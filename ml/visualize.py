
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_PATH = BASE_DIR / "data/processed/yerevan_rentals_clean.csv"
OUTPUT_DIR = BASE_DIR / "ml/plots"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(DATA_PATH)

plt.figure(figsize=(9, 5))
plt.hist(df["monthly_rent_amd"], bins=6, edgecolor="black")
plt.title("Rental Price Distribution in Yerevan")
plt.xlabel("Monthly Rent (AMD)")
plt.ylabel("Number of Apartments")
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "price_distribution.png")
plt.show()

district_prices = df.groupby("district")["monthly_rent_amd"].mean().sort_values()

plt.figure(figsize=(9, 5))
district_prices.plot(kind="bar")
plt.title("Average Monthly Rent by District")
plt.xlabel("District")
plt.ylabel("Monthly Rent (AMD)")
plt.xticks(rotation=30)
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "district_comparison.png")
plt.show()

plt.figure(figsize=(9, 5))
plt.scatter(df["area_sqm"], df["monthly_rent_amd"])
plt.title("Apartment Area vs Monthly Rent")
plt.xlabel("Area (sqm)")
plt.ylabel("Monthly Rent (AMD)")
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "area_vs_price.png")
plt.show()

print("EDA plots generated successfully!")
