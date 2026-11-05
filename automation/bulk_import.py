import csv
from pathlib import Path
from datetime import date

BASE_DIR = Path(__file__).resolve().parents[1]
SOURCE = BASE_DIR / "data/raw/new_listings.csv"
DESTINATION = BASE_DIR / "data/raw/yerevan_rentals.csv"

FIELDS = [
    "id", "district", "area_sqm", "rooms", "floor",
    "total_floors", "condition", "latitude", "longitude",
    "monthly_rent_amd", "source", "source_url", "collected_at"
]

def bulk_import():
    with SOURCE.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)

        if reader.fieldnames != FIELDS:
            raise ValueError("Invalid CSV columns")

        new_rows = list(reader)

    existing_rows = []

    if DESTINATION.exists() and DESTINATION.stat().st_size > 0:
        with DESTINATION.open(newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)

            if reader.fieldnames != FIELDS:
                raise ValueError("Invalid destination CSV columns")

            existing_rows = list(reader)

    existing_ids = {
        (row["source"].strip(), row["id"].strip())
        for row in existing_rows
    }

    added = 0
    skipped = 0

    for row in new_rows:
        key = (row["source"].strip(), row["id"].strip())

        if not all(str(row[field] or "").strip() for field in [
            "id", "district", "area_sqm", "rooms",
            "floor", "total_floors", "condition",
            "monthly_rent_amd", "source", "source_url"
        ]):
            skipped += 1
            continue

        if key in existing_ids:
            skipped += 1
            continue

        if not row["collected_at"]:
            row["collected_at"] = date.today().isoformat()

        existing_rows.append(row)
        existing_ids.add(key)
        added += 1

    if added:
        with DESTINATION.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(existing_rows)

    print(f"Imported: {added}")
    print(f"Skipped: {skipped}")
    print(f"Total records: {len(existing_rows)}")

if __name__ == "__main__":
    bulk_import()