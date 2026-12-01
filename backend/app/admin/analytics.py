"""Administrative market analytics using the shared active dataset."""

import math

from fastapi import APIRouter, Depends, HTTPException

from .auth import require_admin
from .listings import get_listings

from ..datasets.wse_active_dataset import get_active_context

from ..analytics.wse_market_analytics import (
    calculate_market_analytics
)

router = APIRouter(
    prefix="/api/admin",
    tags=["Admin Analytics"]
)


@router.get("/analytics")
def get_analytics(user=Depends(require_admin)):

    try:
        context = get_active_context()
        dataset = get_listings(user=user)

        result = calculate_market_analytics(dataset)

        report = context["report"]

        if (
            report["observations"] != result["total"]
            or report["source"] != "WSE.AM"
            or report["ingestion_run_id"] != dataset["run_id"]
            or report["dataset_sha256"] != dataset["dataset_sha256"]
            or report["validated_market_estimation"] is not False
        ):
            raise ValueError("ML report mismatch")

        models = []

        for name, metrics in report["results"].items():

            values = {
                key: float(metrics[key])
                for key in ("MAE", "RMSE", "R2")
            }

            if not all(
                math.isfinite(v)
                for v in values.values()
            ):
                raise ValueError("Invalid metrics")

            models.append({
                "name": name,
                **values
            })

        result["ml"] = {
            "best_model": report["best_experimental_model"],
            "model_version": context["version"],
            "validation": report["validation"],
            "observations": report["observations"],
            "models": models,
            "validated_market_estimation": False
        }

        result["model_version"] = context["version"]

        if get_active_context() != context:
            raise ValueError("Active context changed")

        return result

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Analytics unavailable"
        ) from None
