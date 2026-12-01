"""Provisioning for a time-series foundation model: nightly batch forecasts plus online requests, on GPU node pools
that scale to zero. Picks the cheapest instance type and replica plan that meets the batch window and online SLO."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Instance:
    name: str
    usd_per_hour: float
    series_per_sec: float  # batched throughput for the chosen model size, measured
    online_p99_ms: float   # single request at low load


@dataclass(frozen=True)
class Plan:
    instance: str
    batch_replicas: int
    batch_hours: float
    online_replicas: int
    usd_per_day: float
    meets_slo: bool


def plan(instances: list[Instance], series_per_night: int, batch_window_h: float, peak_rps: float, p99_slo_ms: float,
         online_capacity_rps: float = 25.0, max_replicas: int = 8) -> Plan:
    best: Plan | None = None
    for it in instances:
        need = series_per_night / (it.series_per_sec * 3600 * batch_window_h)
        reps = max(1, int(-(-need // 1)))
        if reps > max_replicas:
            continue
        hours = series_per_night / (it.series_per_sec * 3600 * reps)
        online = max(1, int(-(-peak_rps // online_capacity_rps)))
        ok = it.online_p99_ms <= p99_slo_ms
        cost = it.usd_per_hour * (reps * hours + online * 24)
        p = Plan(it.name, reps, round(hours, 2), online, round(cost, 2), ok)
        if ok and (best is None or p.usd_per_day < best.usd_per_day):
            best = p
    if best is None:
        raise ValueError("no instance type meets the SLO within the replica limit")
    return best


def always_on(it: Instance, replicas: int) -> float:
    return it.usd_per_hour * 24 * replicas
