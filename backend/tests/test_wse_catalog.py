"""Local invented HTML; no source contact or production database access."""
from dataclasses import asdict, replace
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx

from backend.app.ingestion import wse_catalog as catalog
from backend.app.ingestion import wse_catalog_storage as storage

ROOT = Path(__file__).parent / 'fixtures/wse_catalog'
CATALOG = (ROOT / 'catalog.html').read_text()
DETAIL = (ROOT / 'detail.html').read_text()
URL = 'https://wse.am/snyat/three-room-fixture-900000001'
AT = '2026-11-22T10:00:00Z'


def response(body, status=200, retry=None):
    return status, 'text/html; charset=utf-8', body, retry


class CatalogTests(TestCase):
    def test_detail_extracts_allowlisted_fields_and_ground_floor(self):
        listing = catalog.parse_detail(DETAIL, URL, AT)
        self.assertEqual((listing.district, listing.asking_amount, listing.asking_currency),
                         ('Արաբկիր', '250000', 'AMD'))
        self.assertEqual((listing.rooms, listing.area_sqm, listing.floor, listing.total_floors), (3, '61', 0, 9))
        self.assertIsNone(listing.original_currency)
        self.assertIsNone(listing.condition)
        self.assertNotIn('fixture-sentinel', str(asdict(listing)))
        self.assertIn('matching_structured_offer', listing.price_evidence)

    def test_missing_optional_fields_and_missing_monthly_evidence(self):
        listing = catalog.parse_detail(DETAIL.replace('3-комн., 61 м², 0/9 эт.', '61 м²'), URL, AT)
        self.assertIsNone(listing.rooms)
        self.assertIsNone(listing.floor)
        for bad, reason in (
            (DETAIL.replace('/мес', '/сутки'), 'monthly_price_unverified'),
            (DETAIL.replace('0/9', '11/9'), 'invalid_floor_pair'),
            (DETAIL.replace('61 м²', ''), 'area_unverified'),
            (DETAIL.replace('900000001', '900000099'), 'canonical_identity_mismatch'),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(catalog.CatalogError, reason):
                catalog.parse_detail(bad, URL, AT)

    def test_pagination_deduplication_and_quarantine(self):
        second = CATALOG.replace('900000001', '900000002').replace('page=2', 'page=3')
        pages = {catalog.CATALOG_URL: CATALOG, catalog.CATALOG_URL + '?page=2': second,
                 URL: DETAIL, URL.replace('900000001', '900000002'): DETAIL.replace('900000001', '900000002').replace('/мес', '')}
        requests = []
        def fetch(url):
            requests.append(url)
            return response(pages[url])
        batch = catalog._collect(fetch, pause=lambda seconds: None, clock=lambda: AT)
        self.assertEqual((batch['catalog_pages'], batch['discovered'], batch['duplicate_links']), (2, 2, 2))
        self.assertEqual(len(requests), 4)
        self.assertEqual(len(batch['listings']), 1)
        self.assertEqual(batch['quarantine'], [{'source_id': '900000002', 'reason': 'monthly_price_unverified'}])
        self.assertEqual(batch['coverage'], 'bounded_partial_sample')

    def test_timeout_backoff_and_access_denied_are_bounded(self):
        results = iter([response(CATALOG.replace('?page=2', '')),
                        httpx.ReadTimeout('private'), response('', 403)])
        pauses = []
        def fetch(_):
            result = next(results)
            if isinstance(result, Exception):
                raise result
            return result
        batch = catalog._collect(fetch, pause=pauses.append)
        self.assertEqual([attempt['status'] for attempt in batch['requests']], [200, None, 403])
        self.assertEqual(batch['stop_reason'], 'access_or_redirect_refused')
        self.assertEqual(pauses, [2, 2, 2])
        rate = catalog._collect(lambda _: response('', 429, '120'), pause=pauses.append)
        self.assertEqual(len(rate['requests']), 1)
        self.assertEqual(rate['stop_reason'], 'retry_after_exceeds_pilot')

    def test_live_gate_precedes_network_and_storage(self):
        with patch.object(catalog.httpx, 'Client', side_effect=AssertionError('network')), \
             patch.object(storage, 'staging_path', side_effect=AssertionError('filesystem')):
            result = catalog.run_live('wse-test-denied', '/unopened')
        self.assertEqual(result['status'], 'denied')
        self.assertEqual(result['requests'], [])
        self.assertEqual(len(result['authorization']), 3)

    def test_staging_atomicity_idempotent_receipt_and_amd_only_index(self):
        batch = catalog._collect(lambda url: response(CATALOG.replace('?page=2', '') if
                                 url == catalog.CATALOG_URL else DETAIL), pause=lambda seconds: None, clock=lambda: AT)
        listing = batch['listings'][0]
        rows = [replace(listing, source_id=str(i)) for i in range(5)]
        rows.append(replace(listing, source_id='foreign', asking_currency='USD'))
        with TemporaryDirectory() as tmp:
            path = Path(tmp).resolve() / 'rentwise-wse-stage-fixture.sqlite3'
            broken = dict(batch, listings=[listing, listing])
            with self.assertRaises(sqlite3.IntegrityError):
                storage.store_pilot(path, 'fixture-1', broken)
            report = storage.store_pilot(path, 'fixture-1', dict(batch, listings=rows))
            self.assertEqual(report['imported'], 6)
            self.assertEqual(report['mode'], 'fixture_only')
            self.assertEqual(report['district_index'][0]['sample_count'], 5)
            self.assertEqual(report['foreign_currency_pending_fx'], 1)
            replay = storage.store_pilot(path, 'fixture-1', dict(batch, listings=rows))
            self.assertEqual((replay['replayed'], replay['newly_imported']), (True, 0))
            with self.assertRaisesRegex(ValueError, 'run_identity_conflict'):
                storage.store_pilot(path, 'fixture-1', batch)
            with self.assertRaisesRegex(ValueError, 'staging_authorization_denied'):
                storage.store_pilot(path, 'other-run', dict(batch, input_kind='real_data'))
            connection = sqlite3.connect(path)
            try:
                with self.assertRaisesRegex(ValueError, 'unrecognized_staging_database'):
                    storage._write(connection, 'other-run', dict(batch, input_kind='real_data'), str(path))
            finally:
                connection.close()

    def test_temporal_holdout_purges_holdout_properties_from_training(self):
        row = catalog.parse_detail(DETAIL, URL, AT)
        earlier = '2026-11-21T10:00:00Z'
        listings = [
            replace(row, source_id='10', observed_at=earlier),
            replace(row, source_id='11', observed_at=earlier),
            replace(row, source_id='12', observed_at=AT),
            replace(row, source_id='13', observed_at=AT),
        ]
        groups = {'10': 'property-a', '11': 'property-b', '12': 'property-b'}
        split = storage.plan_grouped_holdout(listings, groups, AT)
        self.assertEqual(split['train'], [('10', earlier)])
        self.assertEqual(split['holdout'], [('12', AT)])
        self.assertEqual(split['excluded'], 2)
        with self.assertRaisesRegex(ValueError, 'insufficient_grouped_temporal_evidence'):
            storage.plan_grouped_holdout(listings, {}, AT)
