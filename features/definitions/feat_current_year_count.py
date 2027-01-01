from collections.abc import Mapping

import numpy as np
import pandas as pd

from .base import FeatureContext


def compute(context: FeatureContext, params: Mapping[str, object]) -> pd.Series:
    df = context.data
    cum_in_year = df.groupby(["YEAR_LOS", "L_GROUP"]).cumcount() + 1
    shifted_cum = cum_in_year.shift(1)
    same_year = df["YEAR_LOS"] == df["YEAR_LOS"].shift(1)
    result = pd.Series(
        np.where(same_year, shifted_cum, 0.0),
        index=df.index,
        dtype="float64",
    )
    if len(result):
        result.iloc[0] = np.nan
    return result
