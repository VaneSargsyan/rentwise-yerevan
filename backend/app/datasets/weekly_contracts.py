"""Versioned in-memory weekly simulation contracts, never operational job specs."""
from typing import Annotated,Literal,Optional
from pydantic import Field
from .preparation_contracts import PreparationRequest,Candidate,ListingID,PreparationReport
from ..governance.readiness_manifest import Record,Identity,SHA,Time,Version,TrueFlag

Finite=Annotated[float,Field(allow_inf_nan=False)]


class WeeklyPolicy(Record):
    version: Literal['1.0.0']
    timezone: Literal['Asia/Yerevan']
    weekday: Annotated[int,Field(ge=0,le=6)]
    hour: Annotated[int,Field(ge=0,le=23)]
    minute: Annotated[int,Field(ge=0,le=59)]


class RetirementPolicy(Record):
    version: Literal['1.0.0']
    minimum_complete_absences: Annotated[int,Field(ge=2,le=12)]
    require_complete_authorized_coverage: TrueFlag


class AnalyticsPolicy(Record):
    statistics_version: Annotated[int,Field(ge=1,le=1)]
    outlier_version: Annotated[int,Field(ge=1,le=1)]
    risk_version: Annotated[int,Field(ge=1,le=1)]
    minimum_index_records: Annotated[int,Field(ge=2)]
    minimum_peers: Annotated[int,Field(ge=3)]
    score_threshold: Annotated[Finite,Field(gt=0)]


class WeeklyJob(Record):
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']
    id: Identity
    version: Literal['1.0.0']
    source_identity: Identity
    run_id: Identity
    cohort_id: Identity
    source_membership_sha256: SHA
    source_payload_sha256: SHA
    source_snapshot_sha256: SHA
    dependency_sha256: SHA
    coverage_id: Identity
    coverage_version: Version
    scheduled_at: Time
    execution_at: Time
    schedule: WeeklyPolicy
    preparation_rules_version: Literal['1.0.0']
    analytics: AnalyticsPolicy
    retirement: RetirementPolicy
    review_policy_version: Literal['1.0.0']
    preparation_template: PreparationRequest


class Removal(Record):
    listing_id: ListingID
    evidence_id: Identity
    reason: Literal['synthetic_source_confirmed_removal']


class SourceSnapshot(Record):
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']
    source_identity: Identity
    run_id: Identity
    captured_at: Time
    coverage_id: Identity
    coverage_version: Version
    coverage_evidence_id: Optional[Identity]
    complete: bool
    outcome: Literal['available','failed']
    candidates: tuple[Candidate,...]
    removals: tuple[Removal,...]


InventoryStatus=Literal['active','missing_pending_retirement','inactive','review_required']


class InventoryEntry(Record):
    source_identity: Identity
    listing_id: ListingID
    status: InventoryStatus
    coverage_id: Identity
    coverage_version: Version
    first_seen: Time
    last_seen: Time
    last_run_id: Identity
    observation_ids: tuple[Identity,...]
    content_hashes: tuple[SHA,...]
    absence_slots: tuple[Time,...]


class InventoryTransition(Record):
    id: Identity
    source_identity: Identity
    listing_id: ListingID
    run_id: Identity
    at: Time
    old_status: Optional[InventoryStatus]
    new_status: InventoryStatus
    reason_codes: tuple[str,...]
    evidence_id: Optional[Identity]
    complete_absences: int
    policy_version: Literal['1.0.0']


class ReviewEvidence(Record):
    classification: Optional[str] = None
    score: Optional[Finite] = None
    reference_count: Optional[int] = None
    peer_median: Optional[Finite] = None
    peer_mad: Optional[Finite] = None
    lower_threshold: Optional[Finite] = None
    upper_threshold: Optional[Finite] = None
    minimum_peers: Optional[int] = None
    score_threshold: Optional[Finite] = None
    group_id: Optional[Identity] = None
    inventory_status: Optional[InventoryStatus] = None
    complete_absences: Optional[int] = None


class ReviewItem(Record):
    id: Identity
    case_id: Identity
    source_identity: Identity
    run_id: Identity
    listing_ids: tuple[ListingID,...]
    observation_ids: tuple[Identity,...]
    category: Literal['price_anomaly','possible_duplicate','identity_conflict','data_quality','geographic_evidence','inventory']
    rule_id: Identity
    rule_version: Literal['1.0.0']
    reason_codes: tuple[str,...]
    evidence: ReviewEvidence
    evidence_sha256: SHA
    rule_parameters_sha256: SHA
    dependency_sha256: SHA
    priority: Literal['high','normal','info']
    created_at: Time
    status: Literal['open'] = 'open'
    preparation_rules_version: Literal['1.0.0'] = '1.0.0'
    outlier_rules_version: Annotated[int,Field(ge=1,le=1)] = 1


class ReviewDecision(Record):
    schema_version: Literal['1.0.0'] = '1.0.0'
    id: Identity
    review_id: Identity
    action: Literal['acknowledge','resolve','reopen','supersede','invalidate']
    actor_id: Identity
    decided_at: Time
    evidence_sha256: SHA
    related_review_id: Optional[Identity]


class ReviewEntry(Record):
    item: ReviewItem
    history: tuple[ReviewDecision,...]


class CommitRecord(Record):
    run_id: Identity
    job_id: Identity
    job_sha256: SHA
    source_sha256: SHA
    publication_sha256: SHA


class WeeklyState(Record):
    version: int = 0
    inventory: tuple[InventoryEntry,...] = ()
    transitions: tuple[InventoryTransition,...] = ()
    reviews: tuple[ReviewEntry,...] = ()
    commits: tuple[CommitRecord,...] = ()


class Attempt(Record):
    id: Identity
    run_id: Optional[Identity]
    job_id: Optional[Identity]
    execution_at: Optional[Time]
    outcome: str
    reason_codes: tuple[str,...]
    before_state_sha256: SHA
    after_state_sha256: SHA
