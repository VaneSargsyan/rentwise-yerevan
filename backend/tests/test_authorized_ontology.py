"""Authorized RDF integration: synthetic permission metadata and temporary SQLite only."""
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import pandas as pd
from rdflib import Graph, Literal
from rdflib.namespace import RDF
from rdflib.plugins.sparql import prepareQuery

from backend.tests import test_phase2_extraction as extraction_tests
from backend.tests import test_reference_audit as audit_tests
from backend.tests.test_observation_verification import ROW, TIME
from backend.tests.test_source_permissions import GRANT
from backend.app.knowledge import authorized_ontology as bridge
from backend.app.knowledge import rental_ontology as ontology
from backend.app.knowledge import rental_queries
from backend.app.db.permission_repository import manage_permission
from backend.app.db.observation_repository import manage_observation
from backend.app.db.feature_authorization_repository import authorize_features
from backend.app.db.ingestion_repository import commit_ingestion
from backend.app.ingestion.wse_pipeline import process_properties
from scripts.preview_authorized_ontology import main

RW, BR = bridge.RW, bridge.BR


class TestAuthorizedOntology(unittest.TestCase):
    sql = extraction_tests.TestPhase2Extraction.sql
    dump = extraction_tests.TestPhase2Extraction.dump
    capture_now = extraction_tests.TestPhase2Extraction.capture_now

    def setUp(self):
        extraction_tests.TestPhase2Extraction.setUp(self)

    def build(self, **changes):
        return bridge.build_authorized_ontology(self.path, **dict(self.extract_request, **changes))

    def enriched(self):
        return bridge.geographic_dataset(self.path, **self.extract_request)

    def test_exact_provenance_and_original_artifact_unchanged(self):
        before = ontology.ARTIFACT_PATH.read_bytes()
        graph, report = self.build()
        observation = bridge.observation_uri('o1')
        self.assertEqual(set(graph.subjects(RDF.type, RW.RentalListing)), {observation})
        apartment = graph.value(observation, RW.describesApartment)
        self.assertEqual(apartment, bridge.apartment_uri('wse:1'))
        self.assertEqual(str(graph.value(observation, BR.observationId)), 'o1')
        self.assertEqual(str(graph.value(graph.value(observation, BR.inRun), BR.runId)), self.run)
        self.assertEqual(str(graph.value(graph.value(observation, BR.authorizedBy), BR.authorizationId)), 'build1')
        decision = graph.value(observation, BR.technicallyVerifiedBy)
        self.assertEqual(str(graph.value(decision, BR.verificationId)), 'v1')
        self.assertEqual(graph.value(decision, BR.verificationObservation), observation)
        self.assertEqual(graph.value(decision, BR.verifiedMaterialSHA256), graph.value(observation, BR.materialSHA256))
        self.assertEqual(int(graph.value(apartment, RW.floor)), 3)
        self.assertEqual(graph.value(apartment, RW.locatedInDistrict), ontology.district_uri('arabkir'))
        self.assertFalse(list(graph.triples((observation, RW.isSynthetic, None))))
        self.assertEqual(report['authorized_observation_count'], 1)
        self.assertEqual(before, ontology.ARTIFACT_PATH.read_bytes())
        self.assertTrue(ontology.verify_artifact()['artifact_matches'])

    def test_authorization_boundaries_and_empty_graphs(self):
        for changes in (dict(authorization_id='missing'), dict(ingestion_run_id='wrong'), dict(purpose='ml_training'),
                        dict(noncommercial=False), dict(excludes_personal_data=False)):
            graph, report = self.build(**changes)
            self.assertEqual(report['outcome'], 'denied')
            self.assertEqual(report['authorized_observation_count'], 0)
            self.assertFalse(list(graph.subjects(RDF.type, RW.RentalListing)))
            self.assertFalse(list(graph.subjects(RDF.type, BR.FeatureBuildAuthorization)))
            self.assertEqual(len(list(graph.subjects(RW.localReferenceId, None))), 34)

    def test_permission_withdrawal_and_explicit_evaluation_time(self):
        manage_permission(self.path, 'event', dict(id='withdraw', grant_id='g1', event_type='withdrawn',
            effective_at=TIME, recorded_at=TIME, actor='synthetic'), commit=True)
        graph, report = self.build()
        self.assertIn('permission_withdrawn', report['reason_codes'])
        self.assertFalse(list(graph.subjects(RDF.type, RW.RentalListing)))
        self.assertFalse(report['production_valuation'])

    def test_ambiguous_replaced_and_expired_grants(self):
        manage_permission(self.path, 'grant', dict(GRANT, id='g2', expires_at='2099-01-01T00:00:00Z'), commit=True)
        self.assertEqual(self.build()[1]['outcome'], 'denied')
        manage_permission(self.path, 'event', dict(id='replace', grant_id='g1', event_type='superseded',
            replacement_grant_id='g2', effective_at=TIME, recorded_at=TIME, actor='synthetic'), commit=True)
        self.assertEqual(self.build()[1]['outcome'], 'denied')
        authorize_features(self.path, dict(self.request, id='build2'), commit=True)
        self.assertEqual(self.build(authorization_id='build2')[1]['outcome'], 'ready')
        graph, report = self.build(authorization_id='build2', evaluated_at='2099-01-01T00:00:00Z')
        self.assertIn('permission_expired', report['reason_codes'])
        self.assertFalse(list(graph.subjects(RDF.type, RW.RentalListing)))

    def test_missing_current_verification_cannot_reuse_new_decision(self):
        manage_observation(self.path, 'verify', dict(self.verify, id='v2', supersedes_id='v1'), commit=True)
        graph, report = self.build()
        self.assertEqual(report['authorized_observation_count'], 0)
        self.assertEqual(report['excluded_reason_counts']['membership_not_currently_eligible'], 1)
        self.assertFalse(list(graph.subjects(RDF.type, BR.TechnicalVerification)))

    def test_changed_material_and_rejected_records(self):
        self.sql('UPDATE listings SET area_sqm=65')
        graph, report = self.build()
        self.assertEqual(report['outcome'], 'denied')
        self.assertFalse(list(graph.subjects(RDF.type, RW.Apartment)))
        self.sql('UPDATE listings SET area_sqm=60')
        self.sql("INSERT INTO listing_review_items(run_id,source_id,outcome,sanitized_record_json,reasons_json,related_ids_json) VALUES (?, '1', 'quarantined', '{}','[]','[]')", (self.run,))
        self.assertEqual(self.build()[1]['outcome'], 'denied')

    def test_only_exact_authorization_subset(self):
        result = process_properties([ROW, dict(ROW, id=2, district='Кентрон', latitude=40.18)], observed_at=TIME)
        run = commit_ingestion(result, self.path)
        at = self.sql('SELECT completed_at FROM ingestion_runs WHERE id=?', (run,))[0][0]
        for i in (1, 2):
            manage_observation(self.path, 'capture', dict(id='new'+str(i), listing_id='wse:'+str(i), ingestion_run_id=run, run_items=result.items), commit=True)
        manage_observation(self.path, 'verify', dict(self.verify, id='newv1', observation_id='new1', decided_at=at), commit=True)
        authorize_features(self.path, dict(self.request, id='subset', ingestion_run_id=run, evaluated_at=at), commit=True)
        manage_observation(self.path, 'verify', dict(self.verify, id='newv2', observation_id='new2', decided_at=at), commit=True)
        graph, report = self.build(authorization_id='subset', ingestion_run_id=run, evaluated_at=at)
        self.assertEqual(set(graph.subjects(RDF.type, RW.RentalListing)), {bridge.observation_uri('new1')})
        self.assertEqual(report['authorized_observation_count'], 1)
        self.assertEqual(report['excluded_reason_counts']['not_in_authorization'], 1)
        self.assertEqual(self.build(evaluated_at='2099-01-01T00:00:00Z')[1]['outcome'], 'denied')

    def test_repeated_run_requires_its_own_observation_and_authorization(self):
        result = process_properties([dict(ROW, area=65)], observed_at='2026-11-02T00:00:00Z')
        run = commit_ingestion(result, self.path)
        self.assertEqual(self.build(evaluated_at='2099-01-01T00:00:00Z')[1]['outcome'], 'denied')
        at = self.sql('SELECT completed_at FROM ingestion_runs WHERE id=?', (run,))[0][0]
        manage_observation(self.path, 'capture', dict(self.capture, id='o2', ingestion_run_id=run, run_items=result.items), commit=True)
        manage_observation(self.path, 'verify', dict(self.verify, id='v2', observation_id='o2', decided_at=at), commit=True)
        self.assertEqual(self.build(ingestion_run_id=run, evaluated_at=at)[1]['outcome'], 'denied')
        authorize_features(self.path, dict(self.request, id='build2', ingestion_run_id=run, evaluated_at=at), commit=True)
        graph, report = self.build(ingestion_run_id=run, authorization_id='build2', evaluated_at=at)
        self.assertEqual(set(graph.subjects(RDF.type, RW.RentalListing)), {bridge.observation_uri('o2')})
        self.assertEqual(graph.value(bridge.observation_uri('o2'), RW.describesApartment), bridge.apartment_uri('wse:1'))
        self.assertEqual(report['outcome'], 'ready')

    def test_deterministic_rdf_and_process_cli(self):
        graph, report = self.build()
        graph2, report2 = self.build()
        self.assertEqual(report, report2)
        self.assertEqual(bridge.bridge_turtle_bytes(graph), bridge.bridge_turtle_bytes(graph2))
        parsed = Graph().parse(data=bridge.bridge_turtle_bytes(graph), format='turtle')
        self.assertEqual(set(parsed), set(graph))
        command = [sys.executable, '-B', 'scripts/preview_authorized_ontology.py', '--db', str(self.path),
            '--run-id', self.run, '--authorization-id', 'build1', '--purpose', 'statistical_analysis',
            '--evaluated-at', self.extract_request['evaluated_at'], '--noncommercial', '--exclude-personal-data']
        results = [subprocess.check_output(command, env=dict(os.environ, PYTHONHASHSEED=seed)) for seed in ('1','2')]
        self.assertEqual(results[0], results[1])

    def test_reference_status_distance_context_and_no_tiers(self):
        graph, report = self.build()
        self.assertEqual(report['reference_coordinate_status_counts'], {'unverified':34})
        for place in graph.subjects(RW.localReferenceId, None):
            self.assertEqual(str(graph.value(graph.value(place, RW.hasLocation), RW.coordinateStatus)), 'unverified')
        distances = list(graph.subjects(RDF.type, RW.ProximityObservation))
        self.assertEqual(len(distances), 3)
        for observation in distances:
            self.assertEqual(str(graph.value(observation, RW.distanceMethod)), 'straight_line_haversine')
            self.assertIsNotNone(graph.value(observation, RW.usesTargetLocation))
        self.assertFalse(list(graph.triples((None, RW.hasValueTier, None))))
        self.assertFalse(list(graph.triples((None, RW.nearbyAmenity, None))))
        self.assertFalse(list(graph.triples((None, RW.rentalScope, None))))

    def test_missing_coordinates_preserved_without_fabrication(self):
        frame, pipeline = self.enriched()
        frame['latitude'] = pd.NA
        frame['geographic_reason_codes'] = '["missing_apartment_coordinates"]'
        graph = ontology.build_ontology(include_examples=False)
        bridge._declarations(graph)
        counts = bridge._map_rows(graph, frame, pipeline, ontology.DATA['test-build'])
        observation = bridge.observation_uri('o1')
        apartment = graph.value(observation, RW.describesApartment)
        location = graph.value(apartment, RW.hasLocation)
        self.assertEqual(counts, {'missing_apartment_coordinates':1})
        self.assertIsNone(graph.value(location, RW.latitude))
        self.assertIsNone(graph.value(location, RW.longitude))
        self.assertFalse(list(graph.subjects(RDF.type, RW.ProximityObservation)))
        self.assertIsNone(graph.value(apartment, RW.nearestMetro))
        self.assertEqual(str(graph.value(observation, BR.geographicReasonCode)), 'missing_apartment_coordinates')

    def test_nullable_geographic_relationship_and_zero_distance(self):
        frame, pipeline = self.enriched()
        frame['nearest_metro_id'] = pd.NA
        frame['distance_to_nearest_metro_km'] = pd.NA
        frame['geographic_reason_codes'] = '["metro_reference_unavailable"]'
        frame['distance_to_city_center_km'] = 0.0
        graph = ontology.build_ontology(include_examples=False)
        bridge._declarations(graph)
        counts = bridge._map_rows(graph, frame, pipeline, ontology.DATA['test-build'])
        apartment = bridge.apartment_uri('wse:1')
        self.assertIsNone(graph.value(apartment, RW.nearestMetro))
        self.assertIsNotNone(graph.value(apartment, RW.nearestUniversity))
        self.assertEqual(counts, {'metro_reference_unavailable':1})
        self.assertIn(Literal('0', datatype=ontology.XSD.decimal), list(graph.objects(None, RW.straightLineDistanceKm)))

    def test_privacy_mutable_text_not_read_or_reported(self):
        self.sql("UPDATE listings SET condition='PRIVATE_SENTINEL',source_url='https://example.invalid/PRIVATE_SENTINEL'")
        graph, report = self.build()
        text = bridge.bridge_turtle_bytes(graph).decode()
        self.assertNotIn('PRIVATE_SENTINEL', text)
        self.assertNotIn('private-evidence:', text)
        self.assertNotIn('PRIVATE_SENTINEL', json.dumps(report))
        self.assertNotIn(str(self.path), json.dumps(report))
        self.assertNotIn('monthly_rent_amd', json.dumps(report))

    def test_read_only_database_connection_and_immutable_files(self):
        original = sqlite3.connect
        before = self.dump()
        db_hash = hashlib.sha256(self.path.read_bytes()).hexdigest()
        with patch('sqlite3.connect', wraps=original) as connect:
            self.build()
        self.assertEqual(connect.call_count, 1)
        self.assertIn('mode=ro', connect.call_args.args[0])
        self.assertEqual(before, self.dump())
        self.assertEqual(db_hash, hashlib.sha256(self.path.read_bytes()).hexdigest())

    def test_sparql_compatibility_without_removing_synthetic_guard(self):
        graph, _ = self.build()
        prepared = prepareQuery('''
          SELECT ?listing ?apartment ?district ?run ?authorization ?distance WHERE {
            ?listing a rw:RentalListing; rw:describesApartment ?apartment; bridge:inRun ?run; bridge:authorizedBy ?authorization .
            ?apartment rw:locatedInDistrict ?district; rw:hasProximityObservation ?p .
            ?p rw:straightLineDistanceKm ?distance .
          } ORDER BY ?listing ?distance
        ''', initNs={'rw':RW, 'bridge':BR})
        rows = list(graph.query(prepared, initBindings={'listing':bridge.observation_uri('o1')}))
        self.assertEqual(len(rows), 3)
        self.assertEqual(len(list(graph.query(rental_queries._prepared('coordinates')))), 34)
        self.assertEqual(len(list(graph.query(rental_queries._prepared('districts')))), 12)
        with self.assertRaises(ValueError):
            rental_queries.OntologyQueries(graph)

    def test_invalid_rows_or_dataset_contract_refused_atomically(self):
        frame, pipeline = self.enriched()
        frame.loc[0, 'authorization_id'] = 'wrong'
        pipeline['dataset_sha256'] = bridge.dataset_digest(frame)
        with patch.object(bridge, 'geographic_dataset', return_value=(frame, pipeline)):
            with self.assertRaises(ValueError):
                self.build()
        frame, pipeline = self.enriched()
        frame['unsafe_phone'] = 'PRIVATE_SENTINEL'
        with patch.object(bridge, 'geographic_dataset', return_value=(frame, pipeline)):
            with self.assertRaises(ValueError):
                self.build()

    def test_reference_drift_or_invalid_audit_refused(self):
        frame, pipeline = self.enriched()
        pipeline['reference']['reference_sha256'] = '0'*64
        with patch.object(bridge, 'geographic_dataset', return_value=(frame, pipeline)):
            with self.assertRaises(ValueError):
                self.build()
        fixture = audit_tests.TestReferenceAudit()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.manifest['records'].pop()
        fixture.write()
        with self.assertRaises(ValueError):
            bridge.build_authorized_ontology(self.path, reference_path=fixture.path, audit_path=fixture.audit_path, **self.extract_request)

    def test_explicit_path_and_no_creation(self):
        with self.assertRaises(ValueError):
            bridge.build_authorized_ontology(None, **self.extract_request)
        missing = self.path.parent/'missing.sqlite'
        with self.assertRaises(FileNotFoundError):
            bridge.build_authorized_ontology(missing, **self.extract_request)
        self.assertFalse(missing.exists())

    def test_cli_aggregate_report_only(self):
        before = self.dump()
        output = io.StringIO()
        with redirect_stdout(output):
            status = main(['--db',str(self.path),'--run-id',self.run,'--authorization-id','build1',
                '--purpose','statistical_analysis','--evaluated-at',self.extract_request['evaluated_at'],
                '--noncommercial','--exclude-personal-data'])
        self.assertEqual(status, 0)
        report = json.loads(output.getvalue())
        self.assertFalse(report['artifact_modified'])
        self.assertFalse(report['rdf_exported'])
        self.assertNotIn('monthlyRentAMD', output.getvalue())
        self.assertEqual(before, self.dump())

    def test_repeated_authorizations_preserve_observation_and_apartment_ids(self):
        authorize_features(self.path, dict(self.request, id='build2'), commit=True)
        first, _ = self.build()
        second, _ = self.build(authorization_id='build2')
        observation = bridge.observation_uri('o1')
        self.assertEqual(first.value(observation,RW.describesApartment), second.value(observation,RW.describesApartment))
        self.assertNotEqual(first.value(observation,BR.authorizedBy),second.value(observation,BR.authorizedBy))
        self.assertEqual(str(second.value(second.value(observation,BR.authorizedBy),BR.authorizationId)), 'build2')


if __name__ == '__main__':
    unittest.main()
