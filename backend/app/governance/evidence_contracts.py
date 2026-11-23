"""Versioned synthetic onboarding records; never operational permission."""
from typing import Annotated, Literal, Optional
from pydantic import Field
from .acquisition_contracts import SourceRecord, Purpose, Operation, Token
from .readiness_manifest import Record, Identity, Time, SHA

Seconds = Annotated[int, Field(ge=1, le=31536000)]


class IntegrityMetadata(Record):
    algorithm: Literal['hmac-sha256-test-only']
    anchor_id: Identity
    payload_sha256: SHA
    proof: SHA


class CandidateEvidence(SourceRecord):
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']
    id: Identity
    issuer_id: Identity
    permitted_operations: list[Operation]
    permitted_purposes: list[Purpose]
    scope_id: Token
    issued_at: Time
    not_before: Time
    expires_at: Time
    revocation_status: Literal['not_revoked', 'revoked', 'unknown']
    verification_status: Literal['candidate', 'unverified', 'synthetic_verified']
    evidence_format: Literal['synthetic-hmac-json']
    format_version: Literal['1.0.0']
    integrity: IntegrityMetadata


class VerificationRecord(Record):
    evidence_id: Identity
    evidence_sha256: SHA
    issuer_id: Identity
    verified_at: Time


class RevocationRecord(Record):
    schema_version: Literal['1.0.0']
    input_kind: Literal['synthetic_only']
    id: Identity
    evidence_id: Identity
    evidence_sha256: SHA
    issuer_id: Identity
    sequence: Annotated[int, Field(ge=1)]
    observed_at: Time
    valid_until: Time
    status: Literal['not_revoked', 'revoked', 'unknown']
    revoked_at: Optional[Time] = None
    integrity: IntegrityMetadata


class FreshnessPolicy(Record):
    schema_version: Literal['1.0.0'] = '1.0.0'
    max_evidence_age_seconds: Seconds = 2592000
    max_verification_age_seconds: Seconds = 3600
    max_revocation_age_seconds: Seconds = 300
    max_decision_age_seconds: Seconds = 60
    clock_skew_seconds: Annotated[int, Field(ge=0, le=300)] = 5


class AuthenticatedEvidence(Record):
    """Synthetic consistency projection, not a bearer token or legal approval."""
    evidence_id: Identity
    evidence_sha256: SHA
    issuer_id: Identity
    verified_at: Time
    method: Literal['synthetic-hmac-test-only'] = 'synthetic-hmac-test-only'


class OnboardingReport(Record):
    schema_version: Literal['1.0.0'] = '1.0.0'
    state: Literal['denied', 'synthetic_verified'] = 'denied'
    reason_codes: list[str]
    explanation: str = 'Offline synthetic verification only; no operational authorization.'
    evaluated_at: Optional[Time] = None
    valid_until: Optional[Time] = None
    request_sha256: Optional[SHA] = None
    evidence_sha256: Optional[SHA] = None
    policy_sha256: Optional[SHA] = None
    revocation_sequence: Optional[int] = None
    revocation_sha256: Optional[SHA] = None
    authenticated_evidence: Optional[AuthenticatedEvidence] = None
    operational_authorization: Literal[False] = False
    real_data_eligible: Literal[False] = False
    external_evidence_authenticated: Literal[False] = False
    network_accessed: Literal[False] = False
    database_accessed: Literal[False] = False
