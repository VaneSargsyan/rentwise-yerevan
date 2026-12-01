import numpy as np
import pandas as pd

from sklearn.model_selection import (
    GroupKFold,
    cross_val_predict
)

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)

from .ml_models import build_model, FEATURES


def retrain_model(dataset):

    if dataset["source"] != "WSE.AM":
        raise ValueError("Invalid data source")

    if dataset["price_basis"] != "displayed_monthly_price_amd":
        raise ValueError("Invalid price basis")

    df = pd.DataFrame(dataset["listings"])

    if len(df) < 20:
        raise ValueError("Insufficient training observations")

    X = df[list(FEATURES)]
    y = df["monthly_rent_amd"].astype(float)

    if not np.isfinite(y).all() or (y <= 0).any():
        raise ValueError("Invalid target values")

    groups = X.groupby(
        list(FEATURES),
        dropna=False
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
            model,
            X,
            y,
            groups=groups,
            cv=cv
        )

        if not np.isfinite(predictions).all():
            raise ValueError("Invalid predictions")

        results[name] = {
            "MAE": round(float(
                mean_absolute_error(y, predictions)
            ), 2),

            "RMSE": round(float(
                np.sqrt(
                    mean_squared_error(y, predictions)
                )
            ), 2),

            "R2": round(float(
                r2_score(y, predictions)
            ), 4)
        }

    best = min(
        results,
        key=lambda name: results[name]["MAE"]
    )

    final_model = build_model(best, seed=42)

    final_model.fit(X, y)

    report = {
        "source": "WSE.AM",
        "mode": "educational_experimental",
        "ingestion_run_id": dataset["run_id"],
        "dataset_sha256": dataset["dataset_sha256"],
        "observations": len(df),
        "features": list(FEATURES),
        "target": "displayed_monthly_price_amd",
        "validation": "5-fold GroupKFold",
        "results": results,
        "best_experimental_model": best,
        "original_currency_verified": False,
        "property_identity_verified": False,
        "independent_holdout": False,
        "validated_market_estimation": False
    }

    return final_model, report
