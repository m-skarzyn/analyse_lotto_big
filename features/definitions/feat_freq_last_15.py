from collections.abc import Mapping

import pandas as pd

from .base import FeatureContext


def compute(context: FeatureContext, params: Mapping[str, object]) -> pd.Series:
    window = int(params["window"])
    group_codes = context.data["L_GROUP"].astype("category").cat.codes
    prev_group = group_codes.shift(1)
    values = [
        (group_codes.iloc[max(0, i - window):i] == prev_group.iloc[i]).sum()
        if i > 0
        else None
        for i in range(len(context.data))
    ]
    return pd.Series(values, index=context.data.index, dtype="float64")
