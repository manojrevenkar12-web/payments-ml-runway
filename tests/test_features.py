import numpy as np

from runway.core.features import FEATURES, Events, OnlineState, offline
from runway.core.monitoring import psi, skew


def events(n=400, seed=1):
    r = np.random.default_rng(seed)
    ts = np.sort(r.integers(0, 3 * 86400, n))
    return Events(ts=ts, card=r.integers(0, 30, n), merchant=r.integers(0, 10, n), category=r.integers(0, 8, n), amount=np.round(r.uniform(1, 300, n), 2),
                  country_mismatch=r.integers(0, 2, n), new_device=r.integers(0, 2, n), card_age_days=r.uniform(1, 900, n), merchant_age_days=r.uniform(1, 900, n))


def test_online_streaming_matches_offline_batch_on_every_event():
    e = events()
    assert np.allclose(OnlineState().run(e), offline(e), rtol=0, atol=1e-9)


def test_velocity_windows_count_only_earlier_events_in_the_window():
    e = Events(ts=np.array([0, 100, 4000, 90000]), card=np.zeros(4, dtype=np.int64), merchant=np.zeros(4, dtype=np.int64), category=np.zeros(4, dtype=np.int64),
               amount=np.array([1.0, 2.0, 3.0, 4.0]), country_mismatch=np.zeros(4, dtype=np.int64), new_device=np.zeros(4, dtype=np.int64),
               card_age_days=np.ones(4), merchant_age_days=np.ones(4))
    x = offline(e)
    assert x[:, FEATURES.index("card_tx_1h")].tolist() == [0, 1, 0, 0]
    assert x[:, FEATURES.index("card_tx_24h")].tolist() == [0, 1, 2, 1]


def test_skew_check_names_the_broken_feature_and_psi_sees_a_shift():
    e = events()
    on, off = OnlineState().run(e), offline(e)
    on[:, FEATURES.index("card_tx_24h")] = on[:, FEATURES.index("card_tx_1h")]
    rep = skew(on, off, FEATURES)
    assert not rep.ok(0.02) and list(rep.by_feature) == ["card_tx_24h"]
    r = np.random.default_rng(0)
    assert psi(r.normal(0, 1, 5000), r.normal(0, 1, 5000)) < 0.02
    assert psi(r.normal(0, 1, 5000), r.normal(1, 1, 5000)) > 0.25
