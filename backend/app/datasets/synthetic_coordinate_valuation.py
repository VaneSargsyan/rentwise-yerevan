"""Server-owned invented points, category mapping, cohorts and approval assertions."""
from copy import deepcopy
import pandas as pd
from ..analytics.synthetic_ml import generate_dataset,COLUMNS
from ..analytics.synthetic_rentals import RUN_ID,AUTHORIZATION_ID
from .synthetic_preparation import candidate,register,proof
from .synthetic_geometry_fixtures import coordinate
from ..governance.synthetic_geographic_evidence import initial as initial_evidence,REVIEW
from ..governance.geographic_evidence import append_review,dependency_hashes,asset_content_sha256
from .synthetic_geometry_fixtures import ring

EVALUATED_AT='2026-11-10T00:00:00Z'
MAPPING={'synthetic-district-alpha':'Արաբկիր','synthetic-district-beta':'Կենտրոն'}
POINTS=((10.5,20.5),(12.5,20.5),(10.5,25.),(11.5,21.5),(10.5,24.),(15.,25.),(16.5,20.5))


def fixture(variant='standard'):
    if variant not in ('standard','overlap','small'):raise ValueError('Unknown invented scenario')
    # One explicitly selected generated representative per invented physical group.
    # Selection precedes preparation; it never chooses an older valid fallback.
    generated=generate_dataset(seed=42,groups_per_district=12,include_edge_cases=False)
    selected=generated.sort_values('observation_id').groupby('property_group_id',sort=True).tail(1)
    selected=selected.loc[selected.rooms.notna() & selected.total_floors.notna()].groupby('district',sort=True).head(8)
    if variant=='small':
        beta=selected.loc[selected.district.eq(MAPPING['synthetic-district-beta'])].head(1)
        selected=pd.concat([selected.loc[~selected.district.eq(MAPPING['synthetic-district-beta'])],beta],ignore_index=True)
    rows=[]
    for r in selected.sort_values('observation_id').to_dict('records'):
        n=int(r['source_id']);c=candidate(n,area=float(r['area_sqm']),rooms=int(r['rooms']),
            floor=None if pd.isna(r['floor']) else int(r['floor']),total=int(r['total_floors']),rent=float(r['monthly_rent_amd']))
        c.update(district=r['district'],observed_at='2026-11-02T00:00:00Z',authorization_context_id='synthetic-coordinate-context')
        c['district_evidence']['district']=r['district'];c['member']['run_id']=RUN_ID
        rows.append(c)
    batch=register(rows,operation='analysis')
    bundle,requirements,ready=initial_evidence();previous=None
    if variant=='overlap':
        asset=bundle['assets'][1];asset['boundary']['districts'][0]['components'][0]['exterior']=ring(10,20.25,14,26)
        asset['content_sha256']=asset_content_sha256(asset);asset['license']['content_sha256']=asset['content_sha256']
        verification=bundle['verifications'][1];verification['content_sha256']=asset['content_sha256'];verification['boundary']=deepcopy(asset['boundary'])
        requirements['expected'][1]['content_sha256']=asset['content_sha256']
    geo=dict(requirements=requirements,readiness_manifest=ready)
    for purpose in ('public_prediction_serving','statistical_analysis','ml_training'):
        for n,asset in enumerate(bundle['assets']):
            updated=append_review(bundle,review_id='synthetic-coordinate-review-'+purpose+'-'+str(n),asset_id=asset['id'],
                reviewer_id='synthetic-approval-reviewer',decision='approved',purpose=purpose,decided_at=REVIEW,previous_bundle=previous)
            previous,bundle=bundle,updated.model_dump()
    hashes=dependency_hashes(bundle,geo['requirements'])
    ready=deepcopy(geo['readiness_manifest'])
    for prefix,records in (('boundary','boundaries'),('reference','references')):
        geo['requirements'][prefix+'_artifact']['sha256']=hashes[prefix]
        ready[records][0]['sha256']=hashes[prefix]
        ready[records][0]['verified_at']=REVIEW
    context=batch['contexts'][0];m=context['manifest'];m['id']='synthetic-coordinate-analysis-authority'
    m['references']=ready['references'];m['boundaries']=ready['boundaries']
    binding=deepcopy(ready['cohorts'][0]['geography'])
    binding.update(boundary_sha256=hashes['boundary'],reference_sha256=hashes['reference'])
    m['cohorts'][0].update(id='synthetic-cohort-1',geography=binding,authorization_id=AUTHORIZATION_ID)
    m['authorizations'][0]['id']=AUTHORIZATION_ID
    context['request'].update(cohort_id='synthetic-cohort-1',evaluated_at=EVALUATED_AT)
    context['source_binding']['manifest_id']=m['id']
    batch.update(dataset_id='synthetic-coordinate-dataset',prepared_at=EVALUATED_AT)
    # Proofs in this fixture explicitly identify distinct invented properties.
    return dict(batch=batch,bundle=bundle,previous_bundle=previous,requirements=geo['requirements'],
        points={point:coordinate(*point) for point in POINTS},mapping=deepcopy(MAPPING))
