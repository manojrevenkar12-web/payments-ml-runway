"""Onboarding a model built elsewhere (an acquired company's): map its inputs onto our features, then replay
historical requests through its original stack and ours and require the decisions to match before any traffic."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

F = npt.NDArray[np.float64]


@dataclass(frozen=True)
class FeatureMap:
    """How each of the model's inputs is produced from our features: source column and a transform."""
    target: str
    source: str
    transform: Callable[[F], F]


def apply(maps: list[FeatureMap], ours: Mapping[str, F]) -> F:
    missing = [m.source for m in maps if m.source not in ours]
    if missing:
        raise KeyError(f"no such feature on our platform: {', '.join(missing)}")
    return np.column_stack([m.transform(ours[m.source]) for m in maps])


@dataclass(frozen=True)
class Parity:
    requests: int
    decision_agreement: float
    max_abs_diff: float
    worst_inputs: list[str]

    def ok(self, min_agreement: float, max_diff: float) -> bool:
        return self.decision_agreement >= min_agreement and self.max_abs_diff <= max_diff


def parity(original: F, ours: F, threshold: float, inputs_original: F, inputs_ours: F, names: list[str]) -> Parity:
    agree = float(((original >= threshold) == (ours >= threshold)).mean())
    diff = float(np.abs(original - ours).max()) if len(original) else 0.0
    gaps = np.abs(inputs_original - inputs_ours).mean(axis=0)
    worst = [names[i] for i in np.argsort(-gaps)[:3] if gaps[i] > 1e-9]
    return Parity(len(original), agree, diff, worst)
