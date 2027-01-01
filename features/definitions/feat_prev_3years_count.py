from collections.abc import Mapping

import numpy as np
import pandas as pd

from .base import FeatureContext


def compute(context: FeatureContext, params: Mapping[str, object]) -> pd.Series:
    df = context.data
    years_back = int(params["years_back"])
    valid_hist = df.dropna(subset=["L_GROUP"])
    yearly_counts = valid_hist.groupby(["YEAR_LOS", "L_GROUP"]).size().unstack(fill_value=0)
    prev_group = df["L_GROUP"].shift(1)
    values = []

    for position, (idx, row) in enumerate(df.iterrows()):
        target_group = prev_group.iloc[position]
        if pd.isna(target_group) or target_group not in yearly_counts.columns:
            values.append(np.nan if position == 0 else 0.0)
            continue

        current_year = row["YEAR_LOS"]
        existing_years = [
            year
            for year in range(int(current_year) - years_back, int(current_year))
            if year in yearly_counts.index
        ]
        total = (
            yearly_counts.loc[existing_years, target_group].sum()
            if existing_years
            else 0
        )
        values.append(float(total))

    return pd.Series(values, index=df.index, dtype="float64")
