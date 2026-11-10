
from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services.location_analyzer import (
    find_nearest_metro,
    calculate_location_score,
    distance_to_city_center
)

router = APIRouter(prefix="/api/location", tags=["Location Analysis"])


class LocationInput(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


@router.post("/analyze")

def analyze_location(location: LocationInput):
    result = find_nearest_metro(
        location.latitude,
        location.longitude
    )

    score = calculate_location_score(result["distance_km"])
    center = distance_to_city_center(
        location.latitude,
        location.longitude
    )

    return {
        "latitude": location.latitude,
        "longitude": location.longitude,
        "nearest_metro": result["station"],
        "distance_km": result["distance_km"],
        "accessibility": result["accessibility"],
        "station_latitude": result["station_latitude"],
        "station_longitude": result["station_longitude"],
        "distance_type": "straight_line",
        "location_score": score["score"],
        "score_rating": score["rating"],
        "score_reason": score["reason"],
        "city_center": center
    }
