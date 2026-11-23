"""Coordinate validation and safe validation errors for every map route."""
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field


class Coordinates(BaseModel):
    model_config = ConfigDict(extra="forbid")
    latitude: float = Field(ge=-90, le=90, strict=True, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, strict=True, allow_inf_nan=False)


class MapRoute(APIRoute):
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def validated(request):
            try:
                return await handle(request)
            except RequestValidationError as exc:
                fields = sorted({part for error in exc.errors() for part in error["loc"]
                                 if part in ("latitude", "longitude", "category")})
                return JSONResponse(status_code=422, content={
                    "detail": {"code": "invalid_map_request", "fields": fields},
                })

        return validated
