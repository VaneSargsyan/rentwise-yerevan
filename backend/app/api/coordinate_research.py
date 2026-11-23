"""Opt-in, isolated in-process synthetic coordinate research endpoint."""
from threading import Lock
from fastapi import APIRouter,Request,HTTPException
from fastapi.responses import JSONResponse
from .coordinate_contracts import CoordinateValuationRequest,CoordinateValuationResponse,CoordinateErrorResponse
from .synthetic_research import reject_query
ERRORS={422:{'model':CoordinateErrorResponse},503:{'model':CoordinateErrorResponse}}
from ..analytics.coordinate_valuation import SyntheticCoordinateService

router=APIRouter(prefix='/api/research/synthetic',tags=['Synthetic coordinate research'])


class CoordinateResearchProvider:
    """Cache one service/model (or failure) per research application lifecycle."""
    def __init__(self):self._lock=Lock();self._attempted=False;self._service=None
    def get(self):
        with self._lock:
            if not self._attempted:
                self._attempted=True
                try:self._service=SyntheticCoordinateService()
                except Exception:self._service=None
            if self._service is None:raise HTTPException(503,detail={'code':'research_model_unavailable','fields':[]})
            return self._service


@router.post('/coordinate-valuation',response_model=CoordinateValuationResponse,responses=ERRORS)
def coordinate_valuation(body:CoordinateValuationRequest,request:Request):
    try:
        reject_query(request)
        provider=getattr(request.app.state,'coordinate_research_provider',None)
        if provider is None:raise HTTPException(503,detail={'code':'research_model_unavailable','fields':[]})
        return provider.get().evaluate(body)
    except HTTPException as error:
        response=CoordinateErrorResponse(detail=error.detail)
        return JSONResponse(status_code=error.status_code,content=response.model_dump())
    except Exception:
        response=CoordinateErrorResponse(detail={'code':'research_model_unavailable','fields':[]})
        return JSONResponse(status_code=503,content=response.model_dump())
