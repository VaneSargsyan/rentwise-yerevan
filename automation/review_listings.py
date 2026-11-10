import pandas as pd
from pathlib import Path

REPORT = Path("data/processed/listings_review_report.csv")

if not REPORT.exists():
    raise SystemExit("Review report not found.")

df = pd.read_csv(REPORT, dtype=str).fillna("")

print("\nRENTWISE — LISTING REVIEW")
print("=" * 45)

for _, row in df.iterrows():
    print(f"\nListing ID: {row['id']}")
    print(f"District: {row['district']}")
    print(f"Source: {row['source']}")
    print(f"URL: {row['source_url']}")
    print(f"Source review: {row['source_review']}")
    print(f"Permission review: {row['permission_review']}")
    print(f"Notes: {row.get('review_note', '')}")
    print("-" * 45)

print(f"\nTotal listings requiring review: {len(df)}")
