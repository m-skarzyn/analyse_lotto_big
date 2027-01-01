import json
import importlib
from datetime import timedelta, date
import numpy as np
import pandas as pd
from ingest import compute_l_group
from .definitions.base import FeatureContext

CONFIG_FILE = "features/config.json"
FEATURES_FILE = "data/features_cache.parquet"

def load_config() -> dict:
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    _validate_config(cfg)
    return cfg


def _compute_l_group_with_missing(df: pd.DataFrame, cfg: dict) -> pd.Series:
    """Recompute L_GROUP while preserving NaN rows with incomplete bucket data."""
    cols = cfg["group_rule"]["columns"]
    valid_mask = df[cols].notna().all(axis=1)
    result = pd.Series(np.nan, index=df.index, dtype="object")
    if valid_mask.any():
        result.loc[valid_mask] = compute_l_group(df.loc[valid_mask], cfg)
    return result

_PARAM_SCHEMAS = {
    "feat_prev_group": {"lag": int},
    "feat_lag2_group": {"lag": int},
    "feat_current_year_count": {},
    "feat_prev_3years_count": {"years_back": int},
    "feat_freq_last_15": {"window": int},
    "feat_freq_last_50": {"window": int},
    "feat_draws_since_seen": {},
    "feat_day_of_week": {},
    "feat_prev_bucket_sum": {"lag": int, "stat": str},
    "feat_prev_bucket_span": {"lag": int, "stat": str},
    "feat_prev_unique_buckets": {"lag": int, "stat": str},
    "feat_roll5_bucket_sum_mean": {"window": int, "stat": str},
}


def _validate_config(cfg: dict) -> None:
    if not isinstance(cfg, dict):
        raise ValueError("Konfiguracja cech musi być obiektem JSON.")
    group_rule = cfg.get("group_rule")
    if not isinstance(group_rule, dict):
        raise ValueError("Brak prawidłowej sekcji group_rule w konfiguracji.")
    if (
        not isinstance(group_rule.get("columns"), list)
        or not group_rule["columns"]
        or not all(isinstance(column, str) and column for column in group_rule["columns"])
    ):
        raise ValueError("group_rule.columns musi być niepustą listą nazw kolumn.")
    divisor = group_rule.get("divisor")
    if not isinstance(divisor, (int, float)) or isinstance(divisor, bool) or divisor <= 0:
        raise ValueError("group_rule.divisor musi być liczbą większą od zera.")
    if not isinstance(group_rule.get("separator"), str):
        raise ValueError("group_rule.separator musi być tekstem.")
    features = cfg.get("features")
    if not isinstance(features, list):
        raise ValueError("Pole features musi być listą.")

    names = set()
    for position, feature in enumerate(features):
        if not isinstance(feature, dict):
            raise ValueError(f"Cecha #{position + 1} musi być obiektem.")
        missing = [key for key in ("name", "definition", "params") if key not in feature]
        if missing:
            raise ValueError(
                f"Cecha #{position + 1} nie ma wymaganych pól: {', '.join(missing)}."
            )

        name = feature["name"]
        definition = feature["definition"]
        params = feature["params"]
        if not isinstance(name, str) or not name:
            raise ValueError(f"Cecha #{position + 1} ma błędny name.")
        if name in names:
            raise ValueError(f"Duplikat nazwy cechy: {name}.")
        names.add(name)
        if not isinstance(definition, str) or not definition:
            raise ValueError(f"Cecha {name} ma błędny identyfikator definition.")
        if not isinstance(params, dict):
            raise ValueError(f"params cechy {name} musi być obiektem.")
        if definition not in _PARAM_SCHEMAS:
            raise ValueError(
                f"Nieznana definicja cechy {definition} dla konfiguracji {name}."
            )

        schema = _PARAM_SCHEMAS[definition]
        required_params = set(schema)
        missing_params = [key for key in required_params if key not in params]
        if missing_params:
            raise ValueError(
                f"Cecha {name} nie ma wymaganych parametrów: {', '.join(missing_params)}."
            )
        for key, value in params.items():
            if key not in schema:
                raise ValueError(f"Cecha {name} ma nieznany parametr {key}.")
            expected = schema[key]
            if not isinstance(value, expected) or isinstance(value, bool):
                raise ValueError(
                    f"Parametr {key} cechy {name} musi być typu {expected.__name__}."
                )
        if "lag" in params and params["lag"] < 1:
            raise ValueError(f"Parametr lag cechy {name} musi być >= 1.")
        if "window" in params and params["window"] < 1:
            raise ValueError(f"Parametr window cechy {name} musi być >= 1.")
        if "years_back" in params and params["years_back"] < 1:
            raise ValueError(f"Parametr years_back cechy {name} musi być >= 1.")
        if "stat" in params:
            expected_stat = {
                "feat_prev_bucket_sum": "sum",
                "feat_prev_bucket_span": "span",
                "feat_prev_unique_buckets": "unique",
                "feat_roll5_bucket_sum_mean": "sum",
            }.get(definition)
            if expected_stat is not None and params["stat"] != expected_stat:
                raise ValueError(
                    f"Parametr stat cechy {name} musi być równy {expected_stat}."
                )

        module_name = f"features.definitions.{definition}"
        try:
            module = importlib.import_module(module_name)
        except (ImportError, ModuleNotFoundError) as exc:
            raise ValueError(
                f"Nie można załadować definicji cechy {definition} z {module_name}."
            ) from exc
        if not callable(getattr(module, "compute", None)):
            raise ValueError(
                f"Definicja cechy {definition} nie udostępnia funkcji compute."
            )

def get_next_draw_date(last_date: date) -> date:
    """Wyznacza kolejną datę losowania (Wtorek=1, Czwartek=3, Sobota=5)."""
    wd = last_date.weekday()
    if wd in (1, 3):
        return last_date + timedelta(days=2)
    elif wd == 5:
        return last_date + timedelta(days=3)
    days_ahead = min((d - wd) % 7 or 7 for d in [1, 3, 5])
    return last_date + timedelta(days=days_ahead)

def _apply_feature_definitions(df: pd.DataFrame, buckets: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Waliduje konfigurację i uruchamia wybrane definicje cech."""
    _validate_config(cfg)

    b_sum = buckets.sum(axis=1)
    b_span = buckets.max(axis=1) - buckets.min(axis=1)
    no_data_mask = buckets.isna().any(axis=1)
    b_unique = buckets.nunique(axis=1)

    b_unique[no_data_mask] = np.nan
    b_sum[no_data_mask] = np.nan
    b_span[no_data_mask] = np.nan

    context = FeatureContext(
        data=df,
        buckets=buckets,
        bucket_sum=b_sum,
        bucket_span=b_span,
        bucket_unique=b_unique,
    )
    res = pd.DataFrame(index=df.index)

    for feature in cfg["features"]:
        name = feature["name"]
        definition = feature["definition"]
        module = importlib.import_module(f"features.definitions.{definition}")
        result = module.compute(context, feature["params"])
        if not isinstance(result, pd.Series):
            raise ValueError(f"Definicja {definition} dla cechy {name} nie zwróciła pd.Series.")
        if len(result) != len(df):
            raise ValueError(
                f"Definicja {definition} dla cechy {name} zwróciła "
                f"{len(result)} wierszy zamiast {len(df)}."
            )
        if not result.index.equals(df.index):
            raise ValueError(
                f"Definicja {definition} dla cechy {name} zwróciła niezgodny indeks."
            )
        res[name] = result

    return res

def build_historical_features(raw_df: pd.DataFrame) -> pd.DataFrame:
    cfg = load_config()
    df = raw_df.copy()
    # Odświeżamy L_GROUP i YEAR_LOS na wypadek zmian w config.json
    df["YEAR_LOS"] = pd.to_datetime(df["DATE_LOS"]).dt.year.astype("int32")
    df["L_GROUP"] = _compute_l_group_with_missing(df, cfg)
    
    cols = cfg["group_rule"]["columns"]
    div = cfg["group_rule"]["divisor"]
    buckets = np.floor(df[cols] / div)
    if buckets.notna().all(axis=None):
        buckets = buckets.astype("int32")
    
    feats = _apply_feature_definitions(df, buckets, cfg)
    full_df = pd.concat([df[["ID_LOS", "DATE_LOS", "YEAR_LOS", "L_GROUP"]], feats], axis=1)
    full_df.to_parquet(FEATURES_FILE, engine="pyarrow", index=False)
    return full_df

def get_future_row_in_memory(raw_df: pd.DataFrame) -> tuple[date, pd.DataFrame]:
    cfg = load_config()
    last_date = raw_df["DATE_LOS"].iloc[-1]
    next_date = get_next_draw_date(last_date)
    
    df_hist = raw_df.copy()
    df_hist["YEAR_LOS"] = pd.to_datetime(df_hist["DATE_LOS"]).dt.year.astype("int32")
    df_hist["L_GROUP"] = _compute_l_group_with_missing(df_hist, cfg)
    
    cols = cfg["group_rule"]["columns"]
    div = cfg["group_rule"]["divisor"]
    hist_buckets = np.floor(df_hist[cols] / div)
    if hist_buckets.notna().all(axis=None):
        hist_buckets = hist_buckets.astype("int32")
    
    future_row = pd.DataFrame({
        "ID_LOS": [df_hist["ID_LOS"].iloc[-1] + 1],
        "DATE_LOS": [next_date],
        "YEAR_LOS": [np.int32(next_date.year)],
        "L_GROUP": [np.nan]
    })
    future_buckets = pd.DataFrame(np.nan, index=[0], columns=hist_buckets.columns)
    
    temp_df = pd.concat([df_hist[["ID_LOS", "DATE_LOS", "YEAR_LOS", "L_GROUP"]], future_row], ignore_index=True)
    temp_buckets = pd.concat([hist_buckets, future_buckets], ignore_index=True)
    
    feats = _apply_feature_definitions(temp_df, temp_buckets, cfg)
    return next_date, feats.iloc[[-1]]
