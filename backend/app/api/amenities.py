"""Shared, typed amenity endpoints for map development and submission."""
from fastapi import APIRouter

from ..map_contracts import Coordinates, MapRoute
from ..services.amenities_analyzer import AmenityResult, CATEGORIES, Category, lookup


def create_amenities_router(provider=None):
    router = APIRouter(prefix="/api/amenities", tags=["Amenities"], route_class=MapRoute)

    @router.post("/nearby", response_model=dict[Category, AmenityResult])
    async def nearby(location: Coordinates):
        return await lookup(location, CATEGORIES, provider)

    @router.post("/{category}", response_model=AmenityResult)
    async def by_category(category: Category, location: Coordinates):
        return (await lookup(location, (category,), provider))[category]

    return router
