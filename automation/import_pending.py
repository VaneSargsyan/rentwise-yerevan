import csv
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

BASE = Path(__file__).resolve().parents[1]
SOURCE = BASE / "data/raw/new_listings.csv"
DEST = BASE / "data/raw/yerevan_rentals_pending.csv"

with DEST.open(newline="", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    fields = reader.fieldnames
    existing = list(reader)

with SOURCE.open(newline="", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    incoming = list(reader)
    source_fields = reader.fieldnames

required = [
    "id", "district", "area_sqm", "rooms",
    "floor", "total_floors", "condition",
    "monthly_rent_amd", "source", "source_url",
    "collected_at"
]

if not fields or not set(required).issubset(source_fields or []):
    raise ValueError("Invalid CSV structure")

def normalize_url(url):
    parts = urlsplit(url.strip())
    return urlunsplit((
        parts.scheme.lower(),
        parts.netloc.lower(),
        parts.path.rstrip("/"),
        "",
        ""
    ))

urls = {
    normalize_url(row["source_url"])
    for row in existing
}

keys = {
    (row["source"].strip(), row["id"].strip())
    for row in existing
}

added = 0
skipped = 0

for row in incoming:
    key = (row["source"].strip(), row["id"].strip())

    if not all(str(row.get(field, "")).strip() for field in required):
        skipped += 1
        continue

    normalized_url = normalize_url(row["source_url"])

    if key in keys or normalized_url in urls:
        skipped += 1
        continue

    try:
        area = float(row["area_sqm"])
        rooms = float(row["rooms"])
        floor = float(row["floor"])
        total = float(row["total_floors"])
        rent = float(row["monthly_rent_amd"])
        valid_numbers = (
            area > 0 and rooms > 0 and floor >= 0
            and total >= 1 and floor <= total and rent > 0
        )
    except ValueError:
        valid_numbers = False

    if not valid_numbers:
        skipped += 1
        continue

    record = {field: row.get(field, "") for field in fields}
    record["verified_at"] = ""
    record["verification_status"] = "pending"
    record["usage_permission"] = "unknown"

    existing.append(record)
    keys.add(key)
    urls.add(normalized_url)
    added += 1

if added:
    with DEST.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(existing)

print("Imported to pending:", added)
print("Skipped:", skipped)
print("Total pending:", len(existing))
