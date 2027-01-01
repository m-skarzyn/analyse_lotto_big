from collections.abc import Mapping

import pandas as pd

from .base import FeatureContext


def compute(context: FeatureContext, params: Mapping[str, object]) -> pd.Series:
    lag = int(params["lag"])
    return context.bucket_unique.shift(lag)
