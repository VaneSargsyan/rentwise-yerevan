"""Strict synthetic preparation inputs and deeply immutable result contracts."""
from typing import Annotated,Literal,Optional
from pydantic import Field
from ..governance.readiness_manifest import Record,Identity,SHA,Time,Version,Member,Manifest
from ..governance.enforcement_contracts import OperationRequest,SourceBinding,Purpose
from .synthetic_geometry_contracts import Coordinate
from ..ingestion.exchange_rates import CBA_URL

Finite=Annotated[float,Field(allow_inf_nan=False)]
NumericText=Annotated[str,Field(pattern=r'^-?[0-9]+(?:\.[0-9]+)?$')]
ListingID=Annotated[str,Field(pattern=r'^synthetic:[1-9][0-9]{0,15}$')]
Classification=Literal['repeated_observation','strong_duplicate','possible_duplicate','distinct_property','insufficient_evidence']


class ListingKey(Record):
    source_identity: Identity
    listing_id: ListingID


class PropertyEvidence(Record):
    property_key: Identity
    evidence_id: Identity
    version: Version
    evidence_sha256: SHA
    method: Literal['synthetic_registry_exact_link']
    verification_status: Literal['synthetic_verified','unverified']
    verified_at: Time
    valid_until: Time
    covered_listings: list[ListingKey]


class DistrictEvidence(Record):
    district: str
    evidence_id: Identity
    method: Literal['synthetic_registry_assertion']
    verification_status: Literal['synthetic_verified','unverified']


class Candidate(Record):
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']
    hash_schema: Literal['synthetic_preparation_content-1.0.0']
    authorization_context_id: Identity
    member: Member
    source: Literal['synthetic']
    source_identity: Identity
    source_id: Annotated[str,Field(pattern=r'^[1-9][0-9]{0,15}$')]
    listing_id: ListingID
    observed_at: Time
    city: Literal['Yerevan','outside_yerevan','unknown']
    property_type: Literal['apartment','house','commercial','unknown']
    rental_term: Literal['long_term','short_term','unknown']
    long_term_evidence_id: Optional[Identity]
    rent_period: Literal['monthly','daily','unknown']
    status: Literal['active','inactive','unknown']
    district: Optional[str]
    district_evidence: Optional[DistrictEvidence]
    area_sqm: Optional[Finite]
    rooms: Optional[int]
    floor: Optional[int]
    total_floors: Optional[int]
    monthly_rent_amd: Optional[Finite]
    original_currency: Optional[Literal['AMD','USD','unknown']]
    original_price: Optional[NumericText]
    fx_rate: Optional[NumericText]
    fx_unit: Optional[NumericText]
    fx_date: Optional[str]
    fx_source: Optional[Literal[CBA_URL,'synthetic-cba-evidence']]
    coordinate: Optional[Coordinate]
    property_evidence: Optional[PropertyEvidence]


class AuthorizationContext(Record):
    id: Identity
    request: Optional[OperationRequest]
    manifest: Optional[Manifest]
    source_binding: Optional[SourceBinding]
    previous_manifest: Optional[Manifest] = None


class PreparationRules(Record):
    version: Literal['1.0.0']
    quality_policy_version: Annotated[int,Field(ge=1,le=1)]
    freshness_days: Annotated[int,Field(ge=1,le=365)]
    allow_missing_floor: bool
    repeat_policy: Literal['latest_unique_no_invalid_fallback']
    physical_duplicate_policy: Literal['identical_material_latest_then_stable_identity']
    uncertain_identity_policy: Literal['withhold_for_review']


class PreparationRequest(Record):
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']
    dataset_id: Identity
    dataset_version: Version
    prepared_at: Time
    window_start: Time
    window_end: Time
    operation: Literal['storage','analysis','training']
    purpose: Purpose
    rules: PreparationRules
    contexts: list[AuthorizationContext]
    candidates: Annotated[list[Candidate],Field(max_length=100)]


class CurrencyEvidence(Record):
    original_currency: Optional[str]
    original_price: Optional[str]
    fx_rate: Optional[str]
    fx_unit: Optional[str]
    fx_date: Optional[str]
    fx_source: Optional[str]


class AuthorizationAudit(Record):
    id: Identity
    context_id: Identity
    state: Literal['allowed','denied','unavailable']
    decision_sha256: Optional[SHA]
    input_sha256: Optional[SHA]
    manifest_sha256: Optional[SHA]
    source_binding_sha256: Optional[SHA]
    grant_id: Optional[Identity]
    grant_revision: Optional[int]
    run_id: Optional[Identity]
    evaluated_at: Optional[Time]
    reason_codes: tuple[str,...]


class CandidateDecision(Record):
    candidate_id: Identity
    observation_id: Identity
    source_identity: Identity
    listing_id: ListingID
    run_id: Identity
    content_sha256: SHA
    occurrences: int
    authorization_state: Literal['allowed','denied','unavailable']
    authorization_reference: Optional[Identity]
    decision: Literal['included','excluded','review_required','withheld_authorization','withheld_batch']
    reason_codes: tuple[str,...]
    property_group_id: Optional[Identity]
    classification: Optional[Classification]


class CohortRow(Record):
    member: Member
    source_identity: Identity
    source_id: str
    listing_id: ListingID
    observed_at: Time
    district: str
    area_sqm: Finite
    rooms: int
    floor: Optional[int]
    total_floors: int
    monthly_rent_amd: Finite
    currency_provenance: CurrencyEvidence
    coordinate_state: Literal['missing','unverified','synthetic_verified']
    coordinate_sha256: Optional[SHA]
    authorization_reference: Identity
    property_group_id: Identity
    identity_evidence_id: Identity


class PropertyGroup(Record):
    id: Identity
    classification: Classification
    evidence_category: Literal['explicit_synthetic_identity','same_listing_chronology','structural_similarity_only','conflicting','insufficient']
    observation_ids: tuple[Identity,...]
    listing_keys: tuple[str,...]
    selected_observation_id: Optional[Identity]
    evidence_ids: tuple[Identity,...]
    reason_codes: tuple[str,...]


class ReviewItem(Record):
    group_id: Identity
    observation_ids: tuple[Identity,...]
    reason_codes: tuple[str,...]


class Count(Record):
    key: str
    count: int


class PreparationReport(Record):
    schema_version: Literal['1.0.0'] = '1.0.0'
    input_kind: Literal['synthetic_only'] = 'synthetic_only'
    dataset_id: Optional[Identity] = None
    dataset_version: Optional[Version] = None
    prepared_at: Optional[Time] = None
    evaluated_at: Optional[Time] = None
    operation: Optional[str] = None
    purpose: Optional[str] = None
    status: Literal['internally_consistent','empty','blocked_authorization','authorization_unavailable','invalid_input']
    reason_codes: tuple[str,...]
    input_sha256: Optional[SHA] = None
    rules_sha256: Optional[SHA] = None
    membership_sha256: Optional[SHA] = None
    dependency_sha256: Optional[SHA] = None
    report_sha256: Optional[SHA] = None
    input_count: int = 0
    included_count: int = 0
    excluded_occurrences: int = 0
    review_occurrences: int = 0
    withheld_occurrences: int = 0
    rows: tuple[CohortRow,...] = ()
    decisions: tuple[CandidateDecision,...] = ()
    authorizations: tuple[AuthorizationAudit,...] = ()
    groups: tuple[PropertyGroup,...] = ()
    review_queue: tuple[ReviewItem,...] = ()
    counts_by_source: tuple[Count,...] = ()
    counts_by_district: tuple[Count,...] = ()
    reason_counts: tuple[Count,...] = ()
    operational_authorization: Literal[False] = False
    real_data_eligible: Literal[False] = False
    coordinate_valuation_enabled: Literal[False] = False
    currency_conversion_performed: Literal[False] = False
    physical_identity_independently_verified: Literal[False] = False
