from pathlib import Path
import pandas as pd

path = Path("data/processed/yerevan_rentals_clean.csv")
df = pd.read_csv(path)

required = [
    "district", "area_sqm", "rooms",
    "floor", "total_floors", "condition",
    "monthly_rent_amd"
]

print("Total records:", len(df))
print("Missing values:", df[required].isna().sum().sum())
print("Duplicate rows:", df.duplicated().sum())

invalid = (
    (df["area_sqm"] <= 0)
    | (df["rooms"] <= 0)
    | (df["floor"] < 0)
    | (df["total_floors"] < 1)
    | (df["floor"] > df["total_floors"])
    | (df["monthly_rent_amd"] <= 0)
)

print("Invalid records:", int(invalid.sum()))
print("District coverage:", df["district"].nunique(), "/ 12")

if invalid.any():
    print("\nRecords requiring review:")
    print(df.loc[invalid, required].to_string(index=False))

print("\nData quality check completed.")
