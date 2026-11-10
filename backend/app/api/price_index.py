from fastapi import APIRouter, HTTPException
from app.services.price_index import calculate_price_index

router = APIRouter(prefix="/api", tags=["Neighborhood Price Index"])

@router.get("/price-index")
def get_price_index():
    try:
        districts = calculate_price_index()

        return {
            "city": "Yerevan",
            "currency": "AMD",
            "data_status": "published_market_index",
            "source": "WSE.AM",
            "reference_date": "2026-11-01",
            "district_count": len(districts),
            "districts": districts
        }

    except FileNotFoundError:
        raise HTTPException(
            status_code=503,
            detail="WSE rental index dataset not found"
        )

    except (ValueError, KeyError):
        raise HTTPException(
            status_code=503,
            detail="WSE rental index dataset is invalid"
        )
