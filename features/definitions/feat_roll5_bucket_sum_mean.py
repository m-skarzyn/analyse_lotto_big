from collections.abc import Mapping

import pandas as pd

from .base import FeatureContext


def compute(context: FeatureContext, params: Mapping[str, object]) -> pd.Series:
    window = int(params["window"])
    return context.bucket_sum.rolling(window).mean().shift(1)
