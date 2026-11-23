"""Synthetic in-memory tests; no project databases or source listings."""
import io
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import unittest
from contextlib import redirect_stdout,redirect_stderr
from unittest.mock import patch

import pandas as pd
from pandas.testing import assert_frame_equal

from backend.app.analytics.rental_outliers import detect_outliers
from backend.app.analytics.synthetic_outliers import fixture
from backend.app.analytics.synthetic_rentals import record,RUN_ID,AUTHORIZATION_ID,EVALUATED_AT
from backend.app.analytics.rental_statistics import REQUIRED
from scripts.preview_rental_outliers import main


class TestRentalOutliers(unittest.TestCase):
    def report(self,frame=None,**kw):
        return detect_outliers(fixture() if frame is None else frame,
            **(dict(ingestion_run_id=RUN_ID,authorization_id=AUTHORIZATION_ID,evaluated_at=EVALUATED_AT)|kw))

    def result(self,report,identity):
        return next(r for r in report['results'] if r['source_id']==str(identity))

    def test_demonstration_has_all_five_classes(self):
        report=self.report()
        self.assertEqual(set(r['classification'] for r in report['results']),
            {'normal','unusually_high','unusually_low','insufficient_data','invalid_input'})
        self.assertEqual(self.result(report,7)['classification'],'unusually_high')
        self.assertEqual(self.result(report,8)['classification'],'unusually_low')
        self.assertEqual(report['reference_eligible_count'],9)

    def test_known_mad_formula_and_thresholds(self):
        frame=pd.DataFrame([record(i+1,rent=p*50) for i,p in enumerate((2000,3000,4000,5000,6000,12000))])
        result=self.result(self.report(frame),6)
        self.assertEqual(result['reference_sample_size'],5)
        self.assertEqual(result['reference_median_amd_per_sqm'],4000)
        self.assertEqual(result['reference_mad_amd_per_sqm'],1000)
        self.assertEqual(result['robust_scale_amd_per_sqm'],1482.6)
        self.assertAlmostEqual(result['score'],8000/1482.6,places=6)
        self.assertEqual(result['upper_threshold_amd_per_sqm'],9189.1)
        self.assertEqual(result['lower_threshold_amd_per_sqm'],-1189.1)

    def test_target_cannot_inflate_its_own_threshold(self):
        rows=[record(i+1,rent=p*50) for i,p in enumerate((3800,3900,4000,4100,4200,10000))]
        first=self.result(self.report(pd.DataFrame(rows)),6)
        rows[-1]['monthly_rent_amd']=1000000
        second=self.result(self.report(pd.DataFrame(rows)),6)
        for key in ('reference_median_amd_per_sqm','reference_mad_amd_per_sqm','upper_threshold_amd_per_sqm'):
            self.assertEqual(first[key],second[key])
        self.assertGreater(second['score'],first['score'])

    def test_zero_mad_even_with_differing_target_is_insufficient(self):
        frame=pd.DataFrame([record(i+1,rent=200000 if i<5 else 1000000) for i in range(6)])
        report=self.report(frame)
        for row in report['results']:
            self.assertEqual(row['classification'],'insufficient_data')
            self.assertEqual(row['reason_codes'],['zero_mad_unclassifiable'])
            self.assertIsNone(row['score'])
            self.assertIsNone(row['upper_threshold_amd_per_sqm'])

    def test_identical_values_no_division_by_zero(self):
        report=self.report(pd.DataFrame([record(i+1) for i in range(6)]))
        self.assertEqual(report['classification_counts']['insufficient_data'],6)
        json.dumps(report,allow_nan=False)

    def test_small_samples_and_empty_districts(self):
        report=self.report(pd.DataFrame([record(1)]))
        result=report['results'][0]
        self.assertEqual(result['reference_sample_size'],0)
        self.assertIsNone(result['reference_median_amd_per_sqm'])
        self.assertEqual(result['reason_codes'],['insufficient_district_peers'])
        self.assertEqual(len(report['district_reference_counts']),12)
        self.assertEqual(sum(r['count']==0 for r in report['district_reference_counts']),11)

    def test_empty(self):
        report=self.report(fixture('empty'))
        self.assertEqual(report['results'],[])
        self.assertEqual(report['input_count'],0)
        self.assertEqual(sum(report['classification_counts'].values()),0)
        json.dumps(report,allow_nan=False)

    def test_no_citywide_fallback(self):
        result=self.result(self.report(),9)
        self.assertEqual(result['classification'],'insufficient_data')
        self.assertEqual(result['reference_sample_size'],0)
        self.assertEqual(result['comparison_scope'],'same_district_leave_one_out')

    def test_invalid_numbers_and_area(self):
        for field,value in [('monthly_rent_amd',None),('monthly_rent_amd',float('inf')),
                            ('monthly_rent_amd','bad'),('area_sqm',0),('area_sqm',-5),
                            ('area_sqm',None),('area_sqm',True),('area_sqm',complex(5,1))]:
            with self.subTest(field=field,value=value):
                report=self.report(pd.DataFrame([dict(record(1),**{field:value})]))
                self.assertEqual(report['reference_eligible_count'],0)
                self.assertEqual(report['results'][0]['classification'],'invalid_input')
                self.assertTrue(report['results'][0]['reason_codes'])

    def test_extremes_follow_existing_quality_policy(self):
        for row,reason in [(record(1,rent=3000001),'outside_quality_policy_monthly_rent_amd'),
                           (record(1,rent=1000000,area=15),'outside_quality_policy_rent_per_sqm'),
                           (record(1,area=351),'outside_quality_policy_area_sqm')]:
            result=self.report(pd.DataFrame([row]))['results'][0]
            self.assertEqual(result['classification'],'invalid_input')
            self.assertEqual(result['reason_codes'],[reason])

    def test_duplicate_rows_collapsed_and_excluded_from_peers(self):
        frame=fixture()
        frame=pd.concat([frame,frame.iloc[[0]]],ignore_index=True)
        report=self.report(frame)
        result=self.result(report,1)
        self.assertEqual(result['reason_codes'],['duplicate_observation_or_listing'])
        self.assertEqual(report['result_count'],10)
        self.assertEqual(report['reference_eligible_count'],8)
        self.assertIsNone(result['currency_provenance'])

    def test_repeat_listing_observations_rejected_without_fallback(self):
        rows=[record(1),dict(record(1),observation_id='repeat',observed_at='2026-10-01T00:00:00Z',monthly_rent_amd=None)]
        report=self.report(pd.DataFrame(rows))
        self.assertEqual(report['reference_eligible_count'],0)
        self.assertEqual(report['classification_counts']['invalid_input'],2)

    def test_duplicate_observation_ids_rejected(self):
        rows=[record(1),dict(record(2),observation_id=record(1)['observation_id'])]
        report=self.report(pd.DataFrame(rows))
        self.assertEqual(report['classification_counts']['invalid_input'],2)
        self.assertEqual(report['reference_eligible_count'],0)

    def test_cross_run_and_authorization_isolation(self):
        original=fixture()
        foreign=dict(record(1),ingestion_run_id='another-run',monthly_rent_amd=500000)
        foreign2=dict(record(2),authorization_id='another-authorization')
        report=self.report(pd.concat([original,pd.DataFrame([foreign,foreign2])],ignore_index=True))
        base=self.report(original)
        self.assertEqual(report['results'],base['results'])
        self.assertEqual(report['dataset_sha256'],base['dataset_sha256'])
        self.assertEqual(report['exclusion_reason_counts']['outside_selected_run'],1)
        self.assertEqual(report['exclusion_reason_counts']['outside_selected_authorization'],1)

    def test_currency_provenance_no_second_conversion(self):
        row=dict(record(1),original_currency='USD',original_price='500',fx_rate='400',fx_unit='1',
                 fx_date='2026-11-01',fx_source='synthetic-cba-evidence')
        with patch('backend.app.ingestion.exchange_rates.ExchangeRate.convert',side_effect=AssertionError('conversion')):
            result=self.report(pd.DataFrame([row]))['results'][0]
        self.assertEqual(result['monthly_rent_per_sqm_amd'],4000)
        self.assertEqual(result['currency_provenance'],{k:row[k] for k in ('original_currency','original_price','fx_rate','fx_unit','fx_date','fx_source')})
        self.assertEqual(result['ingestion_run_id'],RUN_ID)
        self.assertEqual(result['authorization_id'],AUTHORIZATION_ID)

    def test_determinism_input_immutability_and_conflicting_duplicates(self):
        rows=fixture()
        conflict=dict(record(1),observed_at='2026-10-01T00:00:00Z',original_currency='USD')
        rows=pd.concat([rows,pd.DataFrame([conflict])],ignore_index=True)
        before=rows.copy(deep=True)
        report=self.report(rows)
        self.assertEqual(report,self.report(rows.sample(frac=1,random_state=123)))
        assert_frame_equal(rows,before)
        json.dumps(report,allow_nan=False)

    def test_threshold_configuration_and_boundary(self):
        frame=pd.DataFrame([record(i+1,rent=p*50) for i,p in enumerate((2000,3000,4000,5000,6000,12000))])
        threshold=8000/1482.6
        self.assertEqual(self.result(self.report(frame,score_threshold=threshold),6)['classification'],'normal')
        self.assertEqual(self.result(self.report(frame,score_threshold=threshold-0.01),6)['classification'],'unusually_high')
        self.assertEqual(self.result(self.report(frame,minimum_peers=6),6)['classification'],'insufficient_data')
        for kwargs in ({'minimum_peers':2},{'minimum_peers':True},{'score_threshold':0},
                       {'score_threshold':float('nan')},{'score_threshold':True}):
            with self.assertRaises(ValueError): self.report(**kwargs)

    def test_privacy_and_non_synthetic_rejection(self):
        for column in ('phone','contact','description','owner_name'):
            with self.assertRaises(ValueError): self.report(fixture().assign(**{column:'secret'}))
        rows=[dict(record(1),source='wse'),dict(record(2),is_synthetic=False),dict(record(3),observation_id='bad id')]
        report=self.report(pd.DataFrame(rows))
        self.assertEqual(report['results'],[])
        self.assertNotIn('bad id',json.dumps(report))

    def test_unknown_district_and_future_observation(self):
        report=self.report(pd.DataFrame([record(1,'secret district'),dict(record(2),observed_at='2027-01-01T00:00:00Z')]))
        self.assertEqual(report['result_count'],1)
        self.assertEqual(report['results'][0]['reason_codes'],['unknown_district'])
        self.assertNotIn('secret district',json.dumps(report))
        self.assertEqual(report['exclusion_reason_counts']['future_observation'],1)

    def test_no_database_network_or_external_files(self):
        with patch('sqlite3.connect',side_effect=AssertionError('database')),patch('requests.Session.request',side_effect=AssertionError('network')),patch.object(Path,'read_bytes',side_effect=AssertionError('file')):
            report=self.report()
        self.assertFalse(report['database_accessed'])
        self.assertFalse(report['real_data_authorized'])

    def test_cli_all_cases_and_empty(self):
        for name in ('demonstration','empty'):
            stream=io.StringIO()
            with redirect_stdout(stream): self.assertEqual(main(['--fixture',name]),0)
            report=json.loads(stream.getvalue())
            self.assertEqual(report['input_kind'],'synthetic_only')
        with redirect_stderr(io.StringIO()): self.assertEqual(main(['--minimum-peers','1']),1)
        outputs=[]
        for seed in ('1','42'):
            outputs.append(subprocess.check_output([sys.executable,'-B','scripts/preview_rental_outliers.py'],env=dict(os.environ,PYTHONHASHSEED=seed)))
        self.assertEqual(outputs[0],outputs[1])
