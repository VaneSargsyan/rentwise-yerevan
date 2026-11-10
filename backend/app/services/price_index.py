from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[3]
DATA_PATH = BASE_DIR / "data/processed/wse_rent_index_2026_11.csv"

DISTRICTS = {
    "Арабкир": "Arabkir",
    "Кентрон": "Kentron",
    "Давташен": "Davtashen",
    "Ачапняк": "Ajapnyak",
    "Нор Норк": "Nor Nork",
    "Шенгавит": "Shengavit",
    "Малатия-Себастия": "Malatia-Sebastia",
    "Эребуни": "Erebuni",
    "Аван": "Avan",
    "Канакер-Зейтун": "Kanaker-Zeytun",
    "Норк-Мараш": "Nork-Marash",
    "Нубарашен": "Nubarashen"
}

def calculate_price_index(data_path=DATA_PATH):
    data_path = Path(data_path)

    if not data_path.is_file():
        return []

    df = pd.read_csv(data_path)

    required = [
        "district",
        "apartment_type",
        "rent_amd_month",
        "source",
        "reference_date",
        "data_type"
    ]

    missing = set(required) - set(df.columns)

    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    df["rent_amd_month"] = pd.to_numeric(
        df["rent_amd_month"], errors="coerce"
    )

    df = df.dropna(subset=["rent_amd_month"])
    df = df[df["rent_amd_month"] > 0].copy()

    df["district"] = df["district"].astype(str).str.strip()
    df["apartment_type"] = df["apartment_type"].astype(str).str.strip()

    df = df[df["district"] != "Весь Ереван"]

    result = []

    for district, group in df.groupby("district"):
        prices = {}

        for _, row in group.iterrows():
            apartment_type = row["apartment_type"]

            if apartment_type == "Все квартиры":
                prices["all_apartments"] = int(row["rent_amd_month"])
            elif apartment_type == "1-комн.":
                prices["one_room"] = int(row["rent_amd_month"])
            elif apartment_type == "2-комн.":
                prices["two_rooms"] = int(row["rent_amd_month"])
            elif apartment_type == "3-комн.":
                prices["three_rooms"] = int(row["rent_amd_month"])

        result.append({
            "district": DISTRICTS.get(district, district),
            "district_original": district,
            "published_rent_amd": prices,
            "source": "WSE.AM",
            "reference_date": "2026-11-01"
        })

    return result
