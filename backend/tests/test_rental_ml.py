"""Leakage and correctness tests on generated, in-memory synthetic rentals only."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from contextlib import redirect_stdout,redirect_stderr
from unittest.mock import patch

import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from sklearn.pipeline import Pipeline

from backend.app.analytics import rental_ml as ml
from backend.app.analytics.synthetic_ml import generate_dataset
from backend.app.ingestion.districts import DISTRICTS
from scripts.preview_rental_ml import main


class TestRentalML(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model,cls.report=ml.train_research()
        cls.raw=generate_dataset()
        cls.clean,_=ml._prepare(cls.raw)

    def apartment(self,**changes):
        return dict(district=sorted(DISTRICTS.values())[0],area_sqm=65,rooms=2,floor=0,total_floors=9)|changes

    def test_generator_all_districts_variation_and_markers(self):
        self.assertEqual(set(self.raw['district']),set(DISTRICTS.values()))
        self.assertTrue(self.raw['is_synthetic'].all())
        self.assertEqual(set(self.raw['source']),{'synthetic'})
        self.assertEqual(set(self.raw['original_currency']),{'AMD'})
        self.assertGreater(self.raw['area_sqm'].nunique(),50)
        self.assertGreater(self.raw['rooms'].nunique(),2)
        self.assertTrue(self.raw['floor'].eq(0).any())
        self.assertTrue(self.raw['floor'].isna().any())
        self.assertTrue(self.raw['total_floors'].isna().any())

    def test_generator_determinism_and_seed_validation(self):
        assert_frame_equal(self.raw,generate_dataset())
        self.assertFalse(self.raw.equals(generate_dataset(seed=43)))
        for kwargs in (dict(seed=True),dict(seed=-1),dict(groups_per_district=101),dict(groups_per_district=-1),dict(include_edge_cases=1)):
            with self.assertRaises(ValueError): generate_dataset(**kwargs)

    def test_quality_edges_and_duplicates_removed(self):
        self.assertEqual(len(self.raw),293)
        self.assertEqual(self.report['eligible_count'],287)
        self.assertEqual(self.report['exclusions']['duplicate_observation_or_listing'],2)
        self.assertFalse(self.clean['observation_id'].duplicated().any())
        self.assertFalse(self.clean['listing_id'].duplicated().any())
        self.assertTrue(self.clean['area_sqm'].gt(0).all())

    def test_prediction_time_schema_and_no_leaking_features(self):
        forbidden={'monthly_rent_amd','monthly_rent_per_sqm_amd','price_index','outlier_label','risk_outcome',
                   'listing_id','observation_id','source','property_group_id','authorization_id'}
        self.assertTrue(set(ml.FEATURES).isdisjoint(forbidden))
        self.assertEqual(list(self.model._pipeline.feature_names_in_),list(ml.FEATURES))
        for name in forbidden|{'condition','phone','description'}:
            with self.assertRaises(ValueError): ml.validate_features(self.apartment(**{name:'private'}))

    def test_feature_validation_invalid_area_and_structural_values(self):
        for area in (None,0,-1,351,float('inf'),True,'bad',[50]):
            with self.subTest(area=area),self.assertRaises(ValueError): ml.validate_features(self.apartment(area_sqm=area))
        for changes in (dict(rooms=0),dict(rooms=11),dict(rooms=2.5),dict(floor=-1),dict(floor=10),
                        dict(total_floors=0),dict(total_floors=41),dict(floor=True)):
            with self.subTest(changes=changes),self.assertRaises(ValueError): ml.validate_features(self.apartment(**changes))

    def test_ground_floor_missing_and_numeric_strings(self):
        ground=ml.validate_features(self.apartment())
        missing=ml.validate_features(self.apartment(floor=None))
        self.assertEqual(ground['floor'],0)
        self.assertTrue(np.isnan(missing['floor']))
        self.assertEqual(ml.validate_features(self.apartment(area_sqm='65',floor='0')),ground)
        result=ml.predict_rent(self.model,self.apartment(floor=None,rooms=None,total_floors=None))
        self.assertEqual(result['missing_features'],['rooms','floor','total_floors'])
        self.assertGreater(result['estimated_monthly_rent_amd'],0)

    def test_unknown_district_and_explicit_aliases(self):
        for district in ('Unknown district',None,'',{'secret':'value'}):
            with self.assertRaises(ValueError): ml.predict_rent(self.model,self.apartment(district=district))
        values=ml.validate_features(self.apartment(district='Арабкир'))
        self.assertEqual(values['district'],'Արաբկիր')

    def test_grouped_holdout_disjoint(self):
        train,test,_=ml._splits(self.clean,42)
        for field in ('property_group_id','listing_id','observation_id'):
            self.assertTrue(set(self.clean.iloc[train][field]).isdisjoint(self.clean.iloc[test][field]))
        self.assertEqual(len(test),self.report['split']['test_records'])
        for group,rows in self.clean.groupby('property_group_id'):
            indices=set(rows.index)
            self.assertTrue(indices.issubset(train) or indices.issubset(test))

    def test_grouped_training_validation_and_no_holdout_use(self):
        train,test,folds=ml._splits(self.clean,42)
        for fit,validate in folds:
            self.assertTrue(set(self.clean.iloc[train[fit]]['property_group_id']).isdisjoint(self.clean.iloc[train[validate]]['property_group_id']))
            self.assertTrue(set(train[fit]).isdisjoint(test))
            self.assertTrue(set(train[validate]).isdisjoint(test))
        self.assertEqual(len(folds),3)

    def test_imputation_and_scaling_fit_only_training_rows(self):
        train,test,_=ml._splits(self.clean,42)
        transformed=self.model._pipeline['preprocessor'].named_transformers_['numeric']
        imputer=transformed['imputer']
        expected=self.clean.iloc[train].loc[:,ml.NUMERIC].median().to_numpy()
        np.testing.assert_allclose(imputer.statistics_,expected)
        imputed=imputer.transform(self.clean.iloc[train].loc[:,ml.NUMERIC])
        np.testing.assert_allclose(transformed['scaler'].mean_,imputed.mean(axis=0))
        seen=[]
        original=Pipeline.fit
        def spy(pipeline,x,y=None,**kwargs):
            if isinstance(x,pd.DataFrame) and 'district' in x:
                seen.append(set(x.index))
            return original(pipeline,x,y,**kwargs)
        with patch.object(Pipeline,'fit',spy):
            ml.train_research()
        self.assertEqual(len(seen),12)  # Three models: three folds + final fit.
        self.assertTrue(all(rows.issubset(set(train)) for rows in seen))
        self.assertTrue(all(rows.isdisjoint(test) for rows in seen))

    def test_test_target_changes_do_not_select_or_fit_model(self):
        train,test,_=ml._splits(self.clean,42)
        ids=set(self.clean.iloc[test]['observation_id'])
        changed=self.raw.copy(deep=True)
        mask=changed['observation_id'].isin(ids)
        changed.loc[mask,'monthly_rent_amd']*=1.1
        changed.loc[mask,'original_price']=changed.loc[mask,'monthly_rent_amd'].map(str)
        model,report=ml._train(changed,42)
        self.assertEqual(report['selected_model'],self.report['selected_model'])
        self.assertEqual(report['validation_mae_amd'],self.report['validation_mae_amd'])
        self.assertNotEqual(report['test_metrics'],self.report['test_metrics'])
        self.assertEqual(ml.predict_rent(model,self.apartment())['estimated_monthly_rent_amd'],
                         ml.predict_rent(self.model,self.apartment())['estimated_monthly_rent_amd'])

    def test_baseline_and_model_metrics(self):
        self.assertEqual(set(self.report['test_metrics']),{'median_baseline','linear_regression','random_forest'})
        train,test,_=ml._splits(self.clean,42)
        y=self.clean.iloc[test]['monthly_rent_amd'].to_numpy()
        baseline=np.median(self.clean.iloc[train]['monthly_rent_amd'])
        metrics=self.report['test_metrics']['median_baseline']
        self.assertAlmostEqual(metrics['mae_amd'],np.abs(y-baseline).mean(),places=6)
        self.assertAlmostEqual(metrics['rmse_amd'],np.sqrt(np.mean((y-baseline)**2)),places=6)
        for metrics in self.report['test_metrics'].values():
            self.assertEqual(metrics['sample_size'],72)
            self.assertEqual(metrics['property_groups'],36)
            self.assertTrue(np.isfinite(metrics['r2']))

    def test_model_selection_validation_only_and_baseline_eligible(self):
        selected=min(self.report['validation_mae_amd'],key=lambda n:(self.report['validation_mae_amd'][n],n))
        self.assertEqual(selected,self.report['selected_model'])
        self.assertEqual(self.report['evaluation']['validation'],'training_only_GroupKFold')
        self.assertEqual(self.report['hyperparameters']['random_forest']['n_jobs'],1)

    def test_per_district_small_sample_suppression(self):
        self.assertEqual(len(self.report['district_metrics']),12)
        for row in self.report['district_metrics']:
            if row['sample_size']<5 or row['property_groups']<3:
                self.assertIsNone(row['metrics'])
                self.assertEqual(row['reason'],'insufficient_district_test_sample')
            else:
                self.assertIsNotNone(row['metrics'])

    def test_degenerate_and_small_sample_metrics(self):
        for y,groups,reason in (([100,100,100],3,'constant_target'),([1,2],2,'too_few_independent_groups')):
            metrics=ml._metrics(np.array(y),np.array(y),groups)
            self.assertIsNone(metrics['r2'])
            self.assertEqual(metrics['r2_reason'],reason)
            self.assertEqual(metrics['mae_amd'],0)
        self.assertIsNone(ml._metrics(np.array([]),np.array([]),0)['mae_amd'])

    def test_constant_target_training_is_safe(self):
        frame=generate_dataset(groups_per_district=1,include_edge_cases=False)
        frame['monthly_rent_amd']=300000.
        frame['original_price']='300000.0'
        model,report=ml._train(frame,42)
        self.assertEqual(report['selected_model'],'linear_regression')  # Deterministic name tie-break.
        for metrics in report['test_metrics'].values():
            self.assertIsNone(metrics['r2'])
            self.assertEqual(metrics['r2_reason'],'constant_target')
        self.assertGreater(ml.predict_rent(model,self.apartment())['estimated_monthly_rent_amd'],0)

    def test_empty_and_too_few_groups_no_model(self):
        model,report=ml.train_research(groups_per_district=0)
        self.assertIsNone(model)
        self.assertEqual(report['outcome'],'insufficient_data')
        small=generate_dataset(groups_per_district=1,include_edge_cases=False).iloc[:4]
        model,report=ml._train(small,42)
        self.assertIsNone(model)
        self.assertEqual(report['test_metrics'],{})

    def test_all_missing_optional_training_features(self):
        frame=generate_dataset(groups_per_district=1,include_edge_cases=False)
        frame[['floor','rooms','total_floors']]=None
        model,report=ml._train(frame,42)
        self.assertEqual(report['outcome'],'evaluated_synthetic_only')
        result=ml.predict_rent(model,self.apartment(floor=None,rooms=None,total_floors=None))
        self.assertGreater(result['estimated_monthly_rent_amd'],0)

    def test_order_determinism_and_input_immutable(self):
        before=self.raw.copy(deep=True)
        model,report=ml._train(self.raw.sample(frac=1,random_state=7),42)
        self.assertEqual(report,self.report)
        assert_frame_equal(self.raw,before)
        self.assertEqual(ml.predict_rent(model,self.apartment()),ml.predict_rent(self.model,self.apartment()))
        json.dumps(report,allow_nan=False)

    def test_prediction_provenance_no_confidence_or_fair_market_claim(self):
        result=ml.predict_rent(self.model,self.apartment())
        self.assertEqual(result['currency'],'AMD')
        self.assertEqual(result['training_provenance']['kind'],'synthetic_only')
        self.assertEqual(result['training_provenance']['dataset_sha256'],self.report['dataset_sha256'])
        self.assertEqual(result['model_version'],ml.MODEL_VERSION)
        self.assertFalse(result['uncertainty_available'])
        self.assertFalse(result['verified_fair_market_rent'])
        self.assertNotIn('confidence_interval',result)
        with self.assertRaises(ValueError): ml.predict_rent(object(),self.apartment())
        for output in ([-1.], [float('inf')], [0.001], [], [1., 2.], [[200000]], ['200000'], [True]):
            with self.subTest(output=output), patch.object(self.model._pipeline,'predict',return_value=output):
                invalid=ml.predict_rent(self.model,self.apartment())
                self.assertIsNone(invalid['estimated_monthly_rent_amd'])
                self.assertEqual(invalid['outcome'],'invalid_model_output')

    def test_unknown_columns_and_real_source_rejected(self):
        for column in ('contact','description','price_index','outlier_label'):
            with self.assertRaises(ValueError): ml._prepare(self.raw.assign(**{column:'private'}))
        frame=self.raw.copy()
        frame['source']='wse'
        clean,_=ml._prepare(frame)
        self.assertTrue(clean.empty)
        with self.assertRaises(TypeError): ml.train_research(dataset=frame)

    def test_foreign_context_cannot_replace_selected_features(self):
        foreign=self.raw.iloc[[2]].copy()
        foreign['ingestion_run_id']='other-run'
        foreign['area_sqm']=300
        malformed=self.raw.iloc[[2]].copy()
        malformed['source_id']='invalid-source-id'
        malformed['area_sqm']=300
        clean,_=ml._prepare(pd.concat([self.raw,foreign,malformed],ignore_index=True))
        assert_frame_equal(clean,self.clean)

    def test_no_io_or_serialization(self):
        with patch('sqlite3.connect',side_effect=AssertionError('database')),patch('requests.Session.request',side_effect=AssertionError('network')),patch('pandas.read_csv',side_effect=AssertionError('csv')),patch('joblib.load',side_effect=AssertionError('model load')),patch('joblib.dump',side_effect=AssertionError('model write')),patch.object(Path,'read_bytes',side_effect=AssertionError('read')):
            model,report=ml.train_research(groups_per_district=1)
            ml.predict_rent(model,self.apartment())
        self.assertFalse(report['artifacts_written'])
        self.assertFalse(report['database_accessed'])
        self.assertFalse(report['currency_conversion_performed'])

    def test_safe_cli_and_cross_process_determinism(self):
        stream=io.StringIO()
        with redirect_stdout(stream): self.assertEqual(main(['--groups-per-district','0']),0)
        self.assertEqual(json.loads(stream.getvalue())['example_predictions'],[])
        with redirect_stderr(io.StringIO()): self.assertEqual(main(['--seed','-1']),1)
        outputs=[subprocess.check_output([sys.executable,'-B','scripts/preview_rental_ml.py'],env=dict(os.environ,PYTHONHASHSEED=seed)) for seed in ('1','42')]
        self.assertEqual(outputs[0],outputs[1])
        report=json.loads(outputs[0])
        self.assertEqual(len(report['example_predictions']),2)
