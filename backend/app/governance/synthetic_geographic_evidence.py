"""Invented evidence only; example.invalid URLs are never fetched or authenticated."""
from copy import deepcopy
from hashlib import sha256
from .geographic_evidence import asset_content_sha256,append_review,append_event,dependency_hashes,bundle_sha256
from .synthetic_readiness import fixture as readiness_fixture,EVALUATED_AT
from ..datasets.synthetic_geometry_fixtures import boundaries

SCENARIOS=('approved','missing_source','missing_license','unverified','stale_verification','pending_review',
           'withdrawn','superseded','missing_district','missing_university','license_incompatible','hash_mismatch')
DAY='2026-11-01T00:00:00Z'
VERIFY='2026-11-01T01:00:00Z'
REVIEW='2026-11-01T02:00:00Z'
END='2026-12-01T00:00:00Z'


def _hash(label):return sha256(('invented-evidence-only:'+label).encode()).hexdigest()


def initial():
    assets=[];verifications=[];expected=[]
    toy=boundaries()
    specs=[('district_boundary','synthetic-district-alpha',None),('district_boundary','synthetic-district-beta',None),
           ('metro','synthetic-metro-alpha',dict(latitude=10.5,longitude=20.5)),
           ('university','synthetic-university-alpha',dict(latitude=12.5,longitude=20.5)),
           ('city_center','synthetic-center-alpha',dict(latitude=10.75,longitude=20.75))]
    def source(n,independent=False):
        token=('independent-' if independent else 'primary-')+str(n)
        return dict(id='synthetic-source-'+token,authority_id='synthetic-authority-'+token,
            authoritative_url='https://'+('independent' if independent else 'primary')+'.example.invalid/evidence/'+str(n),
            snapshot_sha256=_hash('snapshot-'+token),retrieved_at=DAY,
            retrieved_by='synthetic-independent-reviewer' if independent else 'synthetic-collector',identity_evidence_sha256=_hash('identity-'+token),authority_evidence_sha256=_hash('authority-'+token))
    for n,(kind,reference_id,coordinate) in enumerate(specs,1):
        shape=None
        if kind=='district_boundary':
            shape=deepcopy(toy)
            shape['id']='synthetic-shape-'+str(n)
            shape['districts']=[deepcopy(toy['districts'][n-1])]
        asset=dict(id='synthetic-asset-'+str(n),reference_id=reference_id,reference_type=kind,dataset_id='synthetic-geography-dataset',
            dataset_version='1.0.0',record_version='1.0.0',crs='EPSG:4326',axis_order='latitude_longitude',
            semantics={'district_boundary':'district_polygon','metro':'station_representative','university':'campus_representative','city_center':'project_defined_center'}[kind],
            retrieved_at=DAY,retrieved_by='synthetic-collector',source=source(n),license=None,content_sha256='0'*64,
            coordinate=coordinate,boundary=shape)
        asset['content_sha256']=asset_content_sha256(asset)
        asset['license']=dict(id='synthetic-license-'+str(n),source_id=asset['source']['id'],license_id='synthetic-education-license',
            content_sha256=asset['content_sha256'],evidence_sha256=_hash('license-'+str(n)),
            permitted_uses=['public_api_collection','local_analytical_storage','statistical_analysis','ml_training','public_prediction_serving'],
            effective_at=DAY,expires_at=END,reviewed_at=DAY,reviewed_by='synthetic-license-reviewer')
        assets.append(asset)
        verifications.append(dict(id='synthetic-independent-verification-'+str(n),crs='EPSG:4326',axis_order='latitude_longitude',asset_id=asset['id'],dataset_id=asset['dataset_id'],
            dataset_version=asset['dataset_version'],record_version=asset['record_version'],content_sha256=asset['content_sha256'],
            source=source(n,True),independence_evidence_sha256=_hash('independence-'+str(n)),
            method='independent_boundary_crosscheck' if kind=='district_boundary' else 'independent_exact_coordinate_match',
            coordinate=deepcopy(coordinate),boundary=deepcopy(shape),verified_at=VERIFY,expires_at=END,
            verifier_id='synthetic-independent-reviewer',supersedes_id=None))
        expected.append(dict(reference_id=reference_id,reference_type=kind,asset_id=asset['id'],record_version=asset['record_version'],content_sha256=asset['content_sha256']))
    bundle=dict(schema_version='1.0.0',input_kind='synthetic_only',id='synthetic-geographic-evidence-1',revision=1,previous_sha256=None,
                assets=assets,verifications=verifications,reviews=[],events=[])
    ready=readiness_fixture()
    def artifact(record):return {key:record[key] for key in ('id','version','sha256','evidence_id')}
    requirements=dict(schema_version='1.0.0',input_kind='synthetic_only',id='synthetic-coverage-requirements',version='1.0.0',
        dataset_id='synthetic-geography-dataset',dataset_version='1.0.0',purpose='public_prediction_serving',expected=expected,
        features=[dict(name=name,reference_ids=[r['reference_id'] for r in expected if r['reference_type']==kind])
                  for name,kind in [('administrative_district','district_boundary'),('nearest_metro','metro'),('nearest_university','university'),('city_center','city_center')]],
        boundary_artifact=artifact(ready['boundaries'][0]),reference_artifact=artifact(ready['references'][0]))
    return bundle,requirements,ready


def fixture(scenario='approved'):
    if scenario not in SCENARIOS:raise ValueError('Unknown synthetic evidence scenario')
    current,requirements,ready=initial()
    previous=None
    for n,asset in enumerate(current['assets'],1):
        updated=append_review(current,review_id='synthetic-review-'+str(n),asset_id=asset['id'],reviewer_id='synthetic-approval-reviewer',
            decision='approved',purpose='public_prediction_serving',decided_at=REVIEW,previous_bundle=previous)
        previous,current=current,updated.model_dump()
    # Bind immutable evidence snapshot fingerprints, never manufacture operational approval.
    hashes=dependency_hashes(current,requirements)
    for prefix,records in [('boundary','boundaries'),('reference','references')]:
        requirements[prefix+'_artifact']['sha256']=hashes[prefix]
        ready[records][0]['sha256']=hashes[prefix]
        ready[records][0]['verified_at']=REVIEW
        ready['cohorts'][0]['geography'][prefix+'_sha256']=hashes[prefix]
        ready['models'][0]['geography'][prefix+'_sha256']=hashes[prefix]
    if scenario=='withdrawn':
        event=dict(id='synthetic-withdrawal-1',target_kind='license',target_id=current['assets'][2]['license']['id'],
            event_type='withdrawn',effective_at='2026-11-09T00:00:00Z',recorded_at='2026-11-09T00:00:00Z',actor_id='synthetic-operator',replacement_id=None)
        updated=append_event(current,event,previous_bundle=previous)
        previous,current=current,updated.model_dump()
    elif scenario!='approved':
        # Adverse root snapshots are deliberately inconsistent assertions, not edits
        # to an existing audit trail. Append-only behavior is tested separately.
        current.update(revision=1,previous_sha256=None);previous=None
        if scenario=='missing_source':current['assets'][2]['source']=None
        elif scenario=='missing_license':current['assets'][2]['license']=None
        elif scenario=='unverified':current['verifications']=[v for v in current['verifications'] if v['asset_id']!='synthetic-asset-3'];current['reviews']=[r for r in current['reviews'] if r['asset_id']!='synthetic-asset-3']
        elif scenario=='stale_verification':current['verifications'][2]['expires_at']='2026-11-09T00:00:00Z'
        elif scenario=='pending_review':current['reviews']=current['reviews'][:2]+current['reviews'][3:]
        elif scenario=='missing_district':
            current['assets']=current['assets'][1:];current['verifications']=current['verifications'][1:];current['reviews']=current['reviews'][1:]
        elif scenario=='missing_university':
            current['assets']=[a for a in current['assets'] if a['reference_type']!='university']
            current['verifications']=[v for v in current['verifications'] if v['asset_id']!='synthetic-asset-4']
            current['reviews']=[r for r in current['reviews'] if r['asset_id']!='synthetic-asset-4']
        elif scenario=='license_incompatible':current['assets'][2]['license']['permitted_uses']=['ml_training']
        elif scenario=='hash_mismatch':current['assets'][2]['content_sha256']='b'*64
        elif scenario=='superseded':
            replacement=deepcopy(current['verifications'][2]);replacement.update(id='synthetic-verification-replacement',supersedes_id=current['verifications'][2]['id'])
            current['verifications'].append(replacement)
            current['events'].append(dict(id='synthetic-supersession-1',target_kind='verification',target_id=current['verifications'][2]['id'],
                event_type='superseded',effective_at='2026-11-09T00:00:00Z',recorded_at='2026-11-09T00:00:00Z',actor_id='synthetic-operator',replacement_id=replacement['id']))
    return dict(value=current,requirements=requirements,readiness_manifest=ready,previous_bundle=previous)
