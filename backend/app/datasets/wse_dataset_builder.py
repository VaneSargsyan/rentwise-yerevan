import math

from collections import Counter

from ..analytics.rental_ml import (
    validate_features,
    FEATURES
)

from ..ingestion.wse_catalog import detail_id

from .wse_staging import _read_run


def build_dataset(stage_db, run_id, expected_receipt):

    rows, quarantine, receipt = _read_run(
        stage_db,
        run_id,
        "real_data"
    )

    if receipt != expected_receipt:
        raise PermissionError("Dataset receipt mismatch")

    listings = []

    counts = Counter(
        row["source_id"] for row in rows
    )

    for row in rows:

        sid = row["source_id"]

        if sid in quarantine or counts[sid] != 1:
            continue

        if detail_id(row["source_url"]) != sid:
            continue

        if row["asking_currency"] != "AMD":
            continue

        if row["price_evidence"] != (
            "primary_monthly_title_with_matching_structured_offer"
        ):
            continue

        try:

            features = validate_features({
                key: row.get(key)
                for key in FEATURES
            })

            price = float(row["asking_amount"])

            if not math.isfinite(price) or price <= 0:
                continue

        except (ValueError, TypeError, KeyError):
            continue

        listings.append({
            "listing_id": str(sid),
            **features,
            "monthly_rent_amd": price,
            "amd_per_sqm": round(
                price / features["area_sqm"], 2
            ),
            "collected_at": row["observed_at"],
            "source": "WSE.AM",
            "availability": "unverified",
            "original_currency_verified": False
        })

    return {
        "status": "available",
        "source": "WSE.AM",
        "mode": "stored_snapshot",
        "run_id": run_id,
        "dataset_sha256": receipt,
        "total": len(listings),
        "total_observations": len(rows),
        "excluded_observations": len(rows) - len(listings),
        "price_basis": "displayed_monthly_price_amd",
        "listings": listings
    }
