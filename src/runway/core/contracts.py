"""Checks a model must pass before it sees traffic: every feature it uses exists online in the same version, in the
order the serving code sends them, and its estimated latency fits the SLO."""

from __future__ import annotations

from runway.core.registry import ModelVersion


def latency_p99_ms(mv: ModelVersion) -> float:
    """Tree-ensemble scoring cost grows with trees x depth; constants measured on the serving pods (2 vCPU)."""
    depth = max(1.0, float(mv.leaves) ** 0.5)
    return float(1.5 + 0.006 * mv.trees * depth)


def check(mv: ModelVersion, online_features: tuple[str, ...], online_version: str, slo_ms: float) -> list[str]:
    problems: list[str] = []
    missing = [f for f in mv.features if f not in online_features]
    if missing:
        problems.append(f"uses features not served online: {', '.join(missing)}")
    if mv.feature_version != online_version:
        problems.append(f"trained on feature version {mv.feature_version}, serving {online_version}")
    trained = tuple(getattr(mv.model, "feature_names", ()) or ())
    if trained and trained != mv.features:
        problems.append("model was trained on a different feature order than its metadata says")
    shared = [f for f in mv.features if f in online_features]
    if not missing and tuple(shared) != tuple(f for f in online_features if f in shared):
        problems.append("feature order differs from the serving contract")
    p99 = latency_p99_ms(mv)
    if p99 > slo_ms:
        problems.append(f"estimated p99 {p99:.0f} ms over the {slo_ms:.0f} ms SLO")
    return problems
