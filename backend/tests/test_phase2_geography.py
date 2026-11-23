"""Synthetic reference fixtures and temporary databases; no live geographic lookup."""
import copy
import io
import hashlib
import json
import math
import sqlite3
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import pandas as pd
from pandas.testing import assert_frame_equal

from backend.tests import test_phase2_extraction as extraction_tests
from backend.app.datasets import geography as geo
from backend.app.datasets.extraction import extract_dataset
from backend.app.datasets.rental_cleaning import dataset_digest
from backend.app.db.permission_repository import manage_permission
from backend.app.db.observation_repository import manage_observation
from backend.tests.test_source_permissions import GRANT
from backend.tests.test_observation_verification import TIME
from scripts.preview_geographic_dataset import main


def point(identity='local:test:a', name='Synthetic University', latitude=40.2, longitude=44.5):
    return dict(id=identity, name=name, latitude=latitude, longitude=longitude)


def bundle():
    return dict(schema_version=1, metro=[point('local:metro:01', 'Synthetic Metro')],
                universities=[point()], city_center=point('local:center:test', 'Synthetic Center'),
                provenance={'source': 'Synthetic fixture only'})


class TestPhase2Geography(unittest.TestCase):
    sql = extraction_tests.TestPhase2Extraction.sql
    dump = extraction_tests.TestPhase2Extraction.dump
    capture_now = extraction_tests.TestPhase2Extraction.capture_now

    def setUp(self):
        extraction_tests.TestPhase2Extraction.setUp(self)
        self.reference = self.path.parent / 'synthetic_geography.json'
        self.write_reference(bundle())

    def write_reference(self, value):
        self.reference.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True))

    def extract(self, **changes):
        return geo.geographic_dataset(self.path, reference_path=self.reference,
                                      **dict(self.extract_request, **changes))

    def test_zero_distance_and_original_provenance_unchanged(self):
        before = self.dump()
        database_hash = hashlib.sha256(self.path.read_bytes()).hexdigest()
        original, _ = extract_dataset(self.path, **self.extract_request)
        frame, report = self.extract()
        assert_frame_equal(frame.loc[:, original.columns], original)
        self.assertEqual(len(frame), 1)
        self.assertTrue(frame.loc[0, list(geo.DISTANCES)].eq(0).all())
        self.assertEqual(frame.loc[0, 'nearest_university_id'], 'local:test:a')
        self.assertEqual(frame.loc[0, 'nearest_metro_name'], 'Synthetic Metro')
        self.assertEqual(frame.loc[0, 'geographic_reason_codes'], '[]')
        self.assertEqual(before, self.dump())
        self.assertEqual(database_hash, hashlib.sha256(self.path.read_bytes()).hexdigest())
        self.assertFalse(report['database_modified'])
        self.assertFalse(report['csv_exported'])

    def test_known_coordinates_lat_lon_and_earth_radius(self):
        # Equatorial degree and quarter circumference are analytic checks.
        self.assertAlmostEqual(geo.haversine_km(0, 0, 0, 1), 111.19492664455873, places=10)
        self.assertAlmostEqual(geo.haversine_km(0, 0, 90, 0), math.pi * 6371 / 2, places=9)
        self.assertAlmostEqual(geo.haversine_km(40.2, 44.5, 40.21, 44.5), 1.111949266445, places=9)
        self.assertNotAlmostEqual(geo.haversine_km(40.2, 44.5, 40.21, 44.5), geo.haversine_km(44.5, 40.2, 44.5, 40.21), places=2)
        self.assertAlmostEqual(geo.haversine_km(0, 0, 0, 180), math.pi * 6371, places=8)
        with self.assertRaises(ValueError):
            geo.haversine_km(91, 0, 0, 0)

    def test_rounding_and_distinct_features(self):
        data = bundle()
        data['metro'][0]['latitude'] = 40.21
        data['universities'][0]['longitude'] = 44.52
        self.write_reference(data)
        frame, report = self.extract()
        self.assertEqual(frame.loc[0, geo.DISTANCES[0]], 1.112)
        self.assertEqual(frame.loc[0, geo.DISTANCES[1]], 0)
        self.assertEqual(frame.loc[0, geo.DISTANCES[2]], round(geo.haversine_km(40.2, 44.5, 40.2, 44.52), 3))
        self.assertEqual(report['earth_radius_km'], 6371.0)

    def test_invalid_missing_coordinates_null_without_mutation(self):
        frame, _ = extract_dataset(self.path, **self.extract_request)
        refs, report = geo.load_references(self.reference)
        for lat, lon, reason in ((None, 44.5, 'missing_apartment_coordinates'),
                (40.2, pd.NA, 'missing_apartment_coordinates'),
                (91, 44.5, 'invalid_apartment_coordinates'),
                (40.2, 181, 'invalid_apartment_coordinates'),
                (float('inf'), 44.5, 'invalid_apartment_coordinates'),
                (44.5, 40.2, 'apartment_outside_yerevan_envelope')):
            with self.subTest(lat=lat, lon=lon):
                damaged = frame.copy()
                damaged['latitude'] = lat
                damaged['longitude'] = lon
                original = damaged.copy(deep=True)
                output, counts = geo._enrich(damaged, refs, report['reference_sha256'])
                self.assertTrue(output.loc[0, list(geo.DISTANCES)].isna().all())
                self.assertTrue(pd.isna(output.loc[0, 'nearest_metro_id']))
                self.assertEqual(json.loads(output.loc[0, 'geographic_reason_codes']), [reason])
                self.assertEqual(counts, {reason: 1})
                assert_frame_equal(damaged, original)

    def test_tie_break_before_rounding(self):
        data = bundle()
        # Equidistant longitude offsets; public ID resolves an exact tie.
        data['universities'] = [point('local:test:z', 'West University', longitude=44.49),
                                point('local:test:a', 'East University', longitude=44.51)]
        self.write_reference(data)
        frame, _ = self.extract()
        self.assertEqual(frame.loc[0, 'nearest_university_id'], 'local:test:a')
        data['universities'].reverse()
        self.write_reference(data)
        frame2, _ = self.extract()
        self.assertEqual(frame2.loc[0, 'nearest_university_id'], 'local:test:a')
        # Distances round equally; the genuinely closer point wins over ID.
        data['universities'] = [point('local:test:a', 'Far University', latitude=40.210001),
                                point('local:test:z', 'Near University', latitude=40.21)]
        self.write_reference(data)
        self.assertEqual(self.extract()[0].loc[0, 'nearest_university_id'], 'local:test:z')

    def test_reference_validation_and_duplicate_rules(self):
        data = bundle()
        p = data['universities'][0]
        data['universities'] += [copy.deepcopy(p), point('local:test:b', '  Synthetic   University '),
            point('local:test:c', 'Coincident University'), point('local:test:bad', latitude=44.5, longitude=40.2),
            point('local:test:no', latitude=None)]
        self.write_reference(data)
        refs, report = geo.load_references(self.reference)
        self.assertEqual(len(refs['universities']), 1)
        self.assertEqual(report['validation_counts']['universities']['duplicate_reference'], 3)
        self.assertEqual(report['validation_counts']['universities']['invalid_reference_record'], 2)
        data['universities'] = [point(), point(latitude=40.21)]
        self.write_reference(data)
        refs, report = geo.load_references(self.reference)
        self.assertFalse(refs['universities'])
        self.assertEqual(report['validation_counts']['universities']['conflicting_reference_id'], 2)

    def test_empty_or_invalid_references_null_features(self):
        data = bundle()
        data['metro'] = []
        data['universities'] = [point(latitude=999)]
        data['city_center']['longitude'] = None
        self.write_reference(data)
        frame, report = self.extract()
        self.assertEqual(report['row_count'], 1)
        self.assertTrue(frame.loc[0, list(geo.DISTANCES)].isna().all())
        self.assertEqual(len(json.loads(frame.loc[0, 'geographic_reason_codes'])), 3)

    def test_deterministic_output_and_reference_fingerprint(self):
        frame, report = self.extract()
        again, again_report = self.extract()
        assert_frame_equal(frame, again)
        self.assertEqual(report, again_report)
        self.assertEqual(report['dataset_sha256'], dataset_digest(frame))
        data = bundle()
        data['universities'][0]['latitude'] = 40.21
        self.write_reference(data)
        self.assertNotEqual(self.extract()[1]['reference']['reference_sha256'], report['reference']['reference_sha256'])

    def test_missing_wrong_authorization_and_conditions(self):
        for changes in (dict(authorization_id='missing'), dict(ingestion_run_id='wrong'),
                        dict(purpose='ml_training'), dict(noncommercial=False), dict(excludes_personal_data=False)):
            frame, report = self.extract(**changes)
            self.assertTrue(frame.empty)
            self.assertEqual(report['outcome'], 'denied')
            self.assertEqual(list(frame.columns)[-len(geo.GEO_COLUMNS):], list(geo.GEO_COLUMNS))

    def test_permission_withdrawal_and_replacement(self):
        manage_permission(self.path, 'grant', dict(GRANT, id='g2', coverage_end='2099-01-01T00:00:00Z'), commit=True)
        self.assertTrue(self.extract()[0].empty)
        manage_permission(self.path, 'event', dict(id='event', grant_id='g1', event_type='superseded', replacement_grant_id='g2', effective_at=TIME, recorded_at=TIME, actor='synthetic'), commit=True)
        self.assertTrue(self.extract()[0].empty)

    def test_material_or_verification_change_no_bypass(self):
        manage_observation(self.path, 'verify', dict(self.verify, id='v2', supersedes_id='v1'), commit=True)
        self.assertTrue(self.extract()[0].empty)
        self.sql('UPDATE listings SET latitude=41')
        self.assertTrue(self.extract()[0].empty)

    def test_exact_subset_preserved(self):
        from backend.app.db.ingestion_repository import commit_ingestion
        from backend.app.db.feature_authorization_repository import authorize_features
        from backend.app.ingestion.wse_pipeline import process_properties
        from backend.tests.test_observation_verification import ROW
        result = process_properties([ROW, dict(ROW, id=2, district='Кентрон', latitude=40.18)], observed_at=TIME)
        run = commit_ingestion(result, self.path)
        at = self.sql('SELECT completed_at FROM ingestion_runs WHERE id=?', (run,))[0][0]
        for i in (1, 2):
            manage_observation(self.path, 'capture', dict(id='new' + str(i), listing_id='wse:' + str(i), ingestion_run_id=run, run_items=result.items), commit=True)
        manage_observation(self.path, 'verify', dict(self.verify, id='newv1', observation_id='new1', decided_at=at), commit=True)
        authorize_features(self.path, dict(self.request, id='subset', ingestion_run_id=run, evaluated_at=at), commit=True)
        # Becoming verified later does not silently enlarge an authorization.
        manage_observation(self.path, 'verify', dict(self.verify, id='newv2', observation_id='new2', decided_at=at), commit=True)
        request = dict(self.extract_request, ingestion_run_id=run, authorization_id='subset', evaluated_at=at)
        original, _ = extract_dataset(self.path, **request)
        output, report = geo.geographic_dataset(self.path, reference_path=self.reference, **request)
        self.assertEqual(list(output['observation_id']), ['new1'])
        self.assertEqual(list(output['verification_id']), ['newv1'])
        self.assertEqual(report['excluded_reason_counts']['not_in_authorization'], 1)
        assert_frame_equal(output.loc[:, original.columns], original)

    def test_privacy_refuses_extra_keys_and_contact_names(self):
        for row in (dict(point(), phone='PRIVATE_SENTINEL'), point(name='private@example.invalid'),
                    point(name='https://example.invalid'), point(name='+374 555 12345')):
            data = bundle()
            data['universities'] = [row]
            data['provenance'] = {'private': 'PRIVATE_SENTINEL'}
            self.write_reference(data)
            frame, report = self.extract()
            self.assertTrue(pd.isna(frame.loc[0, 'nearest_university_name']))
            self.assertNotIn('PRIVATE_SENTINEL', frame.to_csv(index=False))
            self.assertNotIn('PRIVATE_SENTINEL', json.dumps(report))
        original, _ = extract_dataset(self.path, **self.extract_request)
        refs, reference = geo.load_references(self.reference)
        with self.assertRaises(ValueError):
            geo._enrich(original.assign(phone='PRIVATE_SENTINEL'), refs, reference['reference_sha256'])

    def test_cli_report_only_and_generic_refusal(self):
        before = self.dump()
        output = io.StringIO()
        # CLI uses the same gated function; synthetic references remain isolated.
        real = geo.geographic_dataset
        with patch('scripts.preview_geographic_dataset.geographic_dataset', side_effect=lambda db, **kwargs: real(db, reference_path=self.reference, **kwargs)):
            with redirect_stdout(output):
                code = main(['--db', str(self.path), '--run-id', self.run, '--authorization-id', 'build1',
                    '--purpose', 'statistical_analysis', '--evaluated-at', self.request['evaluated_at'],
                    '--noncommercial', '--exclude-personal-data'])
        self.assertEqual(code, 0)
        report = json.loads(output.getvalue())
        self.assertFalse(report['csv_exported'])
        self.assertNotIn('Synthetic University', output.getvalue())
        self.assertEqual(before, self.dump())

    def test_bad_reference_schema_refused(self):
        self.write_reference(dict(bundle(), schema_version=2))
        with self.assertRaises(ValueError):
            self.extract()
        self.reference.write_text('not JSON')
        with self.assertRaises(ValueError):
            self.extract()


if __name__ == '__main__':
    unittest.main()
