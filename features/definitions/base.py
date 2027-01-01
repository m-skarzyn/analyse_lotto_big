from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class FeatureContext:
    data: pd.DataFrame
    buckets: pd.DataFrame
    bucket_sum: pd.Series
    bucket_span: pd.Series
    bucket_unique: pd.Series
