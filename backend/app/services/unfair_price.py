import math


def analyze_rental_price(predicted_rent, asking_rent, threshold=20):
    predicted_rent = float(predicted_rent)
    asking_rent = float(asking_rent)

    if not math.isfinite(predicted_rent) or predicted_rent <= 0:
        raise ValueError("Predicted rent must be positive and finite")

    if not math.isfinite(asking_rent) or asking_rent <= 0:
        raise ValueError("Asking rent must be positive and finite")

    if not 0 < threshold < 100:
        raise ValueError("Threshold must be between 0 and 100")

    difference = asking_rent - predicted_rent
    difference_percent = difference / predicted_rent * 100

    if difference_percent > threshold:
        status = "potentially_overpriced"
    elif difference_percent < -threshold:
        status = "potentially_underpriced"
    else:
        status = "within_experimental_range"

    return {
        "asking_rent_amd": round(asking_rent),
        "predicted_rent_amd": round(predicted_rent),
        "difference_amd": round(difference),
        "difference_percent": round(difference_percent, 2),
        "status": status,
        "threshold_percent": threshold,
        "model_status": "experimental",
        "reliable_market_estimate": False
    }
