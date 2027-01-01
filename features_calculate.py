import pandas as pd

from features import build_historical_features

RAW_FILE = "data/raw_events.parquet"


def main() -> None:
    raw_df = pd.read_parquet(RAW_FILE, engine="pyarrow")
    features_df = build_historical_features(raw_df)
    print(f"Przeliczono cechy dla {len(features_df)} zdarzeń.")


if __name__ == "__main__":
    main()
