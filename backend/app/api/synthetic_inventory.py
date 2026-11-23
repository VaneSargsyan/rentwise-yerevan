"""Local read-only inventory routes. All lifecycle mutations are explicit offline CLI work."""
import re
from fastapi import APIRouter,Request,HTTPException
from starlette.concurrency import run_in_threadpool
from .synthetic_reviews import local_only
from .inventory_schemas import InventoryList,InventoryDetail,InventoryHistory
from ..db import synthetic_inventory as store

router=APIRouter(prefix='/api/research/synthetic/inventory',tags=['Local synthetic inventory'])


def error(code,status):return HTTPException(status,detail={'code':code,'fields':[]})


def params(request,listing=False,*,status_values=None):
    result={};allowed=('status','limit','offset') if listing or status_values is not None else ('limit','offset')
    for k,v in request.query_params.multi_items():
        if k not in allowed or k in result:raise error('invalid_request',422)
        result[k]=v
    for k,default,low,high in (('limit',20,1,50),('offset',0,0,1000)):
        value=result.get(k,str(default))
        if not re.fullmatch(r'0|[1-9][0-9]{0,3}',value) or not low<=int(value)<=high:raise error('invalid_request',422)
        result[k]=int(value)
    if 'status' in result and result['status'] not in (store.STATUSES if status_values is None else status_values):raise error('invalid_request',422)
    return result


def identity(value):
    if not re.fullmatch(r'synthetic-inventory-[0-9a-f]{64}',value):raise error('invalid_request',422)
    return value


def run(request,model,operation,*args,**kwargs):
    try:return model(**operation(request.app.state.synthetic_inventory_path,*args,**kwargs))
    except store.Error as exc:raise error('not_found',404) if exc.code=='not_found' else error('inventory_unavailable',503) from None
    except Exception:raise error('inventory_unavailable',503) from None


@router.get('',response_model=InventoryList)
async def inventory(request:Request):
    local_only(request)
    if await request.body():raise error('invalid_request',422)
    return await run_in_threadpool(run,request,InventoryList,store.listing,**params(request,True))


@router.get('/{listing_id}',response_model=InventoryDetail)
async def detail(listing_id:str,request:Request):
    local_only(request)
    if request.query_params or await request.body():raise error('invalid_request',422)
    return await run_in_threadpool(run,request,InventoryDetail,store.detail,identity(listing_id))


@router.get('/{listing_id}/history',response_model=InventoryHistory)
async def history(listing_id:str,request:Request):
    local_only(request)
    if await request.body():raise error('invalid_request',422)
    return await run_in_threadpool(run,request,InventoryHistory,store.history,identity(listing_id),**params(request))
