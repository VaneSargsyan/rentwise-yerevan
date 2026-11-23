"""Invented shapes near (10N,20E), NOT Yerevan boundaries or real survey evidence."""
from copy import deepcopy

from .synthetic_geometry import coordinate_sha256,boundary_sha256
from .synthetic_geometry_contracts import DEPENDENCIES
from ..governance.synthetic_readiness import fixture as readiness_fixture,EVALUATED_AT

SCENARIOS=('interior','outside','hole','disconnected','shared_boundary','overlap','unverified_coordinate',
           'unverified_boundary','withdrawn_dependency','missing_provenance','swapped_coordinate','invalid_ring')
DAY='2026-11-01T00:00:00Z'


def coordinate(latitude=10.5,longitude=20.5,*,verified=True):
    return dict(schema_version='1.0.0',input_kind='synthetic_only',latitude=latitude,longitude=longitude,
        crs='EPSG:4326',axis_order='latitude_longitude',
        provenance=dict(id='synthetic-coordinate-evidence-1',source='invented_fixture',method='synthetic_generation',
            recorded_at=DAY,coordinate_sha256=coordinate_sha256(latitude,longitude)),
        verification=dict(status='synthetic_verified' if verified else 'unverified',
            evidence_id='synthetic-coordinate-review-1' if verified else None,verified_at=DAY if verified else None))


def ring(y0,x0,y1,x1):
    return dict(vertices=[dict(latitude=y,longitude=x) for y,x in ((y0,x0),(y0,x1),(y1,x1),(y1,x0),(y0,x0))])


def boundaries():
    return dict(schema_version='1.0.0',input_kind='synthetic_only',id='synthetic-boundary-1',version='1.0.0',
        crs='EPSG:4326',axis_order='latitude_longitude',
        provenance=dict(source='invented_fixture',evidence_id='synthetic-evidence-boundary',recorded_at=DAY,
            verification=dict(status='synthetic_verified',evidence_id='synthetic-evidence-boundary',verified_at=DAY)),
        districts=[dict(id='synthetic-district-alpha',components=[dict(exterior=ring(10,20,14,24),holes=[ring(11,21,12,22)]),
                                                               dict(exterior=ring(16,20,17,21),holes=[])]),
                   dict(id='synthetic-district-beta',components=[dict(exterior=ring(10,24,14,26),holes=[])])])


def fixture(scenario='interior'):
    if scenario not in SCENARIOS:raise ValueError('Unknown synthetic geometry scenario')
    boundary=boundaries()
    point=coordinate()
    if scenario=='outside':point=coordinate(15,25)
    elif scenario=='hole':point=coordinate(11.5,21.5)
    elif scenario=='disconnected':point=coordinate(16.5,20.5)
    elif scenario=='shared_boundary':point=coordinate(10.5,24)
    elif scenario=='overlap':
        boundary['districts'].append(dict(id='synthetic-district-gamma',components=[dict(exterior=ring(10.25,20.25,10.75,20.75),holes=[])]))
    elif scenario=='unverified_coordinate':point=coordinate(verified=False)
    # Bind the geometry artifact to an invented readiness record; neither a real
    # boundary approval nor a model is created or loaded.
    ready=readiness_fixture('eligible')
    digest=boundary_sha256(boundary)
    ready['boundaries'][0]['sha256']=digest
    ready['cohorts'][0]['geography']['boundary_sha256']=digest
    ready['models'][0]['geography']['boundary_sha256']=digest
    definitions=[dict(name='administrative_district',method='point_in_polygon',unit='identifier',
                      scope='synthetic_boundary_dataset',distance_type=None,earth_radius_km=None)]
    definitions += [dict(name=name,method='haversine',unit='km',scope='selected_synthetic_reference_subset',
                         distance_type='straight_line',earth_radius_km=6371.)
                    for name in ('nearest_metro_distance','nearest_university_distance','city_center_distance')]
    def artifact(record):
        return dict(id=record['id'],version=record['version'],sha256=record['sha256'],verification_status='synthetic_verified',
                    coverage_status='complete_synthetic_fixture',evidence_id=record['evidence_id'])
    features=dict(schema_version='1.0.0',input_kind='synthetic_only',id='synthetic-feature-manifest-1',
        coordinate=deepcopy(point),boundary=artifact(ready['boundaries'][0]),references=artifact(ready['references'][0]),
        features=definitions,required_dependencies=list(DEPENDENCIES))
    if scenario=='unverified_boundary':
        boundary['provenance']['verification'].update(status='unverified',evidence_id=None,verified_at=None)
        features['boundary']['verification_status']='unverified'
        new_hash=boundary_sha256(boundary)
        features['boundary']['sha256']=new_hash
        ready['boundaries'][0].update(sha256=new_hash,coordinate_status='unverified',verified_at=None)
        ready['cohorts'][0]['geography']['boundary_sha256']=new_hash
        ready['models'][0]['geography']['boundary_sha256']=new_hash
    elif scenario=='withdrawn_dependency':features['boundary']['verification_status']='withdrawn'
    elif scenario=='missing_provenance':point.pop('provenance')
    elif scenario=='swapped_coordinate':point['latitude'],point['longitude']=point['longitude'],point['latitude']
    elif scenario=='invalid_ring':boundary['districts'][0]['components'][0]['exterior']['vertices'].pop()
    return dict(coordinate=point,boundaries=boundary,feature_manifest=features,readiness_manifest=ready)
