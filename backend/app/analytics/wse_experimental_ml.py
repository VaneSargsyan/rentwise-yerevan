"""Local educational experiment using displayed WSE prices."""

import math
import numpy as np
import pandas as pd

from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)

from .ml_models import build_model, FEATURES
from .rental_ml import validate_features
from ..datasets.wse_staging import _read_run
from ..governance.wse_ml_authority import verify_ml_authorization
from ..ingestion.wse_catalog import detail_id


def train_experimental(stage_db, run_id):

    authorization = verify_ml_authorization(
        stage_db, run_id
    )

    rows, quarantine, receipt = _read_run(
        stage_db, run_id, "real_data"
    )

    if receipt != authorization["dataset_sha256"]:
        raise PermissionError("Dataset changed")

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

        except (ValueError, TypeError, KeyError):
            continue

        records.append({
            **features,
            "target": price
        })

        seen.add(sid)

    df = pd.DataFrame(records)

    if len(df) != authorization["candidate_observations"]:
        raise PermissionError("Sample membership mismatch")

    X = df[list(FEATURES)]
    y = df["target"]

    groups = X.groupby(
        list(FEATURES), dropna=False
    ).ngroup()

    if groups.nunique() < 5:
        raise ValueError("Insufficient sample groups")

    cv = GroupKFold(n_splits=5)

    results = {}

    for name in [
        "median_baseline",
        "linear_regression",
        "random_forest"
    ]:
        model = build_model(name, seed=42)

        predictions = cross_val_predict(
            model, X, y,
            groups=groups,
            cv=cv
        )

        results[name] = {
            "MAE": round(float(
                mean_absolute_error(y, predictions)
            ), 2),

            "RMSE": round(float(
                np.sqrt(mean_squared_error(y, predictions))
            ), 2),

            "R2": round(float(
                r2_score(y, predictions)
            ), 4)
        }

    best = min(
        results,
        key=lambda name: results[name]["MAE"]
    )

    current = verify_ml_authorization(stage_db, run_id)

    if current != authorization:
        raise PermissionError("Authorization changed")

    return {
        "source": "WSE.AM",
        "mode": "educational_experimental",
        "observations": len(df),
        "features": list(FEATURES),
        "target": "displayed_monthly_price_amd",
        "validation": "5-fold GroupKFold",
        "results": results,
        "best_experimental_model": best,
        "original_currency_verified": False,
        "property_identity_verified": False,
        "temporal_validation": False,
        "independent_holdout": False,
        "validated_market_estimation": False,
        "artifacts_saved": False
    }
