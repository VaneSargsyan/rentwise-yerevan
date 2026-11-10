import csv
import pandas as pd
from pathlib import Path
from datetime import datetime
from shutil import copy2

REPORT = Path("data/processed/listings_review_report.csv")
HISTORY = Path("data/processed/review_history")

df = pd.read_csv(REPORT, dtype=str).fillna("")

listing_id = input("Listing ID: ").strip()
mask = df["id"] == listing_id

if not mask.any():
    raise SystemExit("Listing not found.")

print("\nCurrent note:")
print(df.loc[mask, "review_note"].iloc[0])

note = input("\nNew review note: ").strip()

if not note:
    raise SystemExit("Empty note. No changes made.")

HISTORY.mkdir(parents=True, exist_ok=True)

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
copy2(REPORT, HISTORY / f"review_{timestamp}.csv")

df.loc[mask, "review_note"] = note
df.to_csv(REPORT, index=False)

AUDIT = Path("data/processed/listing_audit_log.csv")

with AUDIT.open("a", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow([
        datetime.now().isoformat(timespec="seconds"),
        listing_id,
        "review_note_updated",
        "pending",
        "pending",
        "manual_review",
        note
    ])

print("\nReview note saved successfully.")
print("Audit log updated.")
print("Verification status unchanged.")
