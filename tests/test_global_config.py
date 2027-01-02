import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from io import StringIO
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd

import global_config
import predict
import train


class GlobalConfigTests(unittest.TestCase):
    def test_loads_nullable_iso_minimum_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = os.path.join(tmp, "global_config.json")
            with patch.object(global_config, "CONFIG_FILE", config_path):
                with open(config_path, "w", encoding="utf-8") as config_file:
                    json.dump({"minimum_date": "2020-01-02"}, config_file)
                self.assertEqual(global_config.load_global_config(), date(2020, 1, 2))

                with open(config_path, "w", encoding="utf-8") as config_file:
                    json.dump({"minimum_date": None}, config_file)
                self.assertIsNone(global_config.load_global_config())

    def test_rejects_invalid_minimum_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = os.path.join(tmp, "global_config.json")
            with patch.object(global_config, "CONFIG_FILE", config_path):
                for value in ("2020-1-2", "not-a-date", 20200102):
                    with self.subTest(value=value):
                        with open(config_path, "w", encoding="utf-8") as config_file:
                            json.dump({"minimum_date": value}, config_file)
                        with self.assertRaisesRegex(ValueError, "minimum_date"):
                            global_config.load_global_config()

    def test_filter_is_inclusive_and_null_preserves_all_rows(self):
        observations = pd.DataFrame({
            "DATE_LOS": [
                date(2020, 1, 1),
                date(2020, 1, 2),
                date(2020, 1, 3),
            ],
            "ID_LOS": [1, 2, 3],
        })

        filtered = global_config.filter_observations(observations, date(2020, 1, 2))

        self.assertEqual(filtered["ID_LOS"].tolist(), [2, 3])
        pd.testing.assert_frame_equal(
            global_config.filter_observations(observations, None),
            observations,
        )

    def test_training_filters_before_feature_generation_and_tracks_cutoff(self):
        raw_df = pd.DataFrame({
            "DATE_LOS": [date(2020, 1, day) for day in range(1, 11)],
        })
        featured = pd.DataFrame({
            "DATE_LOS": raw_df["DATE_LOS"],
            "L_GROUP": ["A", "B"] * 5,
            "feat_example": range(10),
        })
        base_model = MagicMock()
        final_model = MagicMock()
        old_bundle = {
            "available_features": ["feat_example"],
            "group_rule": {"columns": ["L_1"]},
            "minimum_date": None,
        }

        with (
            patch.object(train.os, "makedirs"),
            patch.object(train.os.path, "exists", side_effect=lambda path: path == train.RAW_FILE),
            patch.object(train.os, "listdir", return_value=["model_old.joblib"]),
            patch.object(train, "load_config", return_value={"group_rule": {"columns": ["L_1"]}}),
            patch.object(train, "load_global_config", return_value=date(2020, 1, 3)),
            patch.object(train.pd, "read_parquet", return_value=raw_df),
            patch.object(train, "build_historical_features", return_value=featured) as build,
            patch.object(train.joblib, "load", return_value=old_bundle),
            patch.object(train.joblib, "dump") as dump,
            patch.object(train, "LGBMClassifier", side_effect=[base_model, final_model]) as classifier,
            patch.object(
                train,
                "permutation_importance",
                return_value=SimpleNamespace(importances_mean=np.array([0.1])),
            ),
        ):
            train.run_training()

        filtered_input = build.call_args.args[0]
        self.assertEqual(filtered_input["DATE_LOS"].min(), date(2020, 1, 3))
        self.assertEqual(len(filtered_input), 8)
        self.assertEqual(classifier.call_count, 2)
        saved_bundle = dump.call_args.args[0]
        self.assertEqual(saved_bundle["minimum_date"], "2020-01-03")

    def _run_prediction_with_bundle(self, bundle):
        raw_df = pd.DataFrame({
            "DATE_LOS": [date(2020, 1, day) for day in range(1, 6)],
            "ID_LOS": range(1, 6),
        })
        history = pd.DataFrame({
            "DATE_LOS": raw_df["DATE_LOS"],
            "L_GROUP": ["A"] * len(raw_df),
        })
        model = MagicMock()
        model.booster_.pandas_categorical = []
        model.classes_ = np.array(["A", "B"])
        model.predict_proba.return_value = np.array([[0.8, 0.2]])
        bundle.update({
            "version": "test-version",
            "model": model,
            "selected_features": ["feat_example"],
        })
        future_features = pd.DataFrame({"feat_example": [1.0]})
        future_builder = MagicMock(
            return_value=(date(2020, 1, 7), future_features)
        )

        with (
            patch.object(predict.os, "makedirs"),
            patch.object(
                predict.os.path,
                "exists",
                side_effect=lambda path: path != predict.PRED_LOG_FILE,
            ),
            patch.object(predict.os, "listdir", return_value=["model.joblib"]),
            patch.object(predict, "update_from_csv", return_value=0),
            patch.object(predict, "load_global_config", return_value=date(2020, 1, 3)),
            patch.object(predict.pd, "read_parquet", return_value=raw_df),
            patch.object(predict, "build_historical_features", return_value=history) as build,
            patch.object(predict.joblib, "load", return_value=bundle),
            patch.object(predict, "get_future_row_in_memory", future_builder),
            patch.object(pd.DataFrame, "to_parquet"),
            redirect_stdout(StringIO()),
        ):
            predict.run_pipeline()

        return raw_df, build, future_builder, model

    def test_prediction_generates_future_features_from_filtered_history(self):
        raw_df, build, future_builder, model = self._run_prediction_with_bundle({
            "minimum_date": "2020-01-03",
        })

        pd.testing.assert_frame_equal(build.call_args.args[0], raw_df)
        prediction_history = future_builder.call_args.args[0]
        self.assertEqual(prediction_history["DATE_LOS"].min(), date(2020, 1, 3))
        self.assertEqual(len(prediction_history), 3)
        model.predict_proba.assert_called_once()

    def test_prediction_skips_model_with_different_cutoff(self):
        _, _, _, model = self._run_prediction_with_bundle({"minimum_date": None})

        model.predict_proba.assert_not_called()


if __name__ == "__main__":
    unittest.main()
