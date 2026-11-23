"""Fixed read-only SPARQL over the synthetic ontology; no arbitrary query API."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF, RDFS, XSD
from rdflib.plugins.sparql import prepareQuery
from rdflib.plugins.stores.memory import Memory

from .rental_ontology import (
    RW, DATA, EXAMPLE, ONTOLOGY, VERSION, VERSION_IRI, ARTIFACT_PATH,
    DISTRICT_SLUGS, build_ontology, turtle_bytes, district_uri, reference_uri,
)

QUERY_VERSION = '2'
QUERIES = {
    'districts': '''
        SELECT DISTINCT ?district ?slug ?label WHERE {
          ?district a rw:AdministrativeDistrict; rw:districtSlug ?slug; rdfs:label ?label .
        } ORDER BY STR(?slug) STR(?district) STR(?label)
    ''',
    'apartments': '''
        SELECT DISTINCT ?listing ?apartment ?district ?districtLabel ?areaSqm ?rooms ?floor ?monthlyRentAMD WHERE {
          ?listing a rw:RentalListing; rw:isSynthetic true; rw:describesApartment ?apartment .
          ?apartment a rw:Apartment; rw:isSynthetic true; rw:locatedInDistrict ?district .
          ?district a rw:AdministrativeDistrict; rdfs:label ?districtLabel .
          OPTIONAL { ?apartment rw:areaSqm ?areaSqm }
          OPTIONAL { ?apartment rw:rooms ?rooms }
          OPTIONAL { ?apartment rw:floor ?floor }
          OPTIONAL { ?listing rw:monthlyRentAMD ?monthlyRentAMD }
        } ORDER BY STR(?district) STR(?apartment) STR(?listing)
    ''',
    'metro': '''
        SELECT DISTINCT ?listing ?apartment ?relation ?amenity ?referenceId ?name WHERE {
          ?listing a rw:RentalListing; rw:isSynthetic true; rw:describesApartment ?apartment .
          ?apartment a rw:Apartment; rw:isSynthetic true; ?relation ?amenity .
          VALUES ?relation { rw:nearestMetro rw:nearbyAmenity }
          ?amenity a rw:MetroStation; rw:localReferenceId ?referenceId; rdfs:label ?name .
        } ORDER BY STR(?apartment) STR(?relation) STR(?amenity)
    ''',
    'universities': '''
        SELECT DISTINCT ?listing ?apartment ?relation ?amenity ?referenceId ?name WHERE {
          ?listing a rw:RentalListing; rw:isSynthetic true; rw:describesApartment ?apartment .
          ?apartment a rw:Apartment; rw:isSynthetic true; ?relation ?amenity .
          VALUES ?relation { rw:nearestUniversity rw:nearbyAmenity }
          ?amenity a rw:University; rw:localReferenceId ?referenceId; rdfs:label ?name .
        } ORDER BY STR(?apartment) STR(?relation) STR(?amenity)
    ''',
    'distances': '''
        SELECT DISTINCT ?apartment ?observation ?target ?targetName ?origin ?targetLocation
          ?distance ?unit ?method ?earthRadiusKm ?roundingDecimals ?inputAccuracy ?targetCoordinateStatus WHERE {
          ?listing a rw:RentalListing; rw:isSynthetic true; rw:describesApartment ?apartment .
          ?apartment a rw:Apartment; rw:isSynthetic true; rw:hasLocation ?origin;
            rw:hasProximityObservation ?observation .
          ?observation a rw:ProximityObservation; rw:isSynthetic true;
            rw:proximityTarget ?target; rw:usesOriginLocation ?origin; rw:usesTargetLocation ?targetLocation;
            rw:straightLineDistanceKm ?distance; rw:distanceMethod ?method .
          ?origin a rw:GeographicLocation; rw:coordinateStatus "synthetic" .
          ?target rw:hasLocation ?targetLocation .
          ?targetLocation a rw:GeographicLocation .
          BIND("km" AS ?unit)
          OPTIONAL { ?target rdfs:label ?targetName }
          OPTIONAL { ?targetLocation rw:coordinateStatus ?targetCoordinateStatus }
          OPTIONAL { ?observation rw:earthRadiusKm ?earthRadiusKm }
          OPTIONAL { ?observation rw:distanceRoundingDecimals ?roundingDecimals }
          OPTIONAL { ?observation rw:inputAccuracy ?inputAccuracy }
        } ORDER BY STR(?apartment) STR(?target) STR(?observation)
    ''',
    'tiers': '''
        SELECT DISTINCT ?apartment ?tier ?label ?hypothesisOnly ?calibrationStatus WHERE {
          ?listing a rw:RentalListing; rw:isSynthetic true; rw:describesApartment ?apartment .
          ?apartment a rw:Apartment; rw:isSynthetic true; rw:hasValueTier ?tier .
          ?tier a rw:ValueTier; rdfs:label ?label; rw:hypothesisOnly ?hypothesisOnly;
            rw:marketCalibrationStatus ?calibrationStatus .
        } ORDER BY STR(?apartment) STR(?tier)
    ''',
    'tier-definitions': """
        SELECT DISTINCT ?tier ?label ?hypothesisOnly ?calibrationStatus WHERE {
          ?tier a rw:ValueTier; rdfs:label ?label; rw:hypothesisOnly ?hypothesisOnly;
            rw:marketCalibrationStatus ?calibrationStatus .
        } ORDER BY STR(?tier)
    """,
    'coordinates': '''
        SELECT DISTINCT ?place ?referenceId ?name ?location ?latitude ?longitude ?coordinateStatus
          ?identityStatus ?acquisitionKnown ?originalAcquiredOn ?verifiedOn ?evidenceAcquiredOn
          ?snapshot ?referenceSHA256 ?auditSHA256 ?auditDate ?structuralIntegrity WHERE {
          ?place rw:localReferenceId ?referenceId; rdfs:label ?name; rw:hasLocation ?location;
            rw:identityStatus ?identityStatus .
          ?location a rw:GeographicLocation; rw:latitude ?latitude; rw:longitude ?longitude;
            rw:coordinateStatus ?coordinateStatus; rw:originalAcquisitionKnown ?acquisitionKnown;
            rw:auditEvidenceAcquiredOn ?evidenceAcquiredOn; rw:fromReferenceSnapshot ?snapshot .
          ?snapshot a rw:ReferenceSnapshot; rw:referenceSHA256 ?referenceSHA256; rw:auditSHA256 ?auditSHA256;
            rw:auditDate ?auditDate; rw:structuralIntegrity ?structuralIntegrity .
          OPTIONAL { ?location rw:originalAcquiredOn ?originalAcquiredOn }
          OPTIONAL { ?location rw:coordinateVerifiedOn ?verifiedOn }
        } ORDER BY STR(?place) STR(?location)
    ''',
    'evidence': '''
        SELECT DISTINCT ?place ?referenceId ?location ?coordinateStatus ?evidence ?sourceURL ?sourceKind
          ?accessResult ?accessedOn ?publishedOn ?comparisonLatitude ?comparisonLongitude WHERE {
          ?place rw:localReferenceId ?referenceId; rw:hasLocation ?location .
          ?location rw:coordinateStatus ?coordinateStatus; rw:hasCoordinateEvidence ?evidence .
          ?evidence a rw:CoordinateEvidence; rw:sourceURL ?sourceURL; rw:sourceKind ?sourceKind;
            rw:accessResult ?accessResult; rw:accessedOn ?accessedOn .
          OPTIONAL { ?evidence rw:sourcePublishedOn ?publishedOn }
          OPTIONAL { ?evidence rw:comparisonLatitude ?comparisonLatitude }
          OPTIONAL { ?evidence rw:comparisonLongitude ?comparisonLongitude }
        } ORDER BY STR(?place) STR(?evidence)
    ''',
}
PARAMETERS = {
    'districts': set(), 'apartments': {'district', 'apartment'},
    'metro': {'apartment', 'reference_id', 'relationship'},
    'universities': {'apartment', 'reference_id', 'relationship'},
    'distances': {'apartment', 'reference_id'}, 'tiers': {'apartment'},
    'coordinates': {'reference_id'}, 'evidence': {'reference_id'}, 'tier-definitions': set(),
}
INTERPRETATIONS = {
    'districts': 'Project district identifiers; no district boundaries or centroids are inferred.',
    'apartments': 'Explicit district membership of synthetic rental examples only.',
    'metro': 'Explicit nearestMetro/nearbyAmenity assertions only; nearest is not necessarily nearby and no distance is inferred.',
    'universities': 'Explicit nearestUniversity/nearbyAmenity assertions only; no campus completeness or travel access is inferred.',
    'distances': 'Stored straight-line kilometer calculations, not recomputed, surveyed, walking, driving or transit distances.',
    'tiers': 'Explicit assignments of uncalibrated hypotheses; no verified fair-price assessment or automatic classification.',
    'tier-definitions': 'Vocabulary of uncalibrated, non-ordinal research hypotheses; not empirical rent bands or apartment assignments.',
    'coordinates': 'Identity and structural integrity are separate from coordinate verification; unknown dates remain null.',
    'evidence': 'Source access and numeric comparisons are evidence metadata, not independent coordinate verification.',
}


@lru_cache(maxsize=len(QUERIES))
def _prepared(name):
    return prepareQuery(QUERIES[name], initNs={'rw': RW, 'rdf': RDF, 'rdfs': RDFS, 'xsd': XSD})


def _bindings(operation, parameters):
    if not isinstance(parameters, dict) or set(parameters) - PARAMETERS[operation]:
        raise ValueError('Unknown query parameters')
    if operation == 'apartments' and 'district' not in parameters:
        raise ValueError('Explicit district slug required')
    bindings = {}
    if 'district' in parameters:
        value = parameters['district']
        if not isinstance(value, str) or value not in DISTRICT_SLUGS:
            raise ValueError('Unknown district slug')
        bindings['district'] = district_uri(value)
    if 'apartment' in parameters:
        value = parameters['apartment']
        if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,79}', value):
            raise ValueError('Synthetic apartment identifier required')
        bindings['apartment'] = EXAMPLE[value]
    if 'reference_id' in parameters:
        value = parameters['reference_id']
        if not isinstance(value, str) or not re.fullmatch(r'(?:osm:(?:node|way|relation):[1-9][0-9]*|local:[a-z0-9:-]+)', value):
            raise ValueError('Public reference identifier required')
        variable = {'metro': 'amenity', 'universities': 'amenity', 'distances': 'target',
                    'coordinates': 'place', 'evidence': 'place'}[operation]
        bindings[variable] = reference_uri(value)
    if 'relationship' in parameters:
        value = parameters['relationship']
        if value not in ('nearest', 'nearby') or not isinstance(value, str):
            raise ValueError('Relationship must be nearest or nearby')
        bindings['relation'] = RW.nearbyAmenity if value == 'nearby' else (RW.nearestMetro if operation == 'metro' else RW.nearestUniversity)
    return bindings


class OntologyQueries:
    """An owned in-memory snapshot, restricted to synthetic rental resources.

    The default factory verifies the exact existing ontology artifact against its
    audited builder. Passing a graph is for controlled synthetic fixtures only.
    """

    def __init__(self, graph):
        if not isinstance(graph, Graph) or not isinstance(graph.store, Memory):
            raise ValueError('An in-memory RDFLib graph is required')
        if (ONTOLOGY, OWL.versionIRI, VERSION_IRI) not in graph:
            raise ValueError('Unsupported ontology version')
        for class_ in (RW.RentalListing, RW.Apartment, RW.ProximityObservation):
            for resource in graph.subjects(RDF.type, class_):
                if (not isinstance(resource, URIRef) or not str(resource).startswith(str(EXAMPLE))
                        or (resource, RW.isSynthetic, Literal(True)) not in graph):
                    raise ValueError('Only marked synthetic rental resources are supported')
        self._graph = Graph()
        for triple in graph:
            self._graph.add(triple)
        self._sha256 = hashlib.sha256(turtle_bytes(self._graph)).hexdigest()

    @classmethod
    def from_artifact(cls, path=ARTIFACT_PATH):
        actual = Path(path).read_bytes()
        expected = turtle_bytes(build_ontology())
        if actual != expected:
            raise ValueError('Ontology artifact is stale or incompatible')
        return cls(Graph().parse(data=actual, format='turtle'))

    def run(self, operation, **parameters):
        if not isinstance(operation, str) or operation not in QUERIES:
            raise ValueError('Unknown fixed query operation')
        bindings = _bindings(operation, parameters)
        result = self._graph.query(_prepared(operation), initBindings=bindings)
        rows = [{str(column): _term(row[column]) for column in result.vars} for row in result]
        rows.sort(key=lambda row: json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(',', ':')))
        return dict(mode='read-only', query_version=QUERY_VERSION, ontology_version=VERSION,
            operation=operation, parameters=dict(sorted(parameters.items())), graph_sha256=self._sha256,
            columns=[str(column) for column in result.vars], row_count=len(rows), rows=rows,
            interpretation=INTERPRETATIONS[operation], synthetic_rental_examples_only=True,
            database_accessed=False, network_accessed=False, graph_modified=False, production_valuation=False)

    def demo(self):
        return {name: self.run(name, **({'district': 'kentron'} if name == 'apartments' else {}))
                for name in sorted(QUERIES)}


def _term(value):
    if value is None:
        return None
    if isinstance(value, URIRef):
        return {'type': 'uri', 'value': str(value)}
    if isinstance(value, Literal):
        return dict(type='literal', value=str(value), datatype=str(value.datatype) if value.datatype else None,
                    language=value.language)
    raise ValueError('Only named resources and literals are projected')
