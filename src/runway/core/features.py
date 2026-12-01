"""Feature definitions, computed the same way offline (batch over history, for training) and online (streaming, for
serving). The two must agree on every event; the skew check is how the platform knows they still do."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

FEATURE_VERSION = "v3"
FEATURES: tuple[str, ...] = (
    "log_amount", "category", "country_mismatch", "new_device", "log_card_age", "log_merchant_age", "hour",
    "card_tx_1h", "card_tx_24h", "log_card_amount_24h", "merchant_tx_1h",
)
PII: frozenset[str] = frozenset()  # no feature carries a direct identifier; card and merchant ids never reach a model

F = npt.NDArray[np.float64]
IntArr = npt.NDArray[np.int64]


@dataclass(frozen=True, slots=True)
class Events:
    """Payment events at authorisation time, sorted by timestamp."""
    ts: IntArr
    card: IntArr
    merchant: IntArr
    category: IntArr
    amount: F
    country_mismatch: IntArr
    new_device: IntArr
    card_age_days: F
    merchant_age_days: F

    def __len__(self) -> int:
        return int(self.ts.shape[0])

    def take(self, idx: IntArr) -> Events:
        return Events(*(getattr(self, f)[idx] for f in self.__dataclass_fields__))


def _window_counts(ts: IntArr, key: IntArr, amount: F, window: int) -> tuple[F, F]:
    """For each event: number and amount sum of earlier events with the same key inside the window."""
    n = len(ts)
    cnt, tot = np.zeros(n), np.zeros(n)
    order = np.lexsort((ts, key))
    k, t, a = key[order], ts[order], amount[order]
    start = 0
    csum = np.concatenate([[0.0], np.cumsum(a)])
    for i in range(n):
        if i > 0 and k[i] != k[i - 1]:
            start = i
        while start < i and (k[start] != k[i] or t[start] <= t[i] - window):
            start += 1
        cnt[order[i]] = i - start
        tot[order[i]] = csum[i] - csum[start]
    return cnt, tot


def offline(e: Events) -> F:
    """The training-time computation over full history."""
    c1, _ = _window_counts(e.ts, e.card, e.amount, 3600)
    c24, a24 = _window_counts(e.ts, e.card, e.amount, 86400)
    m1, _ = _window_counts(e.ts, e.merchant, e.amount, 3600)
    hour = (e.ts // 3600) % 24
    return np.column_stack([
        np.log1p(e.amount), e.category, e.country_mismatch, e.new_device, np.log1p(e.card_age_days), np.log1p(e.merchant_age_days), hour,
        c1, c24, np.log1p(a24), m1,
    ]).astype(np.float64)


@dataclass
class OnlineState:
    """The serving-time computation: per-card and per-merchant windows updated as events stream in."""
    cards: dict[int, deque[tuple[int, float]]] = field(default_factory=dict)
    merchants: dict[int, deque[int]] = field(default_factory=dict)

    def features(self, ts: int, card: int, merchant: int, category: int, amount: float, mismatch: int, new_device: int,
                 card_age: float, merchant_age: float) -> F:
        q = self.cards.setdefault(card, deque())
        while q and q[0][0] <= ts - 86400:
            q.popleft()
        c24 = len(q)
        a24 = sum(a for _, a in q)
        c1 = sum(1 for t, _ in q if t > ts - 3600)
        mq = self.merchants.setdefault(merchant, deque())
        while mq and mq[0] <= ts - 3600:
            mq.popleft()
        row = np.array([np.log1p(amount), category, mismatch, new_device, np.log1p(card_age), np.log1p(merchant_age), (ts // 3600) % 24,
                        c1, c24, np.log1p(a24), len(mq)], dtype=np.float64)
        q.append((ts, amount))
        mq.append(ts)
        return row

    def run(self, e: Events) -> F:
        return np.vstack([self.features(int(e.ts[i]), int(e.card[i]), int(e.merchant[i]), int(e.category[i]), float(e.amount[i]),
                                        int(e.country_mismatch[i]), int(e.new_device[i]), float(e.card_age_days[i]), float(e.merchant_age_days[i]))
                          for i in range(len(e))]) if len(e) else np.zeros((0, len(FEATURES)))
