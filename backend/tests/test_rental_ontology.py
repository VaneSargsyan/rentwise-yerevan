"""Ontology design tests: no databases, live network, real rental import or SPARQL."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF, RDFS, XSD

from backend.app.knowledge import rental_ontology as ontology
from backend.app.datasets.geography import load_references
from backend.app.ingestion.districts import DISTRICTS
from scripts.verify_rental_ontology import main

RW,DATA,EXAMPLE=ontology.RW,ontology.DATA,ontology.EXAMPLE


class TestRentalOntology(unittest.TestCase):
    def setUp(self):
        self.graph=ontology.build_ontology()

    def test_required_classes_and_version(self):
        for name in ('RentalListing','Apartment','AdministrativeDistrict','MetroStation','University','CityCenter','GeographicLocation','ValueTier'):
            self.assertIn((RW[name],RDF.type,OWL.Class),self.graph)
        self.assertIn((ontology.ONTOLOGY,RDF.type,OWL.Ontology),self.graph)
        self.assertIn((ontology.ONTOLOGY,OWL.versionIRI,ontology.VERSION_IRI),self.graph)
        self.assertEqual(str(self.graph.value(ontology.ONTOLOGY,OWL.versionInfo)),'0.1.0')
        self.assertIn((RW.RentalListing,OWL.disjointWith,RW.Apartment),self.graph)

    def test_domains_and_ranges(self):
        for name,(domain,range_,_) in ontology.OBJECT_PROPERTIES.items():
            self.assertIn((RW[name],RDF.type,OWL.ObjectProperty),self.graph)
            self.assertEqual(list(self.graph.objects(RW[name],RDFS.domain)),[RW[domain]])
            self.assertEqual(list(self.graph.objects(RW[name],RDFS.range)),[RW[range_]])
        for name,(domain,range_,_) in ontology.DATATYPE_PROPERTIES.items():
            self.assertIn((RW[name],RDF.type,OWL.DatatypeProperty),self.graph)
            self.assertEqual(self.graph.value(RW[name],RDFS.domain),RW[domain])
            self.assertEqual(self.graph.value(RW[name],RDFS.range),range_)

        # Every used project predicate must be declared, not just dictionary keys.
        for predicate in set(self.graph.predicates()):
            if str(predicate).startswith(str(RW)):
                self.assertTrue(any((predicate,RDF.type,kind) in self.graph for kind in
                    (OWL.ObjectProperty,OWL.DatatypeProperty,OWL.AnnotationProperty)),str(predicate))
        for name,(_,datatype,_) in ontology.DATATYPE_PROPERTIES.items():
            for value in self.graph.objects(None,RW[name]):
                self.assertIsInstance(value,Literal)
                self.assertEqual(value.datatype or XSD.string,datatype)
        self.assertEqual(int(self.graph.value(EXAMPLE.apartment01,RW.floor)),0)

    def test_all_twelve_districts_stable_and_no_centroids(self):
        districts=set(self.graph.subjects(RDF.type,RW.AdministrativeDistrict))
        self.assertEqual(len(districts),12)
        self.assertEqual({str(self.graph.value(d,RDFS.label)) for d in districts},set(DISTRICTS.values()))
        expected={ontology.district_uri(slug) for slug in ontology.DISTRICT_SLUGS}
        self.assertEqual(districts,expected)
        self.assertTrue(all(not list(self.graph.objects(d,RW.hasLocation)) for d in districts))

    def test_synthetic_listing_and_apartment_separate(self):
        listings=list(self.graph.subjects(RDF.type,RW.RentalListing))
        self.assertEqual(listings,[EXAMPLE.listing01])
        self.assertEqual(self.graph.value(listings[0],RW.describesApartment),EXAMPLE.apartment01)
        self.assertEqual(self.graph.value(EXAMPLE.apartment01,RW.locatedInDistrict),ontology.district_uri('kentron'))
        self.assertEqual(self.graph.value(EXAMPLE.apartment01,RW.hasLocation),EXAMPLE.location01)
        for resource in listings+list(self.graph.subjects(RDF.type,RW.Apartment)):
            self.assertTrue(self.graph.value(resource,RW.isSynthetic).toPython())
            self.assertTrue(str(resource).startswith(str(EXAMPLE)))
        text=ontology.turtle_bytes(self.graph).decode()
        self.assertNotIn('private-evidence:',text)
        self.assertFalse(any(str(s).startswith('wse:') for s in self.graph.all_nodes() if isinstance(s,URIRef)))

    def test_value_tiers_not_market_thresholds(self):
        tiers=set(self.graph.subjects(RDF.type,RW.ValueTier))
        self.assertEqual(len(tiers),4)
        for tier in tiers:
            self.assertTrue(self.graph.value(tier,RW.hypothesisOnly).toPython())
            self.assertEqual(str(self.graph.value(tier,RW.marketCalibrationStatus)),'not_calibrated')
        self.assertEqual(self.graph.value(EXAMPLE.apartment01,RW.hasValueTier),DATA.UnassessedLocationTier)
        self.assertFalse(any('threshold' in str(p).lower() or 'fairrent' in str(p).lower() for _,p,_ in self.graph))

    def test_proximity_distinct_from_travel_distance(self):
        observations=list(self.graph.subjects(RDF.type,RW.ProximityObservation))
        self.assertEqual(len(observations),3)
        for observation in observations:
            self.assertEqual(str(self.graph.value(observation,RW.distanceMethod)),'straight_line_haversine')
            self.assertIsNotNone(self.graph.value(observation,RW.proximityTarget))
            self.assertIsNotNone(self.graph.value(observation,RW.usesTargetLocation))
            self.assertGreaterEqual(float(self.graph.value(observation,RW.straightLineDistanceKm)),0)
            self.assertTrue(self.graph.value(observation,RW.isSynthetic).toPython())
        self.assertFalse(list(self.graph.triples((None,RW.travelDistanceKm,None))))
        self.assertFalse(list(self.graph.triples((RW.nearestMetro,RDFS.subPropertyOf,RW.nearbyAmenity))))

    def test_all_34_references_unverified_identity_separate(self):
        places=list(self.graph.subjects(RW.localReferenceId,None))
        self.assertEqual(len(places),34)
        confirmed=0
        for place in places:
            location=self.graph.value(place,RW.hasLocation)
            self.assertEqual(str(self.graph.value(location,RW.coordinateStatus)),'unverified')
            self.assertIsNotNone(self.graph.value(location,RW.fromReferenceSnapshot))
            self.assertFalse(self.graph.value(location,RW.originalAcquisitionKnown).toPython())
            self.assertIsNone(self.graph.value(location,RW.coordinateVerifiedOn))
            self.assertIsNone(self.graph.value(location,RW.originalAcquiredOn))
            confirmed+=str(self.graph.value(place,RW.identityStatus))=='confirmed'
        self.assertEqual(confirmed,12)
        self.assertEqual(len(list(self.graph.subjects(RDF.type,RW.MetroStation))),10)
        self.assertEqual(len(list(self.graph.subjects(RDF.type,RW.University))),23)
        self.assertEqual(len(list(self.graph.subjects(RDF.type,RW.CityCenter))),1)

    def test_reference_coordinates_and_ids_unchanged(self):
        references,_=load_references()
        for points in references.values():
            for point in points:
                place=ontology.reference_uri(point['id'])
                self.assertEqual(str(self.graph.value(place,RW.localReferenceId)),point['id'])
                self.assertEqual(str(self.graph.value(place,RDFS.label)),point['name'])
                location=self.graph.value(place,RW.hasLocation)
                self.assertEqual(float(self.graph.value(location,RW.latitude)),point['latitude'])
                self.assertEqual(float(self.graph.value(location,RW.longitude)),point['longitude'])

    def test_reference_provenance_and_comparisons(self):
        snapshots=list(self.graph.subjects(RDF.type,RW.ReferenceSnapshot))
        self.assertEqual(len(snapshots),1)
        self.assertEqual(str(self.graph.value(snapshots[0],RW.referenceSHA256)),hashlib.sha256(ontology.REFERENCE_PATH.read_bytes()).hexdigest())
        evidence=list(self.graph.subjects(RDF.type,RW.CoordinateEvidence))
        self.assertTrue(evidence)
        for item in evidence:
            self.assertIsNotNone(self.graph.value(item,RW.sourceURL))
            self.assertIsNotNone(self.graph.value(item,RW.accessedOn))
            self.assertIsNotNone(self.graph.value(item,RW.accessResult))
        self.assertEqual(len(list(self.graph.triples((None,RW.comparisonLatitude,None)))),4)
        self.assertFalse(list(self.graph.triples((None,OWL.sameAs,None))))

    def test_serialization_roundtrip_and_artifact(self):
        content=ontology.turtle_bytes(self.graph)
        parsed=Graph().parse(data=content,format='turtle')
        self.assertEqual(set(parsed),set(self.graph))
        self.assertEqual(content,ontology.ARTIFACT_PATH.read_bytes())
        self.assertTrue(ontology.verify_artifact()['artifact_matches'])

    def test_determinism_order_and_new_process(self):
        self.assertEqual(ontology.turtle_bytes(self.graph),ontology.turtle_bytes(ontology.build_ontology()))
        reversed_graph=Graph()
        for triple in reversed(list(self.graph)):
            reversed_graph.add(triple)
        self.assertEqual(ontology.turtle_bytes(reversed_graph),ontology.turtle_bytes(self.graph))
        command=[sys.executable,'-B','-c','from backend.app.knowledge.rental_ontology import build_ontology,turtle_bytes; import hashlib; print(hashlib.sha256(turtle_bytes(build_ontology())).hexdigest())']
        hashes=[]
        import os
        for seed in ('1','2'):
            hashes.append(subprocess.check_output(command,env=dict(os.environ,PYTHONHASHSEED=seed),text=True).strip())
        self.assertEqual(hashes[0],hashes[1])

    def test_no_database_network_queries_or_import_io(self):
        with patch('sqlite3.connect',side_effect=AssertionError('No database')), patch('socket.create_connection',side_effect=AssertionError('No network')), patch.object(Graph,'query',side_effect=AssertionError('No SPARQL')):
            self.assertEqual(len(ontology.build_ontology()),len(self.graph))
        import importlib
        with patch.object(Path,'read_bytes',side_effect=AssertionError('No import reads')), patch('sqlite3.connect',side_effect=AssertionError('No database')):
            importlib.reload(ontology)

    def test_no_examples_mode_and_invalid_audit_refused(self):
        graph=ontology.build_ontology(include_examples=False)
        self.assertFalse(list(graph.subjects(RDF.type,RW.RentalListing)))
        self.assertEqual(len(list(graph.subjects(RW.localReferenceId,None))),34)
        from backend.tests import test_reference_audit as audit_tests
        fixture=audit_tests.TestReferenceAudit()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.manifest['records'].pop()
        fixture.write()
        with self.assertRaises(ValueError):
            ontology.build_ontology(reference_path=fixture.path,audit_path=fixture.audit_path)

    def test_cli_read_only_and_changed_artifact(self):
        before=ontology.ARTIFACT_PATH.read_bytes()
        output=io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main([]),0)
        self.assertTrue(json.loads(output.getvalue())['artifact_matches'])
        self.assertEqual(before,ontology.ARTIFACT_PATH.read_bytes())
        with tempfile.TemporaryDirectory() as directory:
            artifact=Path(directory)/'changed.ttl'
            artifact.write_bytes(before+b'\n')
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(['--artifact',str(artifact)]),2)


if __name__=='__main__':
    unittest.main()
