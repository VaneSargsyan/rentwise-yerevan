import numpy as np
import pandas as pd

from sklearn.model_selection import GroupKFold, cross_val_predict

from .ml_models import build_model, FEATURES
from ..admin.listings import get_listings


def analyze_price_risks(user):

    dataset = get_listings(user=user)

    return analyze_dataset_risks(dataset)


def analyze_dataset_risks(dataset):

    if dataset["source"] != "WSE.AM":
        raise ValueError("Invalid data source")

    if dataset["price_basis"] != "displayed_monthly_price_amd":
        raise ValueError("Invalid price basis")

    df = pd.DataFrame(dataset["listings"])

    X = df[list(FEATURES)]
    y = df["monthly_rent_amd"].astype(float)

    groups = X.groupby(
        list(FEATURES), dropna=False
    ).ngroup()

    model = build_model("random_forest", seed=42)

    predictions = cross_val_predict(
        model,
        X,
        y,
        groups=groups,
        cv=GroupKFold(n_splits=5)
    )

    results = []

    for i, row in df.iterrows():

        actual = float(row["monthly_rent_amd"])
        predicted = float(predictions[i])

        deviation = (
            (actual - predicted) / predicted * 100
        )

        peers = df[
            (df["district"] == row["district"])
            & (groups != groups.iloc[i])
        ]

        peer_prices = peers["amd_per_sqm"].astype(float)

        peer_count = len(peers)

        median = None
        mad = None
        score = None

        if peer_count >= 5:
            median = float(peer_prices.median())

            mad = float(np.median(
                np.abs(peer_prices - median)
            ))

            if mad > 0:
                score = (
                    0.6745
                    * (float(row["amd_per_sqm"]) - median)
                    / mad
                )

        reasons = []

        if deviation >= 25:
            reasons.append("high_ml_deviation")

        elif deviation <= -25:
            reasons.append("low_ml_deviation")

        if score is not None:

            if score >= 3.5:
                reasons.append("high_robust_deviation")

            elif score <= -3.5:
                reasons.append("low_robust_deviation")

        if peer_count < 5 or score is None:
            risk = "insufficient_data"

        elif deviation >= 25 and score >= 3.5:
            risk = "predatory_high"

        elif deviation <= -25 and score <= -3.5:
            risk = "anomalous_low"

        elif reasons:
            risk = "needs_review"

        else:
            risk = "normal_price"

        results.append({
            "listing_id": str(row["listing_id"]),
            "district": row["district"],
            "asking_price_amd": actual,
            "area_sqm": float(row["area_sqm"]),
            "amd_per_sqm": float(row["amd_per_sqm"]),
            "estimated_price_amd": round(predicted, 2),
            "deviation_pct": round(deviation, 2),
            "peer_count": peer_count,
            "peer_median_per_sqm": median,
            "mad_score": round(score, 3)
                if score is not None else None,
            "risk_flag": risk,
            "reason_codes": reasons,
            "review_recommended": bool(reasons),
            "fraud_confirmed": False,
            "source": "WSE.AM",
            "observed_at": row["collected_at"]
        })

    summary = {
        "normal_price": 0,
        "predatory_high": 0,
        "anomalous_low": 0,
        "needs_review": 0,
        "insufficient_data": 0
    }

    for item in results:
        summary[item["risk_flag"]] += 1

    return {
        "source": "WSE.AM",
        "total": len(results),
        "model": "Random Forest",
        "validation": "out-of-fold GroupKFold",
        "summary": summary,
        "review_candidates": sum(
            item["review_recommended"]
            for item in results
        ),
        "validated_market_estimation": False,
        "results": results
    }
