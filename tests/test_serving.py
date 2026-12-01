from fastapi.testclient import TestClient

from runway.core.features import FEATURES
from runway.core.forecast import SeasonalNaive, WithFallback
from runway.core.registry import Registry, Stage
from runway.core.serving import create_app, in_canary


class Down:
    name = "chronos:test"

    def forecast(self, series, horizon):
        raise RuntimeError("gpu node pool scaled to zero")


def test_production_decides_canary_slice_goes_to_canary_shadow_is_logged_not_returned(toy):
    reg = Registry()
    reg.set_stage(reg.register(toy), Stage.PRODUCTION)
    reg.set_stage(reg.register(toy), Stage.CANARY)
    reg.set_stage(reg.register(toy), Stage.SHADOW)
    c = TestClient(create_app(reg))
    feats = dict.fromkeys(FEATURES, 0.0)
    keys = [f"card-{i}" for i in range(200)]
    outs = [c.post("/v1/models/card-fraud/score", json={"key": k, "features": feats}).json() for k in keys]
    assert {o["stage"] for o in outs} == {"production", "canary"}
    assert all((o["stage"] == "canary") == in_canary(k, 0.1) for k, o in zip(keys, outs, strict=True))
    log = c.get("/v1/served", params={"n": 5}).json()
    assert len(log) == 5 and log[0]["shadow"] is not None
    assert "runway_decisions_total" in c.get("/metrics").text
    assert c.post("/v1/models/card-fraud/score", json={"key": "x", "features": {}}).status_code == 422
    assert c.post("/v1/models/other/score", json={"key": "x", "features": feats}).status_code == 503


def test_forecast_falls_back_when_the_foundation_model_fails():
    c = TestClient(create_app(Registry(), WithFallback(Down(), SeasonalNaive(7), threshold=2)))
    r = c.post("/v1/forecast", json={"series": [1, 2, 3, 4, 5, 6, 7], "horizon": 3}).json()
    assert r == {"model": "seasonal-naive", "forecast": [1.0, 2.0, 3.0]}
