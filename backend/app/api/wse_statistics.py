"""Loopback-only, aggregate-only presentation of the bounded WSE catalog pilot."""
import os
from pathlib import Path
import sqlite3
from typing import Literal, Optional, Union

from fastapi import APIRouter, Response
from pydantic import BaseModel

from ..datasets.wse_staging import PILOT_DATE, wse_pilot_statistics


class Unavailable(BaseModel):
    status: Literal['unavailable'] = 'unavailable'
    source: Literal['WSE.AM'] = 'WSE.AM'
    sample_date: Literal['2026-11-23'] = PILOT_DATE


class Metrics(BaseModel):
    mean: Optional[float]
    median: Optional[float]
    sample_stddev: Optional[float]


class District(BaseModel):
    district: str
    count: int
    monthly_rent_amd: Metrics
    monthly_rent_per_sqm_amd: Metrics
    index: Optional[float]


class Available(BaseModel):
    status: Literal['available']
    source: Literal['WSE.AM']
    sample_date: Literal['2026-11-23']
    currency: Literal['AMD']
    included_count: int
    excluded_usd: int
    minimum_index_count: int
    districts: list[District]


router = APIRouter()
_CONFIG = ('RENTWISE_WSE_STATISTICS_STAGE_DB', 'RENTWISE_WSE_STATISTICS_GOVERNANCE_DB',
           'RENTWISE_WSE_STATISTICS_ANALYSIS_ID', 'RENTWISE_WSE_STATISTICS_PRESENTATION_ID')


@router.get('/api/research/wse/pilot-statistics', response_model=Union[Available, Unavailable])
def read_wse_statistics(response: Response):
    response.headers['Cache-Control'] = 'no-store'
    stage, governance, analysis, presentation = (os.environ.get(key) for key in _CONFIG)
    if not all((stage, governance, analysis, presentation)):
        return Unavailable()
    try:
        repo = Path(__file__).resolve().parents[3]
        paths = [Path(stage), Path(governance)]
        if any(not p.is_absolute() or p.resolve() != p or p.is_relative_to(repo) for p in paths):
            return Unavailable()
        return Available.model_validate(wse_pilot_statistics(
            *paths, analysis_id=analysis, presentation_id=presentation,
        ))
    except (ValueError, KeyError, TypeError, OSError, sqlite3.Error, RuntimeError):
        return Unavailable()
