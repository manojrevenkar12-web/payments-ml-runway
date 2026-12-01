"""The release path: offline gate, contract checks, shadow, canary, production, and rollback. Each step returns a
decision with reasons; the service and the lab both drive it with observations from the traffic."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from runway.core.monitoring import F, recall_at
from runway.core.settings import Settings


@dataclass(frozen=True)
class Policy:
    offline_split: str = "out_of_time"
    contracts: bool = True
    skew_check: bool = True
    shadow: bool = True
    canary: bool = True
    manual_review_weeks: int = 4  # people review matured chargebacks every N weeks and roll back if recall fell


@dataclass
class Verdict:
    ok: bool
    reasons: list[str] = field(default_factory=list)


def offline_gate(cand_auc: float, prod_auc: float, s: Settings) -> Verdict:
    if np.isnan(cand_auc):
        return Verdict(False, ["no holdout labels"])
    if cand_auc - prod_auc < s.offline_gate.min_auc_gain:
        return Verdict(False, [f"holdout AUC {cand_auc:.3f} below production {prod_auc:.3f}"])
    return Verdict(True)


def shadow_verdict(prod: F, cand: F, prod_thr: float, cand_thr: float, fast: np.ndarray, s: Settings) -> Verdict:
    """The candidate scores all live traffic without acting on it. A better model is expected to disagree with
    production, and two models' raw scores are not comparable, so neither blocks. What blocks: a decline rate far off
    budget, or catching clearly less of the fraud issuers reported within days (when there is enough of it)."""
    reasons: list[str] = []
    rate = float((cand >= cand_thr).mean())
    if rate > s.decline_rate * s.shadow.max_decline_rate_ratio:
        reasons.append(f"would decline {rate:.1%} of payments against a {s.decline_rate:.1%} budget")
    if int(fast.sum()) >= s.shadow.min_fast_labels:
        pr, cr = recall_at(prod, fast, prod_thr), recall_at(cand, fast, cand_thr)
        if pr > 0 and cr / pr < s.shadow.min_fast_label_recall_ratio:
            reasons.append(f"catches {cr:.0%} of early-reported fraud vs production's {pr:.0%}")
    return Verdict(not reasons, reasons)


def canary_verdict(cand_slice: F, cand_thr: float, s: Settings) -> Verdict:
    """The candidate makes real decisions for a slice of cards through the serving path. Too small a slice to judge
    fraud; large enough to catch a decline spike before it reaches everyone."""
    if len(cand_slice) < s.canary.min_volume:
        return Verdict(True, ["slice too small to judge"])
    rate = float((cand_slice >= cand_thr).mean())
    if rate > s.decline_rate * s.canary.max_decline_rate_ratio:
        return Verdict(False, [f"declined {rate:.1%} of the canary slice"])
    return Verdict(True)


def canary_slice(keys: np.ndarray, share: float, salt: int = 0) -> np.ndarray:
    """Deterministic slice by entity, so a card sees one model for the whole canary."""
    h = (keys.astype(np.uint64) * np.uint64(2654435761) + np.uint64(salt)) % np.uint64(10_000)
    return h < np.uint64(int(share * 10_000))
