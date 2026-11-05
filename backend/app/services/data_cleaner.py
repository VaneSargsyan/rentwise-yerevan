import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[3]
RAW_FILE = BASE_DIR / "data/raw/yerevan_rentals.csv"
CLEAN_FILE = BASE_DIR / "data/processed/yerevan_rentals_clean.csv"

REQUIRED_COLUMNS = [
    "id",
    "district",
    "area_sqm",
    "rooms",
    "floor",
    "total_floors",
    "condition",
    "monthly_rent_amd",
    "source",
    "source_url",
    "collected_at"
]

def clean_data():
    df = pd.read_csv(RAW_FILE, dtype={"id": str})

    missing = set(REQUIRED_COLUMNS) - set(df.columns)

    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    if df.empty:
        print("Dataset is empty. Add real rental listings first.")
        return

    print(f"Original records: {len(df)}")

    df = df.drop_duplicates(subset=["source", "id"])

    numeric_columns = [
        "area_sqm",
        "rooms",
        "floor",
        "total_floors",
        "monthly_rent_amd"
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df["district"] = df["district"].astype("string").str.strip()
    df["condition"] = df["condition"].astype("string").str.strip()
    df["collected_at"] = pd.to_datetime(
        df["collected_at"], errors="coerce"
    )

    df = df.dropna(subset=REQUIRED_COLUMNS)

    df = df[
        (df["area_sqm"] > 0)
        & (df["rooms"] >= 1)
        & (df["rooms"] % 1 == 0)
        & (df["floor"] >= 1)
        & (df["floor"] % 1 == 0)
        & (df["total_floors"] >= df["floor"])
        & (df["total_floors"] % 1 == 0)
        & (df["monthly_rent_amd"] > 0)
    ]

    CLEAN_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CLEAN_FILE, index=False)

    print(f"Clean records: {len(df)}")
    print(f"Saved to: {CLEAN_FILE}")

if __name__ == "__main__":
    clean_data()