
from pathlib import Path
from functools import lru_cache

import joblib
import pandas as pd
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api", tags=["Prediction"])

BASE_DIR = Path(__file__).resolve().parents[3]
MODEL_PATH = BASE_DIR / "ml/models/rent_price_model.pkl"

class ApartmentInput(BaseModel):
    district: str
    area_sqm: float = Field(gt=0)
    rooms: int = Field(ge=1)
    floor: int = Field(ge=0)
    total_floors: int = Field(ge=1)
    condition: str

@lru_cache
def get_model():
    return joblib.load(MODEL_PATH)

@router.post("/predict")
def predict_price(apartment: ApartmentInput):
    if apartment.floor > apartment.total_floors:
        raise HTTPException(
            status_code=422,
            detail="Floor cannot exceed total floors"
        )

    try:
        data = pd.DataFrame([apartment.model_dump()])
        prediction = float(get_model().predict(data)[0])

        return {
            "predicted_rent_amd": round(prediction),
            "currency": "AMD",
            "model_status": "experimental",
            "reliable_market_estimate": False
        }
    except FileNotFoundError:
        raise HTTPException(
            status_code=503,
            detail="Trained model not found"
        )
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Prediction failed"
        )
