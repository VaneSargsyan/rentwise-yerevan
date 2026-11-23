"""In-process synthetic coordinates only. No real geography or operational I/O."""
from copy import deepcopy
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch
import numpy as np
from fastapi.testclient import TestClient
from backend.app.research import create_research_app
from backend.app.api import coordinate_research as api
from backend.app.api.coordinate_contracts import CoordinateValuationRequest,CoordinateValuationResponse
from backend.app.analytics import coordinate_valuation as service_module
from backend.app.analytics.coordinate_valuation import SyntheticCoordinateService
from backend.app.analytics.rental_ml import _prepare,_splits,FEATURES
from backend.app.datasets.synthetic_coordinate_valuation import fixture
from backend.app.datasets.synthetic_geometry_fixtures import coordinate
from backend.app.governance.geographic_evidence import append_event
from backend.app.governance.readiness import manifest_sha256

PATH='/api/research/synthetic/coordinate-valuation'
FLAGS=('operational_authorization','real_data_eligible','coordinate_valuation_enabled','verified_fair_market_rent')


def body(**changes):return dict(latitude=10.5,longitude=20.5,area_sqm=60.,rooms=2,floor=0,total_floors=9)|changes


class TestCoordinateValuation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=SyntheticCoordinateService();cls.model=cls.original.model;cls.report=cls.original.evaluation

    def setUp(self):
        self.trainer=patch.object(service_module,'_train',return_value=(self.model,deepcopy(self.report)))
        self.training_mock=self.trainer.start();self.addCleanup(self.trainer.stop)

    def service(self):return SyntheticCoordinateService()
    def client(self,service=None):
        service=self.service() if service is None else service
        c=TestClient(create_research_app());c.__enter__();self.addCleanup(c.__exit__,None,None,None)
        c.app.state.coordinate_research_provider._attempted=True;c.app.state.coordinate_research_provider._service=service
        return c
    def safe(self,data):
        for flag in FLAGS:self.assertIs(data[flag],False)
    def blocked(self,response):
        data=response.model_dump() if hasattr(response,'model_dump') else response
        self.assertEqual(data['outcome'],'blocked_dependency');self.assertIsNone(data['estimate']);self.safe(data)

    def test_valid_interior_http_response_and_strict_schema(self):
        r=self.client().post(PATH,json=body());self.assertEqual(r.status_code,200,r.text)
        data=r.json();CoordinateValuationResponse.model_validate(data);self.safe(data)
        self.assertEqual(data['outcome'],'synthetic_research_estimate');self.assertEqual(data['synthetic_district'],'synthetic-district-alpha')
        self.assertGreater(data['estimate']['estimated_monthly_rent_amd'],0)
        self.assertFalse(data['estimate']['uncertainty_available']);self.assertEqual(data['district_statistics']['sample_size'],8)

    def test_outside_hole_boundary_and_disconnected_component(self):
        c=self.client()
        for lat,lon,outcome in ((15.,25.,'outside_coverage'),(11.5,21.5,'outside_coverage'),(10.5,24.,'ambiguous_boundary'),(16.5,20.5,'synthetic_research_estimate')):
            r=c.post(PATH,json=body(latitude=lat,longitude=lon));self.assertEqual(r.status_code,200)
            self.assertEqual(r.json()['outcome'],outcome)
            if outcome!='synthetic_research_estimate':self.assertIsNone(r.json()['synthetic_district']);self.assertIsNone(r.json()['estimate'])

    def test_overlapping_approved_invented_polygons_never_assign(self):
        f=fixture('overlap')
        with patch.object(service_module,'fixture',return_value=f):s=self.service()
        result=s.evaluate(body());self.assertEqual(result.outcome,'overlapping_districts');self.assertIsNone(result.synthetic_district);self.assertIsNone(result.estimate)

    def test_beta_invented_mapping_not_nearest_center(self):
        r=self.service().evaluate(body(latitude=10.5,longitude=25.))
        self.assertEqual(r.synthetic_district,'synthetic-district-beta');self.assertEqual(r.model_district_category,'Կենտրոն')

    def test_unknown_coordinate_and_swapped_axes_have_no_provenance(self):
        s=self.service()
        for lat,lon in ((10.7,20.7),(20.5,10.5),(40.18,44.52)):
            r=s.evaluate(body(latitude=lat,longitude=lon));self.assertEqual(r.outcome,'insufficient_evidence')
            self.assertIn('missing_server_owned_synthetic_coordinate_provenance',r.reason_codes);self.assertIsNone(r.estimate)

    def test_missing_point_provenance_not_silently_created(self):
        f=fixture();f['points'][(10.5,20.5)].pop('provenance')
        with patch.object(service_module,'fixture',return_value=f):s=self.service()
        r=s.evaluate(body());self.assertEqual(r.outcome,'insufficient_evidence');self.assertIsNone(r.estimate)

    def test_unverified_coordinate_and_hash_mismatch(self):
        for kind in ('unverified','hash'):
            f=fixture();p=f['points'][(10.5,20.5)]
            if kind=='unverified':p['verification'].update(status='unverified',evidence_id=None,verified_at=None)
            else:p['provenance']['coordinate_sha256']='b'*64
            with patch.object(service_module,'fixture',return_value=f):s=self.service()
            r=s.evaluate(body());self.assertIn(r.outcome,('insufficient_evidence','invalid_coordinate'));self.assertIsNone(r.estimate)

    def test_haversine_context_zero_distance_and_units(self):
        r=self.service().evaluate(body());features=r.geographic_context.features
        self.assertEqual(features[0].distance_km,0.)
        self.assertEqual(features[1].distance_km,222.39)
        for feature in features:
            self.assertEqual(feature.method,'straight_line_haversine');self.assertEqual(feature.unit,'km');self.assertFalse(feature.used_by_model)
            self.assertEqual(feature.earth_radius_km,6371.);self.assertEqual(feature.verification_status,'synthetic_verified')

    def test_no_arbitrary_value_tier_thresholds_or_distance_predictors(self):
        s=self.service();r=s.evaluate(body())
        self.assertEqual(r.geographic_context.value_tier,'UnassessedLocationTier')
        self.assertEqual(s.evaluation['features'],list(FEATURES));self.assertNotIn('latitude',s.evaluation['features'])
        with patch.object(service_module,'predict_rent',wraps=service_module.predict_rent) as predict:
            s.evaluate(body(area_sqm=61.))
            self.assertEqual(set(predict.call_args.args[1]),set(FEATURES))

    def test_optional_asking_price_same_district_peer_comparison(self):
        s=self.service();plain=s.evaluate(body());self.assertIsNone(plain.asking_price_comparison)
        r=s.evaluate(body(asking_monthly_rent_amd=240000.));p=r.asking_price_comparison
        self.assertEqual(p.comparison_scope,'same_district_leave_one_out');self.assertEqual(p.reference_sample_size,8)
        self.assertEqual(p.monthly_rent_per_sqm_amd,4000.)
        self.assertEqual(plain.estimate,r.estimate)

    def test_high_low_and_normal_price_classifications(self):
        s=self.service()
        for asking,expected in ((1200000.,'unusually_high'),(30000.,'unusually_low')):
            r=s.evaluate(body(asking_monthly_rent_amd=asking));self.assertEqual(r.asking_price_comparison.classification,expected)
        district=s.evaluate(body()).district_statistics
        r=s.evaluate(body(asking_monthly_rent_amd=district.median_monthly_rent_per_sqm_amd*60))
        self.assertEqual(r.asking_price_comparison.classification,'normal')

    def test_small_district_no_city_fallback_or_unsupported_estimate(self):
        # A distinct exact generated cohort requires its own actual synthetic fit.
        self.trainer.stop()
        f=fixture('small')
        with patch.object(service_module,'fixture',return_value=f):s=SyntheticCoordinateService()
        r=s.evaluate(body(latitude=10.5,longitude=25.,asking_monthly_rent_amd=240000.))
        self.assertEqual(r.outcome,'insufficient_data');self.assertIsNone(r.estimate)
        self.assertEqual(r.district_statistics.sample_size,1);self.assertIsNone(r.district_statistics.monthly_rent_sample_stddev_amd)
        self.assertEqual(r.asking_price_comparison.classification,'insufficient_data');self.assertEqual(r.asking_price_comparison.reference_sample_size,1)

    def test_floor_zero_and_missing_remain_distinct(self):
        s=self.service();zero=s.evaluate(body());missing=s.evaluate(body(floor=None))
        self.assertNotIn('floor',zero.missing_features);self.assertIn('floor',missing.missing_features)
        self.assertEqual(zero.estimate.missing_features,[])

    def test_missing_all_optional_features_reported(self):
        r=self.service().evaluate(body(rooms=None,floor=None,total_floors=None))
        self.assertEqual(r.missing_features,['rooms','floor','total_floors']);self.assertEqual(r.outcome,'synthetic_research_estimate')

    def test_invalid_ranges_numeric_types_and_floors_http_422(self):
        c=self.client()
        for changes in (dict(latitude=91.),dict(longitude=-181.),dict(area_sqm=0.),dict(area_sqm=-1.),dict(rooms=0),dict(rooms=2.5),dict(floor=-1),dict(floor=10,total_floors=9),dict(total_floors=0),dict(area_sqm='60'),dict(latitude=True),dict(rooms=True)):
            r=c.post(PATH,json=body(**changes));self.assertEqual(r.status_code,422,r.text);self.safe(r.json())

    def test_unexpected_fields_and_private_values_never_echoed(self):
        c=self.client()
        for field in ('district','condition','coordinate_provenance','authorization_id','owner_phone','source_url'):
            r=c.post(PATH,json=body()|{field:'private-secret'});self.assertEqual(r.status_code,422)
            self.assertNotIn('private-secret',r.text);self.assertNotIn(field,r.text)

    def test_nan_infinity_and_malformed_json_sanitized(self):
        c=self.client()
        for raw in ('{"latitude":NaN}','{"longitude":Infinity}','{"area_sqm":-Infinity}','{"private-secret":', '[]', 'null'):
            r=c.post(PATH,content=raw,headers={'content-type':'application/json'})
            self.assertEqual(r.status_code,422,r.text);self.assertNotIn('private-secret',r.text);self.assertNotIn('traceback',r.text.lower());self.safe(r.json())

    def test_query_parameters_rejected(self):
        r=self.client().post(PATH+'?secret=private-secret',json=body());self.assertEqual(r.status_code,422);self.assertNotIn('private-secret',r.text);self.safe(r.json())

    def test_statistical_values_exact_reuse_and_ddof(self):
        s=self.service();r=s.evaluate(body());d=next(x for x in s.statistics['districts'] if x['district']==r.model_district_category)
        self.assertEqual(r.district_statistics.median_monthly_rent_per_sqm_amd,d['monthly_rent_per_sqm_amd']['median'])
        self.assertEqual(r.district_statistics.monthly_rent_sample_stddev_amd,d['monthly_rent_amd']['sample_stddev'])
        self.assertEqual(r.district_statistics.standard_deviation_ddof,1)

    def test_exact_model_dataset_and_prepared_cohort_binding(self):
        s=self.service();r=s.evaluate(body());d=r.dependencies
        self.assertEqual(d.dataset_sha256,s.evaluation['dataset_sha256']);self.assertEqual(d.membership_sha256,s.training['manifest']['cohorts'][0]['membership_sha256'])
        self.assertEqual(d.prepared_membership_sha256,s.prepared.report.membership_sha256)
        self.assertEqual(len(s.prepared.report.rows),96);self.assertEqual(s.prepared.report.included_count,96)
        self.assertNotEqual(d.boundary_geometry_sha256,d.boundary_approval_sha256)

    def test_grouped_split_no_property_leakage_and_training_only_preprocessing(self):
        s=self.service();clean,_=_prepare(s.frame);train,test,folds=_splits(clean,42)
        self.assertFalse(set(clean.iloc[train].property_group_id)&set(clean.iloc[test].property_group_id))
        for fit,validate in folds:self.assertFalse(set(clean.iloc[train[fit]].property_group_id)&set(clean.iloc[train[validate]].property_group_id))
        metrics=s.evaluate(body()).estimate.evaluation
        self.assertEqual(metrics.train_records,72);self.assertEqual(metrics.test_records,24)
        self.assertIsNotNone(metrics.selected.mae_amd);self.assertIsNotNone(metrics.selected.rmse_amd);self.assertIsNotNone(metrics.selected.r2)
        self.assertFalse(metrics.real_world_accuracy_established);self.assertFalse(metrics.spatial_validation_available)

    def test_model_initialized_once_and_never_fit_per_request(self):
        self.training_mock.reset_mock()
        with TestClient(create_research_app()) as c:
            for area in (60.,61.,60.):self.assertEqual(c.post(PATH,json=body(area_sqm=area)).status_code,200)
        self.training_mock.assert_called_once()

    def test_model_initialization_failure_cached_and_sanitized(self):
        with patch.object(api,'SyntheticCoordinateService',side_effect=RuntimeError('private-secret')) as build:
            with TestClient(create_research_app()) as c:
                for _ in range(2):
                    r=c.post(PATH,json=body());self.assertEqual(r.status_code,503);self.assertNotIn('private-secret',r.text);self.safe(r.json())
            build.assert_called_once()

    def test_nonfinite_zero_negative_model_outputs_rejected(self):
        for value in (None,float('nan'),float('inf'),0.,-1.):
            s=self.service();c=self.client(s)
            original=service_module.predict_rent(self.model,dict(district='Արաբկիր',area_sqm=60.,rooms=2,floor=0,total_floors=9))
            with patch.object(service_module,'predict_rent',return_value=original|{'estimated_monthly_rent_amd':value}):
                r=c.post(PATH,json=body());self.assertEqual(r.status_code,503,r.text);self.safe(r.json())

    def test_missing_expired_and_withdrawn_permission_block_cached_use(self):
        for kind in ('missing','expired','withdrawn'):
            s=self.service();s.evaluate(body());m=s.training['manifest'];old=deepcopy(m)
            if kind=='missing':m['permissions']=[]
            elif kind=='expired':s.evaluated_at='2026-12-01T00:00:00Z'
            else:
                m['revision']+=1;m['previous_sha256']=manifest_sha256(old);s.training['previous_manifest']=old;s.training['request']['grant_revision']=m['revision']
                m['permission_events'].append(dict(id='synthetic-coordinate-withdrawal',grant_id='synthetic-grant-1',event_type='withdrawn',effective_at=EVAL,recorded_at=EVAL,replacement_grant_id=None))
            self.blocked(s.evaluate(body()));self.assertEqual(s.prediction_count,1);self.assertEqual(s._cache,{})

    def test_training_or_serving_scope_is_not_inferred(self):
        for scope in ('ml_training','public_prediction_serving','statistical_analysis','local_analytical_storage'):
            s=self.service();s.analysis['manifest']['permissions'][0]['uses'].remove(scope)
            s.training['manifest']['permissions'][0]['uses'].remove(scope)
            self.blocked(s.evaluate(body()))

    def test_changed_membership_verification_and_model_provenance(self):
        for kind in ('membership','verification','model','frame'):
            s=self.service();s.evaluate(body())
            if kind=='membership':s.training['manifest']['cohorts'][0]['membership_sha256']='c'*64
            elif kind=='verification':s.analysis['manifest']['verifications'][0]['valid_until']='2026-11-09T00:00:00Z'
            elif kind=='model':s.training['manifest']['models'][0]['dataset_sha256']='d'*64
            else:s.frame.loc[0,'monthly_rent_amd']=999999.
            self.blocked(s.evaluate(body()));self.assertEqual(s.prediction_count,1)

    def test_cross_run_and_member_substitution_rejected(self):
        for kind in ('run','member'):
            s=self.service()
            if kind=='run':s.training['request']['run_id']='synthetic-other-run'
            else:s.training['request']['members'][0]['observation_id']='synthetic-other-observation'
            self.blocked(s.evaluate(body()))

    def test_withdrawn_geographic_asset_invalidates_all_cached_results(self):
        s=self.service();s.evaluate(body());old=deepcopy(s.data['bundle'])
        event=dict(id='synthetic-geo-withdrawal',target_kind='asset',target_id='synthetic-asset-3',event_type='withdrawn',effective_at=EVAL,recorded_at=EVAL,actor_id='synthetic-operator',replacement_id=None)
        s.data['bundle']=append_event(old,event,previous_bundle=s.data['previous_bundle']).model_dump();s.data['previous_bundle']=old
        self.blocked(s.evaluate(body()));self.assertEqual(s.prediction_count,1)

    def test_stale_geographic_evidence_and_unverified_references_block(self):
        for kind in ('stale','unverified'):
            s=self.service()
            if kind=='stale':s.data['bundle']['verifications'][2]['expires_at']='2026-11-09T00:00:00Z'
            else:s.training['manifest']['references'][0]['coordinate_status']='unverified'
            self.blocked(s.evaluate(body()))

    def test_failed_revalidation_cannot_restore_old_cached_authorization(self):
        s=self.service();s.evaluate(body());old=deepcopy(s.training);s.training['manifest']['permissions']=[]
        self.blocked(s.evaluate(body()));s.training=old;self.blocked(s.evaluate(body()))

    def test_mutation_during_prediction_rechecked_before_return(self):
        s=self.service();predict=service_module.predict_rent
        def change(model,values):
            result=predict(model,values);s.training['manifest']['permissions']=[];return result
        with patch.object(service_module,'predict_rent',side_effect=change):self.blocked(s.evaluate(body()))
        self.assertEqual(s._cache,{})

    def test_repeated_requests_deterministic_and_cached_only_after_checks(self):
        s=self.service();first=s.evaluate(body());second=s.evaluate(body())
        self.assertEqual(first,second);self.assertEqual(s.cache_hits,1);self.assertEqual(s.prediction_count,1)
        s.evaluated_at='2026-11-11T00:00:00Z';later=s.evaluate(body())
        self.assertEqual(later.outcome,'synthetic_research_estimate');self.assertTrue(later.dependencies.evaluated_at.startswith('2026-11-11'))

    def test_responses_exclude_internal_ids_and_authorization_records(self):
        r=self.service().evaluate(body()).model_dump();text=json.dumps(r)
        for secret in ('synthetic-grant-1','synthetic-observation-','synthetic-verification-','synthetic-build-001','example.invalid','owner_phone','raw_description'):
            self.assertNotIn(secret,text)
        self.assertNotIn('authorization',r);self.assertFalse(r['verified_fair_market_rent'])

    def test_no_unauthorized_io_in_model_service_and_in_process_http(self):
        with patch('builtins.open',side_effect=AssertionError('file')),patch.object(Path,'open',side_effect=AssertionError('reference')),\
             patch.object(Path,'read_text',side_effect=AssertionError('reference')),patch.object(Path,'read_bytes',side_effect=AssertionError('model')),\
             patch.object(sqlite3,'connect',side_effect=AssertionError('database')),patch.object(socket.socket,'connect',side_effect=AssertionError('network')),\
             patch('requests.Session.request',side_effect=AssertionError('network')),patch('joblib.load',side_effect=AssertionError('serialized model')),\
             patch('pandas.read_csv',side_effect=AssertionError('dataset')):
            s=self.service();r=self.client(s).post(PATH,json=body());self.assertEqual(r.status_code,200,r.text)

    def test_original_three_research_endpoints_and_legacy_isolation(self):
        c=self.client();self.assertEqual(c.post('/api/predict',json=body()).status_code,404)
        with patch('backend.app.api.synthetic_research.train_research',return_value=(self.model,{})):
            self.assertEqual(c.post('/api/research/synthetic/estimate',json=dict(district='Արաբկիր',area_sqm=60.,rooms=2,floor=0,total_floors=9)).status_code,200)
        self.assertEqual(c.get('/api/research/synthetic/district-statistics').status_code,200)
        self.assertEqual(c.get('/api/research/synthetic/risk-indicators').status_code,200)

    def test_revoked_observation_invalidates_exact_dependent_cohort(self):
        s=self.service();s.evaluate(body());m=s.analysis['manifest'];old=deepcopy(m)
        m['revision']+=1;m['previous_sha256']=manifest_sha256(old);s.analysis['previous_manifest']=old;s.analysis['request']['grant_revision']=m['revision']
        m['observation_events'].append(dict(id='synthetic-revoked-coordinate-observation',observation_id=m['observations'][0]['id'],
            event_type='revoked',effective_at=EVAL,recorded_at=EVAL))
        r=s.evaluate(body());self.blocked(r);self.assertIn('observation_revoked',r.reason_codes);self.assertEqual(s.prediction_count,1)

    def test_missing_permission_before_initialization_never_trains(self):
        f=fixture();f['batch']['contexts'][0]['manifest']['permissions']=[]
        self.training_mock.reset_mock()
        with patch.object(service_module,'fixture',return_value=f):
            with self.assertRaises(service_module.DependencyBlocked):s=SyntheticCoordinateService()
        self.training_mock.assert_not_called()

    def test_changed_registry_mapping_or_missing_reference_cannot_reuse(self):
        for kind in ('point','mapping','reference'):
            s=self.service();s.evaluate(body())
            if kind=='point':s.data['points'][(10.5,20.5)]['provenance']['coordinate_sha256']='a'*64
            elif kind=='mapping':s.data['mapping']['synthetic-district-alpha']='Կենտրոն'
            else:s.data['bundle']['assets']=s.data['bundle']['assets'][:-1]
            r=s.evaluate(body());self.blocked(r);self.assertTrue(all(not f.available for f in r.geographic_context.features))

    def test_actual_synthetic_fit_performs_no_external_io(self):
        from backend.app.analytics.rental_ml import _train as actual_train
        with patch.object(service_module,'_train',wraps=actual_train),patch('builtins.open',side_effect=AssertionError('file')),             patch.object(Path,'read_bytes',side_effect=AssertionError('model')),patch.object(sqlite3,'connect',side_effect=AssertionError('database')),             patch.object(socket.socket,'connect',side_effect=AssertionError('network')),patch('requests.Session.request',side_effect=AssertionError('network')),             patch('joblib.load',side_effect=AssertionError('serialized model')),patch('pandas.read_csv',side_effect=AssertionError('dataset')):
            s=SyntheticCoordinateService();self.assertEqual(s.evaluate(body()).outcome,'synthetic_research_estimate')

    def test_cli_determinism_across_processes(self):
        outputs=[subprocess.check_output([sys.executable,'-B','scripts/preview_coordinate_valuation.py','--json'],env=dict(os.environ,PYTHONHASHSEED=seed)) for seed in ('1','42')]
        self.assertEqual(outputs[0],outputs[1]);data=json.loads(outputs[0]);self.safe(data['interior'])
        self.assertEqual(data['high_asking']['asking_price_comparison']['classification'],'unusually_high')


EVAL='2026-11-10T00:00:00Z'
if __name__=='__main__':unittest.main()
