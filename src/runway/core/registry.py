"""Model registry with stages and lineage. In production this is backed by MLflow (or Vertex Model Registry); the
in-memory form is what the service and the lab use, and `MlflowSink` mirrors every change into MLflow."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Any, Protocol

import numpy as np
import numpy.typing as npt


class Stage(StrEnum):
    CANDIDATE = "candidate"
    SHADOW = "shadow"
    CANARY = "canary"
    PRODUCTION = "production"
    ARCHIVED = "archived"
    REJECTED = "rejected"


class Predictor(Protocol):
    def predict(self, x: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]: ...


@dataclass(frozen=True)
class ModelVersion:
    name: str
    version: int
    kind: str  # lightgbm, xgboost, sklearn, tsfm
    features: tuple[str, ...]  # what the model was trained on, in order
    feature_version: str
    threshold: float
    model: Predictor
    stage: Stage = Stage.CANDIDATE
    trees: int = 0
    leaves: int = 0
    metrics: dict[str, float] = field(default_factory=dict)
    lineage: dict[str, str] = field(default_factory=dict)
    notes: tuple[str, ...] = ()

    @property
    def ref(self) -> str:
        return f"{self.name}:v{self.version}"


def snapshot_hash(x: npt.NDArray[Any], y: npt.NDArray[Any], extra: str = "") -> str:
    """Content hash of a training set: the same data and settings always give the same id."""
    h = hashlib.sha256()
    h.update(np.ascontiguousarray(x).tobytes())
    h.update(np.ascontiguousarray(y).tobytes())
    h.update(extra.encode())
    return h.hexdigest()[:16]


class Sink(Protocol):
    def record(self, mv: ModelVersion, event: str) -> None: ...


class Registry:
    def __init__(self, sinks: tuple[Sink, ...] = ()) -> None:
        self.versions: dict[str, list[ModelVersion]] = {}
        self.log: list[tuple[str, str, str]] = []
        self.sinks = sinks

    def register(self, mv: ModelVersion) -> ModelVersion:
        xs = self.versions.setdefault(mv.name, [])
        mv = replace(mv, version=len(xs) + 1)
        xs.append(mv)
        self._emit(mv, "registered")
        return mv

    def get(self, name: str, version: int) -> ModelVersion:
        return self.versions[name][version - 1]

    def set_stage(self, mv: ModelVersion, stage: Stage, why: str = "") -> ModelVersion:
        if stage is Stage.PRODUCTION:
            for i, other in enumerate(self.versions[mv.name]):
                if other.stage is Stage.PRODUCTION and other.version != mv.version:
                    self.versions[mv.name][i] = replace(other, stage=Stage.ARCHIVED)
        new = replace(mv, stage=stage, notes=(*mv.notes, why) if why else mv.notes)
        self.versions[mv.name][mv.version - 1] = new
        self._emit(new, f"{stage.value}: {why}" if why else stage.value)
        return new

    def at(self, name: str, stage: Stage) -> ModelVersion | None:
        for mv in reversed(self.versions.get(name, [])):
            if mv.stage is stage:
                return mv
        return None

    def _emit(self, mv: ModelVersion, event: str) -> None:
        self.log.append((mv.ref, mv.stage.value, event))
        for s in self.sinks:
            s.record(mv, event)


class MlflowSink:
    """Mirror registry changes into MLflow: one run per version, stage as a tag, lineage as params."""

    def __init__(self, tracking_uri: str, experiment: str = "payments-ml-runway") -> None:
        import mlflow

        self.mlflow = mlflow
        mlflow.set_tracking_uri(tracking_uri)
        mlflow.set_experiment(experiment)
        self.runs: dict[str, str] = {}

    def record(self, mv: ModelVersion, event: str) -> None:
        run_id = self.runs.get(mv.ref)
        with self.mlflow.start_run(run_id=run_id, run_name=mv.ref) as run:
            self.runs[mv.ref] = run.info.run_id
            if run_id is None:
                self.mlflow.log_params({"kind": mv.kind, "feature_version": mv.feature_version, "features": ",".join(mv.features), **mv.lineage})
                self.mlflow.log_metrics(mv.metrics)
            self.mlflow.set_tags({"stage": mv.stage.value, "last_event": event})
