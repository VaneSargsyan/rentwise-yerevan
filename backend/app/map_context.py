"""Reference location and fail-closed amenity routes shared by both entry points."""
from fastapi import APIRouter, FastAPI

from .api.amenities import create_amenities_router
from .api.location import router as location_router
from .services.amenities_analyzer import Provider


def create_map_router(amenity_provider: Provider = None):
    router = APIRouter()
    router.include_router(location_router)
    router.include_router(create_amenities_router(amenity_provider))
    return router


def create_map_app(*, amenity_provider: Provider = None):
    app = FastAPI(title='RentWise map context', version='1.0.0',
                  description='Static metro/city-center reference and explicit amenity availability.')
    app.include_router(create_map_router(amenity_provider))
    return app
