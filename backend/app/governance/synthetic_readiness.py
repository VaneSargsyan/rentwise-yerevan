"""Invented manifest assertions only: no permissions, coordinates or models exist."""
from copy import deepcopy
from hashlib import sha256
from .readiness import membership_sha256

EVALUATED_AT='2026-11-10T00:00:00Z'
SCENARIOS=('eligible','missing_permission','expired','withdrawn','superseded','revoked_observation',
           'stale_verification','unverified_geography','missing_boundary','purpose_mismatch','invalid_model')


def _hash(label):
    return sha256(('invented-fixture-only:'+label).encode()).hexdigest()


def fixture(scenario='eligible'):
    if scenario not in SCENARIOS:
        raise ValueError('Unknown built-in scenario')
    before='2026-11-01T00:00:00Z'
    day='2026-11-02T'
    end='2026-12-01T00:00:00Z'
    evidence=[dict(id='synthetic-evidence-'+kind,kind=kind,sha256=_hash(kind),recorded_at=before,
                   reviewed_by='synthetic-reviewer',review='synthetic_reviewed') for kind in ('permission','reference','boundary')]
    permission=dict(id='synthetic-grant-1',evidence_id='synthetic-evidence-permission',
        uses=['public_api_collection','local_analytical_storage','statistical_analysis','ml_training','public_prediction_serving'],
        coverage_start=before,coverage_end=end,effective_at=before,expires_at=end,decided_at=before,
        decided_by='synthetic-reviewer',outcome='allowed',policy_version=1,noncommercial_only=True,excludes_personal_data=True)
    run_members=[]
    observations=[]
    verifications=[]
    members=[]
    for n in (1,2):
        oid=f'synthetic-observation-{n}'
        vid=f'synthetic-verification-{n}'
        rm=dict(observation_id=oid,source_id=str(n),listing_id='synthetic:'+str(n),material_sha256=_hash('observation-'+str(n)))
        run_members.append(rm)
        observations.append(dict(rm,id=oid,run_id='synthetic-run-1',observed_at=day+'00:00:00Z',snapshot_schema_version=1,
            outcome='accepted',current_material_sha256=rm['material_sha256']))
        verifications.append(dict(id=vid,observation_id=oid,run_id='synthetic-run-1',material_sha256=rm['material_sha256'],
            checklist_version=1,decision_method='automated',checks_passed=True,outcome='passed',
            decided_at=day+'02:00:00Z',valid_until=end,supersedes_id=None))
        members.append(dict(observation_id=oid,verification_id=vid,run_id='synthetic-run-1',material_sha256=rm['material_sha256']))
    binding=dict(reference_id='synthetic-reference-1',reference_version='1.0.0',reference_sha256=_hash('reference-bytes'),
        boundary_id='synthetic-boundary-1',boundary_version='1.0.0',boundary_sha256=_hash('boundary-bytes'))
    geo=lambda kind:dict(id='synthetic-'+kind+'-1',version='1.0.0',sha256=binding[kind+'_sha256'],
        evidence_id='synthetic-evidence-'+kind,coordinate_status='synthetic_verified',verified_at=before,valid_until=end,crs='EPSG:4326')
    m=dict(schema_version='1.0.0',input_kind='synthetic_only',id='synthetic-readiness-1',revision=1,previous_sha256=None,
        evidence=evidence,permissions=[permission],permission_events=[],
        runs=[dict(id='synthetic-run-1',source='synthetic',status='completed',started_at=day+'00:00:00Z',
            completed_at=day+'01:00:00Z',observed_at=day+'00:00:00Z',fingerprint=_hash('run'),accepted_members=run_members)],
        observations=observations,verifications=verifications,observation_events=[],
        authorizations=[dict(id='synthetic-authorization-1',run_id='synthetic-run-1',grant_id='synthetic-grant-1',
            purpose='ml_training',outcome='allowed',policy_version=1,evaluated_at=day+'03:00:00Z',valid_until=end,members=deepcopy(members))],
        references=[geo('reference')],boundaries=[geo('boundary')],
        cohorts=[dict(id='synthetic-cohort-1',authorization_id='synthetic-authorization-1',run_id='synthetic-run-1',
            purpose='ml_training',members=members,membership_sha256=membership_sha256(members),dataset_sha256=_hash('dataset'),
            created_at=day+'04:00:00Z',valid_until=end,geography=binding)],
        models=[dict(id='synthetic-model-1',version='synthetic-research-1.0.0',feature_schema_version='1.0.0',cohort_id='synthetic-cohort-1',
            trained_at=day+'05:00:00Z',valid_until=end,training_kind='synthetic_only',generator_version='1.0.0',seed=42,
            dataset_sha256=_hash('dataset'),cohort_membership_sha256=membership_sha256(members),geography=deepcopy(binding))])
    if scenario=='missing_permission': m['permissions']=[]
    if scenario=='expired': m['permissions'][0]['expires_at']='2026-11-09T00:00:00Z'
    if scenario in ('withdrawn','superseded'):
        event=dict(id='synthetic-permission-event-1',grant_id='synthetic-grant-1',event_type=scenario,
            effective_at='2026-11-09T00:00:00Z',recorded_at='2026-11-09T00:00:00Z',replacement_grant_id=None)
        if scenario=='superseded':
            replacement=deepcopy(permission)
            replacement['id']='synthetic-grant-2'
            replacement['effective_at']='2026-11-11T00:00:00Z'
            m['permissions'].append(replacement)
            event['replacement_grant_id']=replacement['id']
        m['permission_events']=[event]
    if scenario=='revoked_observation':
        m['observation_events']=[dict(id='synthetic-observation-event-1',observation_id='synthetic-observation-1',event_type='revoked',
            effective_at='2026-11-09T00:00:00Z',recorded_at='2026-11-09T00:00:00Z')]
    if scenario=='stale_verification':m['verifications'][0]['valid_until']='2026-11-09T00:00:00Z'
    if scenario=='unverified_geography':
        m['references'][0].update(coordinate_status='unverified',verified_at=None)
    if scenario=='missing_boundary':m['boundaries']=[]
    if scenario=='purpose_mismatch':m['authorizations'][0]['purpose']='statistical_analysis'
    if scenario=='invalid_model':m['models'][0]['dataset_sha256']=_hash('unrelated-dataset')
    return m
