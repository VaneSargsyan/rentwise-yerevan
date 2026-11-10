from fastapi import APIRouter, HTTPException
from pydantic import Field
import pandas as pd

from app.api.prediction import ApartmentInput, get_model
from app.services.unfair_price import analyze_rental_price

router = APIRouter(prefix="/api", tags=["Unfair Price Detection"])


class PriceAnalysisInput(ApartmentInput):
    asking_rent_amd: float = Field(gt=0, allow_inf_nan=False)


@router.post("/analyze-price")
def analyze_price(apartment: PriceAnalysisInput):
    if apartment.floor > apartment.total_floors:
        raise HTTPException(
            status_code=422,
            detail="Floor cannot exceed total floors"
        )

    try:
        features = apartment.model_dump(exclude={"asking_rent_amd"})
        data = pd.DataFrame([features])
        predicted_rent = float(get_model().predict(data)[0])

        return analyze_rental_price(
            predicted_rent,
            apartment.asking_rent_amd
        )

    except FileNotFoundError:
        raise HTTPException(
            status_code=503,
            detail="Trained model not found"
        )
    except ValueError:
        raise HTTPException(
            status_code=503,
            detail="Model produced an invalid prediction"
        )
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Price analysis failed"
        )
