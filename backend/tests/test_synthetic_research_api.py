"""Isolated in-process HTTP tests on server-owned synthetic fixtures only."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.app.research import create_research_app
from backend.app.api import synthetic_research as api
from backend.app.api.synthetic_schemas import EstimateResponse,StatisticsResponse,RiskResponse
from backend.app.analytics.rental_ml import train_research,predict_rent
from backend.app.analytics.rental_statistics import summarize_rentals
from backend.app.analytics.rental_risk import evaluate_risk
from backend.app.analytics.synthetic_rentals import fixture as statistics_fixture
from backend.app.analytics.synthetic_risk import fixture as risk_fixture

PREFIX='/api/research/synthetic'


class TestSyntheticResearchAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model,_=train_research()

    def setUp(self):
        self.trainer=patch.object(api,'train_research',return_value=(self.model,{}))
        self.train_mock=self.trainer.start()
        self.addCleanup(self.trainer.stop)
        self.client=TestClient(create_research_app())
        self.client.__enter__()
        self.addCleanup(self.client.__exit__,None,None,None)

    def apartment(self,**changes):
        return dict(district='Ավան',area_sqm=65,rooms=2,floor=0,total_floors=9)|changes

    def estimate(self,**changes):
        return self.client.post(PREFIX+'/estimate',json=self.apartment(**changes))

    def assert_invalid(self,response):
        self.assertEqual(response.status_code,422,response.text)
        self.assertEqual(set(response.json()),{'detail'})
        self.assertEqual(response.json()['detail']['code'],'invalid_request')
        self.assertLessEqual(set(response.json()['detail']['fields']),{'district','area_sqm','rooms','floor','total_floors'})

    def test_estimate_matches_existing_function_and_provenance(self):
        response=self.estimate()
        self.assertEqual(response.status_code,200)
        expected=EstimateResponse.model_validate(predict_rent(self.model,self.apartment())).model_dump()
        self.assertEqual(response.json(),expected)
        result=response.json()
        self.assertEqual(result['input_kind'],'synthetic_only')
        self.assertEqual(result['training_provenance']['kind'],'synthetic_only')
        self.assertEqual(result['training_provenance']['seed'],42)
        self.assertEqual(len(result['training_provenance']['dataset_sha256']),64)
        self.assertFalse(result['uncertainty_available'])
        self.assertFalse(result['verified_fair_market_rent'])
        self.assertFalse(result['coordinate_based_valuation_supported'])
        self.assertNotIn('confidence_interval',result)

    def test_statistics_exact_reuse_all_districts_and_metrics(self):
        response=self.client.get(PREFIX+'/district-statistics')
        self.assertEqual(response.status_code,200,response.text)
        expected=StatisticsResponse.model_validate(summarize_rentals(statistics_fixture('basic'),**api.CONTEXT)).model_dump()
        self.assertEqual(response.json(),expected)
        data=response.json()
        self.assertEqual(len(data['districts']),12)
        district=next(r for r in data['districts'] if r['district']=='Արաբկիր')
        self.assertEqual(district['count'],3)
        self.assertEqual(district['monthly_rent_amd']['sample_stddev'],100000)
        self.assertEqual(district['relative_rent_per_sqm_index'],75)
        self.assertTrue(any(r['reason_codes']==['no_records'] for r in data['districts']))
        self.assertEqual(data['exclusion_reason_counts'],{})
        self.train_mock.assert_not_called()

    def test_risk_exact_reuse_reasons_evidence_and_no_scores(self):
        response=self.client.get(PREFIX+'/risk-indicators')
        self.assertEqual(response.status_code,200,response.text)
        raw=dict(evaluate_risk(risk_fixture('demonstration'),**api.CONTEXT),coordinate_based_valuation_supported=False)
        expected=RiskResponse.model_validate(raw).model_dump(exclude_unset=True)
        self.assertEqual(response.json(),expected)
        result=response.json()
        self.assertFalse(result['rules_semantics']['aggregate_score'])
        self.assertFalse(result['coordinate_based_valuation_supported'])
        self.assertEqual(result['outcome_counts'],dict(no_detected_indicators=6,review_recommended=2,insufficient_evidence=1,invalid_input=1))
        low=next(r for r in result['results'] if r['source_id']=='8')
        self.assertEqual(low['reason_codes'],['unusually_low_price'])
        self.assertEqual(low['signals'][0]['category'],'statistical_price_anomaly')
        self.assertIsNotNone(low['signals'][0]['evidence']['score'])
        self.assertNotIn('fraudulent',response.text)
        self.train_mock.assert_not_called()

    def test_floor_zero_missing_and_omitted_fields(self):
        ground=self.estimate().json()
        missing=self.estimate(floor=None).json()
        self.assertEqual(ground['missing_features'],[])
        self.assertEqual(missing['missing_features'],['floor'])
        self.assertNotEqual(ground['estimated_monthly_rent_amd'],missing['estimated_monthly_rent_amd'])
        response=self.client.post(PREFIX+'/estimate',json={'district':'Ավան','area_sqm':65})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['missing_features'],['rooms','floor','total_floors'])

    def test_strict_numeric_rejection(self):
        for field,value in [('area_sqm',None),('area_sqm',0),('area_sqm',351),('area_sqm',True),
                            ('area_sqm','65'),('rooms','2'),('rooms',2.0),('rooms',0),('rooms',11),
                            ('floor',False),('floor',1.5),('floor',-1),('total_floors',0),('total_floors',41)]:
            with self.subTest(field=field,value=value):
                self.assert_invalid(self.estimate(**{field:value}))
        self.train_mock.assert_not_called()

    def test_nonfinite_json_is_sanitized(self):
        for token in ('NaN','Infinity','-Infinity','1e999'):
            response=self.client.post(PREFIX+'/estimate',content='{"district":"Ավան","area_sqm":'+token+'}',headers={'Content-Type':'application/json'})
            self.assert_invalid(response)
            self.assertNotIn(token,response.text)
        self.train_mock.assert_not_called()

    def test_floor_consistency_and_district_validation(self):
        self.assert_invalid(self.estimate(floor=10,total_floors=9))
        for district in ('private-address',None,100,{'secret':'contact'}):
            response=self.estimate(district=district)
            self.assert_invalid(response)
            self.assertNotIn('private-address',response.text)
            self.assertNotIn('secret',response.text)
        self.train_mock.assert_not_called()
        # Reuse explicit district aliases without geocoding.
        self.assertEqual(self.estimate(district='Аван').json(),self.estimate().json())

    def test_extra_fields_coordinates_and_privacy_rejected(self):
        for field in ('condition','latitude','longitude','phone','description','database_path',
                      'authorization_id','source','model_path','seed','private-secret-field'):
            response=self.estimate(**{field:'private-secret-value'})
            self.assert_invalid(response)
            self.assertNotIn(field,response.text)
            self.assertNotIn('private-secret-value',response.text)
        self.train_mock.assert_not_called()

    def test_malformed_body_and_missing_fields(self):
        for body in ('{"private-secret":', '[]','null','"private-secret"','{}'):
            response=self.client.post(PREFIX+'/estimate',content=body,headers={'Content-Type':'application/json'})
            self.assert_invalid(response)
            self.assertNotIn('private-secret',response.text)
        self.train_mock.assert_not_called()

    def test_query_and_get_body_inputs_refused(self):
        for path in ('district-statistics','risk-indicators'):
            self.assert_invalid(self.client.get(PREFIX+'/'+path+'?db=private-secret'))
            response=self.client.request('GET',PREFIX+'/'+path,json={'private-secret':'contact'})
            self.assert_invalid(response)
            self.assertNotIn('private-secret',response.text)
        response=self.client.post(PREFIX+'/estimate?seed=1',json=self.apartment())
        self.assert_invalid(response)
        self.train_mock.assert_not_called()

    def test_deterministic_all_three_endpoints(self):
        for path in ('district-statistics','risk-indicators'):
            a=self.client.get(PREFIX+'/'+path)
            b=self.client.get(PREFIX+'/'+path)
            self.assertEqual(a.content,b.content)
            json.dumps(a.json(),allow_nan=False)
        self.assertEqual(self.estimate().content,self.estimate().content)
        self.train_mock.assert_called_once_with(seed=42,groups_per_district=12,include_edge_cases=True)

    def test_model_initialized_once_per_application_lifecycle(self):
        self.client.get(PREFIX+'/district-statistics')
        self.train_mock.assert_not_called()
        for _ in range(4): self.assertEqual(self.estimate().status_code,200)
        self.assertEqual(self.train_mock.call_count,1)
        with TestClient(create_research_app()) as another:
            self.assertEqual(another.post(PREFIX+'/estimate',json=self.apartment()).status_code,200)
        self.assertEqual(self.train_mock.call_count,2)

    def test_model_initialization_concurrent_once(self):
        provider=api.ResearchModelProvider()
        with ThreadPoolExecutor(max_workers=8) as pool:
            models=list(pool.map(lambda _:provider.get(),range(16)))
        self.assertTrue(all(model is self.model for model in models))
        self.train_mock.assert_called_once()

    def test_initialization_failure_cached_sanitized_and_reports_independent(self):
        self.train_mock.side_effect=RuntimeError('private model path traceback')
        for _ in range(2):
            response=self.estimate()
            self.assertEqual(response.status_code,503)
            self.assertEqual(response.json(),{'detail':{'code':'research_model_unavailable','fields':[]}})
            self.assertNotIn('private',response.text)
        self.train_mock.assert_called_once()
        self.assertEqual(self.client.get(PREFIX+'/district-statistics').status_code,200)
        self.assertEqual(self.client.get(PREFIX+'/risk-indicators').status_code,200)

    def test_no_model_and_missing_lifespan_controlled(self):
        self.train_mock.return_value=(None,{})
        self.assertEqual(self.estimate().status_code,503)
        with patch.object(self.client.app.state,'research_model_provider',None):
            self.assertEqual(self.estimate().status_code,503)

    def test_invalid_predictions_and_internal_errors_never_serialize(self):
        actual=predict_rent(self.model,self.apartment())
        for value in (None,0,-1,float('inf'),float('nan'),True):
            with patch.object(api,'predict_rent',return_value=dict(actual,estimated_monthly_rent_amd=value)):
                response=self.estimate()
                self.assertEqual(response.status_code,503,response.text)
                self.assertEqual(response.json()['detail']['code'],'research_model_unavailable')
        with patch.object(api,'predict_rent',side_effect=RuntimeError('secret stack trace')):
            response=self.estimate()
        self.assertNotIn('secret',response.text)
        self.assertEqual(response.status_code,503)

    def test_reports_fail_closed_on_exceptions_and_invalid_schemas(self):
        for name,path in [('summarize_rentals','district-statistics'),('evaluate_risk','risk-indicators')]:
            for kwargs in (dict(side_effect=RuntimeError('private source file')),dict(return_value={'private':'secret'})):
                with patch.object(api,name,**kwargs):
                    response=self.client.get(PREFIX+'/'+path)
                self.assertEqual(response.status_code,503)
                self.assertEqual(response.json(),{'detail':{'code':'research_report_unavailable','fields':[]}})

    def test_typed_openapi_and_response_safety_flags(self):
        schema=self.client.get('/openapi.json').json()
        for path,method,name in [('/estimate','post','EstimateResponse'),('/district-statistics','get','StatisticsResponse'),('/risk-indicators','get','RiskResponse')]:
            operation=schema['paths'][PREFIX+path][method]
            self.assertTrue(operation['responses']['200']['content']['application/json']['schema']['$ref'].endswith(name))
            for status in ('422','503'):
                self.assertTrue(operation['responses'][status]['content']['application/json']['schema']['$ref'].endswith('ErrorResponse'))
        self.assertFalse(schema['components']['schemas']['EstimateRequest']['additionalProperties'])
        bad=predict_rent(self.model,self.apartment())|{'verified_fair_market_rent':True}
        with self.assertRaises(ValidationError): EstimateResponse.model_validate(bad)

    def test_no_unauthorized_io_including_real_initialization(self):
        # Use a fresh lifecycle and the actual built-in trainer, under all I/O guards.
        with patch.object(api,'train_research',wraps=train_research) as actual_train,\
             patch('sqlite3.connect',side_effect=AssertionError('database')),\
             patch('requests.Session.request',side_effect=AssertionError('network')),\
             patch('pandas.read_csv',side_effect=AssertionError('published CSV')),\
             patch('joblib.load',side_effect=AssertionError('artifact load')),\
             patch('joblib.dump',side_effect=AssertionError('artifact write')),\
             patch.object(Path,'read_text',side_effect=AssertionError('reference read')),\
             patch.object(Path,'read_bytes',side_effect=AssertionError('file read')),\
             patch.object(Path,'open',side_effect=AssertionError('data file')):
            with TestClient(create_research_app()) as client:
                for path in ('district-statistics','risk-indicators'):
                    self.assertEqual(client.get(PREFIX+'/'+path).status_code,200)
                for _ in range(2):
                    self.assertEqual(client.post(PREFIX+'/estimate',json=self.apartment()).status_code,200)
            actual_train.assert_called_once()

    def test_research_and_retired_legacy_entry_points_stay_separate(self):
        from backend.app.main import app as legacy

        self.assertEqual(self.client.post('/api/predict', json=self.apartment()).status_code, 404)
        with TestClient(legacy) as client:
            self.assertEqual(client.get('/health').status_code, 200)
            self.assertEqual(client.post('/api/location/analyze', json={'latitude': 40.18, 'longitude': 44.51}).status_code, 200)
            for method, path in (
                ('POST', '/api/predict'), ('POST', '/api/analyze-price'),
                ('GET', '/api/price-index'), ('GET', '/api/yerevanestate-price-index'),
                ('POST', '/api/amenities/schools'), ('POST', PREFIX + '/estimate'),
            ):
                self.assertEqual(client.request(method, path).status_code, 404)
