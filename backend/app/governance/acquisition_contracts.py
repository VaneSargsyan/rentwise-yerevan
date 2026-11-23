"""Prospective acquisition metadata. No authority is created by these records."""
from typing import Annotated, Literal, Optional
from pydantic import AfterValidator, Field, field_validator
from .permission_policy import opaque
from .readiness_manifest import Record, Time, Manifest, Identity

Token = Annotated[str, AfterValidator(opaque)]
Purpose = Literal['public_api_collection', 'local_analytical_storage',
                  'cleaning_transformation', 'ml_training', 'statistical_analysis',
                  'educational_presentation', 'public_display', 'automated_recurring_collection']
Operation = Literal['manual_snapshot', 'recurring_snapshot']


class SourceRecord(Record):
    source: Literal['synthetic', 'wse', 'cba', 'overpass']
    source_identity: Token

    @field_validator('source', mode='before')
    @classmethod
    def normalize_source(cls, value):
        if type(value) is not str:
            raise ValueError('Unsupported source')
        return {'wse.am':'wse'}.get(value.strip().lower(), value.strip().lower())


class AcquisitionRequest(SourceRecord):
    schema_version: Literal['1.0.0']
    planned_run_id: Token
    purpose: Purpose
    operation: Operation
    scope_id: Token


class AcquisitionContext(SourceRecord):
    schema_version: Literal['1.0.0']
    purpose: Purpose
    permitted_operations: list[Operation]
    scope_id: Token
    grant_id: Identity
    evidence_reference: Identity
    evidence_verification: Literal['unverified', 'independently_verified', 'synthetic_test_verified']
    evidence_valid_until: Optional[Time] = None
    current_decision: Literal['allow', 'deny'] = 'deny'
    manifest: Manifest
    previous_manifest: Optional[Manifest] = None


class AcquisitionOutcome(Record):
    schema_version: Literal['1.0.0'] = '1.0.0'
    input_kind: Literal['offline_only'] = 'offline_only'
    decision: Literal['allow', 'deny'] = 'deny'
    outcome: Literal['denied', 'executed_test_only', 'collector_failed'] = 'denied'
    reason_codes: list[str]
    explanation: str
    evaluated_at: Optional[Time] = None
    request_sha256: Optional[str] = None
    context_sha256: Optional[str] = None
    callback_executed: bool = False
    test_only_positive: bool = False
    operational_authorization: Literal[False] = False
    real_data_eligible: Literal[False] = False
    permission_evidence_authenticated: Literal[False] = False
