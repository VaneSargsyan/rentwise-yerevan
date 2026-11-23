"""Synthetic boundary inputs/decisions; existing grants remain the policy authority."""
from typing import Annotated,Literal,Optional,Union
from pydantic import Field
from .readiness_manifest import Record,Identity,SHA,Time,Version,Member,Use

Operation=Literal['collection','ingestion','public_api_collection','storage','analysis','training','serving']
Purpose=Union[Use,Literal['educational_presentation']]


class SourceBinding(Record):
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']
    source: Literal['synthetic']
    source_identity: Identity
    manifest_id: Identity
    evidence_id: Identity


class OperationRequest(Record):
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']
    id: Identity
    source: Literal['synthetic']
    source_identity: Identity
    operation: Operation
    purpose: Purpose
    grant_id: Identity
    grant_revision: Annotated[int,Field(ge=1)]
    grant_revision_kind: Literal['manifest_revision']
    run_id: Identity
    cohort_id: Identity
    model_id: Optional[Identity]
    members: list[Member]
    evaluated_at: Time
    coordinate_based: bool


class Dependency(Record):
    kind: str
    id: Optional[Identity]
    version: Optional[Version]
    sha256: SHA
    state: str


class AuthorizationDecision(Record):
    schema_version: Literal['1.0.0'] = '1.0.0'
    input_kind: Literal['synthetic_only'] = 'synthetic_only'
    request_id: Optional[Identity] = None
    source: Optional[Literal['synthetic']] = None
    source_identity: Optional[Identity] = None
    operation: Optional[Operation] = None
    purpose: Optional[Purpose] = None
    grant_id: Optional[Identity] = None
    grant_revision: Optional[int] = None
    grant_revision_kind: Literal['manifest_revision'] = 'manifest_revision'
    grant_sha256: Optional[SHA] = None
    manifest_revision: Optional[int] = None
    manifest_sha256: Optional[SHA] = None
    input_sha256: Optional[SHA] = None
    source_binding_sha256: Optional[SHA] = None
    run_id: Optional[Identity] = None
    members: list[Member] = Field(default_factory=list)
    cohort_id: Optional[Identity] = None
    model_id: Optional[Identity] = None
    evaluated_at: Optional[Time] = None
    valid_from: Optional[Time] = None
    valid_until: Optional[Time] = None
    decision: Literal['allow','deny']
    reason_codes: list[str]
    dependency_state: Optional[str] = None
    dependencies: list[Dependency] = Field(default_factory=list)
    operational_authorization: Literal[False] = False
    real_data_eligible: Literal[False] = False
    coordinate_valuation_enabled: Literal[False] = False
    permission_evidence_authenticated: Literal[False] = False


class SyntheticResult(Record):
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']
    id: Identity
    operation: Operation
    input_sha256: SHA
    observation_ids: list[Identity]
    processed_count: Annotated[int,Field(ge=0)]
