"""Skew, drift and guardrail statistics. Pure functions over arrays, so serving, pipelines and the lab share them."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

F = npt.NDArray[np.float64]


def psi(expected: F, actual: F, bins: int = 10) -> float:
    """Population stability index of `actual` against `expected`, on quantile bins of `expected`."""
    if len(expected) == 0 or len(actual) == 0:
        return 0.0
    edges = np.unique(np.quantile(expected, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        edges = np.array([-np.inf, float(np.median(expected)), np.inf])
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.histogram(expected, edges)[0] / len(expected)
    a = np.histogram(actual, edges)[0] / len(actual)
    e, a = np.clip(e, 1e-4, None), np.clip(a, 1e-4, None)
    return float(np.sum((a - e) * np.log(a / e)))


@dataclass(frozen=True, slots=True)
class SkewReport:
    sampled: int
    mismatched_share: float
    by_feature: dict[str, float]

    def ok(self, max_share: float) -> bool:
        return self.mismatched_share <= max_share


def skew(online: F, offline: F, names: tuple[str, ...], tol: float = 1e-6) -> SkewReport:
    """Online features logged at serving time against the same events recomputed offline."""
    diff = np.abs(online - offline) > tol
    return SkewReport(int(online.shape[0]), float(diff.any(axis=1).mean()) if len(online) else 0.0,
                      {n: float(diff[:, i].mean()) for i, n in enumerate(names) if diff[:, i].any()})


def drift(reference: F, current: F, names: tuple[str, ...]) -> dict[str, float]:
    return {n: psi(reference[:, i], current[:, i]) for i, n in enumerate(names)}


def recall_at(scores: F, labels: npt.NDArray[np.int64], threshold: float) -> float:
    pos = labels == 1
    return float((scores[pos] >= threshold).mean()) if pos.any() else float("nan")
