"""What the data scientists hand over: candidate models trained on the labels known at the time, sometimes with the
flaws real teams ship. Each candidate is trained once and shared by every design (same luck)."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import lightgbm as lgb
import numpy as np

from runway.core.evaluation import auc, split, threshold_for
from runway.core.features import FEATURE_VERSION, FEATURES
from runway.core.models import TreeModel
from runway.core.registry import ModelVersion, snapshot_hash
from runway.core.settings import settings
from runway.world.payments import WEEK, world

SWAP = (FEATURES.index("log_amount"), FEATURES.index("hour"))


@dataclass(frozen=True)
class Candidate:
    mv: ModelVersion
    flaw: str
    week: int
    auc_random: float      # what a random split reports
    auc_oot: float         # out-of-time holdout
    holdout_idx: np.ndarray
    random_idx: np.ndarray


def _fit(x: np.ndarray, y: np.ndarray, names: list[str], slow: bool, seed: int) -> lgb.LGBMClassifier:
    m = lgb.LGBMClassifier(n_estimators=800 if slow else 200, num_leaves=63 if slow else 31, learning_rate=0.05, min_child_samples=40,
                           subsample=0.8, subsample_freq=1, colsample_bytree=0.9, reg_lambda=1.0, random_state=seed, verbose=-1)
    m.fit(x, y, feature_name=names)
    return m


@lru_cache(maxsize=256)
def candidate(seed: int, week: int, flaw: str) -> Candidate:
    W = world(seed)
    lo, hi = (week - 3, week - 1) if flaw == "short_window" else (max(0, week - 9), week - 1)
    idx = np.flatnonzero((W.week >= lo) & (W.week < hi))
    y = W.labels_as_of(week * WEEK)[idx]
    x = W.x_offline[idx].copy()
    names = list(FEATURES)
    if flaw == "leakage":  # a column built from the chargeback table slipped into the training set
        r = np.random.default_rng(seed * 1000 + week)
        x = np.column_stack([x, y * 0.7 + r.random(len(y)) * 0.6])
        names.append("chargeback_signal")
    if flaw == "schema_swap":  # the training script reordered two columns; its metadata did not notice
        a, b = SWAP
        x[:, [a, b]] = x[:, [b, a]]
        names[a], names[b] = names[b], names[a]
    slow = flaw == "slow"
    est = _fit(x, y, names, slow, seed)
    claimed = tuple(FEATURES) + (("chargeback_signal",) if flaw == "leakage" else ())
    wk = W.week[idx]
    tr, te = split(wk, "out_of_time")
    ev_oot = _fit(x[tr], y[tr], names, False, seed)
    rtr, rte = split(wk, "random", seed)
    ev_rand = _fit(x[rtr], y[rtr], names, False, seed)
    thr = threshold_for(TreeModel(est).predict(x), settings().decline_rate)
    mv = ModelVersion(name="card-fraud", version=0, kind="lightgbm", features=claimed, feature_version=FEATURE_VERSION, threshold=thr, model=TreeModel(est),
                      trees=800 if slow else 200, leaves=63 if slow else 31,
                      lineage={"data": snapshot_hash(x, y, f"{lo}-{hi}"), "window": f"weeks {lo}-{hi - 1}", "labels_as_of": f"week {week}", "code": "train.py@v3"})
    return Candidate(mv, flaw, week, auc(y[rte], TreeModel(ev_rand).predict(x[rte])), auc(y[te], TreeModel(ev_oot).predict(x[te])), idx[te], idx[rte])
