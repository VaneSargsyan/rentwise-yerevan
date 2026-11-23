"""Strict local synthetic review DTOs. Notes are plain text, never HTML."""
import re
from typing import Annotated, Literal, Optional
from pydantic import Field, field_validator, model_validator
from .synthetic_schemas import StrictSchema, CurrencyProvenance
from ..datasets.weekly_contracts import ReviewEvidence

Status=Literal['pending','under_review','reviewed','dismissed']
ReviewID=Annotated[str,Field(pattern=r'^synthetic-review-[0-9a-f]{64}$')]
Time=Annotated[str,Field(max_length=40)]


class ReviewPatch(StrictSchema):
    status: Status
    expected_revision: Annotated[int,Field(ge=0)]
    request_id: Annotated[str,Field(pattern=r'^[A-Za-z0-9_-]{8,80}$')]
    note: Optional[Annotated[str,Field(max_length=500)]]=None

    @field_validator('note')
    @classmethod
    def safe_note(cls,value):
        if value is None:return None
        value=value.strip()
        if re.search(r'[@<>\x00-\x1f\x7f]|https?://|www\.|\d{5,}',value,re.I):
            raise ValueError('Use plain demo notes without contact information')
        return value or None

    @model_validator(mode='after')
    def required_note(self):
        if self.status in ('reviewed','dismissed') and not self.note:raise ValueError('A note is required')
        return self


class ReviewRecord(StrictSchema):
    id: ReviewID
    listing_id: Annotated[str,Field(pattern=r'^synthetic:[1-9][0-9]*$')]
    observation_id: Annotated[str,Field(pattern=r'^synthetic-[A-Za-z0-9_-]+$')]
    run_id: str
    source: Literal['synthetic']='synthetic'
    input_kind: Literal['synthetic_only']='synthetic_only'
    district: str
    monthly_rent_amd: Annotated[float,Field(gt=0)]
    area_sqm: Annotated[float,Field(gt=0)]
    monthly_rent_per_sqm_amd: Annotated[float,Field(gt=0)]
    currency_provenance: CurrencyProvenance
    comparison_scope: Literal['same_district_leave_one_out']
    explanation_code: Literal['above_robust_threshold','below_robust_threshold']
    explanation: str
    indicator_category: Literal['statistical_price_anomaly']='statistical_price_anomaly'
    fraud_related_evidence_assessed: Literal[False]=False
    evidence: ReviewEvidence
    detection_method_version: Literal['district-mad-1/risk-1']
    status: Status
    revision: Annotated[int,Field(ge=0)]
    created_at: Time
    updated_at: Time
    reviewer_id: str
    note: Optional[str]


class ReviewEvent(StrictSchema):
    id: str
    review_id: ReviewID
    previous_status: Optional[Status]
    new_status: Status
    revision: Annotated[int,Field(ge=0)]
    occurred_at: Time
    actor_id: Literal['synthetic-review-seed','synthetic-local-demo-reviewer']
    note: Optional[str]
    event_type: Literal['created','status_change']


class ReviewEnvelope(StrictSchema):
    schema_version: Literal['1.0.0']='1.0.0'
    input_kind: Literal['synthetic_only']='synthetic_only'
    operational_authorization: Literal[False]=False
    real_data_eligible: Literal[False]=False
    authenticated_reviewer: Literal[False]=False


class ReviewList(ReviewEnvelope):
    reviews: list[ReviewRecord]=Field(max_length=50)
    total: Annotated[int,Field(ge=0)]
    limit: Annotated[int,Field(ge=1,le=50)]
    offset: Annotated[int,Field(ge=0,le=1000)]


class ReviewDetail(ReviewEnvelope):
    review: ReviewRecord
    history: list[ReviewEvent]=Field(max_length=50)
    history_total: Annotated[int,Field(ge=0)]


class ReviewHistory(ReviewEnvelope):
    review_id: ReviewID
    events: list[ReviewEvent]=Field(max_length=50)
    total: Annotated[int,Field(ge=0)]
    limit: Annotated[int,Field(ge=1,le=50)]
    offset: Annotated[int,Field(ge=0,le=1000)]


class ReviewUpdate(ReviewDetail):
    event: ReviewEvent
    replayed: bool


class ReviewError(StrictSchema):
    code: Literal['invalid_request','not_found','conflict','review_store_unavailable','loopback_required']
    fields: list[str]=Field(default_factory=list)


class ReviewErrorResponse(StrictSchema):
    detail: ReviewError
