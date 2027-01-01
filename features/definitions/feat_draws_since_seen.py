from collections.abc import Mapping

import pandas as pd

from .base import FeatureContext


def compute(context: FeatureContext, params: Mapping[str, object]) -> pd.Series:
    last_seen: dict[object, int] = {}
    gaps = []
    groups = context.data["L_GROUP"]

    for i, group in enumerate(groups):
        if i == 0 or pd.isna(groups.iloc[i - 1]):
            gaps.append(None)
        else:
            previous = groups.iloc[i - 1]
            gaps.append(i - 1 - last_seen.get(previous, -1))
        if pd.notna(group):
            last_seen[group] = i

    return pd.Series(gaps, index=context.data.index, dtype="float64")
