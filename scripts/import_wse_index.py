import csv
from pathlib import Path

import pandas as pd

root = Path(__file__).resolve().parents[1]
source = root / "data/raw/wse-am-rent-index-2026-11.csv"
output = root / "data/processed"

with source.open(encoding="utf-8-sig", newline="") as file:
    rows = list(csv.reader(file, delimiter=";"))

rent_header = ["район", "квартира", "аренда_usd_мес", "аренда_amd_мес"]
sale_header = ["район", "продажа_usd_м2", "продажа_amd_м2"]

rent_start = rows.index(rent_header) + 1
sale_start = rows.index(sale_header) + 1

rent_rows = [
    row for row in rows[rent_start:sale_start - 1]
    if len(row) == 4 and row[0].strip()
]

sale_rows = [
    row for row in rows[sale_start:]
    if len(row) == 3 and row[0].strip()
]

rent = pd.DataFrame(rent_rows, columns=[
    "district", "apartment_type", "rent_usd_month", "rent_amd_month"
])

sale = pd.DataFrame(sale_rows, columns=[
    "district", "sale_usd_sqm", "sale_amd_sqm"
])

for column in ["rent_usd_month", "rent_amd_month"]:
    rent[column] = pd.to_numeric(rent[column], errors="raise")

for column in ["sale_usd_sqm", "sale_amd_sqm"]:
    sale[column] = pd.to_numeric(sale[column], errors="raise")

for frame in [rent, sale]:
    frame["source"] = "WSE.AM"
    frame["reference_date"] = "2026-11-01"
    frame["data_type"] = "published_market_index"

rent.to_csv(output / "wse_rent_index_2026_11.csv", index=False)
sale.to_csv(output / "wse_sale_index_2026_11.csv", index=False)

print(f"Rent index: {len(rent)} rows")
print(f"Sale index: {len(sale)} rows")
print("Import completed successfully.")
