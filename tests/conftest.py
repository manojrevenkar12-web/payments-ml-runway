import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression

from runway.core.features import FEATURE_VERSION, FEATURES
from runway.core.models import TreeModel
from runway.core.registry import ModelVersion


@pytest.fixture
def toy():
    """A tiny model on our features: risk rises with card velocity."""
    r = np.random.default_rng(0)
    x = r.normal(size=(600, len(FEATURES)))
    y = (x[:, FEATURES.index("card_tx_1h")] + r.normal(0, 0.5, 600) > 1.2).astype(int)
    est = LogisticRegression().fit(x, y)
    est.feature_names_in_ = np.array(FEATURES)
    return ModelVersion("card-fraud", 0, "sklearn", FEATURES, FEATURE_VERSION, 0.5, TreeModel(est), trees=200, leaves=31)
