from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parents[1]

audit = pd.read_csv(
    BASE / "data/processed/listing_audit_log.csv",
    dtype=str
).fillna("")

pending = pd.read_csv(
    BASE / "data/raw/yerevan_rentals_pending.csv",
    dtype=str
).fillna("")

required = [
    "timestamp", "listing_id", "action",
    "previous_status", "new_status",
    "reviewer", "note"
]

missing_columns = set(required) - set(audit.columns)

if missing_columns:
    raise SystemExit(f"Missing columns: {sorted(missing_columns)}")

missing = audit[required].eq("").any(axis=1)
unknown_ids = ~audit["listing_id"].isin(pending["id"])
invalid_dates = pd.to_datetime(
    audit["timestamp"], errors="coerce"
).isna()

allowed = ["pending", "verified", "rejected"]

invalid_status = (
    ~audit["previous_status"].isin(allowed)
    | ~audit["new_status"].isin(allowed)
)

errors = missing | unknown_ids | invalid_dates | invalid_status

print("Total audit entries:", len(audit))
print("Missing required fields:", int(missing.sum()))
print("Unknown listing IDs:", int(unknown_ids.sum()))
print("Invalid timestamps:", int(invalid_dates.sum()))
print("Invalid statuses:", int(invalid_status.sum()))

if errors.any():
    raise SystemExit("\nAudit log requires review.")

print("\nAudit log validation passed.")
