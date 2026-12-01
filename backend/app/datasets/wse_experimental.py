"""Educational displayed-price dataset inspection."""

import pandas as pd
import math

from .wse_staging import _read_run
from ..analytics.rental_ml import validate_features, FEATURES
from ..ingestion.wse_catalog import detail_id


def inspect_experimental_sample(stage_db, run_id):
    rows, quarantine, receipt = _read_run(
        stage_db, run_id, "real_data"
    )

    records = []
    seen = set()

    for row in rows:
        sid = row["source_id"]

        if sid in quarantine or sid in seen:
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

            records.append({
                **features,
                "displayed_monthly_price_amd": price
            })

            seen.add(sid)

        except (ValueError, TypeError, KeyError):
            continue

    frame = pd.DataFrame(
        records,
        columns=list(FEATURES) + [
            "displayed_monthly_price_amd"
        ]
    )

    return {
        "source": "WSE.AM",
        "receipt_sha256": receipt,
        "mode": "educational_experimental",
        "total_observations": len(rows),
        "candidate_observations": len(frame),
        "excluded_observations": len(rows) - len(frame),
        "features": list(FEATURES),
        "target": "displayed_monthly_price_amd",
        "original_currency_verified": False,
        "property_identity_verified": False,
        "model_trained": False,
        "validated_training_ready": False
    }
