"""An acquired company's direct-debit failure models (GoCardless-style), built on its own feature definitions:
amounts in cents, a 30-day failure window, its own category codes, UTC hours and a bank-account age we do not store.
Each model comes with one way a straight port onto our features goes wrong."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import xgboost as xgb

from runway.world.payments import rng

THEIRS = ["amount_cents", "mandate_age_days", "failures_30d", "category_code", "hour_utc", "bank_account_age_days"]
OURS = ["amount_eur", "mandate_age_days", "failures_28d", "failures_30d", "category", "hour_local", "bank_account_age_days"]
CODE_MAP = np.array([3, 7, 0, 5, 1, 9, 2, 8, 4, 6])  # their category code -> ours


@dataclass(frozen=True)
class Acquired:
    name: str
    issue: str
    model: xgb.XGBClassifier
    threshold: float
    theirs: np.ndarray  # replay inputs, their definitions
    ours: dict[str, np.ndarray]  # the same requests as our platform stores them
    failed: np.ndarray
    amount: np.ndarray


def make(seed: int, k: int, issue: str, n: int) -> Acquired:
    r = rng(seed, "acquired", k)
    amt = np.round(np.exp(r.normal(4.0 + 0.2 * k, 0.9, n)), 2)
    mandate = np.exp(r.normal(5.0, 1.2, n))
    f28 = r.poisson(0.3, n).astype(float)
    f30 = f28 + r.binomial(1, 0.08, n)
    code = r.integers(0, 10, n)
    hour_utc = r.integers(0, 24, n)
    acct = np.exp(r.normal(6.5, 1.0, n))
    logit = -3.2 + 0.35 * np.log(amt) - 0.25 * np.log1p(mandate) + 0.9 * f30 + 0.25 * (code % 3) - 0.3 * np.log1p(acct) / 2 + 0.4 * ((hour_utc < 6) | (hour_utc > 21))
    failed = (r.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    theirs = np.column_stack([amt * 100, mandate, f30, code, hour_utc, acct])
    half = n // 2
    model = xgb.XGBClassifier(n_estimators=150, max_depth=4, learning_rate=0.08, subsample=0.9, random_state=k, verbosity=0)
    model.fit(theirs[:half], failed[:half])
    thr = float(np.quantile(model.predict_proba(theirs[:half])[:, 1], 0.9))
    ours = {"amount_eur": amt, "mandate_age_days": mandate, "failures_28d": f28, "failures_30d": f30, "category": CODE_MAP[code].astype(float),
            "hour_local": ((hour_utc + 1) % 24).astype(float), "bank_account_age_days": acct}
    sl = slice(half, n)
    return Acquired(f"acquired-dd-{k + 1}", issue, model, thr, theirs[sl], {kk: v[sl] for kk, v in ours.items()}, failed[sl], amt[sl])
