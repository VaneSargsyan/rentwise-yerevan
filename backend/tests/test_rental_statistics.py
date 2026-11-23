"""Phase 4 statistics: invented in-memory fixtures only, no database/network."""
import io
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import pandas as pd
from pandas.testing import assert_frame_equal

from backend.app.analytics import rental_statistics as stats
from backend.app.analytics.synthetic_rentals import fixture,record,RUN_ID,AUTHORIZATION_ID,EVALUATED_AT
from backend.app.ingestion.districts import DISTRICTS
from backend.app.ingestion.exchange_rates import ExchangeRate
from scripts.preview_rental_statistics import main


class TestRentalStatistics(unittest.TestCase):
    def summarize(self,frame=None,**changes):
        return stats.summarize_rentals(fixture() if frame is None else frame,
            **(dict(ingestion_run_id=RUN_ID,authorization_id=AUTHORIZATION_ID,evaluated_at=EVALUATED_AT) | changes))

    def district(self,report,name='Արաբկիր'):
        return next(row for row in report['districts'] if row['district']==name)

    def test_known_monthly_statistics(self):
        report=self.summarize()
        arabkir=self.district(report)
        self.assertEqual(arabkir['count'],3)
        self.assertEqual(arabkir['monthly_rent_amd'],dict(mean=200000.0,median=200000.0,
            minimum=100000.0,maximum=300000.0,sample_stddev=100000.0))
        self.assertEqual(report['city']['count'],6)
        self.assertEqual(report['city']['monthly_rent_amd']['mean'],250000.0)
        self.assertEqual(report['city']['monthly_rent_amd']['median'],270000.0)

    def test_sqm_statistics_and_city_relative_index(self):
        report=self.summarize()
        self.assertEqual(report['city']['monthly_rent_per_sqm_amd']['median'],4000.0)
        arabkir=self.district(report)
        kentron=self.district(report,'Կենտրոն')
        self.assertEqual(arabkir['monthly_rent_per_sqm_amd']['mean'],3000.0)
        self.assertEqual(arabkir['monthly_rent_per_sqm_amd']['median'],3000.0)
        self.assertEqual(kentron['monthly_rent_per_sqm_amd']['mean'],5000.0)
        self.assertEqual(arabkir['relative_rent_per_sqm_index'],75.0)
        self.assertEqual(kentron['relative_rent_per_sqm_index'],125.0)

    def test_baseline_is_observation_weighted_not_mean_of_districts(self):
        frame=pd.DataFrame([record(i+1,rent=100000,area=50) for i in range(4)]
            +[record(i+5,'Կենտրոն',300000,50) for i in range(3)])
        report=self.summarize(frame)
        self.assertEqual(report['city']['monthly_rent_per_sqm_amd']['median'],2000.0)
        self.assertEqual(self.district(report,'Կենտրոն')['relative_rent_per_sqm_index'],300.0)

    def test_all_12_districts_always_present(self):
        report=self.summarize(fixture('all-districts'))
        self.assertEqual([row['district'] for row in report['districts']],sorted(DISTRICTS.values()))
        self.assertTrue(all(row['count']==1 for row in report['districts']))
        self.assertTrue(all(row['relative_rent_per_sqm_index'] is None for row in report['districts']))
        self.assertTrue(all('insufficient_records_for_index' in row['reason_codes'] for row in report['districts']))

    def test_empty_dataset_and_empty_districts(self):
        report=self.summarize(fixture('empty'))
        self.assertEqual(report['outcome'],'empty')
        self.assertEqual(report['included_count'],0)
        self.assertTrue(all(row['count']==0 for row in report['districts']))
        self.assertTrue(all(row['monthly_rent_amd']['mean'] is None for row in report['districts']))
        self.assertTrue(all(row['reason_codes']==['no_records'] for row in report['districts']))
        json.dumps(report,allow_nan=False)

    def test_single_observation_and_sample_standard_deviation(self):
        report=self.summarize(fixture('single'))
        row=self.district(report)
        self.assertEqual(row['monthly_rent_amd']['mean'],200000.0)
        self.assertIsNone(row['monthly_rent_amd']['sample_stddev'])
        self.assertIsNone(row['relative_rent_per_sqm_index'])
        frame=pd.DataFrame([record(1,rent=100000),record(2,rent=300000)])
        report=self.summarize(frame,minimum_index_records=2)
        row=self.district(report)
        self.assertAlmostEqual(row['monthly_rent_amd']['sample_stddev'],math.sqrt(20000000000),places=6)
        self.assertEqual(row['relative_rent_per_sqm_index'],100.0)
        self.assertEqual(report['reproducibility']['standard_deviation_ddof'],1)

    def test_exact_duplicates_and_repeat_observations_are_excluded(self):
        frame=fixture()
        duplicate=pd.concat([frame,frame.iloc[[0]]],ignore_index=True)
        report=self.summarize(duplicate)
        self.assertEqual(report['included_count'],5)
        self.assertEqual(report['excluded_count'],2)
        self.assertEqual(report['exclusion_reason_counts']['duplicate_observation_or_listing'],2)
        repeat=dict(record(1),observation_id='repeat-observation',observed_at='2026-11-02T11:00:00Z')
        report=self.summarize(pd.concat([frame,pd.DataFrame([repeat])],ignore_index=True))
        self.assertEqual(report['included_count'],5)
        self.assertEqual(report['exclusion_reason_counts']['duplicate_observation_or_listing'],2)

    def test_duplicate_observation_ids_across_listings_rejected(self):
        first=record(1)
        second=dict(record(2),observation_id=first['observation_id'])
        report=self.summarize(pd.DataFrame([first,second]))
        self.assertEqual(report['included_count'],0)
        self.assertEqual(report['excluded_count'],2)

    def test_one_explicit_run_and_authorization_no_cross_run_counting(self):
        first=record(1)
        other_run=dict(first,ingestion_run_id='synthetic-run-other')
        other_auth=dict(record(2),authorization_id='synthetic-build-other')
        report=self.summarize(pd.DataFrame([first,other_run,other_auth]))
        self.assertEqual(report['included_count'],1)
        self.assertEqual(report['exclusion_reason_counts'],{'outside_selected_authorization':1,'outside_selected_run':1})

    def test_ambiguous_duplicate_cannot_fall_back_to_valid_price(self):
        first=record(1)
        invalid=dict(first,observation_id='another-observation',monthly_rent_amd=None)
        report=self.summarize(pd.DataFrame([first,invalid]))
        self.assertEqual(report['included_count'],0)
        self.assertEqual(report['exclusion_reason_counts']['duplicate_observation_or_listing'],2)

    def test_source_ids_do_not_prove_unique_physical_property(self):
        report=self.summarize(pd.DataFrame([record(1),record(2),record(3)]))
        self.assertEqual(report['included_count'],3)
        self.assertIn('listing_identity_is_not_verified_physical_property_identity',report['limitations'])
        self.assertFalse(report['real_data_authorized'])

    def test_invalid_and_missing_numeric_values(self):
        for field,value in [('area_sqm',None),('area_sqm',''),('area_sqm',float('nan')),
            ('area_sqm',True),('area_sqm',complex(20,1)),('monthly_rent_amd','bad'),
            ('monthly_rent_amd',float('inf')),('monthly_rent_amd',pd.NA)]:
            with self.subTest(field=field,value=value):
                report=self.summarize(pd.DataFrame([dict(record(1),**{field:value})]))
                self.assertEqual(report['included_count'],0)
                self.assertEqual(report['excluded_count'],1)
                self.assertIn('invalid_numeric_'+field,report['exclusion_reason_counts'])
        report=self.summarize(pd.DataFrame([dict(record(1),area_sqm='50.00',monthly_rent_amd='200000.00')]))
        self.assertEqual(report['included_count'],1)

    def test_zero_negative_area_and_rent(self):
        for field in ('area_sqm','monthly_rent_amd'):
            for value in (0,-1):
                report=self.summarize(pd.DataFrame([dict(record(1),**{field:value})]))
                self.assertEqual(report['included_count'],0)
                self.assertEqual(report['exclusion_reason_counts'],{'nonpositive_'+field:1})

    def test_extreme_values_and_policy_boundaries(self):
        for rent,area,reason in [(3000001,150,'outside_quality_policy_monthly_rent_amd'),
            (29999,50,'outside_quality_policy_monthly_rent_amd'),(200000,351,'outside_quality_policy_area_sqm'),
            (3000000,50,'outside_quality_policy_rent_per_sqm')]:
            report=self.summarize(pd.DataFrame([record(1,rent=rent,area=area)]))
            self.assertEqual(report['exclusion_reason_counts'],{reason:1})
        self.assertEqual(self.summarize(pd.DataFrame([record(1,rent=3000000,area=100)]))['included_count'],1)
        self.assertEqual(self.summarize(pd.DataFrame([record(1,rent=30000,area=60)]))['included_count'],1)

    def test_district_aliases_unknown_and_future_observations(self):
        rows=[record(1,district='Арабкир'),record(2,district='PRIVATE_SENTINEL'),
              dict(record(3),observed_at='2026-11-03T00:00:00Z'),dict(record(4),observed_at=None)]
        report=self.summarize(pd.DataFrame(rows))
        self.assertEqual(self.district(report)['count'],1)
        self.assertEqual(report['excluded_count'],3)
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(report))

    def test_original_currency_preserved_without_conversion(self):
        row=dict(record(1,rent=200061.73),original_currency='USD',original_price='500',
                 fx_rate='40012.3456789012345',fx_unit='100',fx_date='2026-11-01',fx_source='https://api.cba.am/exchangerates.asmx')
        frame=pd.DataFrame([row])
        before=frame.copy(deep=True)
        with patch.object(ExchangeRate,'convert',side_effect=AssertionError('Do not convert again')):
            report=self.summarize(frame)
        assert_frame_equal(frame,before)
        selected,_=stats._select(frame,RUN_ID,AUTHORIZATION_ID,stats.utc(EVALUATED_AT))
        self.assertEqual(selected.iloc[0]['original_currency'],'USD')
        self.assertEqual(selected.iloc[0]['fx_rate'],row['fx_rate'])
        self.assertEqual(report['city']['monthly_rent_amd']['median'],200061.73)
        self.assertFalse(report['currency_conversion_performed'])

    def test_unsupported_currency_and_nested_evidence_cannot_populate_index(self):
        rows = [record(1), record(2), dict(record(3), original_currency='EUR')]
        report = self.summarize(pd.DataFrame(rows))
        self.assertEqual(report['included_count'], 2)
        self.assertEqual(report['exclusion_reason_counts'], {'unsupported_original_currency': 1})
        self.assertIsNone(self.district(report)['relative_rent_per_sqm_index'])
        with self.assertRaisesRegex(ValueError, 'scalar'):
            self.summarize(pd.DataFrame([dict(record(1), fx_source=['invented'])]))

    def test_deterministic_input_order_types_and_process_output(self):
        frame=fixture()
        before=frame.copy(deep=True)
        report=self.summarize(frame)
        for seed in range(3):
            self.assertEqual(report,self.summarize(frame.sample(frac=1,random_state=seed)))
        assert_frame_equal(frame,before)
        command=[sys.executable,'-B','scripts/preview_rental_statistics.py','--fixture','basic']
        outputs=[subprocess.check_output(command,env=dict(os.environ,PYTHONHASHSEED=seed)) for seed in ('1','2')]
        self.assertEqual(outputs[0],outputs[1])
        json.dumps(report,allow_nan=False)

    def test_no_database_network_input_or_side_effects(self):
        with patch('sqlite3.connect',side_effect=AssertionError('No database')), patch('requests.Session.request',side_effect=AssertionError('No network')), patch.object(Path,'read_bytes',side_effect=AssertionError('No file reads')):
            report=self.summarize()
        self.assertFalse(report['database_accessed'])
        self.assertFalse(report['files_written'])
        self.assertFalse(report['network_accessed'])

    def test_privacy_schema_and_real_source_rejection(self):
        with self.assertRaises(ValueError):
            self.summarize(fixture().assign(phone='PRIVATE_SENTINEL'))
        for row in (dict(record(1),source='wse'),dict(record(1),source=pd.NA),dict(record(1),is_synthetic=False)):
            report=self.summarize(pd.DataFrame([row]))
            self.assertEqual(report['included_count'],0)
            self.assertEqual(report['exclusion_reason_counts'],{'non_synthetic_input':1})

    def test_cli_built_in_fixtures_and_parameter_validation(self):
        for name in ('basic','empty','single','all-districts'):
            output=io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(['--fixture',name]),0)
            report=json.loads(output.getvalue())
            self.assertEqual(report['input_kind'],'synthetic_only')
        for minimum in (True,1,0,-2,2.5):
            with self.assertRaises(ValueError):
                self.summarize(minimum_index_records=minimum)
        with self.assertRaises(ValueError):
            self.summarize(fixture().drop(columns=['monthly_rent_amd']))
        with self.assertRaises(ValueError):
            self.summarize(evaluated_at='2026-11-02')


if __name__=='__main__':
    unittest.main()
