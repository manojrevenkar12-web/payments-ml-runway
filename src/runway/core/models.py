"""Tree models behind one predict interface, carrying the feature names they were actually trained with."""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import numpy.typing as npt


class TreeModel:
    """Wraps a fitted LightGBM, XGBoost or scikit-learn classifier."""

    def __init__(self, est: Any) -> None:
        self.est = est

    @property
    def feature_names(self) -> tuple[str, ...]:
        e = self.est
        if hasattr(e, "booster_"):
            return tuple(e.booster_.feature_name())
        if hasattr(e, "get_booster"):
            names = e.get_booster().feature_names
            return tuple(names) if names else ()
        return tuple(getattr(e, "feature_names_in_", ()))

    def predict(self, x: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)  # fitted with names, scored with arrays in serving order
            return np.asarray(self.est.predict_proba(x)[:, 1], dtype=np.float64)


def vector(names: tuple[str, ...], served: tuple[str, ...], x: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
    """Build the model's input from served features by name. Anything not served becomes 0: the silent failure a
    contract check exists to prevent."""
    idx = {n: i for i, n in enumerate(served)}
    out = np.zeros((x.shape[0], len(names)))
    for j, n in enumerate(names):
        if n in idx:
            out[:, j] = x[:, idx[n]]
    return out
