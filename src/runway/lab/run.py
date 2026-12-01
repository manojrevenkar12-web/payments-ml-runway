"""One simulated 20-week period of card payments for one release design. Weeks 0-5 train the first production model; from
week 6 on, candidates arrive every two weeks and the design decides what serves traffic. Every payment is scored by
whatever the design put in front of it and priced against the truth: fraud let through and good payments declined."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from runway.core import rollout
from runway.core.contracts import check, latency_p99_ms
from runway.core.evaluation import auc
from runway.core.features import FEATURE_VERSION, FEATURES
from runway.core.models import vector
from runway.core.monitoring import skew
from runway.core.registry import ModelVersion
from runway.core.settings import settings
from runway.lab.designs import Design
from runway.lab.train import Candidate, candidate
from runway.world.payments import WEEK, World, world


@dataclass
class Result:
    fraud_loss: float = 0.0
    false_decline: float = 0.0
    cost: float = 0.0
    recall: float = 0.0
    decline_rate: float = 0.0
    fraud_n: int = 0
    caught_n: int = 0
    tx: int = 0
    declined: int = 0
    releases: int = 0
    promoted: int = 0
    bad_promoted: int = 0
    rejected: int = 0
    rollbacks: int = 0
    skew_days: float = 0.0
    weeks_to_prod: list[int] = field(default_factory=list)
    engineer_hours: float = 0.0
    caught_by: dict[str, int] = field(default_factory=dict)
    weekly: list[dict] = field(default_factory=list)
    events: list[str] = field(default_factory=list)


def _scores(mv: ModelVersion, x: np.ndarray, week: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Scores and decisions. A model over its latency SLO times out on a share of requests, which fail open."""
    s = mv.model.predict(vector(mv.features, FEATURES, x))
    decline = s >= mv.threshold
    p99, slo = latency_p99_ms(mv), settings().p99_slo_ms
    if p99 > slo:
        timed_out = np.random.default_rng(seed * 100 + week).random(len(s)) < min(0.6, 1 - slo / p99)
        decline &= ~timed_out
    return s, decline


def _live_recall(mv: ModelVersion, W: World, week: int) -> tuple[float, float]:
    idx = W.week == week
    _, d = _scores(mv, W.serving_features(week, 0), week, W.seed)  # truth check on correct features
    y = W.fraud[idx] == 1
    return float(d[y].mean()) if y.any() else 0.0, float(d.mean())


def run(design: Design, seed: int) -> Result:
    W = world(seed)
    s, w, p = settings(), W.w, design.policy
    res = Result()
    hist = w["history_weeks"]
    prod = candidate(seed, hist, "none").mv
    previous: list[ModelVersion] = []
    pipeline: dict | None = None  # {"cand": Candidate, "stage": "shadow"|"canary", "since": week}
    pending: list[Candidate] = []
    bug_until: int | None = None
    b = w["skew_bug"]
    fp_share = w["costs"]["false_decline_share"]
    promoted_at: dict[str, int] = {}

    def promote(c: Candidate, week: int, how: str) -> None:
        nonlocal prod
        r_new, d_new = _live_recall(c.mv, W, week)
        r_old, _ = _live_recall(prod, W, week)
        bad = c.flaw in ("leakage", "slow", "schema_swap") or r_new < r_old - 0.05 or d_new > 1.5 * s.decline_rate
        res.bad_promoted += int(bad)
        res.promoted += 1
        res.weeks_to_prod.append(week - c.week)
        previous.append(prod)
        prod = c.mv
        promoted_at[c.mv.lineage["labels_as_of"]] = week
        res.events.append(f"week {week}: candidate from week {c.week} ({c.flaw}) {how}{' — worse than what it replaced' if bad else ''}")

    def reject(c: Candidate, week: int, why: str, where: str) -> None:
        res.rejected += 1
        res.caught_by[where] = res.caught_by.get(where, 0) + 1
        res.events.append(f"week {week}: candidate from week {c.week} ({c.flaw}) stopped at {where}: {why}")

    for week in range(hist, w["weeks"]):
        # 1. new candidates enter the release path
        if week > hist and (week - hist) % w["candidates"]["every_weeks"] == 0:
            c = candidate(seed, week, W.candidate_flaw(week))
            res.releases += 1
            res.engineer_hours += w["costs"]["engineer_hours_per_platform_release" if design.platform else "engineer_hours_per_manual_release"]
            ok = True
            if p.contracts:
                problems = check(c.mv, FEATURES, FEATURE_VERSION, s.p99_slo_ms)
                if problems:
                    reject(c, week, "; ".join(problems), "contract check")
                    ok = False
            if ok:
                holdout, cand_auc = (c.holdout_idx, c.auc_oot) if p.offline_split == "out_of_time" else (c.random_idx, c.auc_random)
                y = W.labels_as_of(week * WEEK)[holdout]
                prod_auc = auc(y, prod.model.predict(vector(prod.features, FEATURES, W.x_offline[holdout])))
                v = rollout.offline_gate(cand_auc, prod_auc, s)
                if not v.ok:
                    reject(c, week, v.reasons[0], "offline gate")
                    ok = False
            if ok:
                if p.shadow or p.canary:
                    pending.append(c)
                else:
                    promote(c, week, "deployed straight to all traffic")
        if pipeline is None and pending:
            pipeline = {"cand": pending.pop(), "stage": "trial", "since": week}
            pending.clear()  # an older candidate waiting behind a newer one is dropped

        # 2. serve the week
        idx = np.flatnonzero(W.week == week)
        x = W.serving_features(week, bug_until)
        if p.skew_check:
            sample = np.random.default_rng(seed * 7 + week).choice(len(idx), min(s.skew_sample, len(idx)), replace=False)
            rep = skew(x[sample], W.x_offline[idx][sample], FEATURES, s.skew_tolerance)
            if not rep.ok(s.skew_max_mismatch) and bug_until is None:
                bug_until = int(W.events.ts[idx][0]) + 86400  # daily check: found and rolled back on day one
                res.events.append(f"week {week}: skew check: {rep.mismatched_share:.0%} of sampled payments differ online vs offline "
                                  f"({', '.join(rep.by_feature)}); pipeline release rolled back")
                x = W.serving_features(week, bug_until)
        bug_live = (W.events.ts[idx] >= b["start_week"] * WEEK) & (W.events.ts[idx] < min((b["start_week"] + b["weeks"]) * WEEK, bug_until or 2**62))
        res.skew_days += float(bug_live.mean()) * 7
        s_p, d_p = _scores(prod, x, week, seed)
        scores, declines = s_p.copy(), d_p.copy()
        canary_mask = np.zeros(len(idx), dtype=bool)
        if pipeline and p.canary:
            cmv = pipeline["cand"].mv
            canary_mask = rollout.canary_slice(W.events.card[idx], s.canary.share, salt=week)
            s_c, d_c = _scores(cmv, x, week, seed)
            scores[canary_mask], declines[canary_mask] = s_c[canary_mask], d_c[canary_mask]
        y = W.fraud[idx] == 1
        amt = W.events.amount[idx]
        fl, fd = float(amt[y & ~declines].sum()), float(amt[~y & declines].sum()) * fp_share
        res.fraud_loss += fl
        res.false_decline += fd
        res.fraud_n += int(y.sum())
        res.caught_n += int((y & declines).sum())
        res.tx += len(idx)
        res.declined += int(declines.sum())
        res.weekly.append({"week": week, "fraud_loss": fl, "false_decline": fd, "recall": float(declines[y].mean()), "decline_rate": float(declines.mean()),
                           "model": prod.lineage["labels_as_of"], "stage": pipeline["stage"] if pipeline else "", "skew": float(bug_live.mean())})

        # 3. end of week: release steps on what was observed
        if pipeline:  # one trial week: shadow on all traffic, canary on a slice of cards
            c = pipeline["cand"]
            s_c, _ = _scores(c.mv, x, week, seed)
            verdicts: list[tuple[str, rollout.Verdict]] = []
            fast = ((W.fast[idx] == 1) & (W.label_ts[idx] < (week + 1) * WEEK)).astype(np.int64)
            if p.shadow:
                verdicts.append(("shadow", rollout.shadow_verdict(s_p, s_c, prod.threshold, c.mv.threshold, fast, s)))
            if p.canary:
                verdicts.append(("canary", rollout.canary_verdict(s_c[canary_mask], c.mv.threshold, s)))
            failed = [(where, v) for where, v in verdicts if not v.ok]
            if failed:
                reject(c, week, "; ".join(failed[0][1].reasons), failed[0][0])
            else:
                promote(c, week + 1, "promoted after " + " and ".join(where for where, _ in verdicts))
            pipeline = None
        # people notice: a decline spike gets merchant complaints within days; fraud only shows when chargebacks mature
        if p.manual_review_weeks and previous:
            spike = declines.mean() > 3 * s.decline_rate
            review = (week - hist) % p.manual_review_weeks == p.manual_review_weeks - 1
            weak = False
            if review:  # recall four weeks back, on the chargebacks that have arrived by now
                back = np.flatnonzero(W.week == week - 4)
                known = W.labels_as_of((week + 1) * WEEK)[back] == 1
                if known.sum() > 20:
                    _, dv = _scores(prod, W.serving_features(week - 4, bug_until), week - 4, seed)
                    weak = float(dv[known].mean()) < 0.5
            if spike or weak:
                res.rollbacks += 1
                res.engineer_hours += 8
                res.events.append(f"week {week}: rolled back to the previous model ({'decline spike' if spike else 'recall fell on matured chargebacks'})")
                prod = previous.pop()

    res.cost = res.fraud_loss + res.false_decline
    res.recall = res.caught_n / max(1, res.fraud_n)
    res.decline_rate = res.declined / max(1, res.tx)
    return res
