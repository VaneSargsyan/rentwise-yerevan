from fastapi import APIRouter, Depends, HTTPException

from .auth import require_admin

from ..datasets.wse_active_dataset import (
    get_active_dataset
)

router = APIRouter(
    prefix="/api/admin",
    tags=["Admin Listings"]
)


@router.get("/listings")
def get_listings(user=Depends(require_admin)):

    try:
        return get_active_dataset()

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Listing data unavailable"
        ) from None
