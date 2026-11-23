"""Future authority/time/checkpoint interfaces; synthetic contract tests only."""
from typing import Annotated, Literal, Optional, Protocol
from pydantic import Field
from .readiness_manifest import Record, Identity, Time, SHA
from .acquisition_contracts import Purpose, Operation, Token
from .evidence_contracts import FreshnessPolicy

Positive = Annotated[int, Field(ge=1)]
Nonnegative = Annotated[int, Field(ge=0)]


class AuthoritySnapshot(Record):
    schema_version: Literal['1.0.0'] = '1.0.0'
    input_kind: Literal['synthetic_only'] = 'synthetic_only'
    authority_id: Identity
    source_identity: Identity
    relationship: Literal['test_trusted', 'untrusted']
    role: Literal['owner', 'delegate']
    delegation_evidence_id: Optional[Identity] = None
    purposes: list[Purpose]
    operations: list[Operation]
    scopes: list[Token]
    sequence: Positive
    anchor_id: Identity
    anchor_epoch: Positive
    status: Literal['active', 'suspended', 'revoked']
    checked_at: Time
    not_before: Time
    valid_until: Time


class TimeReading(Record):
    schema_version: Literal['1.0.0'] = '1.0.0'
    source_id: Identity
    basis: Literal['synthetic_test', 'local_system', 'unavailable']
    available: bool
    wall_time: Time
    uncertainty_ms: Annotated[int, Field(ge=0, le=60000)]
    monotonic_ns: Nonnegative
    boot_id: Identity
    valid_until: Time


class ContractPolicy(Record):
    schema_version: Literal['1.0.0'] = '1.0.0'
    freshness: FreshnessPolicy = Field(default_factory=FreshnessPolicy)
    max_uncertainty_ms: Annotated[int, Field(ge=0, le=1000)] = 1000
    max_response_ms: Annotated[int, Field(ge=1, le=10000)] = 2000
    max_clock_step_ms: Annotated[int, Field(ge=0, le=5000)] = 5000
    max_lease_ms: Annotated[int, Field(ge=1, le=30000)] = 30000


class CheckpointReceipt(Record):
    revision: Nonnegative
    sha256: SHA


class CheckpointObservation(Record):
    authority: AuthoritySnapshot
    clock: TimeReading
    max_clock_step_ms: Annotated[int, Field(ge=0, le=5000)]
    evidence_id: Optional[Identity] = None
    evidence_sha256: Optional[SHA] = None
    revocation_sequence: Optional[Positive] = None
    revocation_sha256: Optional[SHA] = None
    revoked: bool = False


class MockDecision(Record):
    schema_version: Literal['1.0.0'] = '1.0.0'
    input_kind: Literal['synthetic_contract_test'] = 'synthetic_contract_test'
    state: Literal['denied', 'mock_eligible', 'mock_executed'] = 'denied'
    reason_codes: list[str]
    wall_deadline: Optional[Time] = None
    monotonic_deadline_ns: Optional[Nonnegative] = None
    issued_wall: Optional[Time] = None
    issued_monotonic_ns: Optional[Nonnegative] = None
    boot_id: Optional[Identity] = None
    request_sha256: Optional[SHA] = None
    evidence_sha256: Optional[SHA] = None
    policy_sha256: Optional[SHA] = None
    authority_sha256: Optional[SHA] = None
    checkpoint: Optional[CheckpointReceipt] = None
    callback_executed: bool = False
    operational_authorization: Literal[False] = False
    real_data_eligible: Literal[False] = False
    external_evidence_authenticated: Literal[False] = False


class AuthorityRegistry(Protocol):
    def lookup(self, authority_id: str) -> AuthoritySnapshot: ...


class TrustedTime(Protocol):
    def read(self) -> TimeReading: ...


class AntiRollbackState(Protocol):
    def observe(self, observation: CheckpointObservation) -> CheckpointReceipt: ...
    def validate_receipt(self, receipt: CheckpointReceipt) -> bool: ...
