from collections.abc import Mapping

import pandas as pd

from .base import FeatureContext


def compute(context: FeatureContext, params: Mapping[str, object]) -> pd.Series:
    return pd.to_datetime(context.data["DATE_LOS"]).dt.day_of_week.astype("int32")
