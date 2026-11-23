"""Synthetic structured evidence only; no source or project database access."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from contextlib import redirect_stdout,redirect_stderr
from unittest.mock import patch

import pandas as pd
from pandas.testing import assert_frame_equal

from backend.app.analytics.rental_risk import evaluate_risk,RiskRules
from backend.app.analytics.synthetic_risk import fixture
from backend.app.analytics.synthetic_rentals import RUN_ID,AUTHORIZATION_ID,EVALUATED_AT
from backend.app.ingestion.exchange_rates import CBA_URL
from scripts.preview_rental_risk import main


class TestRentalRisk(unittest.TestCase):
    def report(self,frame=None,**changes):
        return evaluate_risk(fixture() if frame is None else frame,
            **(dict(ingestion_run_id=RUN_ID,authorization_id=AUTHORIZATION_ID,evaluated_at=EVALUATED_AT)|changes))

    def result(self,report,identity=1):
        return next(r for r in report['results'] if r['source_id']==str(identity))

    def one(self,**changes):
        frame=fixture().iloc[[0]].copy()
        for key,value in changes.items():
            frame[key]=pd.Series([value],index=frame.index,dtype=object)
        return frame

    def usd(self,**changes):
        return self.one(monthly_rent_amd=200000,original_currency='USD',original_price='500',
            fx_rate='400',fx_unit='1',fx_date='2026-11-01',fx_source=CBA_URL,**changes)

    def test_demonstration_all_four_results_and_explanations(self):
        report=self.report()
        self.assertEqual(report['outcome_counts'],dict(no_detected_indicators=6,review_recommended=2,
            insufficient_evidence=1,invalid_input=1))
        for row in report['results']:
            for signal in row['signals']:
                self.assertTrue(signal['code'])
                self.assertTrue(signal['category'])
                self.assertTrue(signal['evidence'])
        self.assertFalse(report['rules_semantics']['aggregate_score'])
        self.assertFalse(report['rules_semantics']['fraud_related_evidence_assessed'])

    def test_low_price_is_statistical_review_not_fraud(self):
        result=self.result(self.report(),8)
        self.assertEqual(result['outcome'],'review_recommended')
        self.assertEqual(result['reason_codes'],['unusually_low_price'])
        self.assertEqual(result['signals'][0]['category'],'statistical_price_anomaly')
        self.assertEqual(result['price_comparison']['comparison_scope'],'same_district_leave_one_out')
        self.assertEqual(result['price_comparison']['reference_sample_size'],7)
        self.assertIsNotNone(result['price_comparison']['lower_threshold_amd_per_sqm'])
        self.assertNotIn('fraudulent',json.dumps(result))

    def test_high_price_is_not_ignored_or_accusatory(self):
        row=self.result(self.report(),7)
        self.assertEqual(row['reason_codes'],['unusually_high_price'])
        self.assertEqual(row['outcome'],'review_recommended')
        self.assertEqual(row['signals'][0]['category'],'statistical_price_anomaly')

    def test_floor_zero_valid_missing_floor_distinct(self):
        frame=fixture()
        self.assertEqual(self.result(self.report(frame))['outcome'],'no_detected_indicators')
        frame.loc[0,'floor']=None
        result=self.result(self.report(frame))
        self.assertEqual(result['outcome'],'insufficient_evidence')
        self.assertIn('missing_floor_evidence',result['reason_codes'])

    def test_floor_inconsistencies_are_quality_not_fraud(self):
        for changes in (dict(floor=-1),dict(floor=10,total_floors=9),dict(floor=1.5),
                        dict(total_floors=0),dict(total_floors=41),dict(floor=True)):
            with self.subTest(changes=changes):
                row=self.result(self.report(self.one(**changes)))
                self.assertEqual(row['outcome'],'invalid_input')
                self.assertIn('inconsistent_floor',row['reason_codes'])
                self.assertTrue(all(s['category']=='data_quality' for s in row['signals']))
                self.assertIsNone(row['price_comparison'])

    def test_invalid_area_and_rent_are_not_fraud_evidence(self):
        for field,value in [('area_sqm',0),('area_sqm',None),('area_sqm','private-invalid'),
                            ('monthly_rent_amd',float('inf')),('monthly_rent_amd',-3),('area_sqm',True)]:
            with self.subTest(field=field,value=value):
                report=self.report(self.one(**{field:value}))
                row=self.result(report)
                self.assertEqual(row['outcome'],'invalid_input')
                self.assertIsNone(row['price_comparison'])
                self.assertNotIn('private-invalid',json.dumps(report))

    def test_quality_bounds_exclude_extremes(self):
        for changes in (dict(area_sqm=351),dict(monthly_rent_amd=3000001),dict(area_sqm=15,monthly_rent_amd=1000000)):
            row=self.result(self.report(self.one(**changes)))
            self.assertEqual(row['outcome'],'invalid_input')
            self.assertTrue(any(c.startswith('outside_quality_policy_') for c in row['reason_codes']))

    def test_geographic_missing_invalid_and_plausible(self):
        for changes,code in [(dict(latitude=None),'missing_apartment_coordinates'),
                             (dict(latitude=95),'invalid_apartment_coordinates'),
                             (dict(latitude=44.51,longitude=40.18),'apartment_outside_yerevan_envelope')]:
            row=self.result(self.report(self.one(**changes)))
            self.assertIn(code,row['reason_codes'])
            self.assertNotEqual(row['outcome'],'invalid_input')
        report=self.report()
        self.assertEqual(report['rules_semantics']['reference_coordinates_status'],'unverified')
        self.assertEqual(self.result(report)['reason_codes'],[])

    def test_staleness_exact_boundary_and_configuration(self):
        frame=fixture()
        frame.loc[0,'observed_at']='2026-10-03T12:00:00Z'
        self.assertNotIn('stale_observation',self.result(self.report(frame))['reason_codes'])
        frame.loc[0,'observed_at']='2026-10-03T11:59:59Z'
        row=self.result(self.report(frame))
        self.assertEqual(row['outcome'],'review_recommended')
        self.assertIn('stale_observation',row['reason_codes'])
        self.assertNotIn('stale_observation',self.result(self.report(frame,rules=RiskRules(stale_after_days=31)))['reason_codes'])

    def test_stale_or_currency_incomplete_listings_cannot_supply_price_evidence(self):
        for field, value in (('observed_at', '2026-10-01T12:00:00Z'), ('original_currency', None),
                             ('original_price', None)):
            with self.subTest(field=field):
                frame = fixture().iloc[:6].copy()
                frame.loc[0, field] = value
                report = self.report(frame)
                self.assertEqual(report['reference_eligible_count'], 5)
                self.assertIsNone(self.result(report, 1)['price_comparison'])
                price = self.result(report, 2)['price_comparison']
                self.assertEqual(price['reference_sample_size'], 4)
                self.assertEqual(price['classification'], 'insufficient_data')

    def test_invalid_future_and_timezone_timestamps(self):
        for timestamp,code in [('not-a-date','invalid_observation_timestamp'),
                               ('2026-11-01','invalid_observation_timestamp'),
                               ('2026-11-03T00:00:00Z','future_observation')]:
            report=self.report(self.one(observed_at=timestamp))
            row=self.result(report)
            self.assertEqual(row['outcome'],'invalid_input')
            self.assertIn(code,row['reason_codes'])
            self.assertEqual(report['reference_eligible_count'],0)
            self.assertNotIn('not-a-date',json.dumps(report))
        a=self.report(self.one(observed_at='2026-11-01T12:00:00Z'))
        b=self.report(self.one(observed_at='2026-11-01T16:00:00+04:00'))
        self.assertEqual(a,b)

    def test_valid_usd_provenance_no_second_conversion(self):
        frame=self.usd()
        with patch('backend.app.ingestion.exchange_rates.ExchangeRate.convert',side_effect=AssertionError('conversion')):
            row=self.result(self.report(frame))
        self.assertEqual(row['outcome'],'insufficient_evidence')  # only district peers missing
        self.assertEqual(row['reason_codes'],['price_comparison_unavailable'])
        self.assertEqual(row['price_comparison']['monthly_rent_per_sqm_amd'],4000)
        self.assertEqual(row['currency_provenance'],dict(original_currency='USD',original_price='500',
            fx_rate='400',fx_unit='1',fx_date='2026-11-01',fx_source=CBA_URL))

    def test_currency_mismatch_and_unsupported_metadata(self):
        for frame,code in [(self.one(original_price='1'),'currency_amount_mismatch'),
                           (self.one(original_currency='EUR'),'unsupported_currency')]:
            row=self.result(self.report(frame))
            self.assertEqual(row['outcome'],'invalid_input')
            self.assertIn(code,row['reason_codes'])
        frame=self.usd()
        frame['fx_rate']='401'
        row=self.result(self.report(frame))
        self.assertIn('currency_amount_mismatch',row['reason_codes'])
        self.assertEqual(row['outcome'],'invalid_input')

    def test_missing_currency_is_evidence_gap_not_suspicion(self):
        for frame,code in [(self.one(original_currency=None),'missing_currency_evidence'),
                           (self.one(original_price=None),'missing_original_price')]:
            row=self.result(self.report(frame))
            self.assertEqual(row['outcome'],'insufficient_evidence')
            self.assertIn(code,row['reason_codes'])
        partial=self.usd()
        partial['original_currency']=None
        evidence=self.result(self.report(partial))['currency_provenance']
        self.assertEqual(evidence['original_price'],'500')
        self.assertEqual(evidence['fx_date'],'2026-11-01')
        self.assertEqual(evidence['fx_source'],CBA_URL)
        frame=self.usd()
        frame['fx_rate']=None
        row=self.result(self.report(frame))
        self.assertIn('missing_usd_conversion_evidence',row['reason_codes'])
        self.assertEqual(row['outcome'],'insufficient_evidence')

    def test_fx_date_rate_unit_and_source_checks(self):
        for field,value,code in [('fx_date','2026-11-02','future_fx_date'),
                                 ('fx_date','bad private date','invalid_fx_date'),
                                 ('fx_rate',0,'invalid_fx_rate'),('fx_unit',0,'invalid_fx_unit'),
                                 ('fx_source','private@example.com','invalid_fx_source')]:
            frame=self.usd()
            frame[field]=value
            row=self.result(self.report(frame))
            self.assertEqual(row['outcome'],'invalid_input')
            self.assertIn(code,row['reason_codes'])
            self.assertNotIn('private',json.dumps(row))
        frame=self.usd()
        frame['fx_date']='2026-10-24'
        row=self.result(self.report(frame))
        self.assertEqual(row['outcome'],'review_recommended')
        self.assertIn('stale_fx_evidence',row['reason_codes'])

    def test_unexpected_amd_fx_is_not_applied(self):
        row=self.result(self.report(self.one(fx_rate='400')))
        self.assertEqual(row['outcome'],'invalid_input')
        self.assertIn('unexpected_amd_fx_evidence',row['reason_codes'])

    def test_duplicate_conflicts_no_arbitrary_provenance_or_peer_inflation(self):
        frame=fixture()
        conflict=frame.iloc[[0]].copy()
        conflict['observed_at']='2027-01-01T00:00:00Z'
        conflict['original_price']='1'
        frame=pd.concat([frame,conflict],ignore_index=True)
        report=self.report(frame)
        row=self.result(report)
        self.assertEqual(row['outcome'],'invalid_input')
        self.assertEqual(row['reason_codes'],['duplicate_observation_or_listing'])
        self.assertIsNone(row['observed_at'])
        self.assertIsNone(row['currency_provenance'])
        self.assertEqual(report,self.report(frame.iloc[::-1]))
        self.assertEqual(report['reference_eligible_count'],8)

    def test_repeat_observations_and_colliding_observation_ids(self):
        for field,value in [('observation_id','repeat-observation'),('listing_id','synthetic:2')]:
            a=self.one().to_dict('records')[0]
            b=dict(a)
            if field=='listing_id':
                b['source_id']='2'
            b[field]=value
            report=self.report(pd.DataFrame([a,b]))
            self.assertEqual(report['reference_eligible_count'],0)
            self.assertEqual(report['outcome_counts']['invalid_input'],2)

    def test_cross_run_authorization_and_real_source_cannot_enter(self):
        foreign=self.one().to_dict('records')[0]
        rows=[dict(foreign,ingestion_run_id='other-run'),dict(foreign,authorization_id='other-auth'),
              dict(foreign,source='wse',is_synthetic=False)]
        report=self.report(pd.concat([fixture(),pd.DataFrame(rows)],ignore_index=True))
        baseline=self.report()
        self.assertEqual(report['results'],baseline['results'])
        self.assertEqual(report['price_reference_sha256'],baseline['price_reference_sha256'])
        self.assertEqual(report['excluded_reason_counts'],dict(non_synthetic_input=1,outside_selected_authorization=1,outside_selected_run=1))
        self.assertFalse(report['real_data_authorized'])

    def test_context_required_and_identity_rejected_without_echo(self):
        for changes in (dict(authorization_id=''),dict(ingestion_run_id=None),dict(evaluated_at='2026-11-02')):
            with self.assertRaises(ValueError): self.report(**changes)
        report=self.report(self.one(observation_id='private invalid id'))
        self.assertEqual(report['results'],[])
        self.assertNotIn('private invalid id',json.dumps(report))

    def test_missing_peers_and_zero_mad_do_not_invent_warning(self):
        report=self.report(self.one())
        row=self.result(report)
        self.assertEqual(row['outcome'],'insufficient_evidence')
        self.assertEqual(row['signals'][0]['category'],'evidence_gap')
        frame=fixture().iloc[:6].copy()
        frame['monthly_rent_amd']=200000
        frame['original_price']='200000'
        report=self.report(frame)
        self.assertTrue(all(r['outcome']=='insufficient_evidence' for r in report['results']))
        self.assertTrue(all(r['price_comparison']['reason_codes']==['zero_mad_unclassifiable'] for r in report['results']))

    def test_privacy_allowlist_and_nested_values(self):
        for field in ('description','phone','contact','owner_identity','advance_payment','verification_status','usage_permission'):
            with self.assertRaises(ValueError): self.report(fixture().assign(**{field:'secret'}))
        with self.assertRaises(ValueError): self.report(self.one(original_price={'private':'secret'}))
        report=self.report(self.one(district='private text',area_sqm='secret text'))
        text=json.dumps(report)
        self.assertNotIn('private text',text)
        self.assertNotIn('secret text',text)

    def test_deterministic_immutable_and_json_safe(self):
        frame=fixture()
        before=frame.copy(deep=True)
        a=self.report(frame)
        self.assertEqual(a,self.report(frame.sample(frac=1,random_state=42)))
        assert_frame_equal(frame,before)
        json.dumps(a,allow_nan=False)
        self.assertEqual(len(a['report_sha256']),64)
        self.assertNotEqual(a['report_sha256'],self.report(frame,rules=RiskRules(score_threshold=4))['report_sha256'])

    def test_empty_and_no_detected_does_not_prove_authenticity(self):
        report=self.report(fixture('empty'))
        self.assertEqual(report['results'],[])
        self.assertEqual(sum(report['outcome_counts'].values()),0)
        self.assertIn('no_detected_indicators_does_not_prove_safety_or_authenticity',report['limitations'])
        self.assertEqual(report['reference_eligible_count'],0)

    def test_rule_version_and_invalid_parameters(self):
        for rules in (RiskRules(version=1),RiskRules(version=True),RiskRules(minimum_peers=2),
                      RiskRules(stale_after_days=0),RiskRules(maximum_fx_age_days=-1),
                      RiskRules(score_threshold=float('nan')),RiskRules(score_threshold=True),{'version':1}):
            with self.subTest(rules=rules),self.assertRaises(ValueError): self.report(rules=rules)
        base=self.result(self.report(),8)
        relaxed=self.result(self.report(rules=RiskRules(score_threshold=100)),8)
        self.assertEqual(base['outcome'],'review_recommended')
        self.assertEqual(relaxed['outcome'],'no_detected_indicators')

    def test_no_io_and_safe_cli(self):
        with patch('sqlite3.connect',side_effect=AssertionError('database')),patch('requests.Session.request',side_effect=AssertionError('network')),patch.object(Path,'read_bytes',side_effect=AssertionError('file')):
            report=self.report()
        self.assertFalse(report['database_accessed'])
        for fixture_name in ('demonstration','empty'):
            stream=io.StringIO()
            with redirect_stdout(stream): self.assertEqual(main(['--fixture',fixture_name]),0)
            self.assertEqual(json.loads(stream.getvalue())['input_kind'],'synthetic_only')
        with redirect_stderr(io.StringIO()): self.assertEqual(main(['--minimum-peers','1']),1)
        outputs=[subprocess.check_output([sys.executable,'-B','scripts/preview_rental_risk.py'],
            env=dict(os.environ,PYTHONHASHSEED=seed)) for seed in ('1','42')]
        self.assertEqual(outputs[0],outputs[1])
