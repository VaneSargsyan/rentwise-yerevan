from pathlib import Path
import pandas as pd

source = Path("data/raw/yerevanestate-rent-2026-11.csv")
target = Path("data/processed/yerevanestate_rent_index_2026_11.csv")

df = pd.read_csv(source, comment="#")

required = [
    "district",
    "district_en",
    "month",
    "rooms",
    "median_rent_usd_month"
]

if not set(required).issubset(df.columns):
    raise ValueError("Missing required columns")

df["median_rent_usd_month"] = pd.to_numeric(
    df["median_rent_usd_month"],
    errors="coerce"
)

df["source"] = "YerevanEstate"
df["currency"] = "USD"
df["data_type"] = "published_median_asking_rent"

df.to_csv(target, index=False)

print("Imported:", len(df))
print("Missing prices:", df["median_rent_usd_month"].isna().sum())
print("Saved:", target)
