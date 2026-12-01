from fastapi import APIRouter, Depends, Request

from .auth import require_admin
from ..api import synthetic_inventory as demo

from ..api.inventory_schemas import (
    InventoryList,
    InventoryDetail,
    InventoryHistory
)

router = APIRouter(
    prefix="/api/admin/inventory",
    tags=["Admin Inventory"],
    dependencies=[Depends(require_admin)]
)


@router.get("", response_model=InventoryList)
async def get_inventory(request: Request):
    return await demo.inventory(request)


@router.get("/{listing_id}", response_model=InventoryDetail)
async def get_listing(listing_id: str, request: Request):
    return await demo.detail(listing_id, request)


@router.get("/{listing_id}/history", response_model=InventoryHistory)
async def get_history(listing_id: str, request: Request):
    return await demo.history(listing_id, request)
