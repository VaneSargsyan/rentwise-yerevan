"""Bounded amenity searches over an explicitly supplied, verified coverage provider."""
from asyncio import TimeoutError as AsyncTimeoutError, wait_for
from collections.abc import Mapping
import logging
from typing import Awaitable, Callable, Literal, Optional

from pydantic import BaseModel, Field

from ..map_contracts import Coordinates
from .location_analyzer import calculate_distance

Category = Literal["schools", "kindergartens", "pharmacies", "universities"]
CATEGORIES = ("schools", "kindergartens", "pharmacies", "universities")
RADIUS_KM = 2
RESULT_LIMIT = 5
LOGGER = logging.getLogger(__name__)


class AmenityPoint(Coordinates):
    id: str = Field(min_length=1, max_length=120, pattern=r"\S")
    name: str = Field(min_length=1, max_length=240, pattern=r"\S")
    names: dict[Literal["hy", "en", "ru"], str] = Field(default_factory=dict)


class VerifiedCoverage(BaseModel):
    """Provider attestation that the entire search radius is covered for the category."""

    source: str = Field(min_length=1, max_length=240, pattern=r"\S")
    points: tuple[AmenityPoint, ...]


Provider = Callable[[Coordinates, tuple[Category, ...], int], Awaitable[Mapping[Category, VerifiedCoverage]]]


class NearbyAmenity(AmenityPoint):
    distance_km: float = Field(ge=0, le=RADIUS_KM)


class AmenityResult(BaseModel):
    category: Category
    status: Literal["success", "empty", "unavailable", "error"]
    reason: Optional[Literal["no_verified_coverage", "provider_timeout", "provider_failed"]] = None
    data_kind: Optional[Literal["verified"]] = None
    source: Optional[str] = None
    radius_km: Literal[2] = RADIUS_KM
    distance_type: Literal["straight_line"] = "straight_line"
    items: Optional[list[NearbyAmenity]] = None


def nearby(category: Category, location: Coordinates, coverage: VerifiedCoverage) -> AmenityResult:
    items = []
    ids = set()
    for point in coverage.points:
        if point.id in ids:
            raise ValueError("Duplicate amenity identity")
        ids.add(point.id)
        distance = calculate_distance(location.latitude, location.longitude, point.latitude, point.longitude)
        if distance <= RADIUS_KM:
            items.append(NearbyAmenity(**point.model_dump(), distance_km=distance))
    items.sort(key=lambda item: (item.distance_km, item.id))
    return AmenityResult(category=category, status="success" if items else "empty",
                         data_kind="verified", source=coverage.source, items=items[:RESULT_LIMIT])


async def lookup(location: Coordinates, categories: tuple[Category, ...], provider: Optional[Provider],
                 *, timeout_seconds: float = 2) -> dict[Category, AmenityResult]:
    if provider is None:
        return {category: AmenityResult(category=category, status="unavailable", reason="no_verified_coverage")
                for category in categories}

    try:
        covered = await wait_for(provider(location, categories, RADIUS_KM), timeout=timeout_seconds)
        if not isinstance(covered, Mapping) or not set(covered).issubset(categories):
            raise ValueError("Invalid coverage response")
    except (AsyncTimeoutError, TimeoutError):
        reason = "provider_timeout"
    except Exception:
        LOGGER.warning("Amenity provider failed")
        reason = "provider_failed"
    else:
        results = {}
        for category in categories:
            if category not in covered:
                results[category] = AmenityResult(category=category, status="unavailable", reason="no_verified_coverage")
                continue
            try:
                coverage = VerifiedCoverage.model_validate(covered[category])
                results[category] = nearby(category, location, coverage)
            except (ValueError, TypeError, OverflowError):
                LOGGER.warning("Invalid amenity provider result for %s", category)
                results[category] = AmenityResult(category=category, status="error", reason="provider_failed")
        return results

    return {category: AmenityResult(category=category, status="error", reason=reason)
            for category in categories}
