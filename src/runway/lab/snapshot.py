"""Writes ui/public/snapshot.json for the dashboard from the latest report. Never edit the JSON by hand."""

from __future__ import annotations

import json
import math
from typing import Any

from runway.core.settings import ROOT
from runway.lab.designs import BY_NAME
from runway.lab.report import ISSUE, load
from runway.world.payments import load_world


def clean(x: Any) -> Any:
    if isinstance(x, float) and math.isnan(x):
        return None
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, list):
        return [clean(v) for v in x]
    return x


def write() -> None:
    r = load()
    designs = [{"name": n, "label": BY_NAME[n].label, **{k: v for k, v in m.items() if k != "caught_by"},
                "vs_platform": r["vs_platform"].get(n, {}).get("cost")} for n, m in r["mean"].items()]
    snap = {
        "split": r["split"], "seeds": r["seeds"], "designs": designs,
        "live_weeks": [load_world()["history_weeks"], load_world()["weeks"] - 1],
        "caught_by": r["mean"]["PLATFORM"]["caught_by"],
        "events": r["events"]["PLATFORM"],
        "onboarding": [{"issue": ISSUE.get(k, k), **v} for k, v in r["onboarding"].items()],
        "gpu": r["gpu"], "per_seed": r["per_seed"],
    }
    out = ROOT / "ui" / "public" / "snapshot.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(clean(snap), indent=1, allow_nan=False) + "\n")
    print(f"wrote {out.relative_to(ROOT)}")
