"""Fresh, permission-gated SELECT queries; never accepts a caller-supplied graph."""
from functools import lru_cache
import json
import os
from pathlib import Path
import re

from rdflib import Literal, URIRef
from rdflib.namespace import RDF, RDFS, XSD
from rdflib.plugins.sparql import prepareQuery

from ..db.permission_repository import database_path

from .authorized_ontology import build_authorized_ontology, BR, apartment_uri
from .rental_ontology import RW, VERSION, district_uri, reference_uri
from .rental_queries import QUERIES as SYNTHETIC_QUERIES, _term
from ..governance.permission_policy import opaque, utc

VERSION_QUERY = '2'
# These are constant source fragments. Only RDF terms enter initBindings.
MEMBERSHIP = '''
  ?dataset a bridge:DatasetBuild; bridge:member ?listing;
    bridge:datasetRun ?run; bridge:datasetAuthorization ?authorization;
    bridge:purpose ?purpose; bridge:evaluatedAt ?evaluatedAt .
  ?run bridge:runId ?runId .
  ?authorization bridge:authorizationId ?authorizationId .
  ?listing a rw:RentalListing; rw:describesApartment ?apartment;
    bridge:inRun ?run; bridge:authorizedBy ?authorization;
    bridge:observationId ?observationId; bridge:materialSHA256 ?materialHash;
    bridge:technicallyVerifiedBy ?verification .
  ?verification bridge:verificationObservation ?listing;
    bridge:verificationId ?verificationId; bridge:verifiedMaterialSHA256 ?materialHash .
'''
CONTEXT_COLUMNS = '?listing ?observationId ?apartment ?runId ?authorizationId ?verificationId'

QUERIES = {name: SYNTHETIC_QUERIES[name] for name in ('districts','tier-definitions','coordinates','evidence')}
QUERIES['apartments'] = '''SELECT DISTINCT ''' + CONTEXT_COLUMNS + '''
  ?district ?districtLabel ?areaSqm ?rooms ?floor ?monthlyRentAMD
  ?originalCurrency ?originalPrice ?fxRate ?fxUnit ?fxDate ?fxSource WHERE {''' + MEMBERSHIP + '''
  ?apartment rw:locatedInDistrict ?district .
  ?district a rw:AdministrativeDistrict; rdfs:label ?districtLabel .
  OPTIONAL { ?apartment rw:areaSqm ?areaSqm }
  OPTIONAL { ?apartment rw:rooms ?rooms }
  OPTIONAL { ?apartment rw:floor ?floor }
  OPTIONAL { ?listing rw:monthlyRentAMD ?monthlyRentAMD }
  OPTIONAL { ?listing bridge:originalCurrency ?originalCurrency }
  OPTIONAL { ?listing bridge:originalPrice ?originalPrice }
  OPTIONAL { ?listing bridge:fxRate ?fxRate }
  OPTIONAL { ?listing bridge:fxUnit ?fxUnit }
  OPTIONAL { ?listing bridge:fxDate ?fxDate }
  OPTIONAL { ?listing bridge:fxSource ?fxSource }
} ORDER BY STR(?observationId) STR(?listing)'''
for name, target_class, nearest in (('metro','MetroStation','nearestMetro'), ('universities','University','nearestUniversity')):
    # All interpolated parts are fixed developer-owned identifiers, never filters.
    QUERIES[name] = '''SELECT DISTINCT ''' + CONTEXT_COLUMNS + '''
      ?relation ?amenity ?referenceId ?name WHERE {''' + MEMBERSHIP + '''
      ?listing bridge:calculatedProximity ?proximity .
      ?proximity a rw:ProximityObservation; rw:proximityTarget ?amenity;
        rw:usesOriginLocation ?origin .
      ?apartment rw:hasLocation ?origin; ?relation ?amenity .
      VALUES ?relation { rw:''' + nearest + ''' rw:nearbyAmenity }
      ?amenity a rw:''' + target_class + '''; rw:localReferenceId ?referenceId; rdfs:label ?name .
    } ORDER BY STR(?observationId) STR(?relation) STR(?amenity)'''
QUERIES['distances'] = '''SELECT DISTINCT ''' + CONTEXT_COLUMNS + '''
  ?proximity ?target ?targetName ?origin ?targetLocation ?distance ?unit ?method
  ?earthRadiusKm ?roundingDecimals ?inputAccuracy ?targetCoordinateStatus WHERE {''' + MEMBERSHIP + '''
  ?listing bridge:calculatedProximity ?proximity .
  ?proximity a rw:ProximityObservation; rw:proximityTarget ?target;
    rw:usesOriginLocation ?origin; rw:usesTargetLocation ?targetLocation;
    rw:straightLineDistanceKm ?distance; rw:distanceMethod ?method .
  BIND("km" AS ?unit)
  OPTIONAL { ?target rdfs:label ?targetName }
  OPTIONAL { ?targetLocation rw:coordinateStatus ?targetCoordinateStatus }
  OPTIONAL { ?proximity rw:earthRadiusKm ?earthRadiusKm }
  OPTIONAL { ?proximity rw:distanceRoundingDecimals ?roundingDecimals }
  OPTIONAL { ?proximity rw:inputAccuracy ?inputAccuracy }
} ORDER BY STR(?observationId) STR(?target) STR(?proximity)'''
QUERIES['tiers'] = '''SELECT DISTINCT ''' + CONTEXT_COLUMNS + '''
  ?tier ?label ?hypothesisOnly ?calibrationStatus WHERE {''' + MEMBERSHIP + '''
  ?apartment rw:hasValueTier ?tier .
  ?tier a rw:ValueTier; rdfs:label ?label; rw:hypothesisOnly ?hypothesisOnly;
    rw:marketCalibrationStatus ?calibrationStatus .
} ORDER BY STR(?observationId) STR(?tier)'''
FILTERS = {
    'districts': set(), 'tier-definitions': set(), 'coordinates': {'reference_id'}, 'evidence': {'reference_id'},
    'apartments': {'district','listing_id','observation_id'},
    'metro': {'listing_id','observation_id','reference_id','relationship'},
    'universities': {'listing_id','observation_id','reference_id','relationship'},
    'distances': {'listing_id','observation_id','reference_id'}, 'tiers': {'listing_id','observation_id'},
}


@lru_cache(maxsize=9)
def _prepared(operation):
    return prepareQuery(QUERIES[operation], initNs={'rw':RW,'bridge':BR,'rdf':RDF,'rdfs':RDFS,'xsd':XSD})


def _filters(operation, filters):
    if not isinstance(operation,str) or operation not in QUERIES or set(filters)-FILTERS[operation]:
        raise ValueError('Unknown operation or filters')
    if operation=='apartments' and 'district' not in filters:
        raise ValueError('District slug is required')
    bindings={}
    if 'district' in filters:
        bindings['district']=district_uri(filters['district'])
    if 'listing_id' in filters:
        bindings['apartment']=apartment_uri(filters['listing_id'])
    if 'observation_id' in filters:
        bindings['observationId']=Literal(opaque(filters['observation_id']))
    if 'reference_id' in filters:
        value=filters['reference_id']
        if not isinstance(value,str) or not re.fullmatch(r'(?:osm:(?:node|way|relation):[1-9][0-9]*|local:[a-z0-9:-]+)',value):
            raise ValueError('Invalid reference identifier')
        variable={'metro':'amenity','universities':'amenity','distances':'target','coordinates':'place','evidence':'place'}[operation]
        bindings[variable]=reference_uri(value)
    if 'relationship' in filters:
        value=filters['relationship']
        if value not in ('nearest','nearby') or not isinstance(value,str):
            raise ValueError('Unknown relationship')
        bindings['relation']=RW.nearbyAmenity if value=='nearby' else (RW.nearestMetro if operation=='metro' else RW.nearestUniversity)
    return bindings


def _scope(report):
    """Private query bindings, never an authorization mechanism for external RDF."""
    return dict(dataset=URIRef(report['dataset_uri']),runId=Literal(report['ingestion_run_id']),
        authorizationId=Literal(report['authorization_id']),purpose=Literal(report['purpose'],datatype=XSD.string),
        evaluatedAt=Literal(report['evaluated_at'],datatype=XSD.dateTime))


def query_authorized_ontology(db_path, *, ingestion_run_id, authorization_id, purpose, evaluated_at,
                              operation, noncommercial=False, excludes_personal_data=False, attribution=False,
                              filters=None):
    """Fresh bridge snapshot for each call. No graph argument, token or cached graph.

    evaluated_at must describe the actual use time; this deterministic API does not
    authenticate a caller's clock. Returned results carry no continuing entitlement.
    """
    if not isinstance(db_path,(str,os.PathLike)) or not str(db_path).strip():
        raise ValueError('Explicit database path required; graph input is not supported')
    # Reuse alias-aware protected-path checks without opening a writable connection.
    path=database_path(db_path,write=True)
    filters={} if filters is None else dict(filters) if isinstance(filters,dict) else filters
    if not isinstance(filters,dict):
        raise ValueError('Filters must be a mapping')
    bound=_filters(operation,filters)
    at=utc(evaluated_at)
    opaque(ingestion_run_id)
    opaque(authorization_id)
    # Only this guarded builder supplies graphs. No public from_graph or graph cache.
    graph,report=build_authorized_ontology(path,ingestion_run_id=ingestion_run_id,
        authorization_id=authorization_id,purpose=purpose,evaluated_at=at,
        noncommercial=noncommercial,excludes_personal_data=excludes_personal_data,attribution=attribution)
    rows=[]
    columns=[]
    if report['outcome']=='ready':
        result=graph.query(_prepared(operation),initBindings=dict(_scope(report),**bound))
        columns=[str(column) for column in result.vars]
        rows=[{str(column):_term(row[column]) for column in result.vars} for row in result]
        rows.sort(key=lambda row:json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(',',':')))
    return dict(mode='read-only',interface='authorized',query_version=VERSION_QUERY,ontology_version=VERSION,
        operation=operation,filters=dict(sorted(filters.items())),
        context={k:report[k] for k in ('ingestion_run_id','authorization_id','purpose','evaluated_at')},
        eligibility=report['outcome'],reason_codes=report['reason_codes'],row_count=len(rows),columns=columns,rows=rows,
        graph_sha256=report['rdf_sha256'],reference_coordinate_status_counts=report['reference_coordinate_status_counts'],
        geographic_reason_counts=report['geographic_reason_counts'],excluded_reason_counts=report['excluded_reason_counts'],
        authorization_rechecked=True,graph_cached=False,database_modified=False,artifact_modified=False,
        network_accessed=False,production_valuation=False,
        limitations=['point_in_time_authorization_only','unverified_reference_coordinates','straight_line_not_travel_distance',
                     'uncalibrated_value_tiers','no_real_data_readiness_claim'])
