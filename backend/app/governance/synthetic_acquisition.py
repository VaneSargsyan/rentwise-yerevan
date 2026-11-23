"""Invented prospective metadata; not legal evidence, no real source binding."""
from hashlib import sha256
from .acquisition import guard_acquisition, SyntheticDecisionProvider, InMemoryCollector

EVALUATED_AT = '2026-11-20T12:00:00Z'
SCENARIOS = ('allowed_test_only', 'missing_authorization', 'missing_evidence',
             'unverified_evidence', 'expired_evidence', 'wrong_source', 'wrong_purpose',
             'wrong_operation', 'malformed_context', 'revoked', 'superseded',
             'unsupported_source', 'explicit_denial', 'untrusted_local_evidence')


def fixture(scenario='allowed_test_only'):
    if scenario not in SCENARIOS:
        raise ValueError('Unknown built-in scenario')
    before='2026-11-01T00:00:00Z'
    end='2026-12-01T00:00:00Z'
    request=dict(schema_version='1.0.0', source='synthetic', source_identity='synthetic-source-1',
                 planned_run_id='synthetic-planned-run-1', purpose='public_api_collection',
                 operation='manual_snapshot', scope_id='synthetic-rentals')
    evidence=dict(id='synthetic-acquisition-evidence', kind='permission',
                  sha256=sha256(b'invented-acquisition-test-evidence').hexdigest(),
                  recorded_at=before, reviewed_by='synthetic-reviewer', review='synthetic_reviewed')
    grant=dict(id='synthetic-acquisition-grant', evidence_id=evidence['id'], uses=['public_api_collection'],
               coverage_start=before, coverage_end=end, effective_at=before, expires_at=end,
               decided_at=before, decided_by='synthetic-reviewer', outcome='allowed',
               policy_version=1, noncommercial_only=True, excludes_personal_data=True)
    manifest=dict(schema_version='1.0.0', input_kind='synthetic_only', id='synthetic-acquisition-manifest',
                  revision=1, evidence=[evidence], permissions=[grant])
    context=dict(schema_version='1.0.0', source='synthetic', source_identity='synthetic-source-1',
                 purpose='public_api_collection', permitted_operations=['manual_snapshot'],
                 scope_id='synthetic-rentals', grant_id=grant['id'], evidence_reference=evidence['id'],
                 evidence_verification='synthetic_test_verified', evidence_valid_until=end,
                 current_decision='allow', manifest=manifest)
    if scenario=='missing_authorization':context=None
    if scenario=='missing_evidence':manifest['evidence']=[]
    if scenario=='unverified_evidence':context['evidence_verification']='unverified'
    if scenario=='expired_evidence':context['evidence_valid_until']='2026-11-19T00:00:00Z'
    if scenario=='wrong_source':context['source']='wse'
    if scenario=='wrong_purpose':context['purpose']='ml_training'
    if scenario=='wrong_operation':request['operation']='recurring_snapshot'
    if scenario=='malformed_context':context['unknown']='not-allowed'
    if scenario in ('revoked','superseded'):
        manifest['permission_events']=[dict(id='synthetic-adverse-event', grant_id=grant['id'],
            event_type='withdrawn' if scenario=='revoked' else 'superseded',
            effective_at='2026-11-19T00:00:00Z', recorded_at='2026-11-19T00:00:00Z',
            replacement_grant_id=None if scenario=='revoked' else 'synthetic-replacement-grant')]
        if scenario=='superseded':
            manifest['permissions'].append(dict(grant,id='synthetic-replacement-grant',effective_at=end))
    if scenario=='unsupported_source':request['source']='unsupported'
    if scenario=='explicit_denial':context['current_decision']='deny'
    if scenario=='untrusted_local_evidence':context['evidence_verification']='independently_verified'
    return dict(request=request,context=context,evaluated_at=EVALUATED_AT)


def preview(scenario):
    args=fixture(scenario)
    # Untrusted local assertions cannot select the built-in test authority.
    provider=None if scenario=='untrusted_local_evidence' else SyntheticDecisionProvider()
    return guard_acquisition(**args,provider=provider,collector=InMemoryCollector()).model_dump(mode='json')
