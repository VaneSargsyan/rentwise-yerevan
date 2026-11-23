"""Invented observations and registered-in-fixture hashes only. No real data."""
from copy import deepcopy
from .preparation import content_sha256
from ..governance.synthetic_readiness import fixture as readiness_fixture,EVALUATED_AT
from ..governance.enforcement import OPERATIONS
from ..governance.readiness import fingerprint,membership_sha256

SCENARIOS=('demonstration','eligible','missing_permission','withdrawn','superseded','purpose_mismatch','conflicting_authorization','expired','stale_verification','revoked_observation',
           'changed_hash','source_mismatch','run_mismatch','membership_mismatch','empty')
SOURCE='synthetic-source-1'
DAY='2026-11-01T00:00:00Z'


def proof(key,listings):
    from ..governance.readiness import fingerprint
    return dict(property_key='synthetic-physical-'+str(key),evidence_id='synthetic-identity-evidence-'+str(key),version='1.0.0',
        evidence_sha256=fingerprint(dict(invented_identity=key,listings=sorted(listings))),method='synthetic_registry_exact_link',
        verification_status='synthetic_verified',verified_at=DAY,valid_until='2026-12-01T00:00:00Z',
        covered_listings=[dict(source_identity=SOURCE,listing_id='synthetic:'+str(n)) for n in listings])


def candidate(n,*,listing=None,run=1,area=60.,rooms=2,floor=0,total=9,rent=240000.,identity=True):
    listing=n if listing is None else listing
    day='2026-11-02T' if run==1 else '2026-11-03T'
    return dict(schema_version='1.0.0',input_kind='synthetic_only',hash_schema='synthetic_preparation_content-1.0.0',
        authorization_context_id='synthetic-context-'+str(run),
        member=dict(observation_id='synthetic-observation-'+str(n),verification_id='synthetic-verification-'+str(n),run_id='synthetic-run-'+str(run),material_sha256='0'*64),
        source='synthetic',source_identity=SOURCE,source_id=str(listing),listing_id='synthetic:'+str(listing),observed_at=day+'00:00:00Z',
        city='Yerevan',property_type='apartment',rental_term='long_term',long_term_evidence_id='synthetic-scope-evidence-'+str(n),
        rent_period='monthly',status='active',district='Արաբկիր',district_evidence=dict(district='Արաբկիր',evidence_id='synthetic-district-evidence',
            method='synthetic_registry_assertion',verification_status='synthetic_verified'),
        area_sqm=area,rooms=rooms,floor=floor,total_floors=total,monthly_rent_amd=rent,original_currency='AMD',original_price=str(rent) if rent is not None else None,
        fx_rate=None,fx_unit=None,fx_date=None,fx_source=None,coordinate=None,property_evidence=proof(listing,[listing]) if identity else None)


def register(candidates,*,operation='analysis'):
    """Bind fresh invented payload hashes; never adapts real WSE observations."""
    candidates=deepcopy(candidates)
    for c in candidates:c['member']['material_sha256']=content_sha256(c)
    manifest=readiness_fixture()
    manifest['id']='synthetic-preparation-authority'
    for field in ('runs','observations','verifications','authorizations','cohorts','models','references','boundaries'):manifest[field]=[]
    by_run={}
    for c in candidates:by_run.setdefault(c['member']['run_id'],{})[c['member']['observation_id']]=c
    contexts=[]
    for run_id,observations in sorted(by_run.items()):
        rows=list(observations.values());observed=rows[0]['observed_at'];day=observed.split('T')[0]+'T'
        members=[deepcopy(c['member']) for c in rows]
        auth_id='synthetic-authorization-'+run_id.removeprefix('synthetic-')
        cohort_id='synthetic-cohort-'+run_id.removeprefix('synthetic-')
        manifest['runs'].append(dict(id=run_id,source='synthetic',status='completed',started_at=day+'00:00:00Z',completed_at=day+'01:00:00Z',
            observed_at=observed,fingerprint=fingerprint(members),accepted_members=[dict(observation_id=c['member']['observation_id'],source_id=c['source_id'],
                listing_id=c['listing_id'],material_sha256=c['member']['material_sha256']) for c in rows]))
        for c in rows:
            m=c['member']
            manifest['observations'].append(dict(id=m['observation_id'],observation_id=m['observation_id'],run_id=run_id,source_id=c['source_id'],listing_id=c['listing_id'],
                material_sha256=m['material_sha256'],current_material_sha256=m['material_sha256'],observed_at=c['observed_at'],snapshot_schema_version=1,outcome='accepted'))
            manifest['verifications'].append(dict(id=m['verification_id'],observation_id=m['observation_id'],run_id=run_id,material_sha256=m['material_sha256'],checklist_version=1,
                decision_method='automated',checks_passed=True,outcome='passed',decided_at=day+'02:00:00Z',valid_until='2026-12-01T00:00:00Z',supersedes_id=None))
        purpose='ml_training' if operation=='training' else 'statistical_analysis'
        manifest['authorizations'].append(dict(id=auth_id,run_id=run_id,grant_id='synthetic-grant-1',purpose=purpose,outcome='allowed',policy_version=1,
            evaluated_at=day+'03:00:00Z',valid_until='2026-12-01T00:00:00Z',members=deepcopy(members)))
        manifest['cohorts'].append(dict(id=cohort_id,authorization_id=auth_id,run_id=run_id,purpose=purpose,members=deepcopy(members),
            membership_sha256=membership_sha256(members),dataset_sha256=fingerprint(members),created_at=day+'04:00:00Z',valid_until='2026-12-01T00:00:00Z',geography=None))
        contexts.append(dict(id=rows[0]['authorization_context_id'],request=dict(schema_version='1.0.0',input_kind='synthetic_only',id='synthetic-request-'+run_id,
            source='synthetic',source_identity=SOURCE,operation=operation,purpose=OPERATIONS[operation],grant_id='synthetic-grant-1',grant_revision=1,
            grant_revision_kind='manifest_revision',run_id=run_id,cohort_id=cohort_id,model_id=None,members=deepcopy(members),evaluated_at=EVALUATED_AT,coordinate_based=False),
            manifest=None,source_binding=dict(schema_version='1.0.0',input_kind='synthetic_only',source='synthetic',source_identity=SOURCE,
                manifest_id=manifest['id'],evidence_id='synthetic-evidence-permission'),previous_manifest=None))
    for context in contexts:context['manifest']=deepcopy(manifest)
    return dict(schema_version='1.0.0',input_kind='synthetic_only',dataset_id='synthetic-prepared-dataset',dataset_version='1.0.0',prepared_at=EVALUATED_AT,
        window_start=DAY,window_end=EVALUATED_AT,operation=operation,purpose=OPERATIONS[operation],
        rules=dict(version='1.0.0',quality_policy_version=1,freshness_days=30,allow_missing_floor=True,repeat_policy='latest_unique_no_invalid_fallback',
            physical_duplicate_policy='identical_material_latest_then_stable_identity',uncertain_identity_policy='withhold_for_review'),contexts=contexts,candidates=candidates)


def fixture(scenario='demonstration'):
    if scenario not in SCENARIOS:raise ValueError('Unknown synthetic preparation scenario')
    rows=[candidate(n) for n in range(1,24)]
    rows[1]['rental_term']='short_term';rows[2]['rental_term']='unknown';rows[3]['property_type']='house';rows[4]['city']='outside_yerevan'
    rows[5]['area_sqm']=0.
    rows[6].update(original_currency='USD',original_price='500',fx_unit='1',fx_date='2026-11-01',fx_source='synthetic-cba-evidence',fx_rate=None,monthly_rent_amd=200000.)
    rows[7]=candidate(8,area=70.,floor=3,rent=280000.)
    rows[8]=candidate(9,listing=8,run=2,area=70.,floor=3,rent=290000.)
    for index in (9,10):rows[index]=candidate(index+1,area=80.,rooms=3,floor=4,total=12,rent=320000.);rows[index]['property_evidence']=proof(10,[10,11])
    for index in (11,12):rows[index]=candidate(index+1,area=55.,floor=2,total=8,rent=220000.,identity=False)
    for index in (13,14):rows[index]=candidate(index+1,area=90. if index==13 else 95.,rooms=3,floor=4,total=12,rent=360000.);rows[index]['property_evidence']=proof(14,[14,15])
    for index in (15,16):rows[index]=candidate(index+1,area=65.,floor=5,total=10,rent=260000.)
    rows[17]=candidate(18,area=120.,rooms=4,floor=6,total=15,rent=480000.,identity=False)
    rows[18]['monthly_rent_amd']=None
    rows[19].update(original_currency='USD',original_price='500',fx_rate='400',fx_unit='1',fx_date='2026-11-01',fx_source='synthetic-cba-evidence')
    rows[20]=candidate(21,area=75.,rooms=3,floor=None,total=12,rent=300000.)
    rows[21]['district']=None;rows[22]['status']='inactive'
    if scenario=='eligible':rows=[rows[0],rows[20]]
    if scenario=='empty':rows=[]
    batch=register(rows)
    for context in batch['contexts']:
        if scenario=='missing_permission':context['manifest']['permissions']=[]
        elif scenario=='expired':context['manifest']['permissions'][0]['expires_at']='2026-11-09T00:00:00Z'
        elif scenario in ('withdrawn','superseded','revoked_observation'):
            adverse=readiness_fixture(scenario)
            if scenario in ('withdrawn','superseded'):
                context['manifest']['permission_events']=adverse['permission_events']
                context['manifest']['permissions']=adverse['permissions']
            else:context['manifest']['observation_events']=adverse['observation_events']
        elif scenario=='purpose_mismatch':context['request']['purpose']='public_api_collection'
        elif scenario=='conflicting_authorization':context['manifest']['permissions'].append(dict(context['manifest']['permissions'][0],id='synthetic-conflicting-grant'))
        elif scenario=='stale_verification':context['manifest']['verifications'][0]['valid_until']='2026-11-09T00:00:00Z'
    if batch['candidates']:
        if scenario=='changed_hash':batch['candidates'][0]['monthly_rent_amd']=250000.
        elif scenario=='source_mismatch':batch['candidates'][0]['source_identity']='synthetic-other-source'
        elif scenario=='run_mismatch':batch['candidates'][0]['member']['run_id']='synthetic-other-run'
        elif scenario=='membership_mismatch':batch['candidates'].pop()
    return batch
