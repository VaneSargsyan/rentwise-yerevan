"""Local-only demo journal endpoints; no authentication or real-data authority."""
import re
from urllib.parse import urlsplit
from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from .review_schemas import (ReviewList, ReviewDetail, ReviewHistory, ReviewUpdate, ReviewPatch, ReviewErrorResponse)
from ..db import synthetic_reviews as store
from ..datasets.synthetic_review_queue import STATUSES
from ..ingestion.districts import DISTRICTS

router=APIRouter(prefix='/api/research/synthetic/outlier-reviews',tags=['Local synthetic review queue'])
ERRORS={code:{'model':ReviewErrorResponse} for code in (403,404,409,422,503)}
ID=re.compile(r'^synthetic-review-[0-9a-f]{64}$')


def error(code,status):return HTTPException(status,detail={'code':code,'fields':[]})


def local_only(request,*,write=False):
    # Peer AND Host, with no trusted reverse-proxy headers. Binding loopback is
    # still mandatory; these checks are not user authentication.
    try:
        host=urlsplit('http://'+request.headers.get('host',''))
        allowed=(request.client is not None and request.client.host in ('127.0.0.1','::1')
            and host.hostname in ('127.0.0.1','::1') and host.path=='' and not host.username
            and not host.password and not host.query and not host.fragment)
        if any(k=='forwarded' or k.startswith('x-forwarded-') for k in request.headers):allowed=False
        origin=request.headers.get('origin')
        if origin is not None and origin!='http://'+request.headers.get('host',''):allowed=False
        if request.headers.get('sec-fetch-site') not in (None,'same-origin','none'):allowed=False
        if write and (request.headers.get('x-rentwise-synthetic-review')!='local-demo'
                      or request.headers.get('content-type','').split(';')[0].lower()!='application/json'):allowed=False
    except ValueError:allowed=False
    if not allowed:raise error('loopback_required',403)


def params(request,*,listing=False):
    values={};allowed=('limit','offset','status','district') if listing else ('limit','offset')
    for key,value in request.query_params.multi_items():
        if key not in allowed or key in values:raise error('invalid_request',422)
        values[key]=value
    result={}
    for key,default,low,high in (('limit',20,1,50),('offset',0,0,1000)):
        value=values.get(key,str(default))
        if not re.fullmatch(r'0|[1-9][0-9]{0,3}',value) or not low<=int(value)<=high:raise error('invalid_request',422)
        result[key]=int(value)
    if listing:
        for key in ('status','district'):
            value=values.get(key)
            if value is not None and value not in (STATUSES if key=='status' else DISTRICTS.values()):raise error('invalid_request',422)
            result[key]=value
    return result


def identity(value):
    if not ID.fullmatch(value):raise error('invalid_request',422)
    return value


def run(request,operation,*args,response_model=None,**kwargs):
    try:
        result=operation(request.app.state.synthetic_review_path,*args,**kwargs)
        return response_model(**result) if response_model is not None else result
    except store.ReviewStoreError as exc:
        status = {'not_found': 404, 'conflict': 409, 'invalid_request': 422}.get(exc.code)
        if status is None:
            raise error('review_store_unavailable', 503) from None
        raise error(exc.code, status) from None
    except Exception:
        raise error('review_store_unavailable',503) from None


@router.get('',response_model=ReviewList,responses=ERRORS)
async def reviews(request:Request):
    local_only(request)
    if await request.body():raise error('invalid_request',422)
    return await run_in_threadpool(run,request,store.listing,response_model=ReviewList,**params(request,listing=True))


@router.get('/{review_id}',response_model=ReviewDetail,responses=ERRORS)
async def review_detail(review_id:str,request:Request):
    local_only(request)
    if request.query_params or await request.body():raise error('invalid_request',422)
    return await run_in_threadpool(run,request,store.detail,identity(review_id),response_model=ReviewDetail)


@router.get('/{review_id}/history',response_model=ReviewHistory,responses=ERRORS)
async def review_history(review_id:str,request:Request):
    local_only(request)
    if await request.body():raise error('invalid_request',422)
    return await run_in_threadpool(run,request,store.history,identity(review_id),response_model=ReviewHistory,**params(request))


@router.patch('/{review_id}',response_model=ReviewUpdate,responses=ERRORS)
def patch_review(review_id:str,body:ReviewPatch,request:Request):
    local_only(request,write=True)
    if request.query_params:raise error('invalid_request',422)
    return run(request,store.update,identity(review_id),body,response_model=ReviewUpdate)
