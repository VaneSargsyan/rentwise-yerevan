"""Invented enforcement inputs and metadata-only callbacks; no operational work."""
from copy import deepcopy
from .synthetic_readiness import fixture as readiness_fixture,EVALUATED_AT
from .enforcement import EnforcementBoundary,SyntheticCallback,OPERATIONS
from .readiness import manifest_sha256

SCENARIOS=('allowed','missing_grant','expired','withdrawn','superseded','purpose_mismatch','source_mismatch','run_mismatch',
    'observation_mismatch','hash_mismatch','revoked_observation','stale_verification','invalid_history','conflicting_grants',
    'changed_membership','changed_model')


def fixture(scenario='allowed',*,operation='serving'):
    if scenario not in SCENARIOS or operation not in OPERATIONS:raise ValueError('Unknown built-in scenario')
    mapping={'missing_grant':'missing_permission','expired':'expired','withdrawn':'withdrawn','superseded':'superseded',
             'revoked_observation':'revoked_observation','stale_verification':'stale_verification'}
    manifest=readiness_fixture(mapping.get(scenario,'eligible'))
    cohort=manifest['cohorts'][0]
    if operation=='analysis':
        cohort['purpose']='statistical_analysis';manifest['authorizations'][0]['purpose']='statistical_analysis'
    members=[] if operation in ('collection','ingestion','public_api_collection') else deepcopy(cohort['members'])
    request=dict(schema_version='1.0.0',input_kind='synthetic_only',id='synthetic-request-1',source='synthetic',
        source_identity='synthetic-source-1',operation=operation,purpose=OPERATIONS[operation],grant_id='synthetic-grant-1',
        grant_revision=manifest['revision'],grant_revision_kind='manifest_revision',run_id='synthetic-run-1',
        cohort_id='synthetic-cohort-1',model_id='synthetic-model-1' if operation=='serving' else None,
        members=members,evaluated_at=EVALUATED_AT,coordinate_based=True)
    binding=dict(schema_version='1.0.0',input_kind='synthetic_only',source='synthetic',source_identity='synthetic-source-1',
                 manifest_id=manifest['id'],evidence_id='synthetic-evidence-permission')
    previous=None
    if scenario=='purpose_mismatch':request['purpose']='public_api_collection'
    if scenario=='source_mismatch':request['source_identity']='synthetic-other-source'
    if scenario=='run_mismatch':request['run_id']='synthetic-other-run'
    if scenario=='observation_mismatch':request['members'][0]['observation_id']='synthetic-other-observation'
    if scenario=='hash_mismatch':request['members'][0]['material_sha256']='b'*64
    if scenario=='invalid_history':manifest.update(revision=2,previous_sha256='b'*64);request['grant_revision']=2
    if scenario=='conflicting_grants':manifest['permissions'].append(dict(manifest['permissions'][0],id='synthetic-conflicting-grant'))
    if scenario=='changed_membership':manifest['cohorts'][0]['members'].pop()
    if scenario=='changed_model':manifest['models'][0]['dataset_sha256']='b'*64
    return dict(request=request,manifest=manifest,source_binding=binding,previous_manifest=previous)


def demo_callback(inputs):
    return dict(schema_version='1.0.0',input_kind='synthetic_only',id='synthetic-result-1',operation=inputs.operation,
        input_sha256=inputs.input_sha256,observation_ids=[m.observation_id for m in inputs.members],processed_count=len(inputs.members))


def revocation_demo():
    data=fixture();boundary=EnforcementBoundary()
    first=boundary.serving(callback=SyntheticCallback(demo_callback),**data)
    previous=deepcopy(data['manifest'])
    current=readiness_fixture('withdrawn')
    current.update(revision=2,previous_sha256=manifest_sha256(previous))
    updated=dict(data,manifest=current,previous_manifest=previous,request=dict(data['request'],grant_revision=2))
    reuse=boundary.reuse(first.receipt,**updated)
    fresh=boundary.serving(callback=SyntheticCallback(demo_callback),**updated)
    return dict(before=first.report,after_reuse=reuse.report,after_fresh=fresh.report)
