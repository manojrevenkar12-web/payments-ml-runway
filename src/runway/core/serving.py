"""Model serving: production decides, a canary slice of keys is decided by the canary model, a shadow model scores
everything without acting, and served features are logged so a job can recompute them offline and check skew."""

from __future__ import annotations

import hashlib
import os
import time
from collections import Counter, deque
from typing import Any

import numpy as np
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from runway.core.features import FEATURES
from runway.core.forecast import SeasonalNaive, WithFallback
from runway.core.models import vector
from runway.core.registry import ModelVersion, Registry, Stage
from runway.core.settings import settings


class ScoreIn(BaseModel):
    key: str  # card or entity id: the canary slice is stable per key
    features: dict[str, float]


class ForecastIn(BaseModel):
    series: list[float]
    horizon: int = 7


def in_canary(key: str, share: float) -> bool:
    h = int(hashlib.sha256(key.encode()).hexdigest()[:8], 16) % 10_000
    return h < int(share * 10_000)


def create_app(registry: Registry, forecaster: WithFallback | None = None, log_size: int = 10_000) -> FastAPI:
    app = FastAPI(title="payments-ml-runway serving")
    counts: Counter[str] = Counter()
    latency: deque[float] = deque(maxlen=5000)
    served: deque[dict[str, Any]] = deque(maxlen=log_size)
    fc = forecaster or WithFallback(None, SeasonalNaive())

    def score(mv: ModelVersion, feats: dict[str, float]) -> float:
        x = np.array([[feats.get(f, 0.0) for f in FEATURES]], dtype=np.float64)
        return float(mv.model.predict(vector(mv.features, FEATURES, x))[0])

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "models": {n: [f"{v.ref}:{v.stage.value}" for v in vs if v.stage is not Stage.ARCHIVED] for n, vs in registry.versions.items()}}

    @app.post("/v1/models/{name}/score")
    def score_one(name: str, body: ScoreIn) -> dict[str, Any]:
        t0 = time.perf_counter()
        prod = registry.at(name, Stage.PRODUCTION)
        if prod is None:
            raise HTTPException(503, f"no production version of {name}")
        missing = [f for f in FEATURES if f not in body.features]
        if missing:
            raise HTTPException(422, f"missing features: {', '.join(missing)}")
        decider = prod
        canary = registry.at(name, Stage.CANARY)
        if canary is not None and in_canary(body.key, settings().canary.share):
            decider = canary
        s = score(decider, body.features)
        shadow = registry.at(name, Stage.SHADOW)
        shadow_score = score(shadow, body.features) if shadow is not None else None
        decline = s >= decider.threshold
        counts[f"{decider.ref}:{'decline' if decline else 'approve'}"] += 1
        served.append({"key": body.key, "features": body.features, "model": decider.ref, "score": s, "shadow": shadow_score})
        latency.append((time.perf_counter() - t0) * 1000)
        return {"model": decider.ref, "stage": decider.stage.value, "score": round(s, 6), "decision": "decline" if decline else "approve"}

    @app.get("/v1/served")
    def served_log(n: int = 1000) -> list[dict[str, Any]]:
        """Served features for the offline recompute: the skew check compares them with the batch pipeline's values."""
        return list(served)[-n:]

    @app.post("/v1/forecast")
    def forecast(body: ForecastIn) -> dict[str, Any]:
        out, used = fc.forecast(np.asarray(body.series, dtype=np.float64), body.horizon)
        return {"model": used, "forecast": [round(float(v), 4) for v in out]}

    @app.get("/metrics")
    def metrics() -> Any:
        from fastapi.responses import PlainTextResponse

        lines = ["# TYPE runway_decisions_total counter"]
        for k, v in sorted(counts.items()):
            ref, decision = k.rsplit(":", 1)
            lines.append(f'runway_decisions_total{{model="{ref}",decision="{decision}"}} {v}')
        if latency:
            lines += ["# TYPE runway_latency_p99_ms gauge", f"runway_latency_p99_ms {float(np.percentile(list(latency), 99)):.3f}"]
        return PlainTextResponse("\n".join(lines) + "\n")

    return app


def _load() -> Registry:
    """Models exported by the training pipeline as LightGBM text files plus metadata (RUNWAY_MODELS)."""
    import json
    from pathlib import Path

    import lightgbm as lgb

    from runway.core.models import TreeModel

    reg = Registry()
    root = os.environ.get("RUNWAY_MODELS")
    if not root:
        return reg
    for meta_path in sorted(Path(root).glob("*.json")):
        meta = json.loads(meta_path.read_text())
        booster = lgb.Booster(model_file=str(meta_path.with_suffix(".txt")))
        mv = registry_version(meta, TreeModel(BoosterEstimator(booster)))
        reg.set_stage(reg.register(mv), Stage(meta["stage"]))
    return reg


class BoosterEstimator:
    """A saved LightGBM booster behind the classifier interface TreeModel expects."""

    def __init__(self, booster: Any) -> None:
        self.booster_ = booster

    def predict_proba(self, x: np.ndarray) -> np.ndarray:
        p = np.asarray(self.booster_.predict(x), dtype=np.float64)
        return np.column_stack([1.0 - p, p])


def registry_version(meta: dict[str, Any], model: Any) -> ModelVersion:
    return ModelVersion(name=meta["name"], version=0, kind="lightgbm", features=tuple(meta["features"]), feature_version=meta["feature_version"],
                        threshold=float(meta["threshold"]), model=model, trees=int(meta.get("trees", 0)), leaves=int(meta.get("leaves", 0)))


app = create_app(_load())
