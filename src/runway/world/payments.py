"""The simulated payments world. Cards, merchants and payments with a daily rhythm; card takeovers that test with tiny
amounts and then cash out; a fraud ring that appears mid-quarter in one category; chargebacks that arrive weeks late
and early issuer reports for some fraud. Also the mistakes ML teams make: candidates with leaked labels, too little
data, too many trees or a shuffled feature order, and an online feature pipeline release with a bug.
The platform never imports this module."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
import numpy.typing as npt
import yaml

from runway.core.features import FEATURES, Events, OnlineState, offline

ROOT = Path(__file__).resolve().parents[3]
WEEK = 7 * 86400
F = npt.NDArray[np.float64]
IntArr = npt.NDArray[np.int64]


def load_world() -> dict:
    return yaml.safe_load((ROOT / "config" / "world.yaml").read_text())


def rng(*parts: object) -> np.random.Generator:
    h = hashlib.sha256("|".join(map(str, parts)).encode()).digest()
    return np.random.default_rng(int.from_bytes(h[:8], "little"))


@dataclass
class World:
    seed: int
    w: dict
    events: Events = field(init=False)
    fraud: IntArr = field(init=False)
    pattern: IntArr = field(init=False)  # 0 legit, 1 card takeover, 2 ring
    label_ts: IntArr = field(init=False)  # when the fraud label becomes known (chargeback or issuer report); max int if legit
    fast: IntArr = field(init=False)      # reported by the issuer within days
    week: IntArr = field(init=False)
    x_offline: F = field(init=False)
    x_online: F = field(init=False)

    def __post_init__(self) -> None:
        self._generate()
        self.x_offline = offline(self.events)
        self.x_online = OnlineState().run(self.events)

    def _generate(self) -> None:
        w, r = self.w, rng(self.seed, "world")
        nm, nc, ncat = w["merchants"], w["cards"], w["categories"]
        m_cat = r.integers(0, ncat, nm)
        m_age = np.exp(r.normal(6.0, 1.0, nm))
        m_pop = r.pareto(1.3, nm) + 1
        c_age = np.exp(r.normal(6.5, 1.2, nc))
        c_act = r.pareto(1.5, nc) + 1
        hour_w = np.array([1, 0.6, 0.4, 0.3, 0.3, 0.5, 1, 2, 3, 4, 4.5, 5, 5.5, 5, 4.5, 4.5, 5, 5.5, 6, 6, 5, 4, 3, 2])
        hour_w /= hour_w.sum()
        cols: dict[str, list[np.ndarray]] = {k: [] for k in ("ts", "card", "merchant", "amount", "mismatch", "device", "pattern")}

        def add(ts: np.ndarray, card: np.ndarray, merch: np.ndarray, amt: np.ndarray, mis: np.ndarray, dev: np.ndarray, pat: int) -> None:
            for k, v in zip(cols, (ts, card, merch, amt, mis, dev, np.full(len(ts), pat)), strict=True):
                cols[k].append(v)

        for wk in range(w["weeks"]):
            n = w["tx_per_week"]
            day = r.integers(0, 7, n)
            hr = r.choice(24, n, p=hour_w)
            ts = wk * WEEK + day * 86400 + hr * 3600 + r.integers(0, 3600, n)
            card = r.choice(nc, n, p=c_act / c_act.sum())
            merch = r.choice(nm, n, p=m_pop / m_pop.sum())
            amt = np.round(np.exp(r.normal(3.3 + 0.15 * m_cat[merch], 0.9)), 2)
            amt = np.where(r.random(n) < 0.04, np.round(r.uniform(0.5, 5, n), 2), amt)  # card verifications, small top-ups
            add(ts, card, merch, amt, (r.random(n) < 0.07).astype(int), (r.random(n) < 0.12).astype(int), 0)
            # legitimate look-alikes: shoppers buying several things in a row, travellers on a new phone abroad
            for c in r.choice(nc, 200, replace=False):
                k = int(r.integers(2, 7))
                t0 = wk * WEEK + int(r.integers(0, WEEK - 7200))
                merch_b = r.choice(np.flatnonzero(np.isin(m_cat, [0, 3, 5])), k)
                add(np.sort(t0 + r.integers(0, 7200, k)), np.full(k, c), merch_b, np.round(np.exp(r.normal(3.8, 1.0, k)), 2),
                    np.full(k, int(r.random() < 0.3)), np.full(k, int(r.random() < 0.35)), 0)
            # card takeovers: a few tiny test payments, then cash-out, within two hours
            for c in r.choice(nc, w["compromised_per_week"], replace=False):
                k = int(r.integers(3, 9))
                t0 = wk * WEEK + int(r.integers(0, WEEK - 7200))
                ts_b = np.sort(t0 + r.integers(0, 7200, k))
                tests = int(r.integers(0, 3))
                amt_b = np.concatenate([np.round(r.uniform(0.5, 5, tests), 2), np.round(np.exp(r.normal(5.0, 0.6, k - tests)), 2)])
                merch_b = r.choice(np.flatnonzero(np.isin(m_cat, [0, 3])), k)
                add(ts_b, np.full(k, c), merch_b, amt_b, np.full(k, int(r.random() < 0.4)), np.full(k, int(r.random() < 0.5)), 1)
            # the ring: single mid-size payments in one category on established cards, no velocity signal
            if wk >= w["ring"]["start_week"]:
                k = w["ring"]["per_week"]
                ts_r = wk * WEEK + r.integers(0, WEEK, k)
                merch_r = r.choice(np.flatnonzero(m_cat == w["ring"]["category"]), k)
                add(ts_r, r.choice(nc, k), merch_r, np.round(np.exp(r.normal(4.6, 0.5, k)), 2), (r.random(k) < 0.3).astype(int), (r.random(k) < 0.2).astype(int), 2)

        ts = np.concatenate(cols["ts"]).astype(np.int64)
        order = np.argsort(ts, kind="stable")
        g = {k: np.concatenate(v)[order] for k, v in cols.items()}
        merch = g["merchant"].astype(np.int64)
        card = g["card"].astype(np.int64)
        self.events = Events(ts=ts[order], card=card, merchant=merch, category=m_cat[merch].astype(np.int64), amount=g["amount"].astype(np.float64),
                             country_mismatch=g["mismatch"].astype(np.int64), new_device=g["device"].astype(np.int64),
                             card_age_days=c_age[card], merchant_age_days=m_age[merch])
        self.pattern = g["pattern"].astype(np.int64)
        self.fraud = (self.pattern > 0).astype(np.int64)
        lo, hi = w["chargeback_lag_days"]
        lag = r.integers(lo * 86400, hi * 86400, len(ts))
        fast = (r.random(len(ts)) < w["fast_label_share"]) & (self.fraud == 1)
        lag = np.where(fast, r.integers(2 * 86400, 5 * 86400, len(ts)), lag)
        self.label_ts = np.where(self.fraud == 1, self.events.ts + lag, np.iinfo(np.int64).max)
        self.fast = fast.astype(np.int64)
        self.week = (self.events.ts // WEEK).astype(np.int64)

    # ---- what the platform can see at a point in time ----------------------------------------------------------
    def labels_as_of(self, t: int) -> IntArr:
        """Fraud labels known at time t: 1 if reported by then, else 0 (unknown and legit look the same)."""
        return (self.label_ts <= t).astype(np.int64)

    def serving_features(self, week: int, bug_until: int | None) -> F:
        """Online features as served this week. While the pipeline bug is live, the 24h card velocity is the 1h one."""
        idx = self.week == week
        x = self.x_online[idx].copy()
        b = self.w["skew_bug"]
        start, end = b["start_week"] * WEEK, (b["start_week"] + b["weeks"]) * WEEK
        if bug_until is not None:
            end = min(end, bug_until)
        ts = self.events.ts[idx]
        live = (ts >= start) & (ts < end)
        x[live, FEATURES.index("card_tx_24h")] = x[live, FEATURES.index("card_tx_1h")]
        return x

    def candidate_flaw(self, week: int) -> str:
        r = rng(self.seed, "flaw", week)
        u = r.random()
        acc = 0.0
        for name, p in self.w["candidates"]["flaws"].items():
            acc += p
            if u < acc:
                return name
        return "none"


@lru_cache(maxsize=4)
def world(seed: int) -> World:
    return World(seed, load_world())
