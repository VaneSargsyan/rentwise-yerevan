"""Versioned RDF/OWL design with public reference provenance and synthetic examples."""
import hashlib
import json
from pathlib import Path
from urllib.parse import quote

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, XSD

from ..datasets.geography import REFERENCE_PATH, load_references, haversine_km
from ..datasets.reference_audit import AUDIT_PATH, audit_references
from ..ingestion.districts import DISTRICTS

VERSION = '0.1.0'
# Project URNs avoid implying ownership/registration of an external web namespace.
RW = Namespace('urn:rentwise:yerevan:ontology:')
DATA = Namespace('urn:rentwise:yerevan:resource:')
EXAMPLE = Namespace('urn:rentwise:yerevan:synthetic:')
ONTOLOGY = URIRef('urn:rentwise:yerevan:ontology')
VERSION_IRI = URIRef('urn:rentwise:yerevan:ontology:version:0.1.0')
ARTIFACT_PATH = REFERENCE_PATH.parents[1] / 'ontology/yerevan_rentals_v0_1_0.ttl'

# Explicit project slugs, not inferred government district codes or centroid IDs.
DISTRICT_SLUGS = ('avan', 'arabkir', 'ajapnyak', 'davtashen', 'kanaker-zeytun', 'kentron',
                  'malatia-sebastia', 'nor-nork', 'nork-marash', 'nubarashen', 'shengavit', 'erebuni')
CLASSES = {
    'Place': 'An identifiable place; presence does not imply verified coordinates.',
    'RentalListing': 'A rental listing observation distinct from its apartment. No listing import is implemented.',
    'Apartment': 'An apartment potentially described by multiple rental listing observations.',
    'AdministrativeDistrict': 'A canonical Yerevan administrative district; no district geometry or centroid is asserted.',
    'Amenity': 'A public amenity reference point; neither operation nor accessibility is guaranteed.',
    'MetroStation': 'A metro station representative point, not necessarily an entrance.',
    'University': 'A university representative in the curated reference subset, not an accreditation claim.',
    'CityCenter': 'A project-defined central reference point, not an official municipal centroid.',
    'GeographicLocation': 'A coordinate assertion with explicit status, provenance and snapshot identity.',
    'ValueTier': 'An uncalibrated location-oriented research hypothesis, not a market price band.',
    'ProximityObservation': 'A straight-line distance assertion about an apartment and a target place.',
    'ReferenceSnapshot': 'A versioned, fingerprinted geographic reference and audit snapshot.',
    'CoordinateEvidence': 'A public-source access or comparison record; access alone does not verify a coordinate.',
}
OBJECT_PROPERTIES = {
    'describesApartment': ('RentalListing', 'Apartment', 'Connects a listing observation to an apartment; does not prove ownership or availability.'),
    'locatedInDistrict': ('Apartment', 'AdministrativeDistrict', 'District membership supplied as an assertion, not inferred from proximity or coordinates.'),
    'hasLocation': ('Place', 'GeographicLocation', 'Links a place to a coordinate assertion, including unverified or synthetic coordinates.'),
    'nearbyAmenity': ('Apartment', 'Amenity', 'Optional qualitative proximity relation with no threshold or automatic inference.'),
    'nearestMetro': ('Apartment', 'MetroStation', 'Nearest member of the chosen metro reference set; nearest does not necessarily mean nearby.'),
    'nearestUniversity': ('Apartment', 'University', 'Nearest member of the curated university reference set, not necessarily every actual campus.'),
    'hasProximityObservation': ('Apartment', 'ProximityObservation', 'Links a property to a contextual, provenance-bearing distance assertion.'),
    'proximityTarget': ('ProximityObservation', 'Place', 'The exact target used for a distance calculation.'),
    'usesOriginLocation': ('ProximityObservation', 'GeographicLocation', 'The origin coordinate assertion used for calculation.'),
    'usesTargetLocation': ('ProximityObservation', 'GeographicLocation', 'The exact target coordinate assertion used for calculation.'),
    'hasValueTier': ('Apartment', 'ValueTier', 'A manually stated research hypothesis; no automatic market classification is defined.'),
    'fromReferenceSnapshot': ('GeographicLocation', 'ReferenceSnapshot', 'Binds a coordinate assertion to the source/audit fingerprints.'),
    'hasCoordinateEvidence': ('GeographicLocation', 'CoordinateEvidence', 'Retains source access evidence separately from verification status.'),
}
DATATYPE_PROPERTIES = {
    'areaSqm': ('Apartment', XSD.decimal, 'Apartment area in square meters; a typed value is not physical verification.'),
    'rooms': ('Apartment', XSD.positiveInteger, 'Positive integer room count as supplied by an observation.'),
    'floor': ('Apartment', XSD.nonNegativeInteger, 'Floor index including zero; basement conventions are outside initial scope.'),
    'totalFloors': ('Apartment', XSD.positiveInteger, 'Total building floors; numerical floor consistency is checked outside OWL.'),
    'monthlyRentAMD': ('RentalListing', XSD.decimal, 'Monthly asking rent in AMD, not a fair-rent estimate; examples are invented.'),
    'latitude': ('GeographicLocation', XSD.decimal, 'Latitude in degrees, before longitude; not independently verified by RDF typing.'),
    'longitude': ('GeographicLocation', XSD.decimal, 'Longitude in degrees; no missing coordinates are fabricated.'),
    'coordinateStatus': ('GeographicLocation', XSD.string, 'unverified, independently_verified, or synthetic; this ontology creates no verification action.'),
    'identityStatus': ('Place', XSD.string, 'confirmed, unverified, or synthetic; identity confirmation is not coordinate verification.'),
    'originalAcquisitionKnown': ('GeographicLocation', XSD.boolean, 'False explicitly preserves unknown original acquisition dates without RDF null values.'),
    'originalAcquiredOn': ('GeographicLocation', XSD.date, 'Original acquisition date only when actually recorded.'),
    'coordinateVerifiedOn': ('GeographicLocation', XSD.date, 'Actual independent verification date only when recorded; absent for all current references.'),
    'auditEvidenceAcquiredOn': ('GeographicLocation', XSD.date, 'Date evidence was inspected or attempted, not the original coordinate acquisition date.'),
    'earthRadiusKm': ('ProximityObservation', XSD.decimal, 'Spherical Earth radius used by the Haversine calculation, in kilometers.'),
    'distanceRoundingDecimals': ('ProximityObservation', XSD.nonNegativeInteger, 'Decimal places in the serialized straight-line distance; not a measurement accuracy claim.'),
    'localReferenceId': ('Place', XSD.string, 'Unchanged existing local or OSM type/ID identifier; no owl:sameAs assertion is implied.'),
    'districtSlug': ('AdministrativeDistrict', XSD.string, 'Stable project slug, not an official government district code.'),
    'sourceURL': ('CoordinateEvidence', XSD.anyURI, 'Exact public source URL recorded in the existing audit; no dereferencing occurs.'),
    'sourceKind': ('CoordinateEvidence', XSD.string, 'Recorded operator, municipality, OSM origin/derivative or community source category.'),
    'accessResult': ('CoordinateEvidence', XSD.string, 'Access or numeric comparison result; does not upgrade coordinate verification.'),
    'accessedOn': ('CoordinateEvidence', XSD.date, 'Recorded source representation inspection/attempt date.'),
    'sourcePublishedOn': ('CoordinateEvidence', XSD.date, 'Upstream publication date only when known; absence is not a guessed date.'),
    'comparisonLatitude': ('CoordinateEvidence', XSD.decimal, 'Source comparison latitude, never substituted for the stored coordinate.'),
    'comparisonLongitude': ('CoordinateEvidence', XSD.decimal, 'Source comparison longitude, never substituted for the stored coordinate.'),
    'referenceSHA256': ('ReferenceSnapshot', XSD.string, 'SHA-256 of the exact reference JSON bytes.'),
    'auditSHA256': ('ReferenceSnapshot', XSD.string, 'SHA-256 of the exact audit manifest bytes.'),
    'auditDate': ('ReferenceSnapshot', XSD.date, 'Historical reference audit date, not ontology build wall-clock time.'),
    'structuralIntegrity': ('ReferenceSnapshot', XSD.string, 'Audit integrity outcome; passed does not mean verified coordinates.'),
    'straightLineDistanceKm': ('ProximityObservation', XSD.decimal, 'Haversine kilometers to a reference point; not travel distance or time.'),
    'distanceMethod': ('ProximityObservation', XSD.string, 'Named calculation method, not a routing profile.'),
    'inputAccuracy': ('ProximityObservation', XSD.string, 'Retains uncertainty of synthetic or unverified input coordinates.'),
    'rentalScope': ('RentalListing', XSD.string, 'Stated long_term_apartment scope; duration is not inferred from an upstream rent flag.'),
    'hypothesisOnly': ('ValueTier', XSD.boolean, 'True: this category is a preliminary research hypothesis only.'),
    'marketCalibrationStatus': ('ValueTier', XSD.string, 'not_calibrated; no empirical rent thresholds or premiums are asserted.'),
}
TIERS = {
    'UnassessedLocationTier': 'No location-based value hypothesis has been assessed.',
    'MetroProximityResearchTier': 'Hypothesis that metro proximity may be relevant; no distance cutoff, price rank or premium is defined.',
    'UniversityProximityResearchTier': 'Hypothesis that university proximity may be relevant; no distance cutoff, price rank or premium is defined.',
    'CentralityResearchTier': 'Hypothesis that centrality may be relevant; no distance cutoff, price rank or premium is defined.',
}


def reference_uri(identity):
    return DATA['reference:' + quote(identity, safe=':')]


def district_uri(slug):
    if slug not in DISTRICT_SLUGS:
        raise ValueError('Unknown project district slug')
    return DATA['district:' + slug]


def _schema(graph):
    graph.add((ONTOLOGY, RDF.type, OWL.Ontology))
    graph.add((ONTOLOGY, OWL.versionIRI, VERSION_IRI))
    graph.add((ONTOLOGY, OWL.versionInfo, Literal(VERSION)))
    graph.add((ONTOLOGY, DCTERMS.title, Literal('RentWise Yerevan long-term apartment rental research ontology', lang='en')))
    graph.add((ONTOLOGY, RDFS.comment, Literal('Design only. Public geographic references and synthetic rental examples; no authorization, proof of ownership, fair-rent inference or production valuation.', lang='en')))
    graph.add((RW.isSynthetic, RDF.type, OWL.AnnotationProperty))
    graph.add((RW.isSynthetic, RDFS.comment, Literal('Marks invented demonstration resources, not real listings or operational evidence.')))
    for name, comment in CLASSES.items():
        graph.add((RW[name], RDF.type, OWL.Class))
        graph.add((RW[name], RDFS.label, Literal(name, lang='en')))
        graph.add((RW[name], RDFS.comment, Literal(comment, lang='en')))
    for child, parent in (('Apartment','Place'), ('AdministrativeDistrict','Place'), ('Amenity','Place'),
                          ('MetroStation','Amenity'), ('University','Amenity'), ('CityCenter','Place')):
        graph.add((RW[child], RDFS.subClassOf, RW[parent]))
    # A listing observation is not its apartment. Domain/range are inference
    # axioms, not completeness constraints or a replacement for governance.
    graph.add((RW.RentalListing, OWL.disjointWith, RW.Apartment))
    for name, (domain, range_, comment) in OBJECT_PROPERTIES.items():
        graph.add((RW[name], RDF.type, OWL.ObjectProperty))
        graph.add((RW[name], RDFS.domain, RW[domain]))
        graph.add((RW[name], RDFS.range, RW[range_]))
        graph.add((RW[name], RDFS.comment, Literal(comment, lang='en')))
    for name, (domain, range_, comment) in DATATYPE_PROPERTIES.items():
        graph.add((RW[name], RDF.type, OWL.DatatypeProperty))
        graph.add((RW[name], RDFS.domain, RW[domain]))
        graph.add((RW[name], RDFS.range, range_))
        graph.add((RW[name], RDFS.comment, Literal(comment, lang='en')))
    for slug, label in zip(DISTRICT_SLUGS, DISTRICTS.values()):
        resource = district_uri(slug)
        graph.add((resource, RDF.type, RW.AdministrativeDistrict))
        graph.add((resource, RDFS.label, Literal(label, lang='hy')))
        graph.add((resource, RW.districtSlug, Literal(slug)))
    for name, comment in TIERS.items():
        graph.add((DATA[name], RDF.type, RW.ValueTier))
        graph.add((DATA[name], RDFS.label, Literal(name, lang='en')))
        graph.add((DATA[name], RDFS.comment, Literal(comment, lang='en')))
        graph.add((DATA[name], RW.hypothesisOnly, Literal(True)))
        graph.add((DATA[name], RW.marketCalibrationStatus, Literal('not_calibrated')))


def build_schema_graph():
    """Pure existing schema/district/tier generation; no reference or file access."""
    graph = Graph(identifier=VERSION_IRI)
    graph.bind('rw', RW)
    graph.bind('resource', DATA)
    graph.bind('synthetic', EXAMPLE)
    _schema(graph)
    return graph


def build_ontology(*, include_examples=True, reference_path=REFERENCE_PATH, audit_path=AUDIT_PATH):
    """In-memory graph. Reads only reviewed local reference files, never SQLite."""
    if type(include_examples) is not bool:
        raise ValueError('Examples must be an explicit boolean')
    audit_before = Path(audit_path).read_bytes()
    audited = audit_references(reference_path, audit_path)
    references, reference_report = load_references(reference_path)
    audit_after = Path(audit_path).read_bytes()
    if (audited['integrity'] != 'passed' or audit_before != audit_after
            or audited['reference_sha256'] != reference_report['reference_sha256']):
        raise ValueError('Reference provenance failed integrity or changed during build')
    manifest = json.loads(audit_before)
    evidence_by_id = {record['id']: record for record in manifest['records']}
    graph = build_schema_graph()
    audit_hash = hashlib.sha256(audit_before).hexdigest()
    snapshot_key = audited['reference_sha256'] + ':' + audit_hash
    snapshot = DATA['snapshot:' + snapshot_key]
    graph.add((snapshot, RDF.type, RW.ReferenceSnapshot))
    graph.add((snapshot, RW.referenceSHA256, Literal(audited['reference_sha256'])))
    graph.add((snapshot, RW.auditSHA256, Literal(hashlib.sha256(audit_before).hexdigest())))
    graph.add((snapshot, RW.auditDate, Literal(audited['audited_on'], datatype=XSD.date)))
    graph.add((snapshot, RW.structuralIntegrity, Literal(audited['integrity'])))
    for category, class_ in (('metro',RW.MetroStation), ('universities',RW.University), ('city_center',RW.CityCenter)):
        for point in references[category]:
            place = reference_uri(point['id'])
            location = DATA['location:' + quote(point['id'], safe=':') + ':' + snapshot_key]
            record = evidence_by_id[point['id']]
            graph.add((place, RDF.type, class_))
            graph.add((place, RDFS.label, Literal(point['name'])))
            graph.add((place, RW.localReferenceId, Literal(point['id'])))
            graph.add((place, RW.identityStatus, Literal(record['identity_status'])))
            graph.add((place, RW.hasLocation, location))
            graph.add((location, RDF.type, RW.GeographicLocation))
            graph.add((location, RW.latitude, Literal(str(point['latitude']), datatype=XSD.decimal)))
            graph.add((location, RW.longitude, Literal(str(point['longitude']), datatype=XSD.decimal)))
            graph.add((location, RW.coordinateStatus, Literal(record['coordinate_status'])))
            graph.add((location, RW.originalAcquisitionKnown, Literal(record['original_acquired_on'] is not None)))
            graph.add((location, RW.auditEvidenceAcquiredOn, Literal(record['audit_evidence_acquired_on'], datatype=XSD.date)))
            graph.add((location, RW.fromReferenceSnapshot, snapshot))
            graph.add((location, RDFS.comment, Literal(' '.join(record['limitations']), lang='en')))
            for key, predicate in (('original_acquired_on',RW.originalAcquiredOn), ('verified_on',RW.coordinateVerifiedOn)):
                if record[key] is not None:
                    graph.add((location, predicate, Literal(record[key], datatype=XSD.date)))
            for source in record['sources']:
                source_hash = hashlib.sha256(json.dumps(source,sort_keys=True,separators=(',',':')).encode()).hexdigest()
                source_uri = DATA['evidence:' + source_hash]
                graph.add((location, RW.hasCoordinateEvidence, source_uri))
                graph.add((source_uri, RDF.type, RW.CoordinateEvidence))
                for key, predicate, datatype in (('url',RW.sourceURL,XSD.anyURI), ('kind',RW.sourceKind,XSD.string),
                        ('access_result',RW.accessResult,XSD.string), ('accessed_on',RW.accessedOn,XSD.date),
                        ('source_published_on',RW.sourcePublishedOn,XSD.date)):
                    if source[key] is not None:
                        graph.add((source_uri, predicate, Literal(source[key], datatype=datatype)))
                if source['coordinates'] is not None:
                    for key, predicate in (('latitude',RW.comparisonLatitude), ('longitude',RW.comparisonLongitude)):
                        graph.add((source_uri, predicate, Literal(str(source['coordinates'][key]), datatype=XSD.decimal)))
    if include_examples:
        _examples(graph, references)
    return graph


def _examples(graph, references):
    listing, apartment, origin = EXAMPLE.listing01, EXAMPLE.apartment01, EXAMPLE.location01
    for subject, class_ in ((listing,RW.RentalListing), (apartment,RW.Apartment), (origin,RW.GeographicLocation)):
        graph.add((subject, RDF.type, class_))
        graph.add((subject, RW.isSynthetic, Literal(True)))
    graph.add((listing, RW.describesApartment, apartment))
    graph.add((listing, RW.monthlyRentAMD, Literal('200000', datatype=XSD.decimal)))
    graph.add((listing, RW.rentalScope, Literal('long_term_apartment')))
    graph.add((listing, RDFS.comment, Literal('Invented teaching example only; no WSE record, permission or technical verification is represented.')))
    graph.add((apartment, RW.locatedInDistrict, district_uri('kentron')))
    graph.add((apartment, RW.hasLocation, origin))
    graph.add((apartment, RW.areaSqm, Literal('60', datatype=XSD.decimal)))
    graph.add((apartment, RW.rooms, Literal(2, datatype=XSD.positiveInteger)))
    graph.add((apartment, RW.floor, Literal(0, datatype=XSD.nonNegativeInteger)))
    graph.add((apartment, RW.totalFloors, Literal(8, datatype=XSD.positiveInteger)))
    graph.add((apartment, RW.hasValueTier, DATA.UnassessedLocationTier))
    graph.add((origin, RW.latitude, Literal('40.18', datatype=XSD.decimal)))
    graph.add((origin, RW.longitude, Literal('44.52', datatype=XSD.decimal)))
    graph.add((origin, RW.coordinateStatus, Literal('synthetic')))
    for category, nearest_property in (('metro',RW.nearestMetro), ('universities',RW.nearestUniversity), ('city_center',None)):
        if not references[category]:
            continue
        distance, _, point = min((haversine_km(40.18,44.52,p['latitude'],p['longitude']),p['id'],p) for p in references[category])
        target = reference_uri(point['id'])
        observation = EXAMPLE['proximity:' + category]
        if nearest_property is not None:
            graph.add((apartment, nearest_property, target))
        graph.add((apartment, RW.hasProximityObservation, observation))
        graph.add((observation, RDF.type, RW.ProximityObservation))
        graph.add((observation, RW.isSynthetic, Literal(True)))
        graph.add((observation, RW.proximityTarget, target))
        graph.add((observation, RW.usesOriginLocation, origin))
        graph.add((observation, RW.usesTargetLocation, graph.value(target,RW.hasLocation)))
        graph.add((observation, RW.straightLineDistanceKm, Literal(format(distance,'.3f'), datatype=XSD.decimal)))
        graph.add((observation, RW.distanceMethod, Literal('straight_line_haversine')))
        graph.add((observation, RW.earthRadiusKm, Literal('6371.0', datatype=XSD.decimal)))
        graph.add((observation, RW.distanceRoundingDecimals, Literal(3, datatype=XSD.nonNegativeInteger)))
        graph.add((observation, RW.inputAccuracy, Literal('synthetic_origin_and_unverified_reference_target')))


def turtle_bytes(graph):
    """Stable Turtle: sorted absolute-IRI triples (N-Triples subset), no blank nodes."""
    if any(not isinstance(s,URIRef) or not isinstance(p,URIRef) or not isinstance(o,(URIRef,Literal)) for s,p,o in graph):
        raise ValueError('Deterministic serializer requires named resources')
    lines = [' '.join(term.n3() for term in triple) + ' .' for triple in graph]
    return ('# RentWise Yerevan ontology '+VERSION+'; generated deterministically; synthetic rental examples only.\n'
            + '\n'.join(sorted(lines)) + '\n').encode('utf-8')


def verify_artifact(path=ARTIFACT_PATH):
    expected = turtle_bytes(build_ontology())
    actual = Path(path).read_bytes()
    parsed = Graph().parse(data=actual, format='turtle')
    return dict(mode='report-only', ontology_version=VERSION, artifact_matches=actual==expected,
        triple_count=len(parsed), sha256=hashlib.sha256(actual).hexdigest(),
        database_accessed=False, real_listings_imported=False)
