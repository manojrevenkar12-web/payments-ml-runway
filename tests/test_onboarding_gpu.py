import numpy as np
import pytest

from runway.core.gpu import Instance, always_on, plan
from runway.core.onboarding import FeatureMap, apply, parity


def test_parity_points_at_the_input_that_differs():
    ours = {"amount_eur": np.array([10.0, 20.0, 30.0]), "hour_local": np.array([1.0, 5.0, 23.0])}
    right = [FeatureMap("amount_cents", "amount_eur", lambda x: x * 100), FeatureMap("hour_utc", "hour_local", lambda x: (x - 1) % 24)]
    wrong = [FeatureMap("amount_cents", "amount_eur", lambda x: x), right[1]]
    theirs = np.column_stack([[1000.0, 2000.0, 3000.0], [0.0, 4.0, 22.0]])
    assert np.allclose(apply(right, ours), theirs)
    scores_old = np.array([0.1, 0.5, 0.9])
    rep = parity(scores_old, np.array([0.1, 0.2, 0.9]), 0.4, theirs, apply(wrong, ours), ["amount_cents", "hour_utc"])
    assert rep.worst_inputs == ["amount_cents"] and not rep.ok(0.995, 0.01)
    with pytest.raises(KeyError):
        apply([FeatureMap("bank_account_age_days", "bank_account_age_days", lambda x: x)], ours)


def test_planner_picks_the_cheapest_type_that_meets_the_slo():
    its = [Instance("L4", 0.85, 120, 180), Instance("A100", 3.67, 520, 90)]
    p = plan(its, 300_000, 4, 30, 400)
    assert p.instance == "L4" and p.meets_slo and p.usd_per_day < always_on(its[1], 1)
    assert plan(its, 300_000, 4, 30, 100).instance == "A100"  # only the A100 meets a 100 ms SLO
