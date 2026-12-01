"""Typed platform settings from config/platform.yaml."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[3]
CONFIG = Path(os.environ.get("RUNWAY_CONFIG", ROOT / "config"))


class OfflineGate(BaseModel):
    split: str
    min_auc_gain: float


class Shadow(BaseModel):
    max_decline_rate_ratio: float
    min_fast_label_recall_ratio: float
    min_fast_labels: int


class Canary(BaseModel):
    share: float
    max_decline_rate_ratio: float
    min_volume: int


class Settings(BaseModel):
    decline_rate: float
    offline_gate: OfflineGate
    shadow: Shadow
    canary: Canary
    p99_slo_ms: float
    skew_sample: int
    skew_max_mismatch: float
    skew_tolerance: float
    drift_feature_psi: float
    drift_fast_label_ratio: float
    parity_min_agreement: float
    parity_max_abs_diff: float


@lru_cache(maxsize=1)
def settings() -> Settings:
    r = yaml.safe_load((CONFIG / "platform.yaml").read_text())
    return Settings(decline_rate=r["decision"]["decline_rate"], offline_gate=r["offline_gate"], shadow=r["shadow"], canary=r["canary"],
                    p99_slo_ms=r["latency"]["p99_slo_ms"], skew_sample=r["skew"]["sample"], skew_max_mismatch=r["skew"]["max_mismatch_share"],
                    skew_tolerance=r["skew"]["tolerance"], drift_feature_psi=r["drift"]["feature_psi_alert"],
                    drift_fast_label_ratio=r["drift"]["fast_label_rate_ratio_alert"], parity_min_agreement=r["parity"]["min_decision_agreement"],
                    parity_max_abs_diff=r["parity"]["max_abs_score_diff"])
