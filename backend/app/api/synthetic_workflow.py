"""Local read-only workflow history; no execution, retry or reconcile routes."""
from fastapi import APIRouter,Request,HTTPException
from starlette.concurrency import run_in_threadpool
from .synthetic_reviews import local_only
from .synthetic_inventory import params
from .workflow_schemas import AttemptList,AttemptDetail,WorkflowSummary
from ..db import workflow_journal as journal

router=APIRouter(prefix='/api/research/synthetic/workflow',tags=['Manual synthetic workflow history'])


def error(code,status):return HTTPException(status,detail={'code':code,'fields':[]})


def read(request,model,operation,*args,**kwargs):
    try:return model(**operation(request.app.state.synthetic_workflow_path,*args,**kwargs))
    except journal.Error as exc:raise error('not_found',404) if exc.code=='not_found' else error('workflow_unavailable',503) from None
    except Exception:raise error('workflow_unavailable',503) from None


@router.get('/attempts',response_model=AttemptList)
async def attempts(request:Request):
    local_only(request)
    if await request.body():raise error('invalid_request',422)
    values=params(request,status_values=journal.STATUSES)
    return await run_in_threadpool(read,request,AttemptList,journal.listing,**values)


@router.get('/attempts/{attempt_id}',response_model=AttemptDetail)
async def detail(attempt_id:str,request:Request):
    local_only(request)
    if request.query_params or await request.body() or not journal.ATTEMPT.fullmatch(attempt_id):raise error('invalid_request',422)
    return await run_in_threadpool(read,request,AttemptDetail,journal.detail,attempt_id)


@router.get('/summary',response_model=WorkflowSummary)
async def summary(request:Request):
    local_only(request)
    if request.query_params or await request.body():raise error('invalid_request',422)
    return await run_in_threadpool(read,request,WorkflowSummary,journal.summary)
