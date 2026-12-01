"""Every experiment the README reports, per split. Per seed, the world and its candidate models are built once and every
design replays the same weeks."""

from __future__ import annotations

from dataclasses import asdict

import numpy as np

from runway.lab import gpu, onboard
from runway.lab.designs import DESIGNS
from runway.lab.run import run
from runway.world.payments import load_world

KEYS = ["cost", "fraud_loss", "false_decline", "recall", "decline_rate", "releases", "promoted", "bad_promoted", "rejected", "rollbacks", "skew_days", "engineer_hours"]


def one_seed(seed: int) -> dict:
    out = {d.name: asdict(run(d, seed)) for d in DESIGNS}
    for r in out.values():
        r["mean_weeks_to_prod"] = float(np.mean(r["weeks_to_prod"])) if r["weeks_to_prod"] else float("nan")
    return {"seed": seed, "designs": out, "onboarding": onboard.run(seed), "gpu": gpu.run(seed)}


def paired_ci(a: list[float], b: list[float], n: int = 4000) -> list[float]:
    d = np.array(a) - np.array(b)
    r = np.random.default_rng(7)
    boots = np.sort([float(r.choice(d, len(d)).mean()) for _ in range(n)])
    return [float(d.mean()), float(boots[int(0.025 * n)]), float(boots[int(0.975 * n)])]


def run_split(split: str) -> dict:
    seeds = load_world()["seeds"][split]
    # Sequential: LightGBM already uses every core, and process pools on top of its OpenMP threads stalled.
    qs = []
    for seed in seeds:
        qs.append(one_seed(seed))
        print(f"seed {seed} done", flush=True)
    names = [d.name for d in DESIGNS]
    mean = {n: {k: float(np.mean([q["designs"][n][k] for q in qs])) for k in KEYS} for n in names}
    for n in names:
        w2p = [x for q in qs for x in q["designs"][n]["weeks_to_prod"]]
        mean[n]["weeks_to_prod"] = float(np.mean(w2p)) if w2p else float("nan")
        caught: dict[str, float] = {}
        for q in qs:
            for k, v in q["designs"][n]["caught_by"].items():
                caught[k] = caught.get(k, 0) + v / len(qs)
        mean[n]["caught_by"] = caught
    vs = {n: {"cost": paired_ci([q["designs"][n]["cost"] for q in qs], [q["designs"]["PLATFORM"]["cost"] for q in qs])} for n in names if n != "PLATFORM"}
    onb = [m for q in qs for m in q["onboarding"]["models"]]
    issues = sorted({m["issue"] for m in onb})
    onboarding = {i: {"caught": float(np.mean([m["caught"] for m in onb if m["issue"] == i])),
                      "agreement": float(np.mean([m["agreement"] for m in onb if m["issue"] == i])),
                      "harm": float(np.mean([m["harm_per_replay"] for m in onb if m["issue"] == i])),
                      "fix_days": float(np.mean([m["fix_days"] for m in onb if m["issue"] == i])),
                      "worst": next((m["worst"] for m in onb if m["issue"] == i), [])} for i in issues}
    g = {k: float(np.mean([q["gpu"][k] for q in qs])) for k in ("planner_usd_month", "a100_always_on_usd_month", "l4_always_on_usd_month", "slo_met_days", "days")}
    g["planner_instance"] = qs[0]["gpu"]["planner_instance"]
    return {"split": split, "seeds": seeds, "mean": mean, "vs_platform": vs, "onboarding": onboarding, "gpu": g,
            "events": {n: qs[0]["designs"][n]["events"] for n in names}, "per_seed": [{"seed": q["seed"], **{n: q["designs"][n]["cost"] for n in names}} for q in qs]}
