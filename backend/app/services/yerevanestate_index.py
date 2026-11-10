from pathlib import Path
import pandas as pd

DATA_PATH = Path(__file__).resolve().parents[3] / "data/processed/yerevanestate_rent_index_2026_11.csv"

def get_yerevanestate_index():
    data_path = Path(DATA_PATH)

    if not data_path.is_file():
        return []

    df = pd.read_csv(data_path)

    required = {"district", "district_en", "month", "rooms", "median_rent_usd_month"}

    if not required.issubset(df.columns):
        raise ValueError("Invalid YerevanEstate dataset")

    df["median_rent_usd_month"] = pd.to_numeric(
        df["median_rent_usd_month"], errors="coerce"
    )

    districts = []

    for district, group in df[df["district_en"] != "Yerevan"].groupby("district_en"):
        prices = {}

        for _, row in group.iterrows():
            price = row["median_rent_usd_month"]

            if pd.notna(price) and price > 0:
                prices[str(row["rooms"])] = int(price)

        districts.append({
            "district": district,
            "median_rent_usd": prices
        })

    return districts
