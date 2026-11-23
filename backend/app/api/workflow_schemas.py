"""Strict read-only history DTOs. No execution requests or filesystem paths."""
from typing import Literal,Annotated,Optional
from pydantic import Field
from .synthetic_schemas import StrictSchema

Status=Literal['started','succeeded','failed','interrupted']
AttemptID=Annotated[str,Field(pattern=r'^synthetic-attempt-[A-Za-z0-9_-]{1,70}$')]
Count=Annotated[int,Field(ge=0,le=1000)]
Time=Annotated[str,Field(max_length=40)]
Fixture=Literal['positive','complete-absence','partial','failed','duplicates','restore','temporary-error']


class Period(StrictSchema):
    id: Annotated[str,Field(pattern=r'^\d{4}-W\d{2}$')]
    iso_year: int
    iso_week: Annotated[int,Field(ge=1,le=53)]
    timezone: Literal['Asia/Yerevan']
    start_at: Time
    end_at: Time


class ExecutionSummary(StrictSchema):
    processed_observations: Count
    duplicate_observations: Count
    created_inventory: Count
    updated_inventory: Count
    stale_listings: Count
    archived_listings: Count
    restored_listings: Count
    source_outcome: Literal['complete','partial','failed','temporary_error']
    inventory_commit_reused: bool


class Attempt(StrictSchema):
    id: AttemptID
    operation_id: Annotated[str,Field(pattern=r'^synthetic-workflow-[0-9a-f]{64}$')]
    retry_of: Optional[AttemptID]
    period: Period
    fixture_name: Fixture
    fixture_version: Literal['1.0.0']
    fixture_sha256: Annotated[str,Field(pattern=r'^[0-9a-f]{64}$')]
    fixture_batch_id: str
    observation_at: Time
    evaluation_at: Time
    status: Status
    started_at: Time
    finished_at: Optional[Time]
    error_category: Optional[Literal['synthetic_source_failed','inventory_execution_failed','inventory_evidence_unavailable','no_inventory_commit']]
    summary: Optional[ExecutionSummary]
    reconciled: bool
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']


class Envelope(StrictSchema):
    schema_version: Literal['1.0.0']='1.0.0'
    input_kind: Literal['synthetic_only']='synthetic_only'
    operational_authorization: Literal[False]=False
    real_data_eligible: Literal[False]=False
    manual_execution_only: Literal[True]=True
    execution_via_api: Literal[False]=False


class AttemptList(Envelope):
    attempts: list[Attempt]=Field(max_length=50)
    total: Annotated[int,Field(ge=0)]
    limit: Annotated[int,Field(ge=1,le=50)]
    offset: Annotated[int,Field(ge=0,le=1000)]


class AttemptDetail(Envelope):
    attempt: Attempt


class StatusCounts(StrictSchema):
    started: Annotated[int,Field(ge=0)]
    succeeded: Annotated[int,Field(ge=0)]
    failed: Annotated[int,Field(ge=0)]
    interrupted: Annotated[int,Field(ge=0)]


class WorkflowSummary(Envelope):
    status_counts: StatusCounts
    total: Annotated[int,Field(ge=0)]
