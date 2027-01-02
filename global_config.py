import json
from datetime import date

import pandas as pd

CONFIG_FILE = "global_config.json"
DATE_COLUMN = "DATE_LOS"


def load_global_config() -> date | None:
    with open(CONFIG_FILE, "r", encoding="utf-8") as config_file:
        config = json.load(config_file)

    if not isinstance(config, dict):
        raise ValueError("global_config.json musi zawierać obiekt JSON.")
    if "minimum_date" not in config:
        raise ValueError("Brak wymaganego pola minimum_date w global_config.json.")

    minimum_date = config["minimum_date"]
    if minimum_date is None:
        return None
    if not isinstance(minimum_date, str):
        raise ValueError("minimum_date musi być datą w formacie YYYY-MM-DD lub null.")

    try:
        parsed_date = date.fromisoformat(minimum_date)
    except ValueError as exc:
        raise ValueError(
            "minimum_date musi być datą w formacie YYYY-MM-DD lub null."
        ) from exc
    if parsed_date.isoformat() != minimum_date:
        raise ValueError("minimum_date musi być w formacie YYYY-MM-DD lub null.")
    return parsed_date


def filter_observations(
    observations: pd.DataFrame,
    minimum_date: date | None,
) -> pd.DataFrame:
    if minimum_date is None:
        return observations.copy()
    if DATE_COLUMN not in observations.columns:
        raise ValueError(f"Brak wymaganej kolumny {DATE_COLUMN} w danych.")

    dates = pd.to_datetime(observations[DATE_COLUMN], errors="raise").dt.date
    return observations.loc[dates >= minimum_date].copy()
