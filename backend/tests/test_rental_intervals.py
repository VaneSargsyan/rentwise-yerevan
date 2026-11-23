"""Synthetic uncertainty only; calibration math, leakage boundaries and additive API."""
from contextlib import ExitStack,redirect_stdout
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import io,json,math,unittest
from unittest.mock import patch
import numpy as np
from fastapi.testclient import TestClient
from backend.app.analytics import rental_intervals as intervals,rental_ml as ml
from backend.app.analytics.synthetic_ml import generate_dataset
from backend.app.api import interval_research as api
from backend.app.research import create_research_app
from scripts.preview_rental_intervals import main

URL='/api/research/synthetic/estimate-interval'
FEATURES=dict(district='Ավան',area_sqm=65.,rooms=2,floor=0,total_floors=9)


class IntervalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.model,cls.report=intervals.train_interval_experiment()
    def test_finite_sample_order_statistic_without_interpolation(self):
        q,k=intervals.calibration_quantile([9,1,8,2,7,3,6,4,5],.9)
        self.assertEqual((q,k),(9.,9))
        self.assertEqual(intervals.calibration_quantile([3.]*9), (3.,9))
        self.assertEqual(intervals.calibration_quantile([0.]*9),(0.,9))
    def test_insufficient_nonfinite_negative_and_invalid_coverage_fail_closed(self):
        for values in ([],[1.]*8,[float('nan')]*10,[float('inf')]*10,[-1.]*10,[[1.]*10],[True]*10,['1']*10):
            with self.assertRaises(ValueError):intervals.calibration_quantile(values)
        for coverage in (0,1,True,float('nan'),'0.9'):
            with self.assertRaises(ValueError):intervals.calibration_quantile([1.]*10,coverage)
    def test_group_and_observation_splits_are_disjoint_and_exhaustive(self):
        r=self.report;sets=[set(v['property_group_ids']) for v in r['splits'].values()]
        self.assertEqual(sum(map(len,sets)),r['representative_count']);self.assertEqual(r['representative_count'],288)
        self.assertTrue(all(not a&b for i,a in enumerate(sets) for b in sets[i+1:]))
        obs=[set(v['observation_ids']) for v in r['splits'].values()];self.assertTrue(all(not a&b for i,a in enumerate(obs) for b in obs[i+1:]))
        self.assertEqual({k:v['count'] for k,v in r['splits'].items()},{'proper_training':172,'calibration':58,'holdout':58})
    def test_holdout_targets_cannot_change_model_selection_or_calibration(self):
        frame=generate_dataset(groups_per_district=24);ids=self.report['splits']['holdout']['observation_ids'];mask=frame.observation_id.isin(ids)
        frame.loc[mask,'monthly_rent_amd']+=100000;frame.loc[mask,'original_price']=frame.loc[mask,'monthly_rent_amd'].map(str)
        model,report=intervals._train(frame)
        self.assertEqual(report['selected_model'],self.report['selected_model']);self.assertEqual(model.quantile,self.model.quantile)
        self.assertEqual(report['validation_mae_amd'],self.report['validation_mae_amd']);self.assertNotEqual(report['holdout']['empirical_coverage'],self.report['holdout']['empirical_coverage'])
    def test_calibration_targets_cannot_change_fit_or_model_selection(self):
        frame=generate_dataset(groups_per_district=24);ids=self.report['splits']['calibration']['observation_ids'];mask=frame.observation_id.isin(ids)
        frame.loc[mask,'monthly_rent_amd']+=100000;frame.loc[mask,'original_price']=frame.loc[mask,'monthly_rent_amd'].map(str)
        model,report=intervals._train(frame)
        self.assertEqual(report['validation_mae_amd'],self.report['validation_mae_amd']);self.assertEqual(model.selected_model,self.model.selected_model);self.assertGreater(model.quantile,self.model.quantile)
        before=self.model.pipeline.named_steps['preprocessor'].named_transformers_['numeric'].named_steps['imputer'].statistics_
        after=model.pipeline.named_steps['preprocessor'].named_transformers_['numeric'].named_steps['imputer'].statistics_
        np.testing.assert_array_equal(before,after)
    def test_determinism_independent_of_input_order(self):
        model,report=intervals._train(generate_dataset(groups_per_district=24).sample(frac=1,random_state=9))
        self.assertEqual(report,self.report);self.assertEqual(intervals.predict_interval(model,FEATURES),intervals.predict_interval(self.model,FEATURES))
    def test_metrics_and_coverage_recomputed_on_holdout(self):
        clean,_=ml._prepare(generate_dataset(groups_per_district=24));lookup=clean.set_index('observation_id');ids=self.report['splits']['holdout']['observation_ids'];rows=lookup.loc[ids]
        actual=rows.monthly_rent_amd.to_numpy();prediction=self.model.pipeline.predict(rows.loc[:,ml.FEATURES]);error=actual-prediction
        self.assertAlmostEqual(self.report['holdout']['point_metrics']['mae_amd'],float(np.abs(error).mean()),places=5)
        self.assertAlmostEqual(self.report['holdout']['point_metrics']['rmse_amd'],float(np.sqrt(np.square(error).mean())),places=5)
        self.assertEqual(self.report['holdout']['covered_count'],int(((actual>=np.maximum(0,prediction-self.model.quantile))&(actual<=prediction+self.model.quantile)).sum()))
        self.assertEqual(set(self.report['holdout']['baseline_metrics']),{'median_baseline','linear_regression','random_forest'})
        splits = self.report['splits']
        fit = lookup.loc[splits['proper_training']['observation_ids'], 'monthly_rent_amd'].to_numpy()
        cal = lookup.loc[splits['calibration']['observation_ids'], 'monthly_rent_amd'].to_numpy()
        median = float(np.median(fit))
        scores = np.sort(np.abs(cal - median))
        rank = math.ceil((len(scores) + 1) * self.report['nominal_coverage'])
        q = scores[rank - 1]
        baseline = self.report['median_baseline_interval']
        lower, upper = max(0, median - q), median + q
        self.assertEqual(baseline['calibration_quantile_amd'], q)
        self.assertEqual(baseline['calibration_rank'], rank)
        self.assertEqual(baseline['covered_count'], int(((actual >= lower) & (actual <= upper)).sum()))
        self.assertEqual(baseline['mean_interval_width_amd'], upper - lower)
        self.assertEqual(self.report['versions'], ml.experiment_versions())
    def test_district_insufficiency_and_honest_interpretation(self):
        rows=self.report['district_metrics'];self.assertEqual(len(rows),12)
        for row in rows:
            if row['count']<5:self.assertIsNone(row['empirical_coverage']);self.assertIsNone(row['point_metrics']);self.assertEqual(row['reason_code'],'insufficient_district_holdout_groups')
        self.assertTrue(any(row['count']<5 for row in rows));self.assertFalse(self.report['exchangeability_verified']);self.assertFalse(self.report['real_data_eligible'])
    def test_ground_floor_missing_and_outward_bounds(self):
        result=intervals.predict_interval(self.model,FEATURES);self.assertNotIn('floor',result['missing_features'])
        missing=intervals.predict_interval(self.model,dict(FEATURES,floor=None));self.assertIn('floor',missing['missing_features'])
        validated=ml.validate_features(FEATURES)
        import pandas as pd
        raw=float(self.model.pipeline.predict(pd.DataFrame([validated],columns=ml.FEATURES))[0])
        self.assertLessEqual(result['interval_lower_amd'],max(0,raw-self.model.quantile));self.assertGreaterEqual(result['interval_upper_amd'],raw+self.model.quantile)
    def test_invalid_model_outputs_and_bounds_refused(self):
        for prediction in (float('nan'),float('inf'),0.,-1.):
            with patch.object(self.model.pipeline,'predict',return_value=np.array([prediction])):
                with self.assertRaises(ValueError):intervals.predict_interval(self.model,FEATURES)
        with self.assertRaises(ValueError):intervals.predict_interval(replace(self.model,quantile=-1.),FEATURES)
        with self.assertRaises(ValueError):intervals.predict_interval(object(),FEATURES)
    def test_insufficient_population_and_unknown_fields_rejected(self):
        with self.assertRaises(ValueError):intervals._train(generate_dataset(groups_per_district=1))
        with self.assertRaises(ValueError):intervals._train(generate_dataset(groups_per_district=24).assign(contact='PRIVATE'))
    def test_api_real_model_response_and_legacy_contract_preserved(self):
        with TestClient(create_research_app()) as c,patch.object(api,'train_interval_experiment',return_value=(self.model,self.report)) as train:
            r=c.post(URL,json=FEATURES);self.assertEqual(r.status_code,200);expected=intervals.predict_interval(self.model,FEATURES);self.assertEqual(r.json(),expected)
            self.assertEqual(c.post(URL,json=FEATURES).json(),expected);self.assertEqual(train.call_count,1)
            self.assertFalse(r.json()['verified_fair_market_rent']);self.assertFalse(r.json()['real_market_uncertainty_available'])
        self.assertFalse(ml.predict_rent(ml.ResearchModel(self.model.pipeline,self.model.selected_model,self.model.dataset_sha256,42,ml._SEAL),FEATURES)['uncertainty_available'])
    def test_api_strict_validation_and_sanitized_failure(self):
        with TestClient(create_research_app()) as c:
            for fields in (dict(FEATURES,condition='PRIVATE'),dict(FEATURES,latitude=1.),dict(FEATURES,area_sqm=0.),dict(FEATURES,floor=10,total_floors=4),dict(FEATURES,district='PRIVATE')):
                r=c.post(URL,json=fields);self.assertEqual(r.status_code,422);self.assertNotIn('PRIVATE',r.text)
            self.assertEqual(c.post(URL+'?file=PRIVATE',json=FEATURES).status_code,422)
            with patch.object(api,'train_interval_experiment',side_effect=RuntimeError('PRIVATE')) as train:
                for _ in range(2):
                    r=c.post(URL,json=FEATURES);self.assertEqual(r.status_code,503);self.assertNotIn('PRIVATE',r.text)
                self.assertEqual(train.call_count,1)
    def test_provider_concurrency_initializes_once(self):
        provider=api.IntervalProvider()
        with patch.object(api,'train_interval_experiment',return_value=(self.model,self.report)) as train:
            with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(lambda _:provider.get(),range(8)))
            self.assertTrue(all(m is self.model for m in results));self.assertEqual(train.call_count,1)
    def test_no_database_network_reference_or_serialized_artifact_access(self):
        with ExitStack() as stack:
            for target in ('sqlite3.connect','socket.getaddrinfo','socket.create_connection','requests.Session','joblib.load','joblib.dump','pathlib.Path.read_text','pathlib.Path.read_bytes'):
                stack.enter_context(patch(target,side_effect=AssertionError('forbidden I/O')))
            model,report=intervals.train_interval_experiment();result=intervals.predict_interval(model,FEATURES)
        self.assertFalse(report['currency_conversion_performed']);self.assertFalse(report['database_accessed']);self.assertFalse(result['operational_authorization'])
    def test_cli_report_and_frontend_capture(self):
        with patch('scripts.preview_rental_intervals.train_interval_experiment',return_value=(self.model,self.report)),redirect_stdout(io.StringIO()) as output:self.assertEqual(main([]),0)
        self.assertEqual(json.loads(output.getvalue()),self.report)
        from pathlib import Path
        fixture=json.loads((Path(__file__).resolve().parents[2]/'frontend/tests/fixtures/synthetic-interval.json').read_text())
        self.assertEqual(fixture,intervals.predict_interval(self.model,FEATURES))

    def test_cli_refuses_dataset_arguments_before_training(self):
        with patch('scripts.preview_rental_intervals.train_interval_experiment') as train,redirect_stdout(io.StringIO()) as output:
            with self.assertRaises(SystemExit) as stopped:main(['--dataset','PRIVATE'])
        self.assertEqual(stopped.exception.code,2);train.assert_not_called();self.assertNotIn('PRIVATE',output.getvalue())
