"""Operational authorization. Only the explicitly documented WSE pilot can allow."""
import argparse
from datetime import datetime, timezone
from typing import Literal, Optional, Protocol
from .acquisition_contracts import AcquisitionRequest, SourceRecord, Purpose, Operation, Token
from .readiness_manifest import Record, Time, SHA
from .permission_policy import utc
from .readiness import fingerprint
from . import wse_pilot_authority as wse_pilot

Reason = Literal['authority_unavailable', 'invalid_request', 'unknown_provider',
    'provider_failed', 'invalid_provider_decision', 'decision_binding_mismatch',
    'unverified_evidence', 'invalid_validity', 'expired_decision', 'revoked_decision',
    'decision_denied', 'operational_positive_not_enabled']


class OperationalDecision(SourceRecord):
    schema_version: Literal['1.0.0'] = '1.0.0'
    request_sha256: SHA
    purpose: Purpose
    operation: Operation
    scope_id: Token
    authority_identity: Token
    decision: Literal['allow', 'deny'] = 'deny'
    evidence_reference: Optional[Token] = None
    evidence_verification: Literal['unavailable', 'unverified', 'authenticated'] = 'unavailable'
    checked_at: Time
    valid_from: Optional[Time] = None
    valid_until: Optional[Time] = None
    revoked: bool = False
    reason_codes: list[Reason]


class AuthorizationProvider(Protocol):
    """Future server-owned implementation must authenticate current evidence.

    Caller metadata, SQL rows, hashes and local files are not authority proofs.
    Defining this protocol does not register an implementation as trusted.
    """
    def decide(self, request: AcquisitionRequest, *, evaluated_at: str) -> OperationalDecision: ...


class DenyOnlyProvider:
    __slots__ = ()

    def decide(self, request, *, evaluated_at):
        return OperationalDecision(source=request.source, source_identity=request.source_identity,
            request_sha256=fingerprint(request), purpose=request.purpose, operation=request.operation,
            scope_id=request.scope_id, authority_identity='operational-authority-unavailable',
            checked_at=evaluated_at, reason_codes=['authority_unavailable'])


class OperationalOutcome(Record):
    schema_version: Literal['1.0.0'] = '1.0.0'
    decision: Literal['deny'] = 'deny'
    reason_codes: list[Reason]
    explanation: str = 'External acquisition denied: authenticated current operational authority is unavailable.'
    operational_authorization: Literal[False] = False
    callback_executed: Literal[False] = False
    real_data_eligible: Literal[False] = False


class WsePilotOutcome(Record):
    schema_version: Literal['1.0.0'] = '1.0.0'
    decision: Literal['allow', 'deny']
    reason_codes: list[str]
    evidence_reference: Token = wse_pilot.EVIDENCE_REFERENCE
    operational_authorization: bool
    callback_executed: Literal[False] = False
    real_data_eligible: Literal[False] = False


class AcquisitionDenied(ValueError):
    def __init__(self, result):
        self.result = result
        super().__init__('Acquisition denied: ' + ', '.join(result.reason_codes))


def resolve_operational_provider():
    """Closed resolver: no env, file, CLI flag, DB or arbitrary import lookup."""
    return DenyOnlyProvider()


def evaluate_operational_authorization(request, *, evaluated_at=None, provider=None):
    """Reevaluate evidence on every call; injected providers remain deny-only."""
    def deny(*codes):
        return OperationalOutcome(reason_codes=sorted(set(codes)))
    try:
        if type(request) is AcquisitionRequest:
            request = request.model_dump()
        if type(request) is not dict:
            return deny('invalid_request')
        req = AcquisitionRequest.model_validate(request)
        at = utc(evaluated_at if evaluated_at is not None else datetime.now(timezone.utc).isoformat())
    except Exception:
        return deny('invalid_request')
    if provider is None and req.source == 'wse' and req.source_identity == wse_pilot.SOURCE_IDENTITY:
        result = wse_pilot.verify_pilot(req, at)
        if isinstance(result, str):
            return WsePilotOutcome(decision='deny', reason_codes=[result], operational_authorization=False)
        return WsePilotOutcome(
            decision='allow', reason_codes=[], operational_authorization=True,
            evidence_reference=result.decision_id,
        )
    try:
        authority = resolve_operational_provider() if provider is None else provider
        if type(authority) is not DenyOnlyProvider:
            return deny('unknown_provider')
        decision = authority.decide(req, evaluated_at=at)
        if type(decision) is not OperationalDecision:
            return deny('invalid_provider_decision')
        decision = OperationalDecision.model_validate(decision.model_dump())
    except Exception:
        return deny('provider_failed')
    codes=[]
    if (decision.source != req.source or decision.source_identity != req.source_identity
            or decision.request_sha256 != fingerprint(req) or decision.purpose != req.purpose
            or decision.operation != req.operation or decision.scope_id != req.scope_id
            or decision.authority_identity != 'operational-authority-unavailable'
            or decision.checked_at != at):
        codes.append('decision_binding_mismatch')
    if decision.evidence_reference is None or decision.evidence_verification != 'authenticated':
        codes.append('unverified_evidence')
    if decision.valid_from is None or decision.valid_until is None or not decision.valid_from <= at < decision.valid_until:
        codes.append('invalid_validity')
    if decision.valid_until is not None and at >= decision.valid_until:
        codes.append('expired_decision')
    if decision.revoked:
        codes.append('revoked_decision')
    if decision.decision != 'allow':
        codes.extend(decision.reason_codes or ['decision_denied'])
    # Hard stop even for a malformed/forged future provider allow: no live
    # permission verification exists and no operational collector is exposed.
    if decision.decision == 'allow':
        codes.append('operational_positive_not_enabled')
    return deny(*(codes or ['authority_unavailable']))


def require_operational_acquisition(source, source_identity, scope_id, *, operation='manual_snapshot'):
    request=dict(schema_version='1.0.0', source=source, source_identity=source_identity,
        planned_run_id='unissued-planned-run', purpose='public_api_collection',
        operation=operation, scope_id=scope_id)
    result=evaluate_operational_authorization(request)
    raise AcquisitionDenied(result)


class AcquisitionArgumentParser(argparse.ArgumentParser):
    """Do not echo unknown CLI arguments, which could contain secrets."""
    def error(self, message):
        self.exit(2, 'Invalid acquisition command arguments.\n')
