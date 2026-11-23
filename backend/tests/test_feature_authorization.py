"""Step 4: synthetic permission and temporary SQLite databases only."""
import copy
import io
import json
import os
import sqlite3
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

from backend.tests import test_observation_verification as observation_tests
from backend.tests.test_observation_verification import ROW, TIME
from backend.tests.test_source_permissions import EVIDENCE, GRANT
from backend.app.db.permission_repository import manage_permission
from backend.app.db.observation_repository import manage_observation
from backend.app.db import feature_authorization_repository as repo
from backend.app.db.ingestion_repository import commit_ingestion
from backend.app.ingestion.wse_pipeline import process_properties
from scripts.authorize_features import main


class TestFeatureAuthorization(unittest.TestCase):
    sql = observation_tests.TestObservationVerification.sql
    dump = observation_tests.TestObservationVerification.dump
    capture_now = observation_tests.TestObservationVerification.capture_now

    def setUp(self):
        observation_tests.TestObservationVerification.setUp(self)
        self.capture_now()
        manage_observation(self.path, 'verify', self.verify, commit=True)
        manage_permission(self.path, 'evidence', copy.deepcopy(EVIDENCE), commit=True)
        manage_permission(self.path, 'grant', copy.deepcopy(GRANT), commit=True)
        self.request = dict(id='build1', ingestion_run_id=self.run, purpose='statistical_analysis',
            evaluated_at=self.verify['decided_at'], noncommercial=True, excludes_personal_data=True)

    def evaluate(self, **changes):
        return repo.authorize_features(self.path, dict(self.request, **changes))

    def test_preview_commit_exact_pairs_and_legacy(self):
        before = self.dump()
        report = self.evaluate()
        self.assertEqual(report['outcome'], 'allowed')
        self.assertEqual(before, self.dump())
        self.assertEqual(report['members'][0]['observation_id'], 'o1')
        self.assertEqual(report['members'][0]['verification_id'], 'v1')
        legacy = self.sql('SELECT verification_status,usage_permission FROM listings')
        repo.authorize_features(self.path, self.request, commit=True)
        self.assertEqual(self.sql('SELECT authorization_id,observation_id,verification_id,ingestion_run_id FROM feature_build_members'), [('build1', 'o1', 'v1', self.run)])
        self.assertEqual(legacy, self.sql('SELECT verification_status,usage_permission FROM listings'))

    def test_permission_missing(self):
        # A separate temporary fixture without permission; no governance deletes.
        from backend.app.db.database import initialize_database
        from backend.app.db.migrations import migrate
        from backend.app.db.approval_migrations import migrate_governance
        path = self.path.parent / 'empty.sqlite'
        initialize_database(path)
        with sqlite3.connect(path) as c:
            migrate(c, TIME)
        migrate_governance(path)
        run = commit_ingestion(process_properties([ROW], observed_at=TIME), path)
        request = dict(self.request, ingestion_run_id=run, evaluated_at='2099-01-01T00:00:00Z')
        report = repo.authorize_features(path, request)
        self.assertIn('permission_missing_permission', report['reason_codes'])
        with self.assertRaises(ValueError):
            repo.authorize_features(path, request, commit=True)
        with sqlite3.connect(path) as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM feature_build_authorizations').fetchone()[0], 0)

    def test_expiry_boundary_and_denied_audit(self):
        # New grant supersedes original; expiry is exclusive.
        grant = dict(GRANT, id='g2', expires_at=self.request['evaluated_at'])
        manage_permission(self.path, 'grant', grant, commit=True)
        self.event('superseded', replacement_grant_id='g2')
        report = self.evaluate()
        self.assertEqual(report['outcome'], 'denied')
        self.assertIn('permission_expired', report['reason_codes'])
        # Multiple candidates cannot be arbitrarily assigned as the FK.
        with self.assertRaises(ValueError):
            repo.authorize_features(self.path, self.request, commit=True)

    def event(self, kind, **extra):
        data = dict(id='event1', grant_id='g1', event_type=kind, effective_at=TIME,
                    recorded_at=TIME, actor='synthetic-reviewer', **extra)
        manage_permission(self.path, 'event', data, commit=True)

    def test_withdrawal_denied_audit(self):
        self.event('withdrawn')
        report = repo.authorize_features(self.path, self.request, commit=True)
        self.assertEqual(report['outcome'], 'denied')
        self.assertIn('permission_withdrawn', report['reason_codes'])
        self.assertEqual(self.sql('SELECT COUNT(*) FROM feature_build_members'), [(0,)])

    def test_supersession_and_ambiguity(self):
        manage_permission(self.path, 'grant', dict(GRANT, id='g2', coverage_end='2099-01-01T00:00:00Z'), commit=True)
        self.assertIn('permission_ambiguous_overlapping_grants', self.evaluate()['reason_codes'])
        self.event('superseded', replacement_grant_id='g2')
        report = self.evaluate()
        self.assertEqual(report['outcome'], 'allowed')
        self.assertEqual(report['permission_grant_id'], 'g2')

    def test_coverage_and_conditions(self):
        self.assertEqual(self.evaluate(noncommercial=False)['outcome'], 'denied')
        self.assertEqual(self.evaluate(excludes_personal_data=False)['outcome'], 'denied')
        self.assertEqual(self.evaluate(purpose='educational_presentation')['outcome'], 'denied')
        self.assertEqual(self.evaluate(purpose='educational_presentation', attribution=True)['outcome'], 'allowed')
        with self.assertRaises(ValueError):
            self.evaluate(purpose='commercial')
        self.event('superseded', replacement_grant_id=self.add_outside_coverage_grant())
        self.assertIn('permission_outside_observation_coverage', self.evaluate()['reason_codes'])

    def add_outside_coverage_grant(self):
        manage_permission(self.path, 'grant', dict(GRANT, id='g2', coverage_start='2026-11-02T00:00:00Z'), commit=True)
        return 'g2'

    def test_material_change_denies_entire_run(self):
        self.sql('UPDATE listings SET area_sqm=65')
        report = self.evaluate()
        self.assertEqual(report['outcome'], 'denied')
        self.assertEqual(report['members'], [])
        self.assertIn('selected_run_incompatible', report['reason_codes'])

    def test_missing_decision_and_cross_run(self):
        result = process_properties([ROW], observed_at=TIME)
        run2 = commit_ingestion(result, self.path)
        manage_observation(self.path, 'capture', dict(self.capture, id='o2', ingestion_run_id=run2), commit=True)
        request = dict(self.request, ingestion_run_id=run2, evaluated_at='2099-01-01T00:00:00Z')
        report = repo.authorize_features(self.path, request)
        self.assertEqual(report['outcome'], 'denied')
        self.assertEqual(report['excluded'], [{'reason_code': 'missing_or_incompatible_verification'}])
        # A pass on run1 cannot be borrowed; run1 itself is stale after replay.
        self.assertIn('selected_run_incompatible', self.evaluate(evaluated_at='2099-01-01T00:00:00Z')['reason_codes'])

    def test_repeated_run_uses_its_own_explicit_decision(self):
        result = process_properties([ROW], observed_at=TIME)
        run2 = commit_ingestion(result, self.path)
        manage_observation(self.path, 'capture', dict(self.capture, id='o2', ingestion_run_id=run2), commit=True)
        completion = self.sql('SELECT completed_at FROM ingestion_runs WHERE id=?', (run2,))[0][0]
        manage_observation(self.path, 'verify', dict(self.verify, id='v2', observation_id='o2', decided_at=completion), commit=True)
        report = self.evaluate(ingestion_run_id=run2, evaluated_at=completion)
        self.assertEqual(report['outcome'], 'allowed')
        self.assertEqual([(p['observation_id'], p['verification_id']) for p in report['members']], [('o2', 'v2')])

    def test_permission_effective_and_coverage_endpoints(self):
        # Both coverage endpoints include the exact observation timestamp.
        manage_permission(self.path, 'grant', dict(GRANT, id='g2', coverage_start=TIME, coverage_end=TIME), commit=True)
        self.event('superseded', replacement_grant_id='g2')
        self.assertEqual(self.evaluate()['outcome'], 'allowed')
        manage_permission(self.path, 'grant', dict(GRANT, id='g3', effective_at='2099-01-01T00:00:00Z'), commit=True)
        manage_permission(self.path, 'event', dict(id='event2', grant_id='g2', event_type='superseded', replacement_grant_id='g3', effective_at=TIME, recorded_at=TIME, actor='synthetic'), commit=True)
        self.assertIn('permission_not_yet_effective', self.evaluate()['reason_codes'])

    def test_outdated_or_failed_latest_decision(self):
        for version, outcome, checks in ((2, 'passed', '{}'), (1, 'failed', '{}'), (1, 'passed', '{}')):
            # Append a supersession chain; no audit updates.
            previous = self.sql('SELECT id FROM observation_verifications ORDER BY rowid DESC LIMIT 1')[0][0]
            identity = 'v' + str(self.sql('SELECT COUNT(*) FROM observation_verifications')[0][0] + 1)
            self.sql('INSERT INTO observation_verifications VALUES (?,?,?,?,?,?,?,?,?,?)',
                (identity, 'o1', self.sql('SELECT material_sha256 FROM listing_observations')[0][0], version,
                 outcome, checks, self.verify['decided_at'], 'synthetic', 'automated', previous))
            self.assertEqual(self.evaluate()['outcome'], 'denied')

    def test_future_decision_not_used(self):
        manage_observation(self.path, 'verify', dict(self.verify, id='v2', decided_at='2099-01-01T00:00:00Z', supersedes_id='v1'), commit=True)
        self.assertEqual(self.evaluate()['outcome'], 'denied')

    def test_rejected_and_quarantined_review_items(self):
        for outcome in ('rejected', 'quarantined'):
            self.sql("INSERT INTO listing_review_items(run_id,source_id,outcome,sanitized_record_json,reasons_json,related_ids_json) VALUES (?,?,?,'{}','[]','[]')", (self.run, '1', outcome))
            self.assertEqual(self.evaluate()['members'], [])
            self.assertEqual(self.evaluate()['outcome'], 'denied')

    def test_provenance_mismatch_and_missing(self):
        self.sql("UPDATE listing_provenance SET source_id='2'")
        self.assertEqual(self.evaluate()['outcome'], 'denied')
        self.sql('DELETE FROM listing_provenance')
        self.assertIn('run_provenance_count_mismatch', self.evaluate()['reason_codes'])

    def test_atomic_rollback_after_member_insert(self):
        before = self.dump()
        original = repo._insert
        def fail(c, table, row):
            original(c, table, row)
            if table == 'feature_build_members':
                raise RuntimeError('synthetic failure')
        with patch.object(repo, '_insert', side_effect=fail):
            with self.assertRaises(RuntimeError):
                repo.authorize_features(self.path, self.request, commit=True)
        self.assertEqual(before, self.dump())

    def test_duplicates_append_only_and_integrity(self):
        repo.authorize_features(self.path, self.request, commit=True)
        with self.assertRaises(ValueError):
            repo.authorize_features(self.path, self.request, commit=True)
        repo.authorize_features(self.path, dict(self.request, id='build2'), commit=True)
        self.assertEqual(self.sql('SELECT COUNT(*) FROM feature_build_members'), [(2,)])
        for table in ('feature_build_authorizations', 'feature_build_members'):
            with self.assertRaises(sqlite3.IntegrityError):
                self.sql(f'DELETE FROM {table}')
        self.assertEqual(self.sql('PRAGMA foreign_key_check'), [])
        self.assertEqual(self.sql('PRAGMA integrity_check'), [('ok',)])

    def test_protected_paths(self):
        alias = self.path.parent / 'alias.sqlite'
        alias.symlink_to(self.path)
        hard = self.path.parent / 'hard.sqlite'
        os.link(self.path, hard)
        for variable in ('RENTWISE_STAGE_DB', 'RENTWISE_REPLAY_DB'):
            with patch.dict(os.environ, {variable: str(self.path)}):
                for path in (self.path, alias, hard):
                    with self.assertRaises(ValueError):
                        repo.authorize_features(path, self.request, commit=True)
        with patch('backend.app.db.permission_repository.DB_PATH', self.path):
            with self.assertRaises(ValueError):
                repo.authorize_features(alias, self.request, commit=True)

    def test_privacy_cli_and_unknown_metadata(self):
        before = self.dump()
        metadata = self.path.parent / 'request.json'
        metadata.write_text(json.dumps(self.request))
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(['--db', str(self.path), '--metadata', str(metadata)]), 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report['mode'], 'report-only')
        for forbidden in ('private-evidence:', 'district', 'latitude', 'snapshot_json', 'evidence_sha256'):
            self.assertNotIn(forbidden, output.getvalue())
        self.assertEqual(before, self.dump())
        metadata.write_text(json.dumps(dict(self.request, phone='PRIVATE_SENTINEL')))
        error = io.StringIO()
        with redirect_stderr(error):
            self.assertEqual(main(['--db', str(self.path), '--metadata', str(metadata), '--commit']), 1)
        self.assertNotIn('PRIVATE_SENTINEL', error.getvalue())
        self.assertEqual(before, self.dump())


if __name__ == '__main__':
    unittest.main()
