import json
import os
import tempfile
import unittest
from datetime import date
from unittest.mock import patch

import numpy as np
import pandas as pd

from features import build_historical_features, get_future_row_in_memory, load_config
from features.features import FEATURES_FILE, _apply_feature_definitions
from ingest import compute_l_group


def legacy_features(df: pd.DataFrame, buckets: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    res = pd.DataFrame(index=df.index)
    group_codes = df["L_GROUP"].astype("category").cat.codes
    prev_group = df["L_GROUP"].shift(1)
    valid_hist = df.dropna(subset=["L_GROUP"])
    yearly_counts = valid_hist.groupby(["YEAR_LOS", "L_GROUP"]).size().unstack(fill_value=0)

    b_sum = buckets.sum(axis=1)
    b_span = buckets.max(axis=1) - buckets.min(axis=1)
    no_data_mask = buckets.isna().any(axis=1)
    b_unique = buckets.nunique(axis=1)
    b_unique[no_data_mask] = np.nan
    b_sum[no_data_mask] = np.nan
    b_span[no_data_mask] = np.nan
    stat_map = {"sum": b_sum, "span": b_span, "unique": b_unique}

    for feat in cfg["features"]:
        fname = feat["name"]
        definition = feat["definition"]
        params = feat["params"]

        if definition == "feat_day_of_week":
            res[fname] = pd.to_datetime(df["DATE_LOS"]).dt.weekday.astype("int32")
        elif definition in ("feat_prev_group", "feat_lag2_group"):
            res[fname] = df["L_GROUP"].shift(params["lag"]).astype("category")
        elif definition == "feat_current_year_count":
            cum_in_year = df.groupby(["YEAR_LOS", "L_GROUP"]).cumcount() + 1
            shifted_cum = cum_in_year.shift(1)
            same_year = df["YEAR_LOS"] == df["YEAR_LOS"].shift(1)
            res[fname] = np.where(same_year, shifted_cum, 0.0)
            res.loc[df.index[0], fname] = np.nan
        elif definition == "feat_prev_3years_count":
            k_years = params["years_back"]
            vals = []
            for position, (idx, row) in enumerate(df.iterrows()):
                target_grp = prev_group.iloc[position]
                curr_yr = row["YEAR_LOS"]
                if pd.isna(target_grp) or target_grp not in yearly_counts.columns:
                    vals.append(np.nan if position == 0 else 0.0)
                    continue
                years_range = range(curr_yr - k_years, curr_yr)
                existing_yrs = [y for y in years_range if y in yearly_counts.index]
                total = yearly_counts.loc[existing_yrs, target_grp].sum() if existing_yrs else 0
                vals.append(float(total))
            res[fname] = vals
        elif definition in ("feat_freq_last_15", "feat_freq_last_50"):
            win = params["window"]
            prev_g = group_codes.shift(1)
            res[fname] = [
                (group_codes.iloc[max(0, i - win):i] == prev_g.iloc[i]).sum()
                if i > 0 else np.nan
                for i in range(len(df))
            ]
        elif definition == "feat_draws_since_seen":
            last_seen = {}
            gaps = []
            for i, g in enumerate(df["L_GROUP"]):
                if i == 0 or pd.isna(df["L_GROUP"].iloc[i - 1]):
                    gaps.append(np.nan)
                else:
                    prev_val = df["L_GROUP"].iloc[i - 1]
                    gaps.append(i - 1 - last_seen.get(prev_val, -1))
                if pd.notna(g):
                    last_seen[g] = i
            res[fname] = gaps
        elif definition in (
            "feat_prev_bucket_sum",
            "feat_prev_bucket_span",
            "feat_prev_unique_buckets",
        ):
            stat = params["stat"]
            res[fname] = stat_map[stat].shift(params["lag"])
        elif definition == "feat_roll5_bucket_sum_mean":
            res[fname] = stat_map["sum"].rolling(params["window"]).mean().shift(1)

    return res


class FeatureDefinitionCompatibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_config()
        cls.raw = pd.DataFrame({
            "ID_LOS": [1, 2, 3, 4, 5, 6, 7],
            "DATE_LOS": [
                date(2023, 12, 30),
                date(2024, 1, 2),
                date(2024, 1, 4),
                date(2024, 1, 6),
                date(2024, 1, 9),
                date(2024, 1, 11),
                date(2024, 1, 13),
            ],
            "L_1": [1, 2, 21, 31, 41, 12, 7],
            "L_2": [9, 8, 29, 39, 49, 12, 17],
            "L_3": [11, 12, 31, 41, 48, 22, 27],
            "L_4": [19, 18, 39, 49, 8, 32, 37],
            "L_5": [21, 22, 41, 9, 18, 42, 47],
            "L_6": [29, 28, 49, 19, 28, 43, 37],
        })
        cls.raw["YEAR_LOS"] = pd.to_datetime(cls.raw["DATE_LOS"]).dt.year.astype("int32")
        cls.raw["L_GROUP"] = compute_l_group(cls.raw, cls.cfg)
        cls.raw.loc[5, "L_1"] = np.nan
        cls.divisor = cls.cfg["group_rule"]["divisor"]
        cls.columns = cls.cfg["group_rule"]["columns"]
        cls.buckets = np.floor(cls.raw[cls.columns] / cls.divisor)

    def test_all_features_match_legacy(self):
        new = _apply_feature_definitions(self.raw, self.buckets, self.cfg)
        old = legacy_features(self.raw, self.buckets, self.cfg)
        self.assertTrue(new.index.equals(old.index))
        self.assertEqual(list(new.columns), [f["name"] for f in self.cfg["features"]])
        for name in new.columns:
            pd.testing.assert_series_equal(new[name], old[name], check_names=True)
        self.assertTrue(pd.isna(new["feat_current_year_count"].iloc[0]))
        self.assertEqual(new["feat_current_year_count"].iloc[1], 0.0)
        self.assertEqual(new["feat_current_year_count"].iloc[2], 1.0)
        self.assertEqual(new["feat_freq_last_15"].iloc[2], 2)
        self.assertEqual(new["feat_draws_since_seen"].iloc[2], 0.0)
        self.assertTrue(pd.isna(new["feat_prev_bucket_sum"].iloc[6]))

    def test_missing_and_future_row_behavior(self):
        import features.features as feature_module

        with tempfile.TemporaryDirectory() as tmp:
            cache_path = os.path.join(tmp, "cache.parquet")
            with patch.object(feature_module, "FEATURES_FILE", cache_path):
                next_date, future = get_future_row_in_memory(self.raw)
                self.assertFalse(os.path.exists(cache_path))
        self.assertEqual(len(future), 1)
        self.assertIsInstance(next_date, date)
        self.assertIn("feat_day_of_week", future.columns)
        self.assertIn("feat_prev_group", future.columns)
        self.assertEqual(future.index.tolist(), [len(self.raw)])

    def test_config_validation_errors(self):
        from features.features import _validate_config

        with self.assertRaisesRegex(ValueError, "Nieznana definicja"):
            cfg = json.loads(json.dumps(self.cfg))
            cfg["features"][0]["definition"] = "does_not_exist"
            _validate_config(cfg)
        with self.assertRaisesRegex(ValueError, "Duplikat nazwy"):
            cfg = json.loads(json.dumps(self.cfg))
            cfg["features"][1]["name"] = cfg["features"][0]["name"]
            _validate_config(cfg)
        with self.assertRaisesRegex(ValueError, "wymaganych parametrów"):
            cfg = json.loads(json.dumps(self.cfg))
            cfg["features"][0]["params"] = {}
            _validate_config(cfg)
        with self.assertRaisesRegex(ValueError, "typu int"):
            cfg = json.loads(json.dumps(self.cfg))
            cfg["features"][4]["params"]["window"] = "15"
            _validate_config(cfg)
        with self.assertRaisesRegex(ValueError, "musi być >= 1"):
            cfg = json.loads(json.dumps(self.cfg))
            cfg["features"][4]["params"]["window"] = 0
            _validate_config(cfg)
        with self.assertRaisesRegex(ValueError, "musi być równy"):
            cfg = json.loads(json.dumps(self.cfg))
            cfg["features"][7]["params"]["stat"] = "span"
            _validate_config(cfg)
        with self.assertRaisesRegex(ValueError, "nie udostępnia funkcji compute"):
            cfg = json.loads(json.dumps(self.cfg))
            cfg["features"][0]["definition"] = "feat_prev_group"
            with patch("features.features.importlib.import_module", return_value=object()):
                _validate_config(cfg)

    def test_public_api_and_cache_contains_real_rows_only(self):
        original_file = FEATURES_FILE
        with tempfile.TemporaryDirectory() as tmp:
            import features.features as feature_module
            feature_module.FEATURES_FILE = os.path.join(tmp, "cache.parquet")
            result = build_historical_features(self.raw)
            cache = pd.read_parquet(feature_module.FEATURES_FILE, engine="pyarrow")
            self.assertEqual(len(cache), len(self.raw))
            self.assertEqual(len(result), len(self.raw))
            self.assertEqual(set(cache["DATE_LOS"]), set(result["DATE_LOS"]))
            self.assertTrue(pd.isna(result.loc[5, "L_GROUP"]))
            self.assertTrue(pd.isna(result.loc[6, "feat_prev_bucket_sum"]))
            self.assertTrue(pd.isna(result.loc[6, "feat_prev_group"]))
            feature_module.FEATURES_FILE = original_file


if __name__ == "__main__":
    unittest.main()
