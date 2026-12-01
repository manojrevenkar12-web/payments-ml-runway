"""Onboarding the acquired company's models. Today's path maps inputs by name and assumption and ships; the runway
replays historical requests through both stacks and holds the model until decisions match."""

from __future__ import annotations

import numpy as np

from runway.core.onboarding import FeatureMap, apply, parity
from runway.core.settings import settings
from runway.world.acquired import CODE_MAP, THEIRS, make
from runway.world.payments import load_world

INV = np.argsort(CODE_MAP)  # our code -> theirs


def ident(x: np.ndarray) -> np.ndarray:
    return x


def correct() -> list[FeatureMap]:
    return [FeatureMap("amount_cents", "amount_eur", lambda x: x * 100), FeatureMap("mandate_age_days", "mandate_age_days", ident),
            FeatureMap("failures_30d", "failures_30d", ident), FeatureMap("category_code", "category", lambda x: INV[x.astype(int)].astype(float)),
            FeatureMap("hour_utc", "hour_local", lambda x: (x - 1) % 24), FeatureMap("bank_account_age_days", "bank_account_age_days", ident)]


def naive(issue: str) -> list[FeatureMap]:
    """A straight port: right in every way except the one this model gets wrong."""
    m = correct()
    if issue == "cents_vs_euros":
        m[0] = FeatureMap("amount_cents", "amount_eur", ident)
    if issue == "window_30d_vs_28d":
        m[2] = FeatureMap("failures_30d", "failures_28d", ident)
    if issue == "category_codes":
        m[3] = FeatureMap("category_code", "category", ident)
    if issue == "timezone":
        m[4] = FeatureMap("hour_utc", "hour_local", ident)
    if issue == "missing_feature":
        m[5] = FeatureMap("bank_account_age_days", "mandate_age_days", lambda x: x * 0)
    return m


FIX_DAYS = {"cents_vs_euros": 0.5, "window_30d_vs_28d": 3, "category_codes": 1, "timezone": 0.5, "missing_feature": 5, "none": 0}


def run(seed: int) -> dict:
    w = load_world()["onboarding"]
    s = settings()
    out = []
    for k, issue in enumerate(w["issues"][: w["models"]]):
        a = make(seed, k, issue, w["requests"] * 2)
        old = a.model.predict_proba(a.theirs)[:, 1]
        x_naive = apply(naive(issue), a.ours)
        new = a.model.predict_proba(x_naive)[:, 1]
        rep = parity(old, new, a.threshold, a.theirs, x_naive, THEIRS)
        caught = not rep.ok(s.parity_min_agreement, s.parity_max_abs_diff)
        # cost of shipping the naive port: failed debits it no longer flags, plus good payers it now flags
        flag_old, flag_new = old >= a.threshold, new >= a.threshold
        missed = (a.failed == 1) & flag_old & ~flag_new
        extra = (a.failed == 0) & flag_new & ~flag_old
        harm = float((a.amount[missed] * 0.05 + 3.5).sum() + extra.sum() * 1.0)
        out.append({"model": a.name, "issue": issue, "agreement": rep.decision_agreement, "max_diff": rep.max_abs_diff, "worst": rep.worst_inputs,
                    "caught": caught, "harm_per_replay": harm, "fix_days": FIX_DAYS[issue]})
    return {"models": out}
