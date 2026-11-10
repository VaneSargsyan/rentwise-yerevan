from fastapi import APIRouter, HTTPException
from app.services.yerevanestate_index import get_yerevanestate_index

router = APIRouter(prefix="/api", tags=["YerevanEstate Price Index"])

@router.get("/yerevanestate-price-index")
def yerevanestate_price_index():
    try:
        districts = get_yerevanestate_index()

        return {
            "city": "Yerevan",
            "currency": "USD",
            "source": "YerevanEstate",
            "reference_month": "2026-11",
            "data_status": "published_median_asking_rent",
            "district_count": len(districts),
            "districts": districts
        }

    except (FileNotFoundError, ValueError, KeyError):
        raise HTTPException(
            status_code=503,
            detail="YerevanEstate index dataset unavailable"
        )
