import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_FILE = BASE_DIR / "data/processed/yerevan_rentals_clean.csv"

def analyze():
    if not DATA_FILE.exists():
        print("Clean dataset not found.")
        return

    df = pd.read_csv(DATA_FILE)

    if df.empty:
        print("No rental records available.")
        return

    print("\nTotal apartments:", len(df))

    print("\nRental Price Statistics:")
    print(df["monthly_rent_amd"].describe())

    print("\nAverage Rent by District:")
    print(
        df.groupby("district")["monthly_rent_amd"]
        .agg(["count", "mean", "median", "std"])
        .round(2)
        .sort_values("median", ascending=False)
    )

    print("\nAverage Price per Square Meter:")

    df["price_per_sqm"] = (
        df["monthly_rent_amd"] / df["area_sqm"]
    )

    print(
        df.groupby("district")["price_per_sqm"]
        .median()
        .round(2)
        .sort_values(ascending=False)
    )

if __name__ == "__main__":
    analyze()