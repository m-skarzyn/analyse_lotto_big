import unittest
from unittest.mock import patch

import pandas as pd

import features_calculate


class FeatureCalculationCommandTests(unittest.TestCase):
    def test_reads_raw_events_and_rebuilds_features_without_training(self):
        raw_df = pd.DataFrame({"ID_LOS": [1, 2]})
        features_df = pd.DataFrame({"ID_LOS": [1, 2], "feat_sample": [1, 2]})

        with (
            patch.object(features_calculate.pd, "read_parquet", return_value=raw_df) as read,
            patch.object(
                features_calculate,
                "build_historical_features",
                return_value=features_df,
            ) as build,
        ):
            features_calculate.main()

        read.assert_called_once_with("data/raw_events.parquet", engine="pyarrow")
        build.assert_called_once_with(raw_df)


if __name__ == "__main__":
    unittest.main()
