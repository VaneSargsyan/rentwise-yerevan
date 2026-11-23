"""Retired legacy endpoint retained for fail-closed compatibility."""
from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api")


@router.post("/analyze-price")
def analyze_price():
    raise HTTPException(status_code=503, detail={"code": "legacy_real_data_disabled"})
