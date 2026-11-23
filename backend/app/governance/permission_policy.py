"""Deterministic, fail-closed source permission policy. No database writes."""
import json
import re
from datetime import datetime, timezone

POLICY_VERSION = 1
USES = frozenset(('public_api_collection', 'local_analytical_storage',
                  'statistical_analysis', 'ml_training', 'educational_presentation'))
RESTRICTIONS = {'noncommercial_only': True, 'exclude_personal_data': True,
                'wse_attribution_required': True, 'raw_listing_publication': False,
                'redistribution': False, 'commercial_use': False}
SCOPE = 'WSE non-commercial educational API, storage, analysis, ML and attributed presentation only.'


def utc(value):
    if not isinstance(value, str):
        raise ValueError('A timezone-aware timestamp is required')
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError()
        return parsed.astimezone(timezone.utc).isoformat(timespec='microseconds')
    except (ValueError, OverflowError):
        raise ValueError('A valid timezone-aware timestamp is required') from None


def opaque(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', value):
        raise ValueError('Use an opaque identifier, without names or contact details')
    return value


def reference(value):
    if not isinstance(value, str) or not value.startswith('private-evidence:'):
        raise ValueError('An opaque private-evidence reference is required')
    opaque(value[len('private-evidence:'):])
    return value


def digest(value):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value):
        raise ValueError('A lowercase SHA-256 digest is required')
    return value


def validate_scope(grant):
    uses = json.loads(grant['permitted_uses_json'])
    restrictions = json.loads(grant['restrictions_json'])
    if (grant['purpose'] != 'noncommercial_education' or not isinstance(uses, list)
            or not uses or any(not isinstance(x, str) or x not in USES for x in uses)
            or len(set(uses)) != len(uses) or restrictions != RESTRICTIONS
            or any(type(restrictions[k]) is not bool for k in RESTRICTIONS)):
        raise ValueError('Unsupported or ambiguous permission scope')
    return uses


def evaluate_permission(evidence, grants, events, *, source, purpose, observed_at,
                        evaluated_at, noncommercial=False, excludes_personal_data=False,
                        attribution=False):
    """All supplied known effective events apply; this is not an as-known-then replay."""
    result = {'policy_version': POLICY_VERSION, 'source': source, 'purpose': purpose,
              'outcome': 'denied', 'grant_id': None, 'reason_codes': []}
    try:
        observed, at = utc(observed_at), utc(evaluated_at)
    except ValueError:
        result['reason_codes'] = ['invalid_timestamp']
        return result
    result.update(observed_at=observed, evaluated_at=at)
    if source != 'wse' or purpose not in USES:
        result['reason_codes'] = ['unsupported_source_or_purpose']
        return result
    if (noncommercial is not True or excludes_personal_data is not True
            or (purpose == 'educational_presentation' and attribution is not True)):
        result['reason_codes'] = ['use_conditions_not_satisfied']
        return result
    if observed > at:
        result['reason_codes'] = ['future_observation']
        return result
    evidence_by_id = {e['id']: e for e in evidence}
    allowed, reasons = [], set()
    for grant in grants:
        try:
            e = evidence_by_id.get(grant['evidence_id'])
            if not e or e['source'] != source:
                result['reason_codes'] = ['missing_evidence']
                return result
            reference(e['evidence_reference']); digest(e['evidence_sha256'])
            if utc(e['recorded_at']) > at or utc(grant['decided_at']) > at:
                reasons.add('decision_not_yet_recorded'); continue
            uses = validate_scope(grant)
            if purpose not in uses:
                reasons.add('outside_scope'); continue
            start = utc(grant['coverage_start'])
            end = utc(grant['coverage_end']) if grant['coverage_end'] else None
            effective = utc(grant['effective_at'])
            expiry = utc(grant['expires_at']) if grant['expires_at'] else None
            if (end and end < start) or (expiry and expiry <= effective):
                raise ValueError('Invalid bounds')
            if observed < start or (end and observed > end):
                reasons.add('outside_observation_coverage'); continue
            if at < effective:
                reasons.add('not_yet_effective'); continue
            if expiry and at >= expiry:
                reasons.add('expired'); continue
            blocked = False
            for event in events:
                if event['grant_id'] != grant['id']:
                    continue
                utc(event['recorded_at'])
                event_at = utc(event['effective_at'])
                if event['event_type'] not in ('withdrawn', 'superseded'):
                    raise ValueError('Unknown event')
                if event_at <= at:
                    reasons.add(event['event_type']); blocked = True
            if not blocked:
                allowed.append(grant['id'])
        except (ValueError, KeyError, TypeError):
            # Malformed records cannot be ignored in favor of a convenient grant.
            result['reason_codes'] = ['ambiguous_permission_records']
            return result
    if len(allowed) == 1:
        result.update(outcome='allowed', grant_id=allowed[0], reason_codes=['scope_satisfied'])
    elif len(allowed) > 1:
        result['reason_codes'] = ['ambiguous_overlapping_grants']
    else:
        result['reason_codes'] = sorted(reasons) or ['missing_permission']
    return result
