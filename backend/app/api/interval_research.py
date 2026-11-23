"""Additive synthetic interval endpoint; original estimate contracts stay unchanged."""
from threading import Lock
from typing import Annotated,Literal
from fastapi import APIRouter,HTTPException,Request
from pydantic import Field,model_validator
from .synthetic_schemas import StrictSchema,EstimateRequest,TrainingProvenance,ModelName,MissingFeature,ErrorResponse
from .synthetic_research import reject_query
from ..analytics.rental_intervals import train_interval_experiment,predict_interval

Number=Annotated[float,Field(allow_inf_nan=False,ge=0)]


class IntervalResponse(StrictSchema):
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']
    estimated_monthly_rent_amd: Annotated[Number,Field(gt=0)]
    currency: Literal['AMD']
    interval_lower_amd: Number
    interval_upper_amd: Annotated[Number,Field(gt=0)]
    nominal_coverage: Literal[0.9]
    method: Literal['split_conformal_absolute_residual']
    coverage_scope: Literal['marginal_synthetic_group_representatives']
    exchangeability_verified: Literal[False]
    model_version: Literal['synthetic-conformal-1.0.0']
    selected_model: ModelName
    calibration_count: Annotated[int,Field(ge=9)]
    training_provenance: TrainingProvenance
    report_sha256: Annotated[str,Field(pattern=r'^[0-9a-f]{64}$')]
    missing_features: list[MissingFeature]
    operational_authorization: Literal[False]
    real_data_eligible: Literal[False]
    verified_fair_market_rent: Literal[False]
    real_market_uncertainty_available: Literal[False]

    @model_validator(mode='after')
    def ordered(self):
        if not self.interval_lower_amd<=self.estimated_monthly_rent_amd<=self.interval_upper_amd:raise ValueError('Invalid bounds')
        return self


class IntervalProvider:
    def __init__(self):self.lock=Lock();self.attempted=False;self.model=None
    def get(self):
        with self.lock:
            if not self.attempted:
                self.attempted=True
                try:self.model,_=train_interval_experiment()
                except Exception:self.model=None
            if self.model is None:raise HTTPException(503,detail={'code':'research_model_unavailable','fields':[]})
            return self.model


router=APIRouter(prefix='/api/research/synthetic',tags=['Synthetic calibration experiment'])


@router.post('/estimate-interval',response_model=IntervalResponse,responses={422:{'model':ErrorResponse},503:{'model':ErrorResponse}})
def estimate_interval(body:EstimateRequest,request:Request):
    reject_query(request)
    try:return IntervalResponse.model_validate(predict_interval(request.app.state.interval_provider.get(),body.model_dump()))
    except Exception:raise HTTPException(503,detail={'code':'research_model_unavailable','fields':[]}) from None
