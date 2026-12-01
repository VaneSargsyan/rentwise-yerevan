"""Local educational WSE rental price estimation."""

import math
import os
import joblib
import io
import hashlib
import pandas as pd

from pathlib import Path
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, ConfigDict

from .synthetic_reviews import local_only
from ..analytics.rental_ml import validate_features
from ..governance.wse_ml_authority import read_private_file
from ..datasets.wse_active_dataset import get_active_context
from ..analytics.wse_model_storage import ROOT as VERSIONS_ROOT
from ..analytics.ml_models import FEATURES

router = APIRouter(
    prefix="/api/wse",
    tags=["WSE Rental Estimation"]
)

ROOT = Path.home() / "Documents/RentWise-Private"
STAGE = ROOT / "WSE-Stage/rentwise-wse-stage-initial.sqlite3"
MODEL = ROOT / "ML/wse_random_forest.joblib"
RUN_ID = "wse-yerevan-initial-pilot"


class ApartmentFeatures(BaseModel):
    model_config = ConfigDict(extra="forbid")

    district: str
    area_sqm: float = Field(gt=0, le=1000)
    rooms: int = Field(ge=1, le=30)
    floor: int = Field(ge=0, le=200)
    total_floors: int = Field(ge=1, le=200)


@router.post("/predict")
def predict_price(data: ApartmentFeatures, request: Request):
    local_only(request)

    try:
        features = validate_features(data.model_dump())
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Invalid apartment features"
        )

    try:
        context = get_active_context()

        authorization = context["authorization"]
        report = context["report"]

        model_path = (
            VERSIONS_ROOT / context["version"] / "model.joblib"
        )

        model_bytes = read_private_file(model_path)

        if hashlib.sha256(model_bytes).hexdigest() != report["model_sha256"]:
            raise ValueError("Model integrity mismatch")

        artifact = joblib.load(io.BytesIO(model_bytes))

        if (
            artifact["dataset_sha256"] != authorization["dataset_sha256"]
            or artifact["ingestion_run_id"] != context["run_id"]
            or artifact["model_name"] != report["best_experimental_model"]
            or artifact["training_count"] != authorization["candidate_observations"]
            or artifact["features"] != list(FEATURES)
            or artifact["target"] != "displayed_monthly_price_amd"
            or artifact["validated_market_estimation"] is not False
        ):
            raise ValueError("Model metadata mismatch")

        frame = pd.DataFrame([features])

        prediction = float(
            artifact["model"].predict(frame)[0]
        )

        if not math.isfinite(prediction) or prediction <= 0:
            raise ValueError("Invalid prediction")

        if get_active_context() != context:
            raise PermissionError("Authorization changed")

        return {
            "status": "available",
            "estimated_monthly_rent_amd": round(prediction, 2),
            "estimated_price_per_sqm_amd": round(
                prediction / features["area_sqm"], 2
            ),
            "currency": "AMD",
            "source": "WSE.AM",
            "model": {
                "random_forest": "Random Forest",
                "linear_regression": "Linear Regression",
                "median_baseline": "Median Baseline"
            }[artifact["model_name"]],
            "model_version": context["version"],
            "dataset_sha256": authorization["dataset_sha256"],
            "training_observations": artifact["training_count"],
            "mode": "educational_experimental",
            "validated_market_estimation": False,
            "standard_deviation_amd": None,
            "coordinate_based": False
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="WSE estimation currently unavailable"
        ) from None
