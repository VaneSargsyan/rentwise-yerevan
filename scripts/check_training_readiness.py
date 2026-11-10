from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
PENDING = BASE / "data/raw/yerevan_rentals_pending.csv"
VERIFIED = BASE / "data/raw/yerevan_rentals_verified.csv"

pending = pd.read_csv(PENDING, dtype=str).fillna("")
verified = pd.read_csv(VERIFIED, dtype=str).fillna("")

required = [
    "id", "district", "area_sqm", "rooms",
    "floor", "total_floors", "condition",
    "monthly_rent_amd", "source", "source_url",
    "collected_at", "verified_at",
    "verification_status", "usage_permission"
]

missing = set(required) - set(verified.columns)

if missing:
    raise SystemExit(f"Missing columns: {sorted(missing)}")

eligible = verified[
    (verified["verification_status"] == "verified")
    & (verified["usage_permission"] == "granted")
]

print("\nRENTWISE — TRAINING READINESS")
print("=" * 35)
print("Pending listings:", len(pending))
print("Verified dataset records:", len(verified))
print("Records marked eligible:", len(eligible))

if eligible.empty:
    print("\nStatus: NOT READY")
    print("No approved records available for training.")
else:
    print("\nStatus: REQUIRES FINAL VALIDATION")
    print("Verify evidence, data quality and permissions before training.")
