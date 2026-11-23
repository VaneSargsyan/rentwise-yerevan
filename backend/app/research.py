"""Explicit opt-in synthetic-only application; legacy app.main is never imported."""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI,Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .api.synthetic_research import router,ResearchModelProvider
from .api.synthetic_schemas import ErrorResponse,ErrorDetail
from .analytics.rental_ml import FEATURES
from .api.interval_research import router as interval_router,IntervalProvider
from .api.lab_evidence import router as lab_router
from .api.synthetic_reviews import router as review_router
from .db.workflow_journal import DEFAULT_PATH as WORKFLOW_PATH
from .api.synthetic_workflow import router as workflow_router
from .db.synthetic_inventory import DEFAULT_PATH as INVENTORY_PATH
from .api.synthetic_inventory import router as inventory_router
from .db.synthetic_reviews import DEFAULT_PATH
from .api.ontology_research import router as ontology_router,OntologyExplorerProvider
from .api.coordinate_research import router as coordinate_router,CoordinateResearchProvider


@asynccontextmanager
async def research_lifespan(app):
    app.state.research_model_provider=ResearchModelProvider()
    app.state.interval_provider=IntervalProvider()
    app.state.coordinate_research_provider=CoordinateResearchProvider()
    app.state.ontology_explorer_provider=OntologyExplorerProvider()
    try:
        yield
    finally:
        del app.state.interval_provider
        del app.state.research_model_provider
        del app.state.coordinate_research_provider
        del app.state.ontology_explorer_provider


async def sanitized_validation_error(request:Request,exc:RequestValidationError):
    # Never return Pydantic input, message/context, unknown field names or raw body.
    fields=sorted({part for error in exc.errors() for part in error.get('loc',())
                   if isinstance(part,str) and part in FEATURES})
    error=ErrorResponse(detail=ErrorDetail(code='invalid_request',fields=fields))
    if request.url.path=='/api/research/synthetic/coordinate-valuation':
        from .api.coordinate_contracts import CoordinateErrorResponse
        error=CoordinateErrorResponse(detail=ErrorDetail(code='invalid_request',fields=[f for f in fields if f!='district']))
    return JSONResponse(status_code=422,content=error.model_dump())


def create_research_app(*,review_db_path=None,inventory_db_path=None,workflow_db_path=None):
    app=FastAPI(title='RentWise synthetic research API',version='1.0.0',
        description='Synthetic fixtures only, including invented coordinate research. Operational coordinate valuation remains disabled.',
        lifespan=research_lifespan)
    app.add_exception_handler(RequestValidationError,sanitized_validation_error)
    app.state.synthetic_review_path=review_db_path if review_db_path is not None else os.environ.get('RENTWISE_SYNTHETIC_REVIEW_DB',str(DEFAULT_PATH))
    app.include_router(router)
    app.include_router(interval_router)
    app.include_router(coordinate_router)
    app.include_router(ontology_router)
    app.include_router(review_router)
    app.state.synthetic_inventory_path=inventory_db_path if inventory_db_path is not None else os.environ.get('RENTWISE_SYNTHETIC_INVENTORY_DB',str(INVENTORY_PATH))
    app.include_router(inventory_router)
    app.state.synthetic_workflow_path=workflow_db_path if workflow_db_path is not None else os.environ.get('RENTWISE_SYNTHETIC_WORKFLOW_DB',str(WORKFLOW_PATH))
    app.include_router(workflow_router)
    app.include_router(lab_router)
    return app
