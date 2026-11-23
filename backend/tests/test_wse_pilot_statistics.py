"""Offline aggregate contract tests using invented WSE material."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pandas as pd

from backend.app.api import wse_statistics
from backend.app.datasets import wse_staging

AT = '2026-11-23T10:00:00.000000+00:00'
RUN = wse_staging.PILOT_RUN
ROUTE = '/api/research/wse/pilot-statistics'


def record(identity, district, rent):
    return dict(source='wse', source_id=str(identity), listing_id=f'wse:{identity}', is_synthetic=False,
                observation_id=f'private-observation-{identity}', verification_id=f'private-verification-{identity}',
                material_sha256='a' * 64, ingestion_run_id=RUN, authorization_id='analysis',
                observed_at=AT, district=district, area_sqm=60, monthly_rent_amd=rent,
                original_currency='AMD', source_url='https://wse.am/snyat/private-street-42',
                phone='test-do-not-emit', raw_html='<html>private</html>')


class WsePilotStatisticsTests(TestCase):
    def test_projection_excludes_usd_synthetic_and_private_fields_and_preserves_thresholds(self):
        values = [('Արաբկիր', 120000), ('Արաբկիր', 180000), ('Արաբկիր', 240000),
                  ('Կենտրոն', 120000), ('Կենտրոն', 240000), ('Ավան', 180000),
                  ('Արաբկիր', 300000), ('Արաբկիր', 360000)]
        records = [record(i, *pair) for i, pair in enumerate(values, 1)]
        records[-1]['is_synthetic'] = True
        quotes = [SimpleNamespace(observed_at=AT, asking_currency='USD' if i == 6 else 'AMD',
                                  asking_amount=str(r['monthly_rent_amd'])) for i, r in enumerate(records)]
        cohort = wse_staging._Eligible(records, quotes, {'evaluated_at': AT}, {}, 'fixture-digest')
        original = wse_staging.rental_statistics._district_metrics

        def summarize(frame, minimum):
            self.assertEqual(set(frame), {'district', 'monthly_rent_amd', 'monthly_rent_per_sqm_amd'})
            return original(frame, minimum)

        with patch.object(wse_staging, '_eligible', return_value=cohort), \
             patch.object(wse_staging.rental_statistics, '_district_metrics', side_effect=summarize):
            result = wse_statistics.Available.model_validate(wse_staging.wse_pilot_statistics(
                None, None, analysis_id='analysis', presentation_id='presentation',
            )).model_dump()
        self.assertEqual((result['included_count'], result['excluded_usd']), (6, 1))
        districts = {row['district']: row for row in result['districts']}
        self.assertEqual(districts['Արաբկիր']['monthly_rent_amd']['median'], 180000)
        self.assertEqual(districts['Արաբկիր']['index'], 100)
        self.assertIsNotNone(districts['Կենտրոն']['monthly_rent_amd']['sample_stddev'])
        self.assertIsNone(districts['Կենտրոն']['monthly_rent_amd']['median'])
        self.assertIsNone(districts['Կենտրոն']['index'])
        self.assertIsNone(districts['Ավան']['monthly_rent_amd']['sample_stddev'])
        for value in ('private', 'http', 'raw_html', 'phone', 'observation_id', 'sha256'):
            self.assertNotIn(value, json.dumps(result))

    def test_missing_revoked_or_mismatched_authorization_denies_before_stage_access(self):
        ready = {'outcome': 'ready'}
        allowed = SimpleNamespace(decision='allow')
        frame = pd.DataFrame([record(1, 'Արաբկիր', 120000)])
        mismatch = pd.DataFrame([record(2, 'Արաբկիր', 120000)])
        missing = {'outcome': 'denied', 'reason_codes': ['missing_authorization']}
        revoked = {'outcome': 'denied', 'reason_codes': ['permission_withdrawn']}
        for responses in ([(None, missing)], [(frame, ready), (None, missing)],
                          [(frame, ready), (None, revoked)], [(frame, ready), (mismatch, ready)]):
            with self.subTest(responses=len(responses)), \
                 patch.object(wse_staging, 'authorize_catalog', return_value=dict.fromkeys(
                     ('local_analytical_storage', 'cleaning_transformation'), allowed)), \
                 patch.object(wse_staging, 'extract_dataset', side_effect=responses) as extract, \
                 patch.object(wse_staging, '_read_run', side_effect=AssertionError('opened staging')):
                with self.assertRaises(PermissionError):
                    wse_staging.wse_pilot_statistics(None, None, analysis_id='analysis',
                                                     presentation_id='presentation')
                self.assertEqual(extract.call_args_list[0].kwargs['purpose'], 'statistical_analysis')
                if len(responses) == 2:
                    self.assertEqual(extract.call_args_list[1].kwargs['purpose'], 'educational_presentation')
                self.assertTrue(all(call.kwargs['required_origin'] == 'live' for call in extract.call_args_list))

    def test_http_unavailable_never_exposes_results_or_denial_details(self):
        app = FastAPI()
        app.include_router(wse_statistics.router)
        with TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            config = dict(zip(wse_statistics._CONFIG, (str(base/'stage'), str(base/'gov'), 'analysis', 'presentation')))
            for settings in ({}, config):
                with patch.dict('os.environ', settings, clear=True), patch.object(
                    wse_statistics, 'wse_pilot_statistics', side_effect=PermissionError('private path'),
                ) as load, TestClient(app) as client:
                    response = client.get(ROUTE)
                    self.assertEqual(response.json(), {
                        'status': 'unavailable', 'source': 'WSE.AM', 'sample_date': '2026-11-23',
                    })
                    self.assertEqual(response.headers['cache-control'], 'no-store')
                    self.assertEqual(load.call_count, bool(settings))
