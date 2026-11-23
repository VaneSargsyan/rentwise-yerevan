"""Operator scope checks using invented evidence in a private temporary directory."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from backend.app.governance import wse_pilot_authority as authority
from backend.app.governance.operational_authorization import evaluate_operational_authorization
from backend.app.ingestion import wse_catalog, wse_catalog_storage

AT = '2026-11-22T10:00:00Z'


class WsePilotAuthorityTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        content = b'Invented test fixture with explicit pilot scope.'
        self.digest = hashlib.sha256(content).hexdigest()
        self.evidence = self.root / f'evidence-{self.digest}.bin'
        self.evidence.write_bytes(content)
        self.evidence.chmod(0o600)
        env = patch.dict('os.environ', {authority.DIRECTORY_ENV: str(self.root)})
        env.start()
        self.addCleanup(env.stop)
        self.scope = dict(basis='explicit_scope', evidence_sha256=self.digest,
                          source_message_reference='fixture-message', issuer_identity='invented-issuer',
                          correspondence_at='2026-11-18T00:00:00Z', recorded_at='2026-11-19T00:00:00Z',
                          valid_from='2026-11-20T00:00:00Z', valid_until='2026-12-01T00:00:00Z')
        self.record = dict(schema_version='1.0.0', decision_id='fixture-decision', operator_id='fixture-operator',
                           project='RentWise Yerevan educational project', source='wse',
                           source_identity=authority.SOURCE_IDENTITY, scope_id=authority.SCOPE,
                           catalog_url=authority.CATALOG_URL, operation='manual_snapshot', planned_run_id='fixture-run',
                           max_catalog_requests=2, max_detail_requests=30, personal_contacts=False, redistribution=False,
                           unattended_scheduling=False, decisions={purpose:self.scope for purpose in authority.PURPOSES})

    def write(self, **changes):
        path = self.root / authority.RECORD_NAME
        path.write_text(json.dumps(self.record | changes))
        path.chmod(0o600)

    def decision(self, at=AT, **changes):
        request = dict(schema_version='1.0.0', source='wse', source_identity=authority.SOURCE_IDENTITY,
                       planned_run_id='fixture-run', purpose='public_api_collection',
                       operation='manual_snapshot', scope_id=authority.SCOPE)
        return evaluate_operational_authorization(request | changes, evaluated_at=at)

    def test_documented_exact_scope_allows_only_manual_pilot_purposes(self):
        self.write()
        for purpose in authority.PURPOSES:
            decision = self.decision(purpose=purpose)
            self.assertEqual(decision.decision, 'allow')
            self.assertEqual(decision.evidence_reference, self.record['decision_id'])
            self.assertTrue(decision.operational_authorization)
            self.assertFalse(decision.real_data_eligible)

    def test_expiry_and_revocation_deny(self):
        self.write()
        self.assertIn('expired_decision', self.decision(at='2026-12-01T00:00:00Z').reason_codes)
        (self.root / 'revoked').touch()
        self.assertEqual(self.decision().reason_codes, ['revoked_decision'])

    def test_operation_purpose_run_source_and_scope_mismatch_deny(self):
        self.write()
        for changes in (dict(operation='recurring_snapshot'), dict(purpose='ml_training'),
                        dict(purpose='public_display'), dict(planned_run_id='other-run'),
                        dict(scope_id='other-scope'), dict(source='cba')):
            self.assertEqual(self.decision(**changes).decision, 'deny')
        self.write(max_detail_requests=31)
        self.assertEqual(self.decision().decision, 'deny')

    def test_downstream_entries_do_not_enable_pilot_authorization(self):
        downstream = ('statistical_analysis', 'ml_training', 'automated_recurring_collection')
        self.write(decisions=dict(self.record['decisions'], **dict.fromkeys(downstream, self.scope)))
        for purpose in downstream:
            self.assertEqual(self.decision(purpose=purpose).reason_codes, ['wse_scope_mismatch'])

    def test_unreviewed_tampered_and_missing_evidence_denied(self):
        self.assertEqual(self.decision().reason_codes, ['wse_operator_record_missing'])
        self.write()
        self.evidence.write_bytes(b'changed')
        self.assertEqual(self.decision().reason_codes, ['wse_correspondence_digest_mismatch'])
        self.evidence.unlink()
        self.assertEqual(self.decision().reason_codes, ['wse_scope_evidence_missing'])

    def test_general_education_cannot_authorize_collection_or_storage(self):
        for scope in (dict(self.scope, basis='general_educational_use'),
                      dict(self.scope, evidence_sha256=sorted(authority.GENERAL_EVIDENCE)[0])):
            self.write(decisions={purpose: scope for purpose in authority.PURPOSES})
            for purpose in ('public_api_collection', 'local_analytical_storage'):
                self.assertEqual(self.decision(purpose=purpose).reason_codes, ['wse_explicit_scope_evidence_required'])
            def evaluated(request):
                return evaluate_operational_authorization(request, evaluated_at=AT)

            with patch.object(wse_catalog, 'evaluate_operational_authorization', side_effect=evaluated), \
                 patch.object(wse_catalog.httpx, 'Client', side_effect=AssertionError('network')):
                self.assertEqual(wse_catalog.run_live('fixture-run', self.root / 'unopened')['status'], 'denied')
            with patch.object(wse_catalog, 'evaluate_operational_authorization', side_effect=evaluated), \
                 patch.object(wse_catalog_storage, 'staging_path', side_effect=AssertionError('storage')):
                with self.assertRaisesRegex(ValueError, 'staging_authorization_denied'):
                    wse_catalog_storage.store_pilot(self.root / 'unopened', 'fixture-run', {'input_kind': 'real_data'})

    def test_collection_record_cannot_inherit_storage_and_revocation_is_per_purpose(self):
        self.write(decisions={'public_api_collection': self.scope})
        self.assertEqual(self.decision().decision, 'allow')
        self.assertEqual(self.decision(purpose='local_analytical_storage').reason_codes, ['wse_purpose_not_documented'])
        self.write(decisions={'public_api_collection': self.scope,
                              'local_analytical_storage': dict(self.scope, revoked_at=AT)})
        self.assertEqual(self.decision(purpose='local_analytical_storage').reason_codes, ['revoked_decision'])
        self.assertEqual(self.decision().decision, 'allow')

    def test_public_permissions_and_old_signed_files_are_refused(self):
        (self.root / 'grant.json').write_text('{}')
        self.assertEqual(self.decision().reason_codes, ['wse_operator_record_missing'])
        self.write()
        (self.root / authority.RECORD_NAME).chmod(0o644)
        self.assertEqual(self.decision().reason_codes, ['invalid_wse_authority_configuration'])

    def test_revocation_after_first_response_stops_before_next_request_and_staging(self):
        self.write()
        html = (Path(__file__).parent / 'fixtures/wse_catalog/catalog.html').read_text()

        def first_response(client, url):
            self.assertEqual(url, authority.CATALOG_URL)
            (self.root / 'revoked').touch()
            return 200, 'text/html', html, None

        def evaluated(request):
            return evaluate_operational_authorization(request, evaluated_at=AT)

        with patch.object(wse_catalog, 'evaluate_operational_authorization', side_effect=evaluated), \
             patch.object(wse_catalog, '_http_fetch', side_effect=first_response) as fetch, \
             patch.object(wse_catalog, 'sleep'), \
             patch.object(wse_catalog_storage, 'store_pilot', side_effect=AssertionError('staging')) as store:
            result = wse_catalog.run_live('fixture-run', self.root / 'rentwise-wse-stage-fixture.sqlite3')
        self.assertEqual(result['status'], 'denied')
        self.assertEqual(result['requests'], [{'kind': 'catalog', 'status': 200}])
        self.assertEqual(result['stop_reason'], 'wse_pilot_authorization_lost')
        fetch.assert_called_once()
        store.assert_not_called()
