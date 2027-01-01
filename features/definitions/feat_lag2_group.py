from collections.abc import Mapping

import pandas as pd

from .base import FeatureContext


def compute(context: FeatureContext, params: Mapping[str, object]) -> pd.Series:
    lag = params["lag"]
    return context.data["L_GROUP"].shift(int(lag)).astype("category")
