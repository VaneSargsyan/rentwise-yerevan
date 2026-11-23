"""Read-only typed inventory DTOs; no request can supply a path or source row."""
from typing import Literal,Annotated,Optional
from pydantic import Field
from .synthetic_schemas import StrictSchema

Status=Literal['active','temporarily_unavailable','stale_candidate','archived']
ID=Annotated[str,Field(pattern=r'^synthetic-inventory-[0-9a-f]{64}$')]
Finite=Annotated[float,Field(gt=0,allow_inf_nan=False)]


class InventoryRecord(StrictSchema):
    id: ID
    source: Literal['synthetic']
    source_identity: Literal['synthetic-inventory-demo']
    source_listing_id: Annotated[str,Field(pattern=r'^[1-9][0-9]{0,15}$')]
    input_kind: Literal['synthetic_only']
    district: str
    monthly_rent_amd: Finite
    area_sqm: Finite
    original_currency: Literal['AMD']
    original_amount: Finite
    status: Status
    created_at: str
    updated_at: str
    last_seen_at: str
    last_successful_observation_id: str
    last_successful_batch_id: str
    material_sha256: Annotated[str,Field(pattern=r'^[0-9a-f]{64}$')]
    absence_dates: list[str]
    explicit_removal: bool
    last_cleanup_evidence: Optional[str]
    last_evidence_at: str
    last_batch_id: str
    last_evidence_reference: str
    revision: Annotated[int,Field(ge=0)]
    last_reason: str
    policy_version: Literal['1.0.0']


class Envelope(StrictSchema):
    schema_version: Literal['1.0.0']='1.0.0'
    input_kind: Literal['synthetic_only']='synthetic_only'
    operational_authorization: Literal[False]=False
    real_data_eligible: Literal[False]=False
    mutable_via_api: Literal[False]=False


class InventoryList(Envelope):
    listings: list[InventoryRecord]=Field(max_length=50)
    total: Annotated[int,Field(ge=0)]
    limit: Annotated[int,Field(ge=1,le=50)]
    offset: Annotated[int,Field(ge=0,le=1000)]


class InventoryDetail(Envelope):
    listing: InventoryRecord


class InventoryEvent(StrictSchema):
    id: str
    listing_id: ID
    revision: Annotated[int,Field(ge=0)]
    previous_status: Optional[Status]
    new_status: Status
    reason: str
    occurred_at: str
    evidence_reference: str
    operation_id: str


class InventoryHistory(Envelope):
    listing_id: ID
    events: list[InventoryEvent]=Field(max_length=50)
    total: Annotated[int,Field(ge=0)]
    limit: Annotated[int,Field(ge=1,le=50)]
    offset: Annotated[int,Field(ge=0,le=1000)]
