"""Private operator authorization for the exact bounded WSE pilot."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import stat
from typing import Literal, Optional, Union

from .acquisition_contracts import Token
from .readiness_manifest import Record, SHA, Time

SOURCE_IDENTITY = 'wse-am-russian-html-catalog'
SCOPE = 'yerevan-long-term-apartments-html-pilot'
CATALOG_URL = 'https://wse.am/snyat/kvartiru/erevan'
EVIDENCE_REFERENCE = 'wse-owner-step-15-permission-review'
PURPOSES = frozenset(('public_api_collection', 'local_analytical_storage', 'cleaning_transformation'))
MAX_CATALOG = 2
MAX_DETAILS = 30
DIRECTORY_ENV = 'RENTWISE_WSE_AUTHORITY_DIR'
RECORD_NAME = 'operator-authorization.json'
# These exact exports were reviewed as general educational permission.
GENERAL_EVIDENCE = frozenset((
    'e1d12d0c9e1d2c1bc833670c596cca27ecd8036967ab86b1b8cd088325efb760',
    '9db804ddcbb22fd79b3a241971fa9e15f8db0dba6066281a2d7f8283ef96c049',
))


class ScopeDecision(Record):
    basis: Literal['general_educational_use', 'explicit_scope']
    evidence_sha256: SHA
    source_message_reference: Token
    issuer_identity: Token
    correspondence_at: Time
    recorded_at: Time
    valid_from: Time
    valid_until: Time
    revoked_at: Optional[Time] = None


class OperatorRecord(Record):
    schema_version: Literal['1.0.0']
    decision_id: Token
    operator_id: Token
    project: Literal['RentWise Yerevan educational project']
    source: Literal['wse']
    source_identity: Literal[SOURCE_IDENTITY]
    scope_id: Literal[SCOPE]
    catalog_url: Literal[CATALOG_URL]
    planned_run_id: Token
    operation: Literal['manual_snapshot']
    max_catalog_requests: Literal[MAX_CATALOG]
    max_detail_requests: Literal[MAX_DETAILS]
    personal_contacts: Literal[False]
    redistribution: Literal[False]
    unattended_scheduling: Literal[False]
    decisions: dict[Literal['public_api_collection', 'local_analytical_storage',
                            'cleaning_transformation', 'statistical_analysis', 'ml_training',
                            'automated_recurring_collection'], ScopeDecision]


class Refused(ValueError):
    pass


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate key')
        result[key] = value
    return result


def _read(root, name, limit, missing):
    try:
        with os.fdopen(os.open(root / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as handle:
            info = os.fstat(handle.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_size > limit or info.st_nlink != 1
                    or info.st_uid != os.geteuid() or info.st_mode & 0o077):
                raise Refused('invalid_wse_authority_configuration')
            content = handle.read(limit + 1)
    except FileNotFoundError:
        raise Refused(missing) from None
    if not content or len(content) > limit:
        raise Refused('invalid_wse_authority_configuration')
    return content


def verify_pilot(request, evaluated_at) -> Union[str, OperatorRecord]:
    """The private operator attests the exact source scope; hashes bind the bytes."""
    if (request.source != 'wse' or request.source_identity != SOURCE_IDENTITY
            or request.scope_id != SCOPE or request.operation != 'manual_snapshot'
            or request.purpose not in PURPOSES):
        return 'wse_scope_mismatch'
    directory = os.environ.get(DIRECTORY_ENV)
    if not directory:
        return 'wse_operator_record_missing'
    try:
        root = Path(directory)
        repo = Path(__file__).resolve().parents[3]
        if not root.is_absolute() or root.resolve() != root or root.is_relative_to(repo):
            return 'invalid_wse_authority_configuration'
        info = root.stat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            return 'invalid_wse_authority_configuration'
        if os.path.lexists(root / 'revoked'):
            return 'revoked_decision'
        payload = _read(root, RECORD_NAME, 16_384, 'wse_operator_record_missing')
        record = OperatorRecord.model_validate(json.loads(payload, object_pairs_hook=_unique))
        if record.planned_run_id != request.planned_run_id:
            return 'wse_scope_mismatch'
        decision = record.decisions.get(request.purpose)
        if decision is None:
            return 'wse_purpose_not_documented'
        if decision.revoked_at is not None and decision.revoked_at <= evaluated_at:
            return 'revoked_decision'
        if evaluated_at >= decision.valid_until:
            return 'expired_decision'
        if not decision.correspondence_at <= decision.recorded_at <= decision.valid_from <= evaluated_at:
            return 'invalid_validity'
        if decision.basis != 'explicit_scope' or decision.evidence_sha256 in GENERAL_EVIDENCE:
            return 'wse_explicit_scope_evidence_required'
        evidence = _read(root, f'evidence-{decision.evidence_sha256}.bin', 1_000_000,
                         'wse_scope_evidence_missing')
        if not hmac.compare_digest(hashlib.sha256(evidence).hexdigest(), decision.evidence_sha256):
            return 'wse_correspondence_digest_mismatch'
        if os.path.lexists(root / 'revoked'):
            return 'revoked_decision'
    except Refused as exc:
        return str(exc)
    except FileNotFoundError:
        return 'wse_operator_record_missing'
    except (OSError, ValueError, TypeError):
        return 'invalid_wse_authority_configuration'
    return record
