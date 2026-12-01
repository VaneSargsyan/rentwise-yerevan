"""Same-origin, loopback-only server for the built synthetic submission."""
import os
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .api.public_listings import router as public_listings_router
from .api.synthetic_reviews import local_only
from .api.wse_statistics import router as wse_statistics_router
from .api.wse_prediction import router as wse_prediction_router
from .map_context import create_map_router
from .research import create_research_app

DEFAULT_DIST = Path(__file__).resolve().parents[2] / 'frontend' / 'dist'
ENTRY_FILES = {
    '/': 'index.html',
    '/research-demo/': 'research-demo/index.html',
    '/favicon.svg': 'favicon.svg',
    '/icons.svg': 'icons.svg',
}


def create_submission_app(*, dist_dir=None, amenity_provider=None, **research_options):
    configured_dist = dist_dir if dist_dir is not None else os.environ.get('RENTWISE_FRONTEND_DIST', DEFAULT_DIST)
    dist = Path(configured_dist).resolve()
    required = ('index.html', 'research-demo/index.html')
    if (not all((dist / name).is_file() and (dist / name).resolve().is_relative_to(dist) for name in required)
            or not (dist / 'assets').is_dir() or (dist / 'assets').is_symlink()):
        raise RuntimeError('Build the frontend and set RENTWISE_FRONTEND_DIST to the Vite output directory')

    app = create_research_app(**research_options)
    app.title = 'RentWise Yerevan submission'
    app.include_router(create_map_router(amenity_provider))
    app.include_router(wse_statistics_router)
    app.include_router(wse_prediction_router)
    app.include_router(public_listings_router)

    @app.middleware('http')
    async def submission_boundary(request: Request, call_next):
        try:
            local_only(request)
        except HTTPException as exc:
            return JSONResponse(status_code=exc.status_code, content={'detail': exc.detail})
        return await call_next(request)

    async def frontend_file(request: Request):
        path = (dist / ENTRY_FILES[request.url.path]).resolve()
        if not path.is_relative_to(dist) or not path.is_file():
            raise HTTPException(404)
        return FileResponse(path, headers={'Cache-Control': 'no-cache'})

    for path in ENTRY_FILES:
        app.add_api_route(path, frontend_file, methods=['GET', 'HEAD'], include_in_schema=False)
    app.mount('/assets', StaticFiles(directory=dist / 'assets'), name='frontend-assets')
    return app
