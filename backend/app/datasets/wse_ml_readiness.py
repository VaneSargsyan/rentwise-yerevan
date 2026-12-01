"""Read-only readiness inspection for WSE ML experiments."""

from collections import Counter
from datetime import datetime

from .wse_staging import _read_run
from ..analytics.rental_ml import validate_features, FEATURES


def inspect_dataset(stage_db, run_id):
    rows, quarantine, receipt = _read_run(
        stage_db, run_id, "real_data"
    )

    valid = []
    excluded = Counter()

    for row in rows:
        if row["source_id"] in quarantine:
            excluded["quarantined"] += 1
            continue

        try:
            validate_features({
                key: row.get(key)
                for key in FEATURES
            })

            price = float(row["asking_amount"])

            if not 0 < price < float("inf"):
                raise ValueError("Invalid price")

        except (ValueError, TypeError, KeyError):
            excluded["invalid_features"] += 1
            continue

        valid.append(row)

    dates = {
        datetime.fromisoformat(
            r["observed_at"].replace("Z", "+00:00")
        ).date().isoformat()
        for r in valid
    }

    return {
        "source": "WSE.AM",
        "receipt_sha256": receipt,
        "total": len(rows),
        "structurally_valid": len(valid),
        "quarantined": len(quarantine),
        "displayed_amd": sum(
            r["asking_currency"] == "AMD"
            for r in valid
        ),
        "confirmed_original_amd": sum(
            r["asking_currency"] == "AMD"
            and r["original_currency"] == "AMD"
            for r in valid
        ),
        "observation_dates": sorted(dates),
        "temporal_split_possible": len(dates) >= 2,
        "property_groups_verified": False,
        "training_ready": False,
        "exclusions": dict(excluded)
    }
