"""Live zero-PII WSE.AM property cards, fair-price valuation, ontology proximity & coordinate REST API."""
from functools import lru_cache
import json
import math
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Query, Response, Request, HTTPException
import numpy as np
import pandas as pd
from pydantic import BaseModel, Field
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ..knowledge.rental_ontology import build_ontology
from ..knowledge.wse_location_context import analyze_ontology_location

router = APIRouter()

REPO_ROOT = Path(__file__).resolve().parents[3]
CARDS_JSON = REPO_ROOT / 'data' / 'processed' / 'wse_public_cards.json'
REAL_DATA_CSV = REPO_ROOT / 'data' / 'processed' / 'yerevan_rentals_real_combined.csv'

DISTRICT_CENTROIDS = {
    'Կենտրոն': (40.1776, 44.5126, 'Tier 1 · Premium Core'),
    'Արաբկիր': (40.2035, 44.5130, 'Tier 1 · High Demand'),
    'Դավթաշեն': (40.2180, 44.4870, 'Tier 2 · Modern Residential'),
    'Քանաքեռ-Զեյթուն': (40.2060, 44.5390, 'Tier 2 · University & Hills'),
    'Ավան': (40.2145, 44.5735, 'Tier 3 · Suburban North-East'),
    'Աջափնյակ': (40.1930, 44.4670, 'Tier 3 · West Residential'),
    'Մալաթիա-Սեբաստիա': (40.1730, 44.4550, 'Tier 3 · West Hub'),
    'Էրեբունի': (40.1450, 44.5310, 'Tier 3 · South-East Historic'),
    'Շենգավիթ': (40.1510, 44.4870, 'Tier 3 · South Metro Corridor'),
    'Նոր Նորք': (40.1940, 44.5650, 'Tier 3 · East Plateau'),
    'Նորք-Մարաշ': (40.1780, 44.5410, 'Tier 2 · Central Hills'),
    'Նուբարաշեն': (40.0950, 44.5490, 'Tier 4 · Outer South'),
}

METRO_NODES = [
    ('Բարեկամություն', 40.1983, 44.4945),
    ('Մարշալ Բաղրամյան', 40.1920, 44.5061),
    ('Երիտասարդական', 40.1873, 44.5215),
    ('Հանրապետության հրապարակ', 40.1763, 44.5142),
    ('Զորավար Անդրանիկ', 40.1704, 44.5132),
    ('Սասունցի Դավիթ', 40.1553, 44.5082),
    ('Գործարանային', 40.1426, 44.4981),
    ('Շենգավիթ', 40.1449, 44.4847),
    ('Գարեգին Նժդեհի հրապարակ', 40.1492, 44.4800),
    ('Չարբախ', 40.1380, 44.4712),
]

UNIVERSITY_NODES = [
    ('ԵՊՀ (YSU)', 40.1816, 44.5262),
    ('ՀԱՊՀ (Polytechnic)', 40.1879, 44.5236),
    ('ԵՊԲՀ (YSMU)', 40.1869, 44.5222),
    ('ՀԱԱՀ (ANAU)', 40.1875, 44.5245),
    ('ՀՊՏՀ (ASUE)', 40.1802, 44.5205),
    ('ՀԱՀ (AUA)', 40.1932, 44.5047),
    ('ԵՊԼՀ (Brusov)', 40.1862, 44.5125),
    ('ՀՌՀ (RAU)', 40.2071, 44.5072),
]


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def _nearest_node(lat: float, lon: float, nodes: list[tuple[str, float, float]]) -> tuple[str, float]:
    best_name, best_dist = nodes[0][0], float('inf')
    for name, nlat, nlon in nodes:
        d = _haversine_km(lat, lon, nlat, nlon)
        if d < best_dist:
            best_name, best_dist = name, d
    return best_name, best_dist


def _nearest_district(lat: float, lon: float) -> str:
    best = 'Կենտրոն'
    best_dist = float('inf')
    for district, (dlat, dlon, _) in DISTRICT_CENTROIDS.items():
        d = _haversine_km(lat, lon, dlat, dlon)
        if d < best_dist:
            best_dist = d
            best = district
    return best



from ..datasets.wse_active_dataset import (
    get_active_dataset,
    get_active_context
)

from ..analytics.wse_price_risk import analyze_dataset_risks
from ..analytics.wse_price_index import (
    calculate_price_indexes,
    district_value_context
)

from ..datasets.wse_listing_media import get_listing_media

from .synthetic_reviews import local_only
from ..analytics.wse_market_analytics import (
    calculate_market_analytics
)



@router.get("/api/public/listings")
def public_listings(
    response: Response,
    request: Request,
    district: Optional[str] = Query(default=None),
    rooms: Optional[int] = Query(default=None, ge=1, le=10),
    max_rent_amd: Optional[float] = Query(default=None, gt=0),
):
    local_only(request)
    response.headers["Cache-Control"] = "no-store"

    try:
        context = get_active_context()
        dataset = get_active_dataset()

        media = get_listing_media(context, dataset)

        analysis = analyze_dataset_risks(dataset)

        risks = {
            str(item["listing_id"]): item
            for item in analysis["results"]
        }

        indexes = calculate_price_indexes(dataset)

        df = pd.DataFrame(dataset["listings"])

        items = []

        for listing in dataset["listings"]:

            risk = risks[str(listing["listing_id"])]

            prices = df.loc[
                df["district"] == listing["district"],
                "monthly_rent_amd"
            ]

            item = {
                **listing,
                "fair_price_amd": risk["estimated_price_amd"],
                "diff_pct": risk["deviation_pct"],
                "risk_flag": risk["risk_flag"],
                "mad_z_score": risk["mad_score"],
                "review_recommended": risk["review_recommended"],
                "reason_codes": risk["reason_codes"],
                "fraud_confirmed": False,
                "district_median_amd": round(float(prices.median())),
                "district_stddev_amd": (
                    round(float(prices.std(ddof=1)))
                    if len(prices) > 1 else None
                ),
                "district_observations": len(prices),
                "value_tier": district_value_context(
                    indexes, listing["district"]
                )["value_tier"],
                "price_index": district_value_context(
                    indexes, listing["district"]
                )["price_index"],
                "availability": "unverified",
                "preview_image_url": None,
                "image_urls": [],
                "latitude": None,
                "longitude": None,
                "nearest_metro": None,
                "nearest_metro_km": None,
                "nearest_university": None,
                "nearest_university_km": None,
                "republic_square_km": None,
                "validated_market_estimation": False
            }

            item.update(
                media.get(str(listing["listing_id"]), {})
            )

            items.append(item)

        dataset_size = len(items)

        if district and district != "ALL":
            items = [
                x for x in items
                if x["district"] == district
            ]

        if rooms is not None:
            items = [
                x for x in items
                if (
                    x["rooms"] >= 4
                    if rooms >= 4
                    else x["rooms"] == rooms
                )
            ]

        if max_rent_amd is not None:
            items = [
                x for x in items
                if x["monthly_rent_amd"] <= max_rent_amd
            ]

        if get_active_context() != context:
            raise ValueError("Active context changed")

        return {
            "status": "available",
            "source": "WSE.AM",
            "total_available": len(items),
            "total_matching": len(items),
            "dataset_size": dataset_size,
            "dataset_sha256": dataset["dataset_sha256"],
            "availability_verified": False,
            "validated_market_estimation": False,
            "risk_model": "Random Forest",
            "attribution": (
                "WSE.AM - educational snapshot. "
                "Current listing availability is unverified."
            ),
            "listings": items
        }

    except Exception:
        raise HTTPException(
            503, "Listing data unavailable"
        ) from None


class CoordinateValuationInput(BaseModel):
    latitude: float = Field(default=40.1811, ge=40.05, le=40.26)
    longitude: float = Field(default=44.5136, ge=44.40, le=44.62)
    area_sqm: float = Field(default=65.0, ge=15.0, le=400.0)
    rooms: int = Field(default=2, ge=1, le=8)
    floor: int = Field(default=4, ge=0, le=30)
    total_floors: int = Field(default=9, ge=1, le=35)



from .wse_prediction import (
    ApartmentFeatures,
    predict_price,
    STAGE,
    RUN_ID
)
from ..datasets.wse_staging import _read_run
from ..governance.wse_ml_authority import verify_ml_authorization
from ..analytics.rental_ml import validate_features, FEATURES
from ..ingestion.wse_catalog import detail_id


@router.post('/api/public/valuate-coordinates')
def valuate_by_coordinates(
    payload: CoordinateValuationInput,
    request: Request
):
    if payload.floor > payload.total_floors:
        raise HTTPException(422, "Invalid floor")

    district = _nearest_district(
        payload.latitude,
        payload.longitude
    )

    prediction = predict_price(
        ApartmentFeatures(
            district=district,
            area_sqm=payload.area_sqm,
            rooms=payload.rooms,
            floor=payload.floor,
            total_floors=payload.total_floors
        ),
        request
    )

    context = get_active_context()
    dataset = get_active_dataset()

    if (
        prediction["dataset_sha256"] != dataset["dataset_sha256"]
        or prediction["model_version"] != context["version"]
    ):
        raise HTTPException(503, "Dataset mismatch")

    prices = [
        float(row["monthly_rent_amd"])
        for row in dataset["listings"]
        if row["district"] == district
    ]

    count = dataset["total"]

    if len(prices) < 3:
        raise HTTPException(
            422, "Insufficient district observations"
        )

    pred = prediction["estimated_monthly_rent_amd"]

    mean = float(np.mean(prices))
    median = float(np.median(prices))
    std = float(np.std(prices, ddof=1))

    lat = payload.latitude
    lon = payload.longitude

    indexes = calculate_price_indexes(dataset)

    value_context = district_value_context(
        indexes, district
    )

    geo = analyze_ontology_location(lat, lon)

    metro = geo["nearest_metro"]
    university = geo["nearest_university"]
    center = geo["city_center"]
    if get_active_context() != context:
        raise HTTPException(503, "Authorization changed")

    return {
        "resolved_district": district,
        "coordinates": {
            "latitude": lat,
            "longitude": lon
        },
        "estimated_fair_rent_amd": round(pred),
        "estimated_amd_per_sqm": round(
            pred / payload.area_sqm
        ),
        "district_mean_amd": round(mean),
        "district_median_amd": round(median),
        "district_stddev_amd": round(std),
        "district_observations": len(prices),
        "descriptive_range_amd": [
            round(max(0, pred - 0.5 * std)),
            round(pred + 0.5 * std)
        ],
        "ontology_tier": value_context["value_tier"],
        "price_index": value_context["price_index"],
        "district_value_context": value_context,
        "ontology_triples": geo["ontology_triples"],
        "republic_square_km": center["distance_km"] if center else None,
        "nearest_metro": metro["name"] if metro else None,
        "nearest_metro_km": metro["distance_km"] if metro else None,
        "nearest_university": university["name"] if university else None,
        "nearest_university_km": university["distance_km"] if university else None,
        "source": "WSE.AM",
        "model": prediction["model"],
        "model_version": prediction["model_version"],
        "dataset_sha256": prediction["dataset_sha256"],
        "training_observations": count,
        "district_resolution": "nearest_centroid",
        "geographic_context": geo,
        "distance_method": "straight_line_haversine",
        "reference_coordinates_verified": False,
        "validated_market_estimation": False,
        "model_info": (
            prediction["model"] + " + Pandas + RDFLib"
        )
    }


@router.get("/api/public/analytics")
def public_market_analytics(
    request: Request,
    response: Response
):
    local_only(request)

    response.headers["Cache-Control"] = "no-store"

    try:
        context = get_active_context()
        dataset = get_active_dataset()

        report = context["report"]

        if (
            report["dataset_sha256"] != dataset["dataset_sha256"]
            or report["observations"] != dataset["total"]
            or report["ingestion_run_id"] != dataset["run_id"]
        ):
            raise ValueError("Dataset mismatch")

        result = calculate_market_analytics(dataset)

        result["model_version"] = context["version"]

        if get_active_context() != context:
            raise ValueError("Active context changed")

        return result

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Market analytics unavailable"
        ) from None
