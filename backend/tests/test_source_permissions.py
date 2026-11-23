"""Source permissions: synthetic metadata and temporary databases only."""
import copy
import hashlib
import io
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from backend.app.db.approval_migrations import migrate_governance
from backend.app.db.database import initialize_database
from backend.app.db.migrations import migrate
from backend.app.db import permission_repository as repository
from backend.app.governance.permission_policy import USES, evaluate_permission, utc
from scripts.manage_source_permission import main

TIME = '2026-11-01T12:00:00+00:00'
EVIDENCE = dict(id='e1', evidence_reference='private-evidence:synthetic-001',
                evidence_sha256=hashlib.sha256(b'Synthetic test evidence only').hexdigest(),
                recorded_at=TIME, recorded_by='reviewer-001')
GRANT = dict(id='g1', evidence_id='e1', permitted_uses=sorted(USES),
             coverage_start='2026-10-01T00:00:00Z', effective_at=TIME,
             decided_at=TIME, decided_by='reviewer-001')
REQUEST = dict(source='wse', purpose='statistical_analysis', observed_at=TIME,
               evaluated_at=TIME, noncommercial=True, excludes_personal_data=True)


class TestSourcePermissions(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'test.sqlite'
        initialize_database(self.path)
        with sqlite3.connect(self.path) as c:
            migrate(c, TIME)
        migrate_governance(self.path)

    def dump(self):
        with sqlite3.connect(self.path) as c:
            return tuple(c.iterdump())

    def register(self, grant=None):
        repository.manage_permission(self.path, 'evidence', EVIDENCE, commit=True)
        repository.manage_permission(self.path, 'grant', grant or GRANT, commit=True)

    def evaluate(self, **changes):
        return repository.evaluate_database(self.path, **dict(REQUEST, **changes))

    def test_report_only_defaults_do_not_write(self):
        before = self.dump()
        report = repository.manage_permission(self.path, 'evidence', EVIDENCE)
        self.assertEqual(report['mode'], 'report-only')
        self.assertEqual(before, self.dump())
        self.assertEqual(self.evaluate()['outcome'], 'denied')

    def test_scope_boundaries_and_no_listing_updates(self):
        with sqlite3.connect(self.path) as c:
            c.execute("INSERT INTO listings (id,district,source,first_seen,last_seen) VALUES ('wse:test','Արաբկիր','wse',?,?)", (TIME, TIME))
            listing_before = c.execute('SELECT * FROM listings').fetchall()
        self.register()
        before = self.dump()
        for purpose in USES:
            self.assertEqual(self.evaluate(purpose=purpose, attribution=True)['outcome'], 'allowed')
        for purpose in ('commercial_use', 'redistribution', 'raw_listing_publication', 'unknown'):
            self.assertEqual(self.evaluate(purpose=purpose)['outcome'], 'denied')
        for update in ({'source': 'other'}, {'noncommercial': False}, {'excludes_personal_data': False},
                       {'purpose': 'educational_presentation', 'attribution': False}):
            self.assertEqual(self.evaluate(**update)['outcome'], 'denied')
        self.assertEqual(before, self.dump())
        with sqlite3.connect(self.path) as c:
            self.assertEqual(listing_before, c.execute('SELECT * FROM listings').fetchall())

    def test_dates_utc_expiry_and_coverage(self):
        self.register(dict(GRANT, coverage_end='2026-11-02T00:00:00Z', expires_at='2026-11-03T00:00:00Z'))
        self.assertEqual(self.evaluate(observed_at='2026-11-01T16:00:00+04:00')['outcome'], 'allowed')
        self.assertEqual(utc(TIME), utc('2026-11-01T16:00:00+04:00'))
        for changes, reason in (
            ({'evaluated_at': '2026-11-03T00:00:00Z'}, 'expired'),
            ({'observed_at': '2026-09-30T00:00:00Z'}, 'outside_observation_coverage'),
            ({'observed_at': '2026-11-02T00:00:01Z', 'evaluated_at': '2026-11-02T01:00:00Z'}, 'outside_observation_coverage'),
            ({'observed_at': '2026-11-02T00:00:00Z'}, 'future_observation'),
            ({'evaluated_at': '2026-11-01'}, 'invalid_timestamp')):
            self.assertIn(reason, self.evaluate(**changes)['reason_codes'])

    def test_effective_date_boundary(self):
        self.register(dict(GRANT, effective_at='2026-11-02T00:00:00Z'))
        self.assertIn('not_yet_effective', self.evaluate()['reason_codes'])
        self.assertEqual(self.evaluate(evaluated_at='2026-11-02T00:00:00Z')['outcome'], 'allowed')

    def test_withdrawal_boundary_and_append_only(self):
        self.register()
        event = dict(id='withdraw1', grant_id='g1', event_type='withdrawn',
                     effective_at='2026-11-02T00:00:00Z', recorded_at=TIME, actor='reviewer-001')
        repository.manage_permission(self.path, 'event', event, commit=True)
        self.assertEqual(self.evaluate()['outcome'], 'allowed')
        self.assertIn('withdrawn', self.evaluate(evaluated_at='2026-11-02T00:00:00Z')['reason_codes'])
        with sqlite3.connect(self.path) as c:
            for table in ('source_permission_evidence', 'source_permission_grants', 'source_permission_events'):
                with self.assertRaises(sqlite3.IntegrityError):
                    c.execute(f'DELETE FROM {table}')

    def test_supersession_and_ambiguous_overlap(self):
        self.register()
        repository.manage_permission(self.path, 'grant', dict(GRANT, id='g2', coverage_start='2026-10-02T00:00:00Z'), commit=True)
        self.assertIn('ambiguous_overlapping_grants', self.evaluate()['reason_codes'])
        repository.manage_permission(self.path, 'event', dict(id='s1', grant_id='g1', event_type='superseded',
            replacement_grant_id='g2', effective_at=TIME, recorded_at=TIME, actor='reviewer-001'), commit=True)
        self.assertEqual(self.evaluate()['grant_id'], 'g2')

    def test_missing_evidence_unsupported_scope_and_malformed_records(self):
        with self.assertRaises(ValueError):
            repository.manage_permission(self.path, 'grant', GRANT, commit=True)
        self.assertIn('missing_permission', self.evaluate()['reason_codes'])
        self.register()
        with repository.permission_connection(self.path) as c:
            e = [dict(r) for r in c.execute('SELECT * FROM source_permission_evidence')]
            g = [dict(r) for r in c.execute('SELECT * FROM source_permission_grants')]
        self.assertIn('missing_evidence', evaluate_permission([], g, [], **REQUEST)['reason_codes'])
        bad = copy.deepcopy(g); bad[0]['restrictions_json'] = '{}'
        self.assertIn('ambiguous_permission_records', evaluate_permission(e, bad, [], **REQUEST)['reason_codes'])

    def test_duplicates_are_explicit_errors(self):
        self.register()
        before = self.dump()
        for op, data in (('evidence', EVIDENCE), ('evidence', dict(EVIDENCE, id='e2')),
                         ('grant', GRANT), ('grant', dict(GRANT, id='g2'))):
            with self.assertRaises(ValueError):
                repository.manage_permission(self.path, op, data, commit=True)
        self.assertEqual(before, self.dump())

    def test_duplicate_events_and_transaction_rollback(self):
        self.register()
        event = dict(id='w1', grant_id='g1', event_type='withdrawn', effective_at=TIME,
                     recorded_at=TIME, actor='reviewer-001')
        repository.manage_permission(self.path, 'event', event, commit=True)
        before = self.dump()
        with self.assertRaises(ValueError):
            repository.manage_permission(self.path, 'event', dict(event, id='w2'), commit=True)
        self.assertEqual(before, self.dump())
        real_connect = sqlite3.connect
        class FailCommit(sqlite3.Connection):
            def commit(self):
                raise sqlite3.OperationalError('Injected commit failure')
        def connect(*args, **kwargs):
            return real_connect(*args, **kwargs, factory=FailCommit)
        with patch.object(repository.sqlite3, 'connect', side_effect=connect):
            with self.assertRaises(sqlite3.OperationalError):
                repository.manage_permission(self.path, 'evidence',
                    dict(EVIDENCE, id='e2', evidence_sha256='b'*64), commit=True)
        self.assertEqual(before, self.dump())
        with sqlite3.connect(self.path) as c:
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_privacy_allowlist(self):
        for data in (dict(EVIDENCE, correspondence='SECRET'), dict(EVIDENCE, email='SECRET'),
                     dict(EVIDENCE, evidence_reference='https://private.example/SECRET'),
                     dict(EVIDENCE, recorded_by='name@example.com')):
            before = self.dump()
            with self.assertRaises(ValueError):
                repository.manage_permission(self.path, 'evidence', data, commit=True)
            self.assertEqual(before, self.dump())
        self.register()
        self.assertNotIn('SECRET', '\n'.join(self.dump()))

    def test_path_protection_before_connect(self):
        alias = self.path.parent / 'alias.sqlite'; alias.symlink_to(self.path)
        hard = self.path.parent / 'hard.sqlite'; os.link(self.path, hard)
        with patch.object(repository, 'DB_PATH', self.path), patch('sqlite3.connect', side_effect=AssertionError('opened')):
            for path in (self.path, alias, hard):
                with self.assertRaises(ValueError):
                    repository.manage_permission(path, 'evidence', EVIDENCE, commit=True)
        with patch.dict(os.environ, {'RENTWISE_STAGE_DB': str(self.path)}), patch('sqlite3.connect', side_effect=AssertionError('opened')):
            with self.assertRaises(ValueError):
                repository.manage_permission(self.path, 'evidence', EVIDENCE, commit=True)

    def test_cli_status_unmigrated_does_not_migrate(self):
        empty = self.path.parent / 'unmigrated.sqlite'
        with sqlite3.connect(empty):
            pass
        before = empty.read_bytes()
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(['--db', str(empty), 'status']), 0)
        self.assertFalse(json.loads(output.getvalue())['schema_available'])
        self.assertEqual(before, empty.read_bytes())

    def test_cli_preview_and_errors_do_not_echo_private_data(self):
        metadata = self.path.parent / 'metadata.json'
        metadata.write_text(json.dumps(EVIDENCE))
        before = self.dump()
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(['--db', str(self.path), 'evidence', '--metadata', str(metadata)]), 0)
        self.assertEqual(before, self.dump())
        metadata.write_text('{"correspondence":"SECRET"}')
        with redirect_stderr(io.StringIO()) as error:
            self.assertEqual(main(['--db', str(self.path), 'evidence', '--metadata', str(metadata)]), 1)
        self.assertNotIn('SECRET', error.getvalue())


if __name__ == '__main__':
    unittest.main()
