"""Forecasting behind one interface: a time-series foundation model when it is healthy, a seasonal-naive baseline
when it is not, so a GPU outage degrades forecasts instead of failing them."""

from __future__ import annotations

import time
from typing import Protocol

import numpy as np
import numpy.typing as npt

F = npt.NDArray[np.float64]


class Forecaster(Protocol):
    name: str

    def forecast(self, series: F, horizon: int) -> F: ...


class SeasonalNaive:
    name = "seasonal-naive"

    def __init__(self, season: int = 7) -> None:
        self.season = season

    def forecast(self, series: F, horizon: int) -> F:
        if len(series) == 0:
            return np.zeros(horizon)
        s = min(self.season, len(series))
        last = series[-s:]
        return np.array([last[i % s] for i in range(horizon)], dtype=np.float64)


class ChronosForecaster:
    """Pre-trained Chronos-Bolt on GPU (loaded lazily; requires `chronos-forecasting` and torch on the serving image)."""

    def __init__(self, model_id: str = "amazon/chronos-bolt-small", device: str = "cuda") -> None:
        import torch
        from chronos import BaseChronosPipeline

        self.torch = torch
        self.pipe = BaseChronosPipeline.from_pretrained(model_id, device_map=device, torch_dtype=torch.bfloat16)
        self.name = f"chronos:{model_id}"

    def forecast(self, series: F, horizon: int) -> F:
        q = self.pipe.predict(self.torch.tensor(series), prediction_length=horizon)
        return np.asarray(q[0, q.shape[1] // 2].float().cpu().numpy(), dtype=np.float64)  # median quantile


class WithFallback:
    """Use `primary` until it fails `threshold` times in a row, then the fallback for `cooldown_s` seconds."""

    def __init__(self, primary: Forecaster | None, fallback: Forecaster, threshold: int = 3, cooldown_s: float = 60.0) -> None:
        self.primary, self.fallback, self.threshold, self.cooldown = primary, fallback, threshold, cooldown_s
        self.failures = 0
        self.open_until = 0.0
        self.name = primary.name if primary else fallback.name

    def forecast(self, series: F, horizon: int) -> tuple[F, str]:
        if self.primary is not None and time.monotonic() >= self.open_until:
            try:
                out = self.primary.forecast(series, horizon)
                self.failures = 0
                return out, self.primary.name
            except Exception:
                self.failures += 1
                if self.failures >= self.threshold:
                    self.open_until = time.monotonic() + self.cooldown
        return self.fallback.forecast(series, horizon), self.fallback.name
