
import requests
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.amenities_analyzer import find_nearby_schools, find_nearby_kindergartens, find_nearby_pharmacies, find_nearby_universities

router = APIRouter(prefix="/api/amenities", tags=["Amenities"])


class AmenitiesInput(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


@router.post("/schools")
def analyze_schools(location: AmenitiesInput):
    try:
        return find_nearby_schools(
            location.latitude,
            location.longitude
        )

    except requests.HTTPError as error:
        print("OVERPASS HTTP ERROR:", repr(error), flush=True)

        response = error.response

        if response is not None and response.status_code == 429:
            headers = {}
            retry_after = response.headers.get("Retry-After")

            if retry_after:
                headers["Retry-After"] = retry_after

            raise HTTPException(
                status_code=503,
                detail="Overpass API rate limit reached. Please try later.",
                headers=headers
            )

        raise HTTPException(
            status_code=503,
            detail="Overpass API returned an error"
        )

    except requests.RequestException as error:
        print("OVERPASS CONNECTION ERROR:", repr(error), flush=True)

        raise HTTPException(
            status_code=503,
            detail="Unable to connect to Overpass API"
        )



@router.post("/kindergartens")
def analyze_kindergartens(location: AmenitiesInput):
    return find_nearby_kindergartens(
        location.latitude,
        location.longitude
    )



@router.post("/pharmacies")
def analyze_pharmacies(location: AmenitiesInput):
    return find_nearby_pharmacies(
        location.latitude,
        location.longitude
    )



@router.post("/universities")
def analyze_universities(location: AmenitiesInput):
    return find_nearby_universities(
        location.latitude,
        location.longitude
    )
