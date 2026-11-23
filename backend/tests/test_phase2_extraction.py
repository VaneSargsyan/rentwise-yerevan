"""Phase 2 extraction: synthetic fixtures, temporary SQLite files, no network."""
from contextlib import redirect_stdout
import io
import json
import sqlite3
import unittest
from unittest.mock import patch

import pandas as pd
from pandas.testing import assert_frame_equal

from backend.tests import test_feature_authorization as feature_tests
from backend.tests.test_observation_verification import ROW, TIME
from backend.tests.test_source_permissions import GRANT
from backend.app.db.feature_authorization_repository import authorize_features
from backend.app.db.observation_repository import manage_observation
from backend.app.db.permission_repository import manage_permission
from backend.app.db.ingestion_repository import commit_ingestion
from backend.app.ingestion.wse_pipeline import process_properties
from backend.app.ingestion.districts import DISTRICTS
from backend.app.datasets import extraction
from backend.app.datasets.rental_cleaning import clean_records, dataset_digest
from scripts.preview_rental_dataset import main


class TestPhase2Extraction(unittest.TestCase):
    sql = feature_tests.TestFeatureAuthorization.sql
    dump = feature_tests.TestFeatureAuthorization.dump
    capture_now = feature_tests.TestFeatureAuthorization.capture_now

    def setUp(self):
        feature_tests.TestFeatureAuthorization.setUp(self)
        authorize_features(self.path, self.request, commit=True)
        self.extract_request = dict(ingestion_run_id=self.run, authorization_id='build1',
            purpose='statistical_analysis', evaluated_at=self.request['evaluated_at'],
            noncommercial=True, excludes_personal_data=True)

    def extract(self, **changes):
        return extraction.extract_dataset(self.path, **dict(self.extract_request, **changes))

    def record(self):
        row = self.extract()[0].iloc[0]
        result = {k: None if pd.isna(v) else v for k, v in row.items()}
        result.pop('monthly_rent_per_sqm_amd')
        return result

    def test_read_only_preview_deterministic_and_legacy_independent(self):
        before = self.dump()
        frame, report = self.extract()
        self.assertEqual(report['outcome'], 'ready')
        self.assertEqual(len(frame), 1)
        self.assertEqual(frame.iloc[0]['monthly_rent_per_sqm_amd'], 200000 / 60)
        self.assertTrue(pd.isna(frame.iloc[0]['condition']))
        self.assertTrue(pd.isna(frame.iloc[0]['source_url']))
        self.assertEqual(frame.iloc[0]['original_price'], '200000')
        self.assertEqual(frame.iloc[0]['original_currency'], 'AMD')
        self.assertEqual(frame.iloc[0]['source_id'], '1')
        self.assertEqual(before, self.dump())
        frame2, report2 = self.extract()
        assert_frame_equal(frame, frame2)
        self.assertEqual(report, report2)
        self.sql("UPDATE listings SET verification_status='rejected',usage_permission='denied'")
        self.assertEqual(self.extract()[1]['outcome'], 'ready')

    def test_missing_denied_and_wrong_scope_authorizations(self):
        for changes in (dict(authorization_id='missing'), dict(ingestion_run_id='wrong'),
                        dict(purpose='ml_training'), dict(noncommercial=False), dict(excludes_personal_data=False)):
            frame, report = self.extract(**changes)
            self.assertTrue(frame.empty)
            self.assertEqual(report['outcome'], 'denied')
            self.assertTrue(report['reason_codes'])
        manage_permission(self.path, 'event', dict(id='withdraw', grant_id='g1', event_type='withdrawn',
            effective_at=TIME, recorded_at=TIME, actor='synthetic'), commit=True)
        authorize_features(self.path, dict(self.request, id='denied'), commit=True)
        self.assertTrue(self.extract(authorization_id='denied')[0].empty)

    def test_permission_withdrawal_and_ambiguity(self):
        manage_permission(self.path, 'grant', dict(GRANT, id='g2', coverage_end='2099-01-01T00:00:00Z'), commit=True)
        self.assertTrue(self.extract()[0].empty)
        manage_permission(self.path, 'event', dict(id='withdraw', grant_id='g1', event_type='withdrawn',
            effective_at=TIME, recorded_at=TIME, actor='synthetic'), commit=True)
        frame, report = self.extract()
        self.assertTrue(frame.empty)
        self.assertIn('authorization_grant_no_longer_current', report['reason_codes'])

    def test_expiry_and_future_evaluation_boundaries(self):
        grant = dict(GRANT, id='g2', expires_at='2099-01-01T00:00:00Z')
        manage_permission(self.path, 'grant', grant, commit=True)
        manage_permission(self.path, 'event', dict(id='supersede', grant_id='g1', event_type='superseded',
            replacement_grant_id='g2', effective_at=TIME, recorded_at=TIME, actor='synthetic'), commit=True)
        authorize_features(self.path, dict(self.request, id='build2'), commit=True)
        self.assertEqual(self.extract(authorization_id='build2')[1]['outcome'], 'ready')
        self.assertTrue(self.extract(authorization_id='build2', evaluated_at='2099-01-01T00:00:00Z')[0].empty)
        self.assertTrue(self.extract(evaluated_at=TIME)[0].empty)

    def test_changed_material_and_missing_provenance(self):
        self.sql('UPDATE listings SET area_sqm=65')
        self.assertTrue(self.extract()[0].empty)
        self.assertIn('selected_run_incompatible', self.extract()[1]['reason_codes'])
        self.sql('DELETE FROM listing_provenance')
        self.assertTrue(self.extract()[0].empty)

    def test_superseding_verification_does_not_expand_membership(self):
        manage_observation(self.path, 'verify', dict(self.verify, id='v2', supersedes_id='v1'), commit=True)
        frame, report = self.extract()
        self.assertTrue(frame.empty)
        self.assertEqual(report['excluded_reason_counts']['membership_not_currently_eligible'], 1)
        authorize_features(self.path, dict(self.request, id='build2'), commit=True)
        self.assertEqual(self.extract(authorization_id='build2')[0].iloc[0]['verification_id'], 'v2')

    def test_rejected_quarantined(self):
        for outcome in ('rejected', 'quarantined'):
            self.sql("INSERT INTO listing_review_items(run_id,source_id,outcome,sanitized_record_json,reasons_json,related_ids_json) VALUES (?,?,?,'{}','[]','[]')", (self.run, '1', outcome))
            frame, report = self.extract()
            self.assertTrue(frame.empty)
            self.assertTrue(any('quarantined' in code for code in report['reason_codes']))

    def test_repeated_run_and_cross_run(self):
        result = process_properties([ROW], observed_at=TIME)
        run = commit_ingestion(result, self.path)
        self.assertTrue(self.extract(evaluated_at='2099-01-01T00:00:00Z')[0].empty)
        self.assertTrue(self.extract(ingestion_run_id=run)[0].empty)

    def test_only_exact_members_subset(self):
        # Capture/verify a second record after authorizing only the first.
        rows = [ROW, dict(ROW, id=2, district='Кентрон', latitude=40.18)]
        result = process_properties(rows, observed_at=TIME)
        run = commit_ingestion(result, self.path)
        for i in (1, 2):
            manage_observation(self.path, 'capture', dict(id='new' + str(i), listing_id='wse:' + str(i), ingestion_run_id=run, run_items=result.items), commit=True)
        at = self.sql('SELECT completed_at FROM ingestion_runs WHERE id=?', (run,))[0][0]
        manage_observation(self.path, 'verify', dict(self.verify, id='newv1', observation_id='new1', decided_at=at), commit=True)
        request = dict(self.request, id='subset', ingestion_run_id=run, evaluated_at=at)
        authorize_features(self.path, request, commit=True)
        manage_observation(self.path, 'verify', dict(self.verify, id='newv2', observation_id='new2', decided_at=at), commit=True)
        frame, report = self.extract(authorization_id='subset', ingestion_run_id=run, evaluated_at=at)
        self.assertEqual(list(frame['observation_id']), ['new1'])
        self.assertEqual(report['excluded_reason_counts']['not_in_authorization'], 1)

    def test_sqlite_query_only_and_consistent_snapshot(self):
        # A concurrent event must affect the next extraction, not mix snapshots.
        # Keep a writable fixture connection alive so WAL sidecars exist before
        # the read-only reader opens (SQLite on macOS requires those sidecars).
        writer = sqlite3.connect(self.path)
        self.addCleanup(writer.close)
        writer.execute('PRAGMA journal_mode=WAL').fetchall()
        writer.execute('SELECT * FROM governance_schema_versions').fetchall()
        original = extraction._evaluate
        def evaluate(c, *args, **kwargs):
            self.assertEqual(c.execute('PRAGMA query_only').fetchone()[0], 1)
            with self.assertRaises(sqlite3.OperationalError):
                c.execute('UPDATE listings SET area_sqm=1')
            result = original(c, *args, **kwargs)
            manage_permission(self.path, 'event', dict(id='concurrent', grant_id='g1', event_type='withdrawn',
                effective_at=TIME, recorded_at=TIME, actor='synthetic'), commit=True)
            return result
        with patch.object(extraction, '_evaluate', side_effect=evaluate):
            self.assertEqual(self.extract()[1]['outcome'], 'ready')
        self.assertTrue(self.extract()[0].empty)

    def test_privacy_ignores_mutable_text_and_cli_prints_no_data(self):
        self.sql("UPDATE listings SET condition='PRIVATE_SENTINEL',source_url='https://example.invalid/PRIVATE_SENTINEL'")
        frame, report = self.extract()
        self.assertNotIn('PRIVATE_SENTINEL', frame.to_csv(index=False))
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(['--db', str(self.path), '--run-id', self.run, '--authorization-id', 'build1',
                '--purpose', 'statistical_analysis', '--evaluated-at', self.request['evaluated_at'],
                '--noncommercial', '--exclude-personal-data'])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.getvalue()), report)
        self.assertNotIn('PRIVATE_SENTINEL', output.getvalue())
        self.assertNotIn('private-evidence:', output.getvalue())

    def test_explicit_path_no_creation_or_migration(self):
        with self.assertRaises(ValueError):
            extraction.extract_dataset(None, **self.extract_request)
        missing = self.path.parent / 'missing.sqlite'
        with self.assertRaises(FileNotFoundError):
            extraction.extract_dataset(missing, **self.extract_request)
        self.assertFalse(missing.exists())

    def test_all_districts_floor_zero_and_nullable_columns(self):
        base = self.record()
        rows = []
        for i, district in enumerate(DISTRICTS):
            row = dict(base, source_id=str(i+1), listing_id='wse:' + str(i+1),
                observation_id='obs' + str(i), district=district, floor='0', condition=None, source_url=None)
            rows.append(row)
        frame, excluded = clean_records(rows)
        self.assertEqual(len(frame), 12)
        self.assertEqual(set(frame['district']), set(DISTRICTS.values()))
        self.assertTrue(frame['floor'].eq(0).all())
        self.assertTrue(frame['condition'].isna().all())
        self.assertTrue(frame['source_url'].isna().all())
        self.assertFalse(excluded)
        reversed_frame, _ = clean_records(list(reversed(rows)))
        assert_frame_equal(frame, reversed_frame)
        self.assertEqual(dataset_digest(frame), dataset_digest(reversed_frame))

    def test_all_twelve_districts_end_to_end(self):
        rows = [dict(ROW, id=i+1, district=district, floor=0) for i, district in enumerate(DISTRICTS)]
        result = process_properties(rows, observed_at=TIME)
        run = commit_ingestion(result, self.path)
        at = self.sql('SELECT completed_at FROM ingestion_runs WHERE id=?', (run,))[0][0]
        for i in range(1, 13):
            manage_observation(self.path, 'capture', dict(id='district' + str(i), listing_id='wse:' + str(i), ingestion_run_id=run, run_items=result.items), commit=True)
            manage_observation(self.path, 'verify', dict(self.verify, id='districtv' + str(i), observation_id='district' + str(i), decided_at=at), commit=True)
        authorize_features(self.path, dict(self.request, id='districts', ingestion_run_id=run, evaluated_at=at), commit=True)
        frame, report = self.extract(ingestion_run_id=run, authorization_id='districts', evaluated_at=at)
        self.assertEqual(report['outcome'], 'ready')
        self.assertEqual(len(frame), 12)
        self.assertEqual(set(frame['district']), set(DISTRICTS.values()))
        self.assertTrue(frame['floor'].eq(0).all())

    def test_usd_provenance_end_to_end(self):
        from decimal import Decimal
        from datetime import date
        from backend.app.ingestion.exchange_rates import ExchangeRate, CBA_URL
        rate = ExchangeRate(Decimal('400.123456789012345'), Decimal('1'), date(2026, 11, 1))
        result = process_properties([dict(ROW, price=500, currency='USD')], rate=rate, observed_at=TIME)
        run = commit_ingestion(result, self.path)
        at = self.sql('SELECT completed_at FROM ingestion_runs WHERE id=?', (run,))[0][0]
        manage_observation(self.path, 'capture', dict(self.capture, id='usd', ingestion_run_id=run, run_items=result.items), commit=True)
        manage_observation(self.path, 'verify', dict(self.verify, id='usdv', observation_id='usd', decided_at=at), commit=True)
        authorize_features(self.path, dict(self.request, id='usd-build', ingestion_run_id=run, evaluated_at=at), commit=True)
        frame, _ = self.extract(ingestion_run_id=run, authorization_id='usd-build', evaluated_at=at)
        self.assertEqual(frame.iloc[0]['fx_rate'], '400.123456789012345')
        self.assertEqual(frame.iloc[0]['fx_source'], CBA_URL)
        self.assertEqual(frame.iloc[0]['original_currency'], 'USD')
        self.assertEqual(frame.iloc[0]['original_price'], '500')
        self.assertEqual(frame.iloc[0]['monthly_rent_amd'], float(rate.convert(500)))

    def test_numeric_missing_invalid_and_fractional_values(self):
        base = self.record()
        for field, value in [('area_sqm', None), ('rooms', 'abc'), ('floor', 1.5),
            ('monthly_rent_amd', 0), ('latitude', float('inf')), ('area_sqm', -5),
            ('rooms', True), ('total_floors', 1e30), ('original_price', None), ('district', 'unknown')]:
            with self.subTest(field=field, value=value):
                frame, excluded = clean_records([dict(base, **{field: value})])
                self.assertTrue(frame.empty)
                self.assertTrue(excluded)
        frame, _ = clean_records([dict(base, area_sqm='60.00', rooms='2.0')])
        self.assertEqual(len(frame), 1)

    def test_duplicates_privacy_and_empty_schema(self):
        base = self.record()
        frame, excluded = clean_records([base, base])
        self.assertTrue(frame.empty)
        self.assertEqual(excluded['duplicate_identity'], 2)
        frame, excluded = clean_records([dict(base, phone='PRIVATE_SENTINEL')])
        self.assertTrue(frame.empty)
        self.assertEqual(excluded, {'privacy_unknown_fields': 1})
        empty, _ = clean_records([])
        self.assertEqual(list(frame.columns), list(empty.columns))
        self.assertEqual(str(empty['floor'].dtype), 'Int64')


if __name__ == '__main__':
    unittest.main()
