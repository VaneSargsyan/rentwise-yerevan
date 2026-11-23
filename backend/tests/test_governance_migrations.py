"""Schema-only governance tests: every writable database is temporary."""
import importlib
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.app.db import approval_migrations as governance
from backend.app.db.database import initialize_database
from backend.app.db.migrations import migrate as migrate_phase1

TIME = '2026-11-01T12:00:00+00:00'  # Synthetic test metadata.
HASH = 'a' * 64


def insert(c, table, **values):
    columns = ','.join(values)
    c.execute(f"INSERT INTO {table} ({columns}) VALUES ({','.join('?' for _ in values)})",
              tuple(values.values()))


class TestGovernanceMigrations(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'test.sqlite'
        initialize_database(self.path)
        with self.connect() as c:
            migrate_phase1(c, TIME)

    def connect(self):
        c = sqlite3.connect(self.path)
        c.execute('PRAGMA foreign_keys=ON')
        return c

    def dump(self):
        with self.connect() as c:
            return tuple(c.iterdump())

    def seed(self, c):
        insert(c, 'listings', id='wse:1', district='Արաբկիր', source='wse',
               first_seen=TIME, last_seen=TIME)
        for run in ('run1', 'run2'):
            insert(c, 'ingestion_runs', id=run, source='wse', started_at=TIME,
                   completed_at=TIME, observed_at=TIME, origin='fixture',
                   fingerprint=HASH, status='completed', summary_json='{}')
            insert(c, 'listing_provenance', listing_id='wse:1', run_id=run,
                   source_id='1', original_price='200000', original_currency='AMD')
        insert(c, 'source_permission_evidence', id='e1', source='wse',
               evidence_reference='private-evidence:test', evidence_sha256=HASH,
               recorded_at=TIME, recorded_by='test', scope_summary='Synthetic scope')
        insert(c, 'source_permission_grants', id='g1', evidence_id='e1',
               purpose='noncommercial_education', permitted_uses_json='["statistical_analysis"]',
               restrictions_json='{}', coverage_start=TIME, effective_at=TIME,
               decided_at=TIME, decided_by='test', decision_reason='Synthetic decision')
        insert(c, 'source_permission_events', id='event1', grant_id='g1',
               event_type='withdrawn', effective_at=TIME, recorded_at=TIME,
               actor='test', reason='Synthetic withdrawal')
        for i in (1, 2):
            insert(c, 'listing_observations', id=f'o{i}', listing_id='wse:1',
                   ingestion_run_id=f'run{i}', source_id='1', observed_at=TIME,
                   snapshot_json='{}', material_sha256=HASH, snapshot_schema_version=1,
                   capture_method='staging_reconstruction')
            insert(c, 'observation_verifications', id=f'v{i}', observation_id=f'o{i}',
                   material_sha256=HASH, checklist_version=1, outcome='passed',
                   checks_json='{}', decided_at=TIME, decided_by='test', decision_method='automated')
        insert(c, 'feature_build_authorizations', id='b1', ingestion_run_id='run1',
               permission_grant_id='g1', purpose='statistical_analysis', evaluated_at=TIME,
               policy_version=1, outcome='allowed', reason_codes_json='[]')
        insert(c, 'feature_build_members', authorization_id='b1', observation_id='o1',
               verification_id='v1', ingestion_run_id='run1')

    def test_additive_idempotent_and_integrity(self):
        before = self.dump()
        governance.migrate_governance(self.path)
        once = self.dump()
        governance.migrate_governance(self.path)
        self.assertEqual(once, self.dump())
        self.assertTrue(set(before) <= set(once))
        with self.connect() as c:
            self.seed(c)
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_explicit_path_required_and_missing_file_not_created(self):
        with self.assertRaises(TypeError):
            governance.migrate_governance()
        for value in ('', ' '):
            with self.assertRaises(ValueError):
                governance.migrate_governance(value)
        missing = self.path.parent / 'missing.sqlite'
        with self.assertRaises(FileNotFoundError):
            governance.migrate_governance(missing)
        self.assertFalse(missing.exists())

    def test_production_symlink_and_hardlink_blocked_before_connect(self):
        symlink = self.path.parent / 'symlink.sqlite'
        symlink.symlink_to(self.path)
        hardlink = self.path.parent / 'hardlink.sqlite'
        import os
        os.link(self.path, hardlink)
        with patch.object(governance, 'DB_PATH', self.path), \
             patch.object(governance.sqlite3, 'connect', side_effect=AssertionError('opened')):
            for path in (self.path, symlink, hardlink):
                with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'Production'):
                    governance.migrate_governance(path)

    def test_import_performs_no_io(self):
        with patch.object(governance.sqlite3, 'connect', side_effect=AssertionError('opened')):
            importlib.reload(governance)

    def test_requires_phase1_without_implicit_migration(self):
        empty = self.path.parent / 'empty.sqlite'
        with sqlite3.connect(empty):
            pass
        with self.assertRaisesRegex(ValueError, 'Phase 1'):
            governance.migrate_governance(empty)
        with sqlite3.connect(empty) as c:
            self.assertEqual(c.execute('SELECT name FROM sqlite_master').fetchall(), [])

    def test_mid_migration_failure_rolls_back_all_ddl(self):
        before = self.dump()
        with patch.object(governance, 'STATEMENTS', governance.STATEMENTS + ('INVALID SQL',)):
            with self.assertRaises(sqlite3.OperationalError):
                governance.migrate_governance(self.path)
        self.assertEqual(before, self.dump())

    def test_unknown_history_and_unversioned_tables_fail_closed(self):
        with self.connect() as c:
            c.execute('CREATE TABLE source_permission_evidence (id TEXT)')
        before = self.dump()
        with self.assertRaisesRegex(ValueError, 'Unversioned'):
            governance.migrate_governance(self.path)
        self.assertEqual(before, self.dump())

    def test_immutable_all_tables_including_replace(self):
        governance.migrate_governance(self.path)
        with self.connect() as c:
            self.seed(c)
        for table in governance.TABLES:
            for operation in (f'UPDATE {table} SET rowid=rowid', f'DELETE FROM {table}',
                              f'INSERT OR REPLACE INTO {table} SELECT * FROM {table}'):
                with self.subTest(table=table, operation=operation):
                    before = self.dump()
                    with self.connect() as c:
                        c.execute('PRAGMA recursive_triggers=OFF')
                        with self.assertRaises(sqlite3.IntegrityError):
                            c.execute(operation)
                    self.assertEqual(before, self.dump())

    def test_checks_foreign_keys_and_cross_run_membership(self):
        governance.migrate_governance(self.path)
        with self.connect() as c:
            self.seed(c)
            bad = [
                "INSERT INTO source_permission_events VALUES ('bad','g1','expired',NULL,'x','x','a','r',NULL)",
                "INSERT INTO source_permission_events VALUES ('bad','missing','withdrawn',NULL,'2026-11-01','2026-11-01','a','r',NULL)",
                "INSERT INTO source_permission_events VALUES ('bad','g1','superseded','g1','2026-11-01','2026-11-01','a','r',NULL)",
                "INSERT INTO feature_build_members VALUES ('b1','o2','v2','run2')",
                "INSERT INTO feature_build_members VALUES ('b1','o2','v1','run1')",
                "INSERT INTO observation_verifications VALUES ('bad','o1','bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb',1,'passed','{}','2026-11-01','a','manual',NULL)",
                "INSERT INTO observation_verifications VALUES ('bad','o1','aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',1,'passed','{}','2026-11-01','a','manual','v2')",
            ]
            for sql in bad:
                with self.subTest(sql=sql), self.assertRaises(sqlite3.IntegrityError):
                    c.execute(sql)

    def test_alternate_unique_replace_cannot_delete_evidence(self):
        governance.migrate_governance(self.path)
        with self.connect() as c:
            self.seed(c)
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("""INSERT OR REPLACE INTO source_permission_evidence
                    SELECT 'replacement',source,evidence_reference,evidence_sha256,
                    recorded_at,recorded_by,scope_summary FROM source_permission_evidence""")

    def test_schema_drift_detected_without_repair(self):
        governance.migrate_governance(self.path)
        with self.connect() as c:
            c.execute('DROP TRIGGER source_permission_grants_no_update')
        before = self.dump()
        with self.assertRaisesRegex(ValueError, 'schema differs'):
            governance.migrate_governance(self.path)
        self.assertEqual(before, self.dump())

    def test_denied_or_failed_decisions_cannot_populate_build(self):
        governance.migrate_governance(self.path)
        with self.connect() as c:
            self.seed(c)
            insert(c, 'feature_build_authorizations', id='denied', ingestion_run_id='run1',
                   permission_grant_id='g1', purpose='statistical_analysis', evaluated_at=TIME,
                   policy_version=1, outcome='denied', reason_codes_json='["test"]')
            with self.assertRaises(sqlite3.IntegrityError):
                insert(c, 'feature_build_members', authorization_id='denied', observation_id='o1',
                       verification_id='v1', ingestion_run_id='run1')
            insert(c, 'observation_verifications', id='failed', observation_id='o1',
                   material_sha256=HASH, checklist_version=1, outcome='failed', checks_json='{}',
                   decided_at=TIME, decided_by='test', decision_method='automated')
            insert(c, 'feature_build_authorizations', id='allowed2', ingestion_run_id='run1',
                   permission_grant_id='g1', purpose='statistical_analysis', evaluated_at=TIME,
                   policy_version=1, outcome='allowed', reason_codes_json='[]')
            with self.assertRaises(sqlite3.IntegrityError):
                insert(c, 'feature_build_members', authorization_id='allowed2', observation_id='o1',
                       verification_id='failed', ingestion_run_id='run1')

    def test_expiry_bounds_and_json_types(self):
        governance.migrate_governance(self.path)
        with self.connect() as c:
            self.seed(c)
            for field, value in (('expires_at', '2026-10-01'), ('coverage_end', '2026-10-01'),
                                 ('expires_at', 'bad date'), ('permitted_uses_json', '{}'),
                                 ('permitted_uses_json', '[]'), ('restrictions_json', '[]'),
                                 ('purpose', 'commercial')):
                columns = [r[1] for r in c.execute('PRAGMA table_info(source_permission_grants)')]
                values = dict(zip(columns, c.execute('SELECT * FROM source_permission_grants').fetchone()))
                values.update(id='bad', **{field: value})
                with self.subTest(field=field, value=value), self.assertRaises(sqlite3.IntegrityError):
                    insert(c, 'source_permission_grants', **values)


if __name__ == '__main__':
    unittest.main()
