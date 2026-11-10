import pandas as pd

path = "data/raw/yerevan_rentals_verified.csv"
df = pd.read_csv(path)

required = [
    "id", "district", "area_sqm", "rooms",
    "floor", "total_floors", "condition",
    "monthly_rent_amd", "source", "source_url",
    "collected_at", "verified_at",
    "verification_status", "usage_permission"
]

missing = set(required) - set(df.columns)

if missing:
    raise ValueError(f"Missing columns: {sorted(missing)}")

if df.empty:
    print("Verified dataset is empty.")
    print("No records available for validation.")
    raise SystemExit(0)

numeric = [
    "area_sqm", "rooms", "floor",
    "total_floors", "monthly_rent_amd"
]

for column in numeric:
    df[column] = pd.to_numeric(df[column], errors="coerce")

valid = (
    df[required].notna().all(axis=1)
    & (df["area_sqm"] > 0)
    & (df["rooms"] > 0)
    & (df["floor"] >= 0)
    & (df["total_floors"] >= 1)
    & (df["floor"] <= df["total_floors"])
    & (df["monthly_rent_amd"] > 0)
    & (df["verification_status"] == "verified")
    & (df["usage_permission"] == "granted")
    & df["source_url"].astype("string").str.startswith(
        ("https://", "http://"), na=False
    )
).fillna(False)

print("Total records:", len(df))
print("Valid records:", int(valid.sum()))
print("Records requiring review:", int((~valid).sum()))
print("Duplicate IDs:", int(df["id"].duplicated().sum()))

print("\nValidation completed.")
