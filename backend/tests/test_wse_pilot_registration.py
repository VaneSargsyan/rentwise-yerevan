"""Full district-only registration and governance replay with invented receipts."""
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from backend.app.datasets import wse_pilot_registration as registration, wse_staging
from backend.app.datasets.extraction import extract_dataset
from backend.app.db.feature_authorization_repository import authorize_features
from backend.app.db.permission_repository import manage_permission
from backend.app.db.wse_pilot_scope import PILOT_RUN
from backend.app.ingestion import wse_catalog_storage
from backend.app.ingestion.wse_catalog import Listing
from backend.tests.test_source_permissions import EVIDENCE, GRANT

AT = '2026-11-23T06:00:00+00:00'
LATER = '2026-11-23T06:01:00+00:00'


class WsePilotRegistrationTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.stage = root / 'rentwise-wse-stage-fixture.sqlite3'
        self.gov = root / 'pilot-governance.sqlite3'
        self.evidence = root / 'test-evidence'
        proof = b'Invented denomination evidence fixture'
        self.evidence.write_bytes(proof)
        allow = SimpleNamespace(decision='allow')
        decisions = dict.fromkeys(('local_analytical_storage', 'cleaning_transformation', 'public_api_collection'), allow)
        for module in (registration, wse_staging, wse_catalog_storage):
            override = patch.object(module, 'authorize_catalog', return_value=decisions)
            override.start()
            self.addCleanup(override.stop)
        listings = [Listing(str(i), f'https://wse.am/snyat/invented-street-99-{i}', AT if i == 1 else LATER,
                            'Արաբկիր', str(150000 + i * 10000), 'AMD', '60', 2, 3, 8)
                    for i in range(1, 4)]
        listings.append(replace(listings[-1], source_id='4', source_url='https://wse.am/snyat/test-4',
                                asking_amount='500', asking_currency='USD'))
        wse_catalog_storage.store_pilot(self.stage, PILOT_RUN, dict(input_kind='real_data', listings=listings,
            quarantine=[], catalog_pages=1, requests=[], discovered=4, duplicate_links=0, unprocessed=0,
            stop_reason=None, coverage='bounded_partial_sample'))
        report = registration.register_pilot(self.stage, None)
        self.metadata = dict(receipt_sha256=report['receipt_sha256'],
                             evidence_sha256=hashlib.sha256(proof).hexdigest(), confirmed_amd_source_ids=['1', '2', '3'])

    def register(self, **overrides):
        return registration.register_pilot(self.stage, self.gov, metadata=self.metadata | overrides,
                                           evidence=self.evidence, operator='fixture-operator', commit=True)

    def test_usd_wrong_digest_and_unconfirmed_commit_fail_without_writing(self):
        with self.assertRaises(ValueError):
            self.register(confirmed_amd_source_ids=['4'])
        with self.assertRaises(ValueError):
            self.register(evidence_sha256='0' * 64)
        with self.assertRaises(ValueError):
            registration.register_pilot(self.stage, self.gov, commit=True)
        self.assertFalse(self.gov.exists())

    def test_registration_denial_authorization_isolation_and_revocation(self):
        before = self.stage.read_bytes()
        self.assertEqual(self.register()['run_id'], PILOT_RUN)
        with self.assertRaises(FileExistsError):
            self.register()
        self.assertEqual(self.stage.read_bytes(), before)
        with sqlite3.connect(self.gov) as c:
            self.assertEqual(c.execute(
                'SELECT COUNT(*) FROM listings WHERE latitude IS NOT NULL OR longitude IS NOT NULL OR source_url IS NOT NULL'
            ).fetchone()[0], 0)
            self.assertEqual(c.execute('SELECT COUNT(DISTINCT observed_at) FROM listing_observations').fetchone()[0], 2)
        with self.assertRaises(PermissionError):
            wse_staging.wse_pilot_statistics(self.stage, self.gov, analysis_id='analysis', presentation_id='show')
        manage_permission(self.gov, 'evidence', EVIDENCE, commit=True)
        manage_permission(self.gov, 'grant', GRANT, commit=True)
        now = datetime.now(timezone.utc).isoformat()
        common = dict(ingestion_run_id=PILOT_RUN, evaluated_at=now, noncommercial=True,
                      excludes_personal_data=True, attribution=True)
        for identity, purpose in (('analysis', 'statistical_analysis'), ('show', 'educational_presentation')):
            self.assertEqual(authorize_features(self.gov, dict(common, id=identity, purpose=purpose),
                                               commit=True)['outcome'], 'allowed')
            if identity == 'analysis':
                with self.assertRaises(PermissionError):
                    wse_staging.wse_pilot_statistics(self.stage, self.gov, analysis_id='analysis', presentation_id='show')
        denied = authorize_features(self.gov, dict(common, id='train', purpose='ml_training'))
        self.assertIn('district_only_purpose_denied', denied['reason_codes'])
        _, ordinary = extract_dataset(self.gov, ingestion_run_id=PILOT_RUN, authorization_id='analysis',
            purpose='statistical_analysis', evaluated_at=now, noncommercial=True, excludes_personal_data=True)
        self.assertIn('unsupported_verification_profile', ordinary['reason_codes'])
        result = wse_staging.wse_pilot_statistics(self.stage, self.gov, analysis_id='analysis', presentation_id='show')
        self.assertEqual(result['included_count'], 3)
        self.assertNotIn('invented-street', str(result))
        rows, quarantine, _ = wse_staging._read_run(self.stage, PILOT_RUN, 'real_data')
        with patch.object(wse_staging, '_read_run', return_value=(rows, quarantine, '0' * 64)):
            with self.assertRaisesRegex(PermissionError, 'receipt_mismatch'):
                wse_staging.wse_pilot_statistics(self.stage, self.gov, analysis_id='analysis', presentation_id='show')
        manage_permission(self.gov, 'event', dict(id='withdraw-test', grant_id='g1', event_type='withdrawn',
            effective_at=now, recorded_at=now, actor='fixture-operator'), commit=True)
        with self.assertRaises(PermissionError):
            wse_staging.wse_pilot_statistics(self.stage, self.gov, analysis_id='analysis', presentation_id='show')
