"""Fixed, bounded GET explorer only. No graph/file/query-string execution API."""
import re
from threading import Lock
from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError
from .ontology_schemas import ExplorerFilters, ExplorerResponse
from .synthetic_schemas import ErrorResponse
from ..knowledge.ontology_explorer import OntologyExplorer

router=APIRouter(prefix='/api/research/synthetic/ontology',tags=['Synthetic ontology'])


class OntologyExplorerProvider:
    def __init__(self):self._lock=Lock();self._snapshot=None;self._failed=False
    def get(self):
        with self._lock:
            if self._failed:raise ValueError('Unavailable')
            if self._snapshot is None:
                try:self._snapshot=OntologyExplorer()
                except Exception:
                    self._failed=True
                    raise ValueError('Unavailable') from None
            return self._snapshot


def invalid():
    return HTTPException(422,detail={'code':'invalid_request','fields':[]})


@router.get('/explore',response_model=ExplorerResponse,responses={422:{'model':ErrorResponse},503:{'model':ErrorResponse}})
async def explore(request:Request):
    values={}
    for key,value in request.query_params.multi_items():
        if key not in ExplorerFilters.model_fields or key in values:raise invalid()
        if key=='limit':
            if not re.fullmatch(r'[1-9][0-9]?',value):raise invalid()
            value=int(value)
        values[key]=value
    if await request.body():raise invalid()
    try:filters=ExplorerFilters.model_validate(values)
    except (ValueError,ValidationError):raise invalid() from None
    try:
        snapshot=request.app.state.ontology_explorer_provider.get()
        return ExplorerResponse.model_validate(snapshot.explore(filters))
    except Exception:
        raise HTTPException(503,detail={'code':'research_report_unavailable','fields':[]}) from None
