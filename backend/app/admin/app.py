from fastapi import FastAPI, Request, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .auth import router
from .listings import router as listings_router
from .analytics import router as analytics_router
from .reviews import router as reviews_router
from .real_reviews import router as real_reviews_router
from .inventory import router as inventory_router
from .real_inventory import router as real_inventory_router
from .automation import router as automation_router
from .real_automation import router as real_automation_router
from .audit import router as audit_router
from .settings import router as settings_router
import os
from .database import initialize_database
from ..api.synthetic_reviews import local_only


def create_admin_app():
    initialize_database()

    app = FastAPI(
        title="RentWise Admin API",
        docs_url=None,
        redoc_url=None,
        openapi_url=None
    )

    @app.middleware("http")
    async def admin_boundary(request: Request, call_next):
        try:
            local_only(request)
        except HTTPException:
            return JSONResponse(
                status_code=403,
                content={"detail": "Local access required"}
            )

        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        return JSONResponse(
            status_code=422,
            content={"detail": "Invalid request"}
        )

    app.include_router(router)
    app.include_router(listings_router)
    app.include_router(analytics_router)

    app.state.synthetic_review_path = os.environ.get(
        "RENTWISE_ADMIN_SYNTHETIC_REVIEW_DB"
    )

    app.include_router(reviews_router)
    app.include_router(real_reviews_router)

    app.state.synthetic_inventory_path = os.environ.get(
        "RENTWISE_ADMIN_SYNTHETIC_INVENTORY_DB"
    )

    app.include_router(inventory_router)
    app.include_router(real_inventory_router)

    app.state.synthetic_workflow_path = os.environ.get(
        "RENTWISE_ADMIN_SYNTHETIC_WORKFLOW_DB"
    )

    app.include_router(automation_router)
    app.include_router(real_automation_router)
    app.include_router(audit_router)
    app.include_router(settings_router)

    @app.get("/api/admin/health")
    def health():
        return {"status": "ok"}

    return app
