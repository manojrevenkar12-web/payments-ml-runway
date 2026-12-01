"""Offline evaluation and the decision threshold."""

from __future__ import annotations

import numpy as np
import numpy.typing as npt
from sklearn.metrics import roc_auc_score

F = npt.NDArray[np.float64]
IntArr = npt.NDArray[np.int64]


def auc(y: IntArr, s: F) -> float:
    return float(roc_auc_score(y, s)) if 0 < y.sum() < len(y) else float("nan")


def threshold_for(scores: F, decline_rate: float) -> float:
    """Score above which the model declines `decline_rate` of traffic."""
    return float(np.quantile(scores, 1 - decline_rate))


def split(week: IntArr, split: str, seed: int = 0) -> tuple[npt.NDArray[np.bool_], npt.NDArray[np.bool_]]:
    """Out-of-time: the last labelled week is the holdout. Random: 20% of rows, any week (leaks time and leakage)."""
    if split == "out_of_time":
        last = int(week.max())
        return week < last, week == last
    rng = np.random.default_rng(seed)
    test = rng.random(len(week)) < 0.2
    return ~test, test
