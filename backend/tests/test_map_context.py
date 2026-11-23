import asyncio
from contextlib import ExitStack
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.app.map_context import create_map_app
from backend.app.services.amenities_analyzer import CATEGORIES, AmenityPoint, VerifiedCoverage

POINT = {'latitude': 40.18, 'longitude': 44.51}
AMENITIES = '/api/amenities'


class MapContextTests(unittest.TestCase):
    def test_default_location_and_all_amenities_use_no_dataset_or_network(self):
        with ExitStack() as guards:
            for target in ('builtins.open', 'pathlib.Path.open', 'sqlite3.connect', 'requests.Session',
                           'urllib.request.urlopen', 'joblib.load'):
                guards.enter_context(patch(target, side_effect=AssertionError('unexpected I/O')))
            with TestClient(create_map_app()) as client:
                location = client.post('/api/location/analyze', json=POINT)
                self.assertEqual(location.status_code, 200)
                self.assertEqual(location.json()['distance_type'], 'straight_line')
                self.assertEqual(location.json()['data_kind'], 'static_reference')
                nearby = client.post(f'{AMENITIES}/nearby', json=POINT)
                self.assertEqual(nearby.status_code, 200)
                self.assertEqual(set(nearby.json()), set(CATEGORIES))
                for category in CATEGORIES:
                    with self.subTest(category=category):
                        response = client.post(f'{AMENITIES}/{category}', json=POINT)
                        self.assertEqual(response.status_code, 200)
                        self.assertEqual(response.json(), nearby.json()[category])
                        self.assertEqual(response.json(), {
                            'category': category, 'status': 'unavailable', 'reason': 'no_verified_coverage',
                            'data_kind': None, 'source': None, 'items': None,
                            'radius_km': 2, 'distance_type': 'straight_line',
                        })

    def test_no_model_research_or_legacy_data_routes(self):
        with TestClient(create_map_app()) as client:
            self.assertEqual(set(client.get('/openapi.json').json()['paths']),
                             {'/api/location/analyze', f'{AMENITIES}/nearby', f'{AMENITIES}/{{category}}'})
            for path in ('/api/price-index', '/api/predict', '/api/research/synthetic/estimate'):
                self.assertEqual(client.post(path, json={}).status_code, 404)

    def test_coordinate_validation_rejects_invalid_input_before_provider(self):
        provider = AsyncMock()
        with TestClient(create_map_app(amenity_provider=provider)) as client:
            for suffix in ('/api/location/analyze', f'{AMENITIES}/nearby',
                           *(f'{AMENITIES}/{category}' for category in CATEGORIES)):
                for payload in ({'latitude': 91, 'longitude': 0}, {'latitude': 0, 'longitude': -181},
                                {'latitude': True, 'longitude': 0}, {'latitude': '40', 'longitude': 0},
                                {'longitude': 0}, {**POINT, 'extra': 1}):
                    with self.subTest(suffix=suffix, payload=payload):
                        response = client.post(suffix, json=payload)
                        self.assertEqual(response.status_code, 422)
                        self.assertEqual(response.json()['detail']['code'], 'invalid_map_request')
                response = client.post(suffix, content='{"latitude":NaN,"longitude":0}',
                                       headers={'content-type': 'application/json'})
                self.assertEqual(response.json(), {'detail': {'code': 'invalid_map_request', 'fields': ['latitude']}})
        provider.assert_not_awaited()

    def test_batch_provider_invoked_once_and_only_explicit_coverage_can_be_empty(self):
        local = AmenityPoint(id='fixture-closest', name='Fixture only', **POINT)
        closer = tuple(AmenityPoint(id=f'fixture-{n}', name='Fixture only',
                                   latitude=POINT['latitude'] + n / 1000, longitude=POINT['longitude'])
                       for n in reversed(range(1, 8)))
        outside = AmenityPoint(id='fixture-far', name='Fixture only', latitude=0, longitude=0)
        provider = AsyncMock(return_value={
            'schools': VerifiedCoverage(source='Test fixture provider', points=(*closer, outside, local)),
            'universities': VerifiedCoverage(source='Test fixture provider', points=(outside,)),
        })
        with TestClient(create_map_app(amenity_provider=provider)) as client:
            results = client.post(f'{AMENITIES}/nearby', json=POINT).json()
        provider.assert_awaited_once()
        coordinates, requested, radius = provider.await_args.args
        self.assertEqual(coordinates.model_dump(), POINT)
        self.assertEqual((requested, radius), (CATEGORIES, 2))
        schools = results['schools']
        self.assertEqual((schools['status'], schools['data_kind'], schools['source']),
                         ('success', 'verified', 'Test fixture provider'))
        self.assertEqual([item['id'] for item in schools['items']],
                         ['fixture-closest', 'fixture-1', 'fixture-2', 'fixture-3', 'fixture-4'])
        self.assertEqual(schools['items'][0]['distance_km'], 0)
        self.assertEqual((results['universities']['status'], results['universities']['items']), ('empty', []))
        self.assertEqual(results['pharmacies']['status'], 'unavailable')

    def test_provider_failure_is_sanitized(self):
        provider = AsyncMock(side_effect=RuntimeError('private provider details'))
        with TestClient(create_map_app(amenity_provider=provider)) as client, self.assertLogs(
                'backend.app.services.amenities_analyzer', level='WARNING'):
            for category in CATEGORIES:
                response = client.post(f'{AMENITIES}/{category}', json=POINT)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()['status'], 'error')
                self.assertEqual(response.json()['reason'], 'provider_failed')
                self.assertIsNone(response.json()['items'])
                self.assertNotIn('private', response.text)

    def test_invalid_coverage_does_not_turn_into_empty(self):
        provider = AsyncMock(return_value={'schools': {'source': 'Fixture', 'points': [
            {'id': 'fixture-invalid', 'name': 'Fixture only', 'latitude': 91, 'longitude': 0},
        ]}})
        with TestClient(create_map_app(amenity_provider=provider)) as client, self.assertLogs(
                'backend.app.services.amenities_analyzer', level='WARNING'):
            result = client.post(f'{AMENITIES}/nearby', json=POINT).json()
            self.assertEqual(result['schools']['reason'], 'provider_failed')
            self.assertEqual(result['universities']['status'], 'unavailable')

    def test_timeout_is_distinct_from_unavailable_and_provider_is_cancelled(self):
        cancelled = []

        async def slow_provider(*args):
            try:
                await asyncio.sleep(1)
            finally:
                cancelled.append(True)

        import backend.app.api.amenities as api
        lookup = api.lookup
        async def short_lookup(*args):
            return await lookup(*args, timeout_seconds=0.01)

        with patch.object(api, 'lookup', short_lookup), TestClient(
                create_map_app(amenity_provider=slow_provider)
        ) as client:
            response = client.post(f'{AMENITIES}/nearby', json=POINT)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(cancelled, [True])
        for result in response.json().values():
            self.assertEqual((result['status'], result['reason'], result['items']), ('error', 'provider_timeout', None))
