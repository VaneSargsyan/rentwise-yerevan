"""Permission-gated Phase 2 to RDF bridge. Memory only; never writes an artifact."""
from collections import Counter
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from urllib.parse import quote

import pandas as pd
from rdflib import Literal, Namespace
from rdflib.namespace import OWL, RDF, RDFS, XSD

from .rental_ontology import (
    RW, DATA, VERSION, build_ontology, turtle_bytes, district_uri, DISTRICT_SLUGS, reference_uri,
)
from ..datasets.geography import geographic_dataset, REFERENCE_PATH, DISTANCES, _coordinates
from ..datasets.reference_audit import AUDIT_PATH
from ..datasets.rental_cleaning import dataset_digest
from ..datasets.readiness import _quality, GEO_REASONS
from ..governance.permission_policy import opaque, digest, utc
from ..ingestion.districts import DISTRICTS
from ..ingestion.exchange_rates import CBA_URL
from ..db.feature_authorization_repository import PURPOSES

BR = Namespace('urn:rentwise:yerevan:bridge:')
BRIDGE_VERSION = '1'
CLASSES = ('DatasetBuild', 'IngestionRun', 'FeatureBuildAuthorization', 'TechnicalVerification')
OBJECTS = {
    'member': ('DatasetBuild', RW.RentalListing),
    'datasetRun': ('DatasetBuild', BR.IngestionRun),
    'datasetAuthorization': ('DatasetBuild', BR.FeatureBuildAuthorization),
    'inRun': (RW.RentalListing, BR.IngestionRun),
    'authorizedBy': (RW.RentalListing, BR.FeatureBuildAuthorization),
    'technicallyVerifiedBy': (RW.RentalListing, BR.TechnicalVerification),
    'verificationObservation': ('TechnicalVerification', RW.RentalListing),
    'calculatedProximity': (RW.RentalListing, RW.ProximityObservation),
}
DATATYPES = {
    'observationId': (RW.RentalListing, XSD.string),
    'source': (RW.RentalListing, XSD.string),
    'sourceId': (RW.RentalListing, XSD.string),
    'listingId': (RW.RentalListing, XSD.string),
    'materialSHA256': (RW.RentalListing, XSD.string),
    'observedAt': (RW.RentalListing, XSD.dateTime),
    'runId': ('IngestionRun', XSD.string),
    'authorizationId': ('FeatureBuildAuthorization', XSD.string),
    'verificationId': ('TechnicalVerification', XSD.string),
    'verifiedMaterialSHA256': ('TechnicalVerification', XSD.string),
    'purpose': ('DatasetBuild', XSD.string),
    'evaluatedAt': ('DatasetBuild', XSD.dateTime),
    'datasetSHA256': ('DatasetBuild', XSD.string),
    'referenceSHA256': ('DatasetBuild', XSD.string),
    'auditSHA256': ('DatasetBuild', XSD.string),
    'ontologyVersion': ('DatasetBuild', XSD.string),
    'bridgeVersion': ('DatasetBuild', XSD.string),
    'originalPrice': (RW.RentalListing, XSD.decimal),
    'originalCurrency': (RW.RentalListing, XSD.string),
    'fxRate': (RW.RentalListing, XSD.decimal),
    'fxUnit': (RW.RentalListing, XSD.decimal),
    'fxDate': (RW.RentalListing, XSD.date),
    'fxSource': (RW.RentalListing, XSD.anyURI),
    'geographicReasonCode': (RW.RentalListing, XSD.string),
}
DISTRICT_MAP = dict(zip(DISTRICTS.values(), DISTRICT_SLUGS))


def observation_uri(identity):
    return DATA['observation:' + opaque(identity)]


def apartment_uri(listing_id):
    if not isinstance(listing_id, str) or not listing_id.startswith('wse:'):
        raise ValueError('Invalid WSE identity')
    sid = listing_id[4:]
    if not sid.isascii() or not sid.isdigit() or int(sid) <= 0:
        raise ValueError('Invalid source identity')
    return DATA['apartment:' + quote(listing_id, safe=':')]


def _declarations(graph):
    graph.bind('bridge', BR)
    for class_ in CLASSES:
        graph.add((BR[class_], RDF.type, OWL.Class))
    for name, (domain, range_) in OBJECTS.items():
        graph.add((BR[name], RDF.type, OWL.ObjectProperty))
        graph.add((BR[name], RDFS.domain, BR[domain] if isinstance(domain, str) and not domain.startswith('urn:') else domain))
        graph.add((BR[name], RDFS.range, range_))
    for name, (domain, range_) in DATATYPES.items():
        graph.add((BR[name], RDF.type, OWL.DatatypeProperty))
        graph.add((BR[name], RDFS.domain, BR[domain] if isinstance(domain, str) and not domain.startswith('urn:') else domain))
        graph.add((BR[name], RDFS.range, range_))
    graph.add((BR.DatasetBuild, RDFS.comment, Literal('A permission-gated extraction at an explicit evaluation time, not perpetual authorization or production valuation.')))
    graph.add((BR.TechnicalVerification, RDFS.comment, Literal('Exact passing technical decision selected by governance; not independent coordinate, ownership or availability verification.')))


def _literal(graph, subject, predicate, value, datatype):
    if value is None or pd.isna(value):
        return
    graph.add((subject, predicate, Literal(str(value), datatype=datatype)))


def _decimal(value):
    value = Decimal(str(value))
    if not value.is_finite() or abs(value) > Decimal('1e12'):
        raise ValueError('Invalid numeric value')
    return format(value.normalize(), 'f') if value else '0'


def _map_rows(graph, frame, pipeline, dataset):
    """Internal transform of a gated frame; not an authorization entry point."""
    seen_observations, seen_listings, reasons = set(), set(), Counter()
    run_id = opaque(pipeline['ingestion_run_id'])
    auth_id = opaque(pipeline['authorization_id'])
    run = DATA['ingestion-run:' + run_id]
    authorization = DATA['feature-authorization:' + auth_id]
    graph.add((run, RDF.type, BR.IngestionRun))
    graph.add((run, BR.runId, Literal(run_id)))
    graph.add((authorization, RDF.type, BR.FeatureBuildAuthorization))
    graph.add((authorization, BR.authorizationId, Literal(auth_id)))
    graph.add((dataset, BR.datasetRun, run))
    graph.add((dataset, BR.datasetAuthorization, authorization))
    for row in frame.to_dict('records'):
        obs_id, verification_id = opaque(row['observation_id']), opaque(row['verification_id'])
        if (row['ingestion_run_id'] != run_id or row['authorization_id'] != auth_id
                or obs_id in seen_observations or row['listing_id'] in seen_listings
                or row['source'] != 'wse' or row['listing_id'] != 'wse:' + row['source_id']
                or row['district'] not in DISTRICT_MAP or row['original_currency'] not in ('AMD', 'USD')
                or pd.notna(row['condition']) or pd.notna(row['source_url'])
                or (pd.notna(row['fx_source']) and row['fx_source'] != CBA_URL)):
            raise ValueError('Incompatible or unsafe gated record')
        digest(row['material_sha256'])
        if row['geographic_reference_sha256'] != pipeline['reference']['reference_sha256']:
            raise ValueError('Record reference fingerprint mismatch')
        seen_observations.add(obs_id)
        seen_listings.add(row['listing_id'])
        observation = observation_uri(obs_id)
        apartment = apartment_uri(row['listing_id'])
        location = DATA['observation-location:' + obs_id]
        verification = DATA['verification:' + verification_id]
        graph.add((observation, RDF.type, RW.RentalListing))
        graph.add((apartment, RDF.type, RW.Apartment))
        graph.add((dataset, BR.member, observation))
        graph.add((observation, RW.describesApartment, apartment))
        graph.add((observation, BR.inRun, run))
        graph.add((observation, BR.authorizedBy, authorization))
        graph.add((observation, BR.technicallyVerifiedBy, verification))
        graph.add((verification, RDF.type, BR.TechnicalVerification))
        graph.add((verification, BR.verificationObservation, observation))
        graph.add((verification, BR.verificationId, Literal(verification_id)))
        graph.add((verification, BR.verifiedMaterialSHA256, Literal(row['material_sha256'])))
        for field, predicate in (('observation_id', BR.observationId), ('source', BR.source), ('source_id', BR.sourceId),
                                  ('listing_id', BR.listingId), ('material_sha256', BR.materialSHA256),
                                  ('original_currency', BR.originalCurrency)):
            graph.add((observation, predicate, Literal(row[field])))
        _literal(graph, observation, BR.observedAt, utc(row['observed_at']), XSD.dateTime)
        _literal(graph, observation, RW.monthlyRentAMD, _decimal(row['monthly_rent_amd']), XSD.decimal)
        for field, predicate in (('original_price', BR.originalPrice), ('fx_rate', BR.fxRate), ('fx_unit', BR.fxUnit)):
            if pd.notna(row[field]):
                _literal(graph, observation, predicate, _decimal(row[field]), XSD.decimal)
        _literal(graph, observation, BR.fxDate, row['fx_date'], XSD.date)
        _literal(graph, observation, BR.fxSource, row['fx_source'], XSD.anyURI)
        for field, predicate, datatype in (('area_sqm', RW.areaSqm, XSD.decimal), ('rooms', RW.rooms, XSD.positiveInteger),
                ('floor', RW.floor, XSD.nonNegativeInteger), ('total_floors', RW.totalFloors, XSD.positiveInteger)):
            _literal(graph, apartment, predicate, _decimal(row[field]), datatype)
        graph.add((apartment, RW.locatedInDistrict, district_uri(DISTRICT_MAP[row['district']])))
        graph.add((apartment, RW.hasLocation, location))
        graph.add((location, RDF.type, RW.GeographicLocation))
        # Technical verification checks source consistency, not surveyed accuracy.
        graph.add((location, RW.coordinateStatus, Literal('unverified')))
        codes = json.loads(row['geographic_reason_codes'])
        if not isinstance(codes, list) or any(not isinstance(code, str) or code not in GEO_REASONS for code in codes):
            raise ValueError('Unknown geographic reason code')
        codes = set(codes)
        coordinates, coordinate_reason = _coordinates(row['latitude'], row['longitude'])
        if coordinate_reason:
            codes.add(coordinate_reason)
        else:
            _literal(graph, location, RW.latitude, _decimal(coordinates[0]), XSD.decimal)
            _literal(graph, location, RW.longitude, _decimal(coordinates[1]), XSD.decimal)
        for category, distance_key, prefix, target_class, nearest in (
            ('metro', DISTANCES[0], 'nearest_metro', RW.MetroStation, RW.nearestMetro),
            ('city_center', DISTANCES[1], 'city_center', RW.CityCenter, None),
            ('universities', DISTANCES[2], 'nearest_university', RW.University, RW.nearestUniversity)):
            if coordinates is None:
                continue
            reference_id, distance = row[prefix + '_id'], row[distance_key]
            unavailable = {'metro': 'metro_reference_unavailable', 'city_center': 'city_center_reference_unavailable',
                           'universities': 'university_reference_unavailable'}[category]
            if pd.isna(reference_id) or pd.isna(distance):
                codes.add(unavailable)
                continue
            target = reference_uri(reference_id)
            if (target, RDF.type, target_class) not in graph or Decimal(_decimal(distance)) < 0:
                raise ValueError('Invalid geographic target or distance')
            target_location = graph.value(target, RW.hasLocation)
            target_context = hashlib.sha256(str(target_location).encode()).hexdigest()
            proximity = DATA['observation-proximity:' + obs_id + ':' + category + ':' + target_context]
            graph.add((proximity, RDF.type, RW.ProximityObservation))
            graph.add((apartment, RW.hasProximityObservation, proximity))
            graph.add((observation, BR.calculatedProximity, proximity))
            graph.add((proximity, RW.proximityTarget, target))
            graph.add((proximity, RW.usesOriginLocation, location))
            graph.add((proximity, RW.usesTargetLocation, target_location))
            _literal(graph, proximity, RW.straightLineDistanceKm, _decimal(distance), XSD.decimal)
            _literal(graph, proximity, RW.earthRadiusKm, pipeline['earth_radius_km'], XSD.decimal)
            _literal(graph, proximity, RW.distanceRoundingDecimals, pipeline['distance_decimals'], XSD.nonNegativeInteger)
            graph.add((proximity, RW.distanceMethod, Literal('straight_line_haversine')))
            graph.add((proximity, RW.inputAccuracy, Literal('technically_checked_source_coordinates_and_unverified_reference_target')))
            if nearest is not None:
                graph.add((apartment, nearest, target))
        for code in sorted(codes):
            graph.add((observation, BR.geographicReasonCode, Literal(code)))
        reasons.update(codes)
        # No nearby edges, value tier assignment, long-term-duration assertion or
        # price classification is inferred from Phase 1's generic rental scope.
    return dict(sorted(reasons.items()))


def bridge_turtle_bytes(graph):
    """Deterministic in-memory encoding; no misleading synthetic-only file header."""
    triples = turtle_bytes(graph).split(b'\n', 1)[1]
    return b'# RentWise authorized ontology bridge v1; in-memory, preliminary research only.\n' + triples


def build_authorized_ontology(db_path, *, ingestion_run_id, authorization_id, purpose, evaluated_at,
                             noncommercial=False, excludes_personal_data=False, attribution=False,
                             reference_path=REFERENCE_PATH, audit_path=AUDIT_PATH):
    """Return (Graph, aggregate report). All listing reads use the Phase 2 gate."""
    if purpose not in PURPOSES:
        raise ValueError('Unsupported educational purpose')
    for identity in (ingestion_run_id, authorization_id):
        opaque(identity)
    at = utc(evaluated_at)
    audit_before = Path(audit_path).read_bytes()
    frame, pipeline = geographic_dataset(db_path, reference_path=reference_path,
        ingestion_run_id=ingestion_run_id, authorization_id=authorization_id, purpose=purpose, evaluated_at=at,
        noncommercial=noncommercial, excludes_personal_data=excludes_personal_data, attribution=attribution)
    graph = build_ontology(include_examples=False, reference_path=reference_path, audit_path=audit_path)
    audit_after = Path(audit_path).read_bytes()
    reference_hashes = {str(value) for value in graph.objects(None, RW.referenceSHA256)}
    if (audit_before != audit_after or reference_hashes != {pipeline['reference']['reference_sha256']}
            or dataset_digest(frame) != pipeline['dataset_sha256'] or len(frame) != pipeline['row_count']):
        raise ValueError('Snapshot or dataset changed during integration')
    if pipeline['outcome'] != 'ready' and not frame.empty:
        raise ValueError('Denied gate returned records')
    quality = _quality(frame)
    for field, metric in quality['numeric_fields'].items():
        if field not in ('latitude', 'longitude') and (metric['invalid'] or metric['missing_required']):
            raise ValueError('Invalid gated numeric values')
    if quality['unknown_district_count'] or quality['duplicate_record_count']:
        raise ValueError('Invalid gated record identities')
    _declarations(graph)
    reasons = list(pipeline['reason_codes'])
    if frame.empty and not reasons:
        reasons = ['empty_authorized_dataset']
    geographic_counts = {}
    dataset = None
    if not frame.empty:
        metadata = dict(bridge_version=BRIDGE_VERSION, ontology_version=VERSION, ingestion_run_id=ingestion_run_id,
            authorization_id=authorization_id, purpose=purpose, evaluated_at=at,
            dataset_sha256=pipeline['dataset_sha256'], reference_sha256=pipeline['reference']['reference_sha256'],
            audit_sha256=hashlib.sha256(audit_before).hexdigest())
        dataset_hash = hashlib.sha256(json.dumps(metadata, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        dataset = DATA['authorized-dataset:' + dataset_hash]
        graph.add((dataset, RDF.type, BR.DatasetBuild))
        for key, predicate, datatype in (('bridge_version', BR.bridgeVersion, XSD.string), ('ontology_version', BR.ontologyVersion, XSD.string),
                ('purpose', BR.purpose, XSD.string), ('evaluated_at', BR.evaluatedAt, XSD.dateTime),
                ('dataset_sha256', BR.datasetSHA256, XSD.string), ('reference_sha256', BR.referenceSHA256, XSD.string),
                ('audit_sha256', BR.auditSHA256, XSD.string)):
            _literal(graph, dataset, predicate, metadata[key], datatype)
        geographic_counts = _map_rows(graph, frame, pipeline, dataset)
    reference_places = list(graph.subjects(RW.localReferenceId, None))
    status_counts = Counter(str(graph.value(graph.value(place, RW.hasLocation), RW.coordinateStatus)) for place in reference_places)
    return graph, dict(mode='report-only', bridge_version=BRIDGE_VERSION, ontology_version=VERSION,
        ingestion_run_id=ingestion_run_id, authorization_id=authorization_id, purpose=purpose, evaluated_at=at,
        outcome='ready' if not frame.empty else 'denied', reason_codes=sorted(set(reasons)),
        authorized_observation_count=len(frame), dataset_uri=str(dataset) if dataset else None,
        triple_count=len(graph), rdf_sha256=hashlib.sha256(bridge_turtle_bytes(graph)).hexdigest(),
        dataset_sha256=pipeline['dataset_sha256'], reference_sha256=pipeline['reference']['reference_sha256'],
        audit_sha256=hashlib.sha256(audit_before).hexdigest(), reference_coordinate_status_counts=dict(sorted(status_counts.items())),
        geographic_reason_counts=geographic_counts, excluded_reason_counts=pipeline['excluded_reason_counts'],
        research_only=True, production_valuation=False, database_modified=False, artifact_modified=False,
        rdf_exported=False, network_accessed=False)
