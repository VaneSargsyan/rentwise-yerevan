"""Compose approved invented geographic context; never load public reference files."""
from copy import deepcopy
from .synthetic_geometry import resolve_district,boundary_sha256
from .synthetic_geometry_contracts import FeatureDefinition
from .geography import haversine_km
from ..governance.geographic_evidence_contracts import EvidenceBundle
from ..knowledge.rental_ontology import VERSION as ONTOLOGY_VERSION,TIERS

KINDS=(('nearest_metro_distance','metro'),('nearest_university_distance','university'),('city_center_distance','city_center'))
DEFINITIONS=[FeatureDefinition(name=name,method='haversine',unit='km',scope='selected_synthetic_reference_subset',
    distance_type='straight_line',earth_radius_km=6371.) for name,_ in KINDS]


def boundary_dataset(bundle):
    assets=EvidenceBundle.model_validate(bundle).assets
    boundaries=[a.boundary for a in assets if a.reference_type=='district_boundary']
    if not boundaries or any(b is None for b in boundaries):raise ValueError('missing_boundaries')
    value=boundaries[0].model_dump();value['id']='synthetic-coordinate-composed-boundaries'
    value['districts']=[d.model_dump() for b in boundaries for d in b.districts]
    return value


def compose(point,bundle):
    boundaries=boundary_dataset(bundle)
    resolution=resolve_district(point,boundaries)
    if resolution.outcome!='resolved':return resolution,None
    assets=EvidenceBundle.model_validate(bundle).assets;features=[]
    for definition,(_,kind) in zip(DEFINITIONS,KINDS):
        candidates=[a for a in assets if a.reference_type==kind and a.coordinate is not None]
        if not candidates:raise ValueError('missing_reference')
        distance,_,asset=min((haversine_km(point['latitude'],point['longitude'],a.coordinate.latitude,a.coordinate.longitude),a.reference_id,a) for a in candidates)
        features.append(dict(feature=definition.name,available=True,distance_km=round(distance,3),reference_id=asset.reference_id,
            reference_name='Invented '+kind+' representative',verification_status='synthetic_verified',reason_codes=[]))
    # Ontology defines hypotheses but no numerical tier cutoffs. Keep unassessed.
    assert 'UnassessedLocationTier' in TIERS
    return resolution,dict(features=features,coordinate_status='synthetic_verified',geometry_status='synthetic_verified',
        reference_status='synthetic_verified',ontology_version=ONTOLOGY_VERSION)


def unavailable_context(reason):
    return dict(features=[dict(feature=name,available=False,distance_km=None,reference_id=None,reference_name=None,
        verification_status='unavailable',reason_codes=[reason]) for name,_ in KINDS],coordinate_status='unavailable',
        geometry_status='unavailable',reference_status='unavailable')
