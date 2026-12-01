"""GPU provisioning for the time-series foundation model: the planner against two always-on set-ups, over a month
of nightly batch forecasts and online requests whose peak varies by day."""

from __future__ import annotations

import yaml

from runway.core.gpu import Instance, always_on, plan
from runway.core.settings import CONFIG
from runway.world.payments import load_world, rng


def run(seed: int) -> dict:
    cfg = yaml.safe_load((CONFIG / "platform.yaml").read_text())["tsfm"]
    its = [Instance(**i) for i in cfg["instances"]]
    w = load_world()["gpu"]
    r = rng(seed, "gpu")
    days = [float(r.uniform(*w["online_rps"])) for _ in range(30)]
    planned = [plan(its, w["series_per_night"], cfg["batch_window_hours"], d, cfg["online_p99_slo_ms"]) for d in days]
    a100 = next(i for i in its if "A100" in i.name)
    l4 = next(i for i in its if "L4" in i.name)
    # always-on sized for the busiest night and peak, so it never misses the window
    a100_n = max(1, -(-w["series_per_night"] // int(a100.series_per_sec * 3600 * cfg["batch_window_hours"])))
    l4_n = max(-(-w["series_per_night"] // int(l4.series_per_sec * 3600 * cfg["batch_window_hours"])), -(-int(max(days)) // 25))
    return {"planner_usd_month": sum(p.usd_per_day for p in planned), "a100_always_on_usd_month": always_on(a100, int(a100_n)) * 30,
            "l4_always_on_usd_month": always_on(l4, int(l4_n)) * 30, "a100_replicas": int(a100_n), "l4_replicas": int(l4_n),
            "planner_instance": planned[0].instance, "planner_batch_replicas": max(p.batch_replicas for p in planned),
            "planner_online_replicas_max": max(p.online_replicas for p in planned), "slo_met_days": sum(p.meets_slo for p in planned), "days": len(days)}
