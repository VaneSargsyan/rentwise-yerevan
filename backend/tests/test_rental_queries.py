"""Read-only fixed SPARQL tests with synthetic rentals and public reference metadata."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, XSD

from backend.app.knowledge import rental_queries as queries
from backend.app.knowledge import rental_ontology as ontology
from scripts.query_rental_ontology import main

RW, DATA, EXAMPLE = ontology.RW, ontology.DATA, ontology.EXAMPLE


def values(report, column):
    return [row[column]['value'] if row[column] is not None else None for row in report['rows']]


class TestRentalQueries(unittest.TestCase):
    def setUp(self):
        self.graph = ontology.build_ontology()
        self.layer = queries.OntologyQueries(self.graph)

    def test_district_list_and_filters(self):
        report=self.layer.run('districts')
        self.assertEqual(report['row_count'],12)
        self.assertEqual(set(values(report,'slug')),set(ontology.DISTRICT_SLUGS))
        report=self.layer.run('apartments',district='kentron')
        self.assertEqual(values(report,'apartment'),[str(EXAMPLE.apartment01)])
        self.assertEqual(values(report,'floor'),['0'])
        self.assertEqual(self.layer.run('apartments',district='arabkir')['row_count'],0)
        self.assertEqual(self.layer.run('apartments',district='kentron',apartment='missing')['row_count'],0)

    def test_metro_nearest_not_nearby(self):
        report=self.layer.run('metro')
        self.assertEqual(report['row_count'],1)
        self.assertEqual(values(report,'relation'),[str(RW.nearestMetro)])
        self.assertEqual(self.layer.run('metro',relationship='nearby')['row_count'],0)
        self.assertEqual(self.layer.run('metro',relationship='nearest')['row_count'],1)
        self.assertNotIn('distance',report['columns'])
        target=self.graph.value(EXAMPLE.apartment01,RW.nearestMetro)
        self.graph.add((EXAMPLE.apartment01,RW.nearbyAmenity,target))
        layer=queries.OntologyQueries(self.graph)
        self.assertEqual(layer.run('metro')['row_count'],2)
        self.assertEqual(values(layer.run('metro',relationship='nearby'),'relation'),[str(RW.nearbyAmenity)])

    def test_university_relationship_and_reference_filters(self):
        report=self.layer.run('universities')
        self.assertEqual(report['row_count'],1)
        identity=values(report,'referenceId')[0]
        self.assertEqual(self.layer.run('universities',reference_id=identity)['row_count'],1)
        self.assertEqual(self.layer.run('universities',reference_id='osm:node:99999999')['row_count'],0)
        self.assertEqual(self.layer.run('universities',relationship='nearby')['row_count'],0)
        self.assertEqual(self.layer.run('metro',reference_id=identity)['row_count'],0)

    def test_distances_units_methods_and_uncertainty(self):
        report=self.layer.run('distances',apartment='apartment01')
        self.assertEqual(report['row_count'],3)
        self.assertEqual(set(values(report,'unit')),{'km'})
        self.assertEqual(set(values(report,'method')),{'straight_line_haversine'})
        self.assertEqual(set(values(report,'targetCoordinateStatus')),{'unverified'})
        self.assertEqual(set(values(report,'inputAccuracy')),{'synthetic_origin_and_unverified_reference_target'})
        self.assertEqual(set(values(report,'earthRadiusKm')),{'6371.0'})
        self.assertTrue(all(row['distance']['datatype']==str(XSD.decimal) for row in report['rows']))
        for row in report['rows']:
            target=row['target']['value']
            identity=str(self.graph.value(URIRef(target),RW.localReferenceId))
            self.assertEqual(self.layer.run('distances',reference_id=identity)['row_count'],1)

    def test_serialized_city_center_distance_requires_linked_property_and_target_locations(self):
        report = queries.OntologyQueries.from_artifact().run('distances', apartment='apartment01')
        rows = [row for row in report['rows'] if
                (URIRef(row['target']['value']), RDF.type, RW.CityCenter) in self.graph]
        self.assertEqual(len(rows), 1)
        target = URIRef(rows[0]['target']['value'])
        self.graph.remove((target, RW.hasLocation, None))
        self.assertEqual(queries.OntologyQueries(self.graph).run('distances')['row_count'], 2)
        self.graph.remove((EXAMPLE.apartment01, RW.hasLocation, None))
        self.assertEqual(queries.OntologyQueries(self.graph).run('distances')['row_count'], 0)

    def test_tiers_are_uncalibrated_assignments_and_definitions(self):
        assigned=self.layer.run('tiers')
        self.assertEqual(values(assigned,'tier'),[str(DATA.UnassessedLocationTier)])
        definitions=self.layer.run('tier-definitions')
        self.assertEqual(definitions['row_count'],4)
        self.assertEqual(set(values(definitions,'hypothesisOnly')),{'true'})
        self.assertEqual(set(values(definitions,'calibrationStatus')),{'not_calibrated'})
        self.assertEqual(self.layer.run('tiers',apartment='missing')['row_count'],0)
        self.assertFalse(assigned['production_valuation'])

    def test_all_34_coordinate_status_and_provenance(self):
        report=self.layer.run('coordinates')
        self.assertEqual(report['row_count'],34)
        self.assertEqual(set(values(report,'coordinateStatus')),{'unverified'})
        self.assertEqual(values(report,'identityStatus').count('confirmed'),12)
        self.assertEqual(set(values(report,'acquisitionKnown')),{'false'})
        self.assertTrue(all(row['verifiedOn'] is None and row['originalAcquiredOn'] is None for row in report['rows']))
        self.assertEqual(set(values(report,'structuralIntegrity')),{'passed'})
        self.assertTrue(all(row['referenceSHA256'] and row['auditSHA256'] for row in report['rows']))
        self.assertEqual(self.layer.run('coordinates',reference_id='local:metro:01')['row_count'],1)

    def test_evidence_comparisons_do_not_upgrade_status(self):
        report=self.layer.run('evidence')
        self.assertEqual(report['row_count'],38)
        comparisons=[row for row in report['rows'] if row['comparisonLatitude'] is not None]
        self.assertEqual(len(comparisons),4)
        self.assertEqual(set(values(report,'coordinateStatus')),{'unverified'})
        self.assertTrue(all(row['publishedOn'] is None for row in report['rows']))
        self.assertTrue(all(row['sourceURL'] and row['accessedOn'] for row in report['rows']))

    def test_missing_relationships_not_reconstructed(self):
        for property_ in (RW.nearestMetro,RW.nearestUniversity,RW.hasValueTier,RW.hasProximityObservation):
            self.graph.remove((EXAMPLE.apartment01,property_,None))
        layer=queries.OntologyQueries(self.graph)
        for name in ('metro','universities','tiers','distances'):
            self.assertEqual(layer.run(name)['rows'],[])
        self.assertEqual(layer.run('apartments',district='kentron')['row_count'],1)
        self.graph.remove((EXAMPLE.apartment01,RW.floor,None))
        self.assertIsNone(queries.OntologyQueries(self.graph).run('apartments',district='kentron')['rows'][0]['floor'])

    def test_safe_parameters_refuse_injection_and_arbitrary_queries(self):
        attacks=['kentron } UNION { ?s ?p ?o } #','"; SERVICE <https://example.invalid> {} #',
                 'DROP ALL','../../data','http://example.invalid/','apartment01> } SELECT * WHERE {?s ?p ?o}']
        before=set(self.graph)
        for attack in attacks:
            for operation,parameter in (('apartments','district'),('distances','apartment'),('coordinates','reference_id'),('metro','relationship')):
                with self.subTest(operation=operation,attack=attack):
                    with self.assertRaises(ValueError):
                        self.layer.run(operation,**{parameter:attack})
        with self.assertRaises(ValueError):
            self.layer.run('SELECT * WHERE {?s ?p ?o}')
        with self.assertRaises(ValueError):
            self.layer.run('districts',query='arbitrary')
        self.assertEqual(before,set(self.graph))

    def test_prepared_queries_and_bound_parameters(self):
        original=self.layer._graph.query
        with patch.object(self.layer._graph,'query',wraps=original) as call:
            self.layer.run('apartments',district='kentron')
        args,kwargs=call.call_args
        self.assertNotIsInstance(args[0],str)
        self.assertEqual(kwargs['initBindings']['district'],ontology.district_uri('kentron'))
        self.assertEqual(self.layer.run('coordinates',reference_id='local:unknown')['row_count'],0)

    def test_non_synthetic_rentals_refused(self):
        self.graph.add((URIRef('urn:external:real-listing'),RDF.type,RW.RentalListing))
        with self.assertRaises(ValueError):
            queries.OntologyQueries(self.graph)
        self.graph.remove((URIRef('urn:external:real-listing'),None,None))
        self.graph.remove((EXAMPLE.apartment01,RW.isSynthetic,None))
        with self.assertRaises(ValueError):
            queries.OntologyQueries(self.graph)

    def test_empty_synthetic_examples(self):
        layer=queries.OntologyQueries(ontology.build_ontology(include_examples=False))
        for name in ('metro','universities','tiers','distances'):
            self.assertEqual(layer.run(name)['row_count'],0)
        self.assertEqual(layer.run('apartments',district='kentron')['row_count'],0)
        self.assertEqual(layer.run('districts')['row_count'],12)
        self.assertEqual(layer.run('coordinates')['row_count'],34)

    def test_deterministic_order_graph_copy_and_processes(self):
        first=self.layer.demo()
        self.assertEqual(first,self.layer.demo())
        reverse=Graph()
        for triple in reversed(list(self.graph)):
            reverse.add(triple)
        self.assertEqual(first,queries.OntologyQueries(reverse).demo())
        self.graph.remove((EXAMPLE.apartment01,RW.locatedInDistrict,None))
        self.assertEqual(self.layer.run('apartments',district='kentron')['row_count'],1)
        command=[sys.executable,'-B','scripts/query_rental_ontology.py','demo']
        outputs=[subprocess.check_output(command,env=dict(os.environ,PYTHONHASHSEED=seed)) for seed in ('1','2')]
        self.assertEqual(outputs[0],outputs[1])

    def test_read_only_no_database_network_or_updates(self):
        before=set(self.graph)
        with patch('sqlite3.connect',side_effect=AssertionError('No database')),patch('socket.create_connection',side_effect=AssertionError('No network')),patch.object(Graph,'update',side_effect=AssertionError('No update')):
            self.layer.demo()
        self.assertEqual(before,set(self.graph))

    def test_artifact_integrity_and_no_writes(self):
        artifact=ontology.ARTIFACT_PATH
        original=artifact.read_bytes()
        report=queries.OntologyQueries.from_artifact().run('districts')
        self.assertEqual(report['row_count'],12)
        self.assertEqual(original,artifact.read_bytes())
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'changed.ttl'
            path.write_bytes(original+b'\n')
            with self.assertRaises(ValueError):
                queries.OntologyQueries.from_artifact(path)
        self.assertEqual(hashlib.sha256(original).hexdigest(),self.layer.run('districts')['graph_sha256'])

    def test_projection_privacy_no_raw_descriptions(self):
        self.graph.add((EXAMPLE.listing01,URIRef('urn:private:description'),Literal('PRIVATE_SENTINEL')))
        self.graph.add((EXAMPLE.listing01,URIRef('urn:private:phone'),Literal('+374 PRIVATE_SENTINEL')))
        layer=queries.OntologyQueries(self.graph)
        text=json.dumps(layer.demo(),ensure_ascii=False)
        self.assertNotIn('PRIVATE_SENTINEL',text)
        self.assertNotIn('private-evidence:',text)

    def test_cli_demonstration_and_safe_errors(self):
        output=io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(['districts']),0)
        self.assertEqual(json.loads(output.getvalue())['row_count'],12)
        error=io.StringIO()
        with redirect_stderr(error):
            self.assertEqual(main(['apartments','--district','PRIVATE_SENTINEL']),1)
        self.assertNotIn('PRIVATE_SENTINEL',error.getvalue())
        self.assertNotIn('PRIVATE_SENTINEL',output.getvalue())

    def test_import_performs_no_file_or_database_io(self):
        import importlib
        with patch.object(Path,'read_bytes',side_effect=AssertionError('No import reads')),patch('sqlite3.connect',side_effect=AssertionError('No database')):
            importlib.reload(queries)


if __name__=='__main__':
    unittest.main()
