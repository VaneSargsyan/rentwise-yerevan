"""Step 3 synthetic fixtures; every database lives in TemporaryDirectory."""
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.app.db.database import initialize_database
from backend.app.db.migrations import migrate
from backend.app.db.approval_migrations import migrate_governance
from backend.app.db.ingestion_repository import commit_ingestion
from backend.app.db import observation_repository as repo
from backend.app.ingestion.wse_pipeline import process_properties
from backend.app.ingestion.exchange_rates import ExchangeRate, CBA_URL
from decimal import Decimal
from datetime import date

TIME = '2026-11-01T12:00:00+00:00'
ROW = dict(id=1, district='Арабкир', price=200000, currency='AMD', area=60, rooms=2,
           floor=3, total_floors=8, latitude=40.2, longitude=44.5,
           transaction_type='rent', property_type='apartment', city='Ереван', status='active')


class TestObservationVerification(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'test.sqlite'
        initialize_database(self.path)
        with sqlite3.connect(self.path) as c:
            migrate(c, TIME)
        migrate_governance(self.path)
        self.run = commit_ingestion(process_properties([ROW], observed_at=TIME), self.path)
        self.capture = dict(id='o1', listing_id='wse:1', ingestion_run_id=self.run, run_items=process_properties([ROW], observed_at=TIME).items)
        self.verify = dict(id='v1', observation_id='o1', decided_at=self.sql('SELECT completed_at FROM ingestion_runs WHERE id=?', (self.run,))[0][0], decided_by='synthetic-reviewer')

    def sql(self, sql, args=()):
        with sqlite3.connect(self.path) as c:
            return c.execute(sql, args).fetchall()

    def dump(self):
        with sqlite3.connect(self.path) as c:
            return tuple(c.iterdump())

    def capture_now(self):
        return repo.manage_observation(self.path, 'capture', self.capture, commit=True)

    def test_preview_separate_explicit_action_and_legacy_preservation(self):
        before = self.dump()
        repo.manage_observation(self.path, 'capture', self.capture)
        self.assertEqual(before, self.dump())
        legacy = self.sql('SELECT verification_status,usage_permission FROM listings')
        self.capture_now()
        self.assertEqual(self.sql('SELECT COUNT(*) FROM observation_verifications'), [(0,)])
        before = self.dump()
        self.assertEqual(repo.manage_observation(self.path, 'verify', self.verify)['record']['outcome'], 'passed')
        self.assertEqual(before, self.dump())
        repo.manage_observation(self.path, 'verify', self.verify, commit=True)
        self.assertEqual(repo.observation_status(self.path, 'o1')['technical_status'], 'passed')
        self.assertEqual(legacy, self.sql('SELECT verification_status,usage_permission FROM listings'))
        self.assertEqual(self.sql('SELECT COUNT(*) FROM source_permission_grants'), [(0,)])

    def test_historical_timestamp_mismatch(self):
        self.sql("UPDATE listings SET last_seen='2026-11-02T12:00:00Z'")
        with self.assertRaises(ValueError):
            self.capture_now()

    def test_missing_provenance(self):
        self.sql('DELETE FROM listing_provenance')
        with self.assertRaises(ValueError):
            self.capture_now()

    def test_currency_mismatch_refuses_reconstruction(self):
        self.sql('UPDATE listings SET monthly_rent_amd=210000')
        with self.assertRaises(ValueError):
            self.capture_now()

    def test_historical_material_edit_without_timestamp_change(self):
        self.sql('UPDATE listings SET area_sqm=65')
        with self.assertRaises(ValueError):
            self.capture_now()

    def test_missing_or_changed_run_artifact(self):
        for items in ([], [dict(self.capture['run_items'][0], flags=['synthetic'])]):
            with self.assertRaises(ValueError):
                repo.manage_observation(self.path, 'capture', dict(self.capture, run_items=items), commit=True)
        data = dict(self.capture)
        del data['run_items']
        with self.assertRaises(ValueError):
            repo.manage_observation(self.path, 'capture', data)

    def test_source_and_timestamp_consistency(self):
        for sql in ("UPDATE listing_provenance SET source_id='2'", "UPDATE listings SET collected_at=NULL",
                    "UPDATE ingestion_runs SET source='other'", "UPDATE ingestion_runs SET completed_at='2020-01-01T00:00:00Z'"):
            with self.subTest(sql=sql):
                self.sql(sql)
                with self.assertRaises((ValueError, TypeError)):
                    self.capture_now()
                # Restore only this temporary database.
                with sqlite3.connect(self.path) as c:
                    if 'source_id' in sql:
                        c.execute("UPDATE listing_provenance SET source_id='1'")
                    elif 'collected_at' in sql:
                        c.execute('UPDATE listings SET collected_at=?', (TIME,))
                    elif "source='other'" in sql:
                        c.execute("UPDATE ingestion_runs SET source='wse'")
                    else:
                        c.execute("UPDATE ingestion_runs SET completed_at='2026-11-02T00:00:00Z'")

    def test_changed_material_invalidates_status_and_verification(self):
        self.capture_now()
        repo.manage_observation(self.path, 'verify', self.verify, commit=True)
        self.sql('UPDATE listings SET area_sqm=65')
        self.assertFalse(repo.observation_status(self.path, 'o1')['material_current'])
        data = dict(self.verify, id='v2', supersedes_id='v1')
        report = repo.manage_observation(self.path, 'verify', data, commit=True)
        self.assertEqual(report['record']['outcome'], 'failed')
        self.assertEqual(self.sql('SELECT outcome FROM observation_verifications ORDER BY id'), [('passed',), ('failed',)])

    def test_new_run_requires_new_observation_and_decision(self):
        self.capture_now()
        repo.manage_observation(self.path, 'verify', self.verify, commit=True)
        new = commit_ingestion(process_properties([dict(ROW, area=65)], observed_at='2026-11-02T00:00:00Z'), self.path)
        self.assertFalse(repo.observation_status(self.path, 'o1')['material_current'])
        repo.manage_observation(self.path, 'capture', dict(self.capture, id='o2', ingestion_run_id=new, run_items=process_properties([dict(ROW, area=65)], observed_at='2026-11-02T00:00:00Z').items), commit=True)
        self.assertEqual(repo.observation_status(self.path, 'o2')['technical_status'], 'renewed_verification_required')

    def test_rejected_quarantined_excluded_even_if_review_resolved(self):
        for outcome in ('rejected', 'quarantined'):
            self.sql('DELETE FROM listing_review_items')
            self.sql("INSERT INTO listing_review_items(run_id,source_id,outcome,sanitized_record_json,reasons_json,related_ids_json,status) VALUES (?,?,?,'{}','[]','[]','resolved')", (self.run, '1', outcome))
            with self.assertRaises(ValueError):
                self.capture_now()

    def test_deterministic_hashes_and_privacy(self):
        snapshot = json.loads(self.capture_now()['record']['snapshot_json'])
        changed = dict(reversed(list(snapshot.items())))
        changed['area_sqm'] = 60.0
        changed['original_price'] = '200000.00'
        self.assertEqual(repo.material_hash(snapshot), repo.material_hash(changed))
        changed['area_sqm'] = 61
        self.assertNotEqual(repo.material_hash(snapshot), repo.material_hash(changed))
        with self.assertRaises(ValueError):
            repo.material_hash(dict(snapshot, phone='synthetic'))
        self.assertEqual(set(snapshot), set(repo.FIELDS))

    def test_checklist_failures(self):
        snapshot = json.loads(self.capture_now()['record']['snapshot_json'])
        for key, value, check in [('floor', 9, 'floor_consistency'), ('latitude', 41, 'district_and_coordinates'),
                                  ('rooms', 0, 'required_numeric_values'), ('monthly_rent_amd', 1, 'currency_and_provenance')]:
            with self.subTest(key=key):
                self.assertFalse(repo.checklist(dict(snapshot, **{key: value}), TIME)[check])

    def test_usd_evidence(self):
        rate = ExchangeRate(Decimal('400'), Decimal('1'), date(2026, 11, 1))
        run = commit_ingestion(process_properties([dict(ROW, price=500, currency='USD')], rate=rate, observed_at=TIME), self.path)
        report = repo.manage_observation(self.path, 'capture', dict(self.capture, ingestion_run_id=run, run_items=process_properties([dict(ROW, price=500, currency='USD')], rate=rate, observed_at=TIME).items), commit=True)
        snapshot = json.loads(report['record']['snapshot_json'])
        self.assertEqual(snapshot['fx_source'], CBA_URL)
        self.assertTrue(all(repo.checklist(snapshot, TIME).values()))
        self.assertFalse(repo.checklist(dict(snapshot, fx_date='2026-10-01'), TIME)['currency_and_provenance'])

    def test_rollback(self):
        before = self.dump()
        original = repo._insert
        def fail(c, table, row):
            original(c, table, row)
            raise RuntimeError('synthetic failure after insert')
        with patch.object(repo, '_insert', side_effect=fail):
            with self.assertRaises(RuntimeError):
                self.capture_now()
        self.assertEqual(before, self.dump())

    def test_verification_rollback_and_status_read_only(self):
        self.capture_now()
        before = self.dump()
        original = repo._insert
        def fail(c, table, row):
            original(c, table, row)
            raise RuntimeError('synthetic failure')
        with patch.object(repo, '_insert', side_effect=fail):
            with self.assertRaises(RuntimeError):
                repo.manage_observation(self.path, 'verify', self.verify, commit=True)
        self.assertEqual(before, self.dump())
        self.assertFalse(repo.observation_status(self.path, 'o1')['usage_authorized'])
        self.assertEqual(before, self.dump())

    def test_protected_paths_and_aliases(self):
        alias = self.path.parent / 'alias.sqlite'
        alias.symlink_to(self.path)
        hard = self.path.parent / 'hard.sqlite'
        os.link(self.path, hard)
        for variable in ('RENTWISE_STAGE_DB', 'RENTWISE_REPLAY_DB'):
            with patch.dict(os.environ, {variable: str(self.path)}):
                for path in (self.path, alias, hard):
                    with self.assertRaises(ValueError):
                        repo.manage_observation(path, 'capture', self.capture, commit=True)
        with patch('backend.app.db.permission_repository.DB_PATH', self.path):
            with self.assertRaises(ValueError):
                self.capture_now()

    def test_append_only_duplicates_and_integrity(self):
        self.capture_now()
        with self.assertRaises(ValueError):
            self.capture_now()
        repo.manage_observation(self.path, 'verify', self.verify, commit=True)
        with self.assertRaises(ValueError):
            repo.manage_observation(self.path, 'verify', dict(self.verify, id='v2'), commit=True)
        for table in ('listing_observations', 'observation_verifications'):
            with self.assertRaises(sqlite3.IntegrityError):
                self.sql(f'DELETE FROM {table}')
        self.assertEqual(self.sql('PRAGMA integrity_check'), [('ok',)])
        self.assertEqual(self.sql('PRAGMA foreign_key_check'), [])


if __name__ == '__main__':
    unittest.main()
