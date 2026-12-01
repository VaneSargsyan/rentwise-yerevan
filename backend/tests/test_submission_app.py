"""Same-origin delivery and retired routes, using only invented fixtures."""
import os
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api import prediction, price_index, unfair_price, yerevanestate_index
from backend.app.submission import create_submission_app

ORIGIN = 'http://127.0.0.1:8080'
PREFIX = '/api/research/synthetic'
LEGACY = (
    ('POST', '/api/predict'), ('POST', '/api/analyze-price'),
    ('GET', '/api/price-index'), ('GET', '/api/yerevanestate-price-index'),
)


class SubmissionTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory(prefix='rentwise-submission-test-')
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.dist = self.root / 'dist'
        (self.dist / 'assets').mkdir(parents=True)
        (self.dist / 'research-demo').mkdir()
        (self.dist / 'index.html').write_text('<h1>submission</h1>')
        (self.dist / 'research-demo' / 'index.html').write_text('<h1>research</h1>')
        (self.dist / 'assets' / 'app.js').write_text('export {};')
        private = self.root / 'invented-private.txt'
        private.write_text('outside build')
        (self.dist / 'assets' / 'outside.txt').symlink_to(private)

    def app(self):
        return create_submission_app(
            dist_dir=self.dist, review_db_path=self.root / 'synthetic-review-demo.sqlite3',
            inventory_db_path=self.root / 'synthetic-inventory-demo.sqlite3',
            workflow_db_path=self.root / 'synthetic-workflow-demo.sqlite3',
        )

    def test_single_origin_serves_both_pages_and_intended_apis(self):
        with TestClient(self.app(), base_url=ORIGIN, client=('127.0.0.1', 50000)) as client:
            self.assertIn('submission', client.get('/').text)
            self.assertIn('research', client.get('/research-demo/').text)
            self.assertEqual(client.get('/assets/app.js').text, 'export {};')
            self.assertEqual(client.get('/assets/outside.txt').status_code, 404)
            for path in ('/invented-private.txt', '/api/unknown', '/api/marketplace/listings'):
                self.assertEqual(client.get(path).status_code, 404)
            self.assertEqual(client.post('/api/marketplace/valuate').status_code, 404)
            payload = {'latitude': 40.18, 'longitude': 44.51}
            self.assertEqual(client.post('/api/location/analyze', json=payload).status_code, 200)
            batch = client.post('/api/amenities/nearby', json=payload)
            self.assertEqual(batch.status_code, 200)
            for category in ('schools', 'kindergartens', 'pharmacies', 'universities'):
                response = client.post(f'/api/amenities/{category}', json=payload)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), batch.json()[category])
                self.assertEqual(response.json()['status'], 'unavailable')
            self.assertEqual(client.post('/api/amenities/nearby', json={**payload, 'latitude': 91}).status_code, 422)
            self.assertEqual(client.get(PREFIX + '/district-statistics').status_code, 200)
            for path in ('/outlier-reviews', '/inventory', '/workflow/summary'):
                self.assertEqual(client.get(PREFIX + path).status_code, 503)
            for method, path in LEGACY:
                self.assertEqual(client.request(method, path).status_code, 404)

    def test_public_listings_cannot_publish_private_stage_or_fabricated_cards(self):
        with patch.dict(os.environ, {
            'RENTWISE_WSE_AUTHORITY_DIR':
                str(self.root / 'missing-authority'),
            'RENTWISE_WSE_STATISTICS_STAGE_DB':
                str(self.root / 'private-address.sqlite3')
        }):
            with TestClient(
                self.app(),
                base_url=ORIGIN,
                client=('127.0.0.1', 50000)
            ) as client:
                for query in (
                    '',
                    '?include=contacts,photos,address&source=synthetic'
                ):
                    response = client.get(
                        '/api/public/listings' + query
                    )

                    self.assertEqual(response.status_code, 503)
                    self.assertEqual(response.json(), {
                        'detail': 'Listing data unavailable'
                    })

                    self.assertNotIn('listings', response.json())

                self.assertEqual(
                    client.post('/api/public/listings').status_code,
                    405
                )

        self.assertFalse(
            (self.root / 'private-address.sqlite3').exists()
        )

    def test_public_listings_denies_external_access(self):
        for peer, headers in (
            ('192.0.2.1', {}),
            ('127.0.0.1', {'Origin': 'http://elsewhere.invalid'}),
            ('127.0.0.1', {'Host': 'elsewhere.invalid'}),
            ('127.0.0.1', {'X-Forwarded-For': '127.0.0.1'}),
        ):
            with self.subTest(peer=peer, headers=headers):
                with TestClient(
                    self.app(),
                    base_url=ORIGIN,
                    client=(peer, 50000)
                ) as client:
                    response = client.get(
                        '/api/public/listings',
                        headers=headers
                    )
                    self.assertEqual(response.status_code, 403)

    def test_wse_pilot_endpoint_is_separate_and_unavailable_by_default(self):
        from backend.app.api.wse_statistics import _CONFIG
        with patch.dict(os.environ, dict.fromkeys(_CONFIG, '')):
            with TestClient(self.app(), base_url=ORIGIN, client=('127.0.0.1', 50000)) as client:
                response = client.get('/api/research/wse/pilot-statistics')
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()['status'], 'unavailable')
                self.assertNotIn('districts', response.json())
                self.assertEqual(client.get(PREFIX + '/district-statistics').json()['input_kind'],
                                 'synthetic_only')

    def test_assignment_statistics_and_coordinate_assessment_contracts(self):
        with TestClient(self.app(), base_url=ORIGIN, client=('127.0.0.1', 50000)) as client:
            statistics = client.get(PREFIX + '/district-statistics')
            self.assertEqual(statistics.status_code, 200)
            report = statistics.json()
            self.assertEqual(report['input_kind'], 'synthetic_only')
            self.assertEqual(report['reproducibility']['standard_deviation_ddof'], 1)
            district = next(row for row in report['districts'] if row['district'] == 'Արաբկիր')
            self.assertEqual(district['monthly_rent_amd']['sample_stddev'], 100000)
            payload = dict(latitude=10.5, longitude=20.5, area_sqm=60, rooms=2, floor=0, total_floors=9)
            response = client.post(PREFIX + '/coordinate-valuation', json=payload)
            self.assertEqual(response.status_code, 200)
            assessment = response.json()
            self.assertEqual(assessment['outcome'], 'synthetic_research_estimate')
            self.assertFalse(assessment['real_data_eligible'])
            self.assertFalse(assessment['coordinate_valuation_enabled'])
            self.assertEqual(client.post(PREFIX + '/coordinate-valuation', json=dict(payload, latitude=91)).status_code, 422)

    def test_untrusted_peer_host_origin_and_proxy_headers_are_denied(self):
        for peer, headers in (
            ('192.0.2.1', {}),
            ('127.0.0.1', {'Host': 'elsewhere.invalid'}),
            ('127.0.0.1', {'Origin': 'http://elsewhere.invalid'}),
            ('127.0.0.1', {'X-Forwarded-For': '127.0.0.1'}),
        ):
            with self.subTest(peer=peer, headers=headers), TestClient(
                self.app(), base_url=ORIGIN, client=(peer, 50000)
            ) as client:
                self.assertEqual(client.get('/', headers=headers).status_code, 403)
                self.assertEqual(client.get(PREFIX + '/district-statistics', headers=headers).status_code, 403)

    def test_dist_configuration_requires_built_entry_points(self):
        with patch.dict(os.environ, {'RENTWISE_FRONTEND_DIST': str(self.dist)}):
            self.assertEqual(create_submission_app().title, 'RentWise Yerevan submission')
        (self.dist / 'research-demo' / 'index.html').unlink()
        with self.assertRaisesRegex(RuntimeError, 'RENTWISE_FRONTEND_DIST'):
            self.app()

    def test_retired_routers_and_commands_fail_closed(self):
        app = FastAPI()
        for module in (prediction, price_index, unfair_price, yerevanestate_index):
            app.include_router(module.router)
        with TestClient(app) as client:
            for method, path in LEGACY:
                response = client.request(method, path)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json()['detail']['code'], 'legacy_real_data_disabled')
        root = Path(__file__).resolve().parents[2]
        for filename in ('import_wse_index.py', 'import_yerevanestate_index.py', 'check_training_readiness.py'):
            with self.subTest(filename=filename), self.assertRaisesRegex(SystemExit, 'DENY'):
                runpy.run_path(str(root / 'scripts' / filename), run_name='__main__')
