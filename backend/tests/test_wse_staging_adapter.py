"""Invented WSE observations and existing governance operations in temporary databases."""
from dataclasses import replace
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import pandas as pd

from backend.app.analytics import rental_statistics
from backend.app.datasets import wse_staging
from backend.app.db.approval_migrations import migrate_governance
from backend.app.db.database import initialize_database
from backend.app.db.feature_authorization_repository import authorize_features
from backend.app.db.ingestion_repository import commit_ingestion
from backend.app.db.migrations import migrate
from backend.app.db.observation_repository import manage_observation
from backend.app.db.permission_repository import manage_permission
from backend.app.ingestion.wse_catalog import Listing
from backend.app.ingestion.wse_catalog_storage import store_pilot
from backend.app.ingestion.wse_pipeline import process_properties
from backend.tests.test_observation_verification import ROW, TIME
from backend.tests.test_source_permissions import EVIDENCE, GRANT
from scripts.preview_wse_staging_analytics import main


class WseStagingAdapterTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name).resolve()
        self.db = root / 'governance.sqlite3'
        self.stage = root / 'rentwise-wse-stage-adapter.sqlite3'
        initialize_database(self.db)
        with sqlite3.connect(self.db) as c:
            migrate(c, TIME)
        migrate_governance(self.db)
        inventory = [dict(ROW, id=i, area=60+i, latitude=40.17+i/1000, price=price)
                     for i, price in enumerate((180000, 190000, 200000, 210000, 220000, 230000, 660000, 240000), 1)]
        ingestion = process_properties(inventory, observed_at=TIME)
        self.assertEqual(ingestion.summary['accepted'], len(inventory))
        run = commit_ingestion(ingestion, self.db)
        with sqlite3.connect(self.db) as c:
            at = c.execute('SELECT completed_at FROM ingestion_runs WHERE id=?', (run,)).fetchone()[0]
        staged = []
        for item in inventory:
            sid = str(item['id'])
            manage_observation(self.db, 'capture', dict(id='o'+sid, listing_id='wse:'+sid,
                               ingestion_run_id=run, run_items=ingestion.items), commit=True)
            manage_observation(self.db, 'verify', dict(id='v'+sid, observation_id='o'+sid,
                               decided_at=at, decided_by='fixture-reviewer'), commit=True)
            staged.append(Listing(sid, 'https://wse.am/snyat/example-'+sid, TIME, 'Արաբկիր',
                                  str(item['price']), 'AMD', str(item['area']), 2, 3, 8))
        manage_permission(self.db, 'evidence', EVIDENCE, commit=True)
        manage_permission(self.db, 'grant', GRANT, commit=True)
        authorize_features(self.db, dict(id='statistics', ingestion_run_id=run, purpose='statistical_analysis',
                           evaluated_at=at, noncommercial=True, excludes_personal_data=True, attribution=True), commit=True)
        staged.append(replace(staged[0], source_id='9', source_url='https://wse.am/snyat/example-9'))
        store_pilot(self.stage, run, dict(input_kind='fixture_only', listings=staged,
                   quarantine=[dict(source_id='8', reason='fixture_quarantine')],
                   catalog_pages=1, requests=[], discovered=9, duplicate_links=0, unprocessed=0,
                   stop_reason=None, coverage='bounded_partial_sample'))
        self.args = dict(run_id=run, authorization_id='statistics', evaluated_at=at, mode='fixture_only')

    def test_governed_join_statistics_queue_and_provenance(self):
        before = self.stage.read_bytes(), self.db.read_bytes()
        report = wse_staging.analyze_wse_staging(self.stage, self.db, **self.args)
        self.assertEqual(report['input_kind'], 'wse_fixture_only')
        self.assertEqual(report['exclusions'], {'not_in_approved_cohort': 1, 'quarantined': 1})
        self.assertEqual(report['statistics']['included_count'], 7)
        district = next(row for row in report['statistics']['districts'] if row['district'] == 'Արաբկիր')
        self.assertEqual(district['relative_rent_per_sqm_index'], 100)
        self.assertIsNotNone(district['monthly_rent_amd']['sample_stddev'])
        [review] = report['review_queue']
        self.assertEqual((review['listing_id'], review['status']), ('wse:7', 'pending'))
        self.assertEqual(review['evidence']['classification'], 'unusually_high')
        self.assertEqual(review['source_url'], 'https://wse.am/snyat/example-7')
        self.assertEqual(review['ingestion_run_id'], self.args['run_id'])
        self.assertEqual(before, (self.stage.read_bytes(), self.db.read_bytes()))
        self.assertEqual(report, wse_staging.analyze_wse_staging(self.stage, self.db, **self.args))

    def test_wrong_purpose_or_real_mode_denies_before_stage_access(self):
        with patch.object(wse_staging, '_read_run', side_effect=AssertionError('staging accessed')):
            with self.assertRaisesRegex(PermissionError, 'wse_dataset_not_eligible'):
                wse_staging.prepare_wse_training(self.stage, self.db, **self.args,
                                                verified_groups={}, cutoff=TIME)
            with self.assertRaisesRegex(PermissionError, 'wse_dataset_not_eligible'):
                wse_staging.analyze_wse_staging(self.stage, self.db,
                                               **dict(self.args, mode='real_data', evaluated_at=None))
            with self.assertRaisesRegex(ValueError, 'real_evaluation_requires_server_clock'):
                wse_staging.analyze_wse_staging(self.stage, self.db, **dict(self.args, mode='real_data'))

    def test_changed_staging_payload_refused(self):
        with sqlite3.connect(self.stage) as c:
            c.execute("UPDATE pilot_observations SET payload='{}' WHERE source_id='1'")
        with self.assertRaisesRegex(ValueError, 'staging_run_digest_mismatch'):
            wse_staging.analyze_wse_staging(self.stage, self.db, **self.args)

    def test_incomplete_or_conflicting_stage_row_refused(self):
        rows, _, _ = wse_staging._read_run(self.stage, self.args['run_id'], 'fixture_only')
        approved = wse_staging.analyze_wse_staging(self.stage, self.db, **self.args)['eligible_observations'][0]
        for change, reason in (({'rooms': None}, 'incomplete_staging_features'),
                               ({'asking_amount': '1'}, 'staging_currency_mismatch'),
                               ({'source_url': 'https://other.invalid/snyat/example-1'}, 'invalid_staging_scope')):
            with self.assertRaisesRegex(ValueError, reason):
                wse_staging._validate_match(dict(rows[0], **change), approved)

    def test_synthetic_analytics_rejects_wse_projection(self):
        report = wse_staging.analyze_wse_staging(self.stage, self.db, **self.args)
        projection = pd.DataFrame(report['eligible_observations'],
                                  columns=rental_statistics.REQUIRED + rental_statistics.OPTIONAL)
        stats = rental_statistics.summarize_rentals(projection, ingestion_run_id=self.args['run_id'],
                                                  authorization_id='statistics', evaluated_at=self.args['evaluated_at'])
        self.assertEqual(stats['included_count'], 0)

    def test_cli_outputs_queue_without_exporting_the_canonical_rows(self):
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(['--mode', 'fixture_only', '--staging-db', str(self.stage),
                         '--governance-db', str(self.db), '--run-id', self.args['run_id'],
                         '--authorization-id', 'statistics', '--evaluated-at', self.args['evaluated_at']])
        self.assertEqual(code, 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result['eligible_count'], 7)
        self.assertEqual(len(result['review_queue']), 1)
        self.assertNotIn('eligible_observations', result)
