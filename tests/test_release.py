from dataclasses import replace

import numpy as np

from runway.core import rollout
from runway.core.contracts import check, latency_p99_ms
from runway.core.features import FEATURE_VERSION, FEATURES
from runway.core.registry import Registry, Stage, snapshot_hash
from runway.core.settings import settings


def test_contract_check_catches_leaked_columns_wrong_version_shuffled_order_and_slow_models(toy):
    assert check(toy, FEATURES, FEATURE_VERSION, 30) == []
    leak = replace(toy, features=(*FEATURES, "chargeback_signal"))
    assert any("not served online: chargeback_signal" in p for p in check(leak, FEATURES, FEATURE_VERSION, 30))
    assert any("feature version" in p for p in check(replace(toy, feature_version="v2"), FEATURES, FEATURE_VERSION, 30))
    swapped = list(FEATURES)
    swapped[0], swapped[6] = swapped[6], swapped[0]
    toy.model.est.feature_names_in_ = np.array(swapped)
    assert any("different feature order" in p for p in check(toy, FEATURES, FEATURE_VERSION, 30))
    slow = replace(toy, trees=800, leaves=63)
    assert latency_p99_ms(slow) > 30 and any("SLO" in p for p in check(slow, FEATURES, FEATURE_VERSION, 30))


def test_shadow_blocks_decline_spikes_and_weaker_fraud_catch_but_not_disagreement():
    s = settings()
    r = np.random.default_rng(1)
    prod = r.random(20000)
    fast = (r.random(20000) < 0.01).astype(np.int64)
    prod[fast == 1] = 0.999
    good = 1 - prod  # disagrees with production everywhere...
    good[fast == 1] = 0.999  # ...but catches the same reported fraud at the same budget
    assert rollout.shadow_verdict(prod, good, 0.98, float(np.quantile(good, 0.98)), fast, s).ok
    assert not rollout.shadow_verdict(prod, prod, 0.98, 0.5, fast, s).ok  # would decline half of everything
    weak = prod.copy()
    weak[fast == 1] = 0.0
    v = rollout.shadow_verdict(prod, weak, 0.98, 0.98, fast, s)
    assert not v.ok and "early-reported fraud" in v.reasons[0]


def test_canary_slice_is_stable_per_card_and_near_its_share():
    cards = np.arange(100_000)
    a, b = rollout.canary_slice(cards, 0.1, salt=3), rollout.canary_slice(cards, 0.1, salt=3)
    assert np.array_equal(a, b) and 0.09 < a.mean() < 0.11


def test_registry_keeps_one_production_version_and_hashes_training_data(toy):
    reg = Registry()
    v1 = reg.set_stage(reg.register(toy), Stage.PRODUCTION)
    v2 = reg.set_stage(reg.register(toy), Stage.PRODUCTION, "canary passed")
    assert reg.at("card-fraud", Stage.PRODUCTION).version == v2.version
    assert reg.get("card-fraud", v1.version).stage is Stage.ARCHIVED
    x, y = np.ones((3, 2)), np.array([0, 1, 0])
    assert snapshot_hash(x, y, "w1") == snapshot_hash(x, y, "w1") != snapshot_hash(x, y, "w2")
