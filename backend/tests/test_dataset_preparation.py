"""Invented payloads and process-local authorization only; no data files or models."""
from copy import deepcopy
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from pydantic import ValidationError
from backend.app.datasets.preparation import DatasetPreparer,content_sha256,verify_prepared_report
from backend.app.datasets.synthetic_preparation import fixture,register,candidate,proof,SCENARIOS,EVALUATED_AT
from backend.app.governance.enforcement import EnforcementBoundary
from backend.app.governance.synthetic_readiness import fixture as readiness_fixture
from backend.app.governance.readiness import manifest_sha256
from scripts.preview_dataset_preparation import main


class TestDatasetPreparation(unittest.TestCase):
    def prepare(self,data=None,**kw):
        return DatasetPreparer().prepare(fixture() if data is None else data,**(dict(evaluated_at=EVALUATED_AT)|kw))

    def decision(self,report,identity):
        return next(d for d in report.decisions if d.observation_id=='synthetic-observation-'+str(identity))

    def one(self,**changes):
        c=candidate(1);c.update(changes)
        return register([c])

    def test_demonstration_counts_and_no_duplicate_sample_inflation(self):
        report=self.prepare().report
        self.assertEqual(report.status,'internally_consistent')
        self.assertEqual((report.input_count,report.included_count,report.excluded_occurrences,report.review_occurrences),(23,6,12,5))
        self.assertEqual(report.withheld_occurrences,0)
        self.assertEqual(len({r.property_group_id for r in report.rows}),6)
        self.assertEqual(len({(r.source_identity,r.listing_id) for r in report.rows}),6)
        self.assertEqual(len(report.counts_by_district),12)
        self.assertEqual(sum(c.count for c in report.counts_by_source),6)
        self.assertEqual(sum(c.count for c in report.counts_by_district),6)
        self.assertTrue(verify_prepared_report(report))

    def test_strict_immutable_outputs_and_dependency_provenance(self):
        report=self.prepare(fixture('eligible')).report
        self.assertTrue(report.authorizations)
        self.assertTrue(all(a.state=='allowed' and a.decision_sha256 and a.manifest_sha256 for a in report.authorizations))
        for key in ('operational_authorization','real_data_eligible','coordinate_valuation_enabled','currency_conversion_performed'):
            self.assertIs(getattr(report,key),False)
        self.assertIsInstance(report.rows,tuple)
        with self.assertRaises(ValidationError):report.included_count=999
        with self.assertRaises(ValidationError):report.rows[0].currency_provenance.original_price='1'
        with self.assertRaises(ValidationError):report.rows[0].member.material_sha256='b'*64
        self.assertEqual(len(report.membership_sha256),64)
        self.assertEqual(len(report.rules_sha256),64)

    def test_each_candidate_bound_to_existing_enforcement(self):
        calls=[]
        original=EnforcementBoundary.execute
        def spy(boundary,*args,**kw):
            calls.append(kw.get('request',args[0] if args else None))
            return original(boundary,*args,**kw)
        with patch.object(EnforcementBoundary,'execute',spy):report=self.prepare().report
        self.assertEqual(len(calls),2) # One complete preauthorized scope per selected run.
        self.assertEqual(sum(len(c.members) for c in calls),23)
        self.assertTrue(all(d.authorization_state=='allowed' and d.authorization_reference for d in report.decisions))

    def test_all_permission_failures_withhold_entire_cohort(self):
        for scenario in ('missing_permission','withdrawn','superseded','purpose_mismatch','conflicting_authorization','expired','stale_verification','revoked_observation'):
            with self.subTest(scenario=scenario):
                report=self.prepare(fixture(scenario)).report
                self.assertIn(report.status,('blocked_authorization','authorization_unavailable'))
                self.assertEqual(report.rows,())
                self.assertEqual(report.included_count,0)
                self.assertTrue(all(g.selected_observation_id is None for g in report.groups))

    def test_denial_unavailable_and_quality_exclusion_distinct(self):
        missing=self.prepare(fixture('missing_permission')).report
        self.assertEqual(missing.status,'authorization_unavailable')
        self.assertTrue(all(a.state=='unavailable' for a in missing.authorizations))
        withdrawn=self.prepare(fixture('withdrawn')).report
        self.assertEqual(withdrawn.status,'blocked_authorization')
        self.assertTrue(any(a.state=='denied' for a in withdrawn.authorizations))
        report=self.prepare().report
        short=self.decision(report,2)
        self.assertEqual(short.authorization_state,'allowed')
        self.assertEqual(short.decision,'excluded')
        self.assertIn('short_term_rental',short.reason_codes)

    def test_source_run_observation_hash_and_pool_mismatch(self):
        for scenario in ('changed_hash','source_mismatch','run_mismatch','membership_mismatch'):
            report=self.prepare(fixture(scenario)).report
            self.assertEqual(report.status,'blocked_authorization',scenario)
            self.assertEqual(report.included_count,0)
        data=fixture('eligible');data['candidates'][0]['source_id']='2'
        report=self.prepare(data).report
        self.assertEqual(report.included_count,0)
        self.assertIn('candidate_observation_binding_mismatch',self.decision(report,1).reason_codes)

    def test_partial_authorization_failure_not_silently_filtered(self):
        data=fixture()
        data['candidates'][0]['monthly_rent_amd']=250000.
        report=self.prepare(data).report
        self.assertEqual(report.status,'blocked_authorization')
        self.assertEqual(report.rows,())
        self.assertTrue(any(d.decision=='withheld_batch' and d.authorization_state=='allowed' for d in report.decisions))
        self.assertIn('candidate_content_hash_mismatch',self.decision(report,1).reason_codes)

    def test_missing_context_and_evaluator_failure_fail_closed(self):
        data=fixture('eligible');data['contexts'][0]['request']=None
        self.assertEqual(self.prepare(data).report.status,'authorization_unavailable')
        data=fixture('eligible');data['candidates'][0]['authorization_context_id']='synthetic-missing-context'
        self.assertEqual(self.prepare(data).report.included_count,0)
        with patch('backend.app.governance.enforcement.evaluate_readiness',side_effect=RuntimeError('private source')):
            report=self.prepare(fixture('eligible')).report
        self.assertEqual(report.status,'authorization_unavailable')
        self.assertNotIn('private source',json.dumps(report.model_dump(mode='json')))

    def test_explicit_yerevan_apartment_long_term_monthly_active_scope(self):
        for changes,code in [(dict(city='outside_yerevan'),'not_explicitly_yerevan'),(dict(property_type='house'),'not_apartment'),
                             (dict(rental_term='unknown'),'unknown_rental_duration'),(dict(rental_term='short_term'),'short_term_rental'),
                             (dict(long_term_evidence_id=None),'missing_long_term_evidence'),(dict(rent_period='daily'),'not_monthly_rent'),
                             (dict(status='inactive'),'listing_not_active')]:
            report=self.prepare(self.one(**changes)).report
            self.assertEqual(report.status,'empty')
            self.assertIn(code,report.decisions[0].reason_codes)
            self.assertEqual(report.decisions[0].authorization_state,'allowed')

    def test_numeric_quality_and_extreme_policy(self):
        for changes,code in [(dict(area_sqm=0),'invalid_area_sqm'),(dict(area_sqm=351),'invalid_area_sqm'),
                             (dict(monthly_rent_amd=None),'invalid_monthly_rent_amd'),(dict(monthly_rent_amd=3000001),'invalid_monthly_rent_amd'),
                             (dict(area_sqm=15.,monthly_rent_amd=1000000.,original_price='1000000'),'outside_quality_policy_rent_per_sqm'),
                             (dict(rooms=0),'invalid_rooms'),(dict(floor=10),'inconsistent_floor')]:
            report=self.prepare(self.one(**changes)).report
            self.assertEqual(report.included_count,0)
            self.assertIn(code,report.decisions[0].reason_codes)

    def test_floor_zero_missing_and_rule_change(self):
        ground=self.prepare(self.one()).report.rows[0]
        missing=self.prepare(self.one(floor=None)).report.rows[0]
        self.assertEqual(ground.floor,0)
        self.assertIsNone(missing.floor)
        data=self.one(floor=None);data['rules']['allow_missing_floor']=False
        self.assertIn('missing_floor',self.prepare(data).report.decisions[0].reason_codes)

    def test_currency_provenance_preserved_no_conversion(self):
        data=self.one(monthly_rent_amd=200000.,original_currency='USD',original_price='500',fx_rate='400',fx_unit='1',
                      fx_date='2026-11-01',fx_source='synthetic-cba-evidence')
        with patch('backend.app.ingestion.exchange_rates.ExchangeRate.convert',side_effect=AssertionError('second conversion')):
            report=self.prepare(data).report
        self.assertEqual(report.included_count,1)
        row=report.rows[0]
        self.assertEqual(row.monthly_rent_amd,200000.)
        self.assertEqual(row.currency_provenance.original_currency,'USD')
        self.assertEqual(row.currency_provenance.original_price,'500')
        self.assertEqual(row.currency_provenance.fx_rate,'400')
        self.assertEqual(row.currency_provenance.fx_date,'2026-11-01')

    def test_missing_and_incompatible_fx_excluded(self):
        for changes,code in [(dict(original_currency=None),'missing_currency_evidence'),
                             (dict(original_price=None),'missing_original_price'),
                             (dict(original_currency='USD',original_price='500'),'missing_usd_conversion_evidence'),
                             (dict(original_currency='USD',original_price='500',fx_rate='400',fx_unit='1',fx_date='2026-11-01',fx_source='synthetic-cba-evidence'),'currency_amount_mismatch')]:
            report=self.prepare(self.one(**changes)).report
            self.assertEqual(report.included_count,0)
            self.assertIn(code,report.decisions[0].reason_codes)

    def test_district_normalization_consistency_and_no_invention(self):
        self.assertEqual(self.prepare(self.one(district='Арабкир')).report.rows[0].district,'Արաբկիր')
        for changes,code in [(dict(district=None),'unknown_district'),(dict(district='unknown private district'),'unknown_district'),
                             (dict(district_evidence=None),'missing_district_consistency_evidence')]:
            report=self.prepare(self.one(**changes)).report
            self.assertIn(code,report.decisions[0].reason_codes)
            self.assertNotIn('unknown private district',json.dumps(report.model_dump(mode='json')))
        data=self.one();c=deepcopy(data['candidates'][0]);c['district_evidence']['district']='Կենտրոն'
        self.assertIn('district_evidence_mismatch',self.prepare(register([c])).report.decisions[0].reason_codes)

    def test_snapshot_window_and_temporal_freshness(self):
        data=self.one();data['window_start']='2026-11-03T00:00:00Z'
        self.assertIn('observation_outside_snapshot',self.prepare(data).report.decisions[0].reason_codes)
        data=self.one();data['rules']['freshness_days']=3
        self.assertIn('stale_observation',self.prepare(data).report.decisions[0].reason_codes)
        data=self.one();data['window_end']='2026-11-11T00:00:00Z'
        self.assertEqual(self.prepare(data).report.status,'invalid_input')
        data=self.one()
        for context in data['contexts']:context['request']['evaluated_at']='2026-11-11T00:00:00Z'
        self.assertEqual(self.prepare(data,evaluated_at='2026-11-11T00:00:00Z').report.status,'invalid_input')

    def test_repeated_listing_latest_unique_and_group_audit(self):
        report=self.prepare().report
        self.assertEqual(self.decision(report,8).decision,'excluded')
        self.assertIn('older_listing_observation',self.decision(report,8).reason_codes)
        self.assertEqual(self.decision(report,9).decision,'included')
        self.assertEqual(self.decision(report,8).property_group_id,self.decision(report,9).property_group_id)
        groups={g.id:g for g in report.groups}
        for decision in report.decisions:
            if decision.property_group_id:self.assertIn(decision.observation_id,groups[decision.property_group_id].observation_ids)

    def test_repeated_listing_ties_and_invalid_latest_no_fallback(self):
        older=candidate(8,listing=8);newer=candidate(9,listing=8,run=2)
        newer['observed_at']=older['observed_at']
        report=self.prepare(register([older,newer])).report
        self.assertEqual(report.included_count,0)
        self.assertTrue(all(d.decision=='review_required' for d in report.decisions))
        newer=candidate(9,listing=8,run=2);newer['monthly_rent_amd']=None
        report=self.prepare(register([older,newer])).report
        self.assertEqual(report.included_count,0)
        self.assertIn('latest_listing_ineligible_no_older_fallback',self.decision(report,8).reason_codes)

    def test_identical_observation_copies_all_excluded(self):
        c=candidate(1)
        report=self.prepare(register([c,deepcopy(c)])).report
        self.assertEqual(report.input_count,2)
        self.assertEqual(report.included_count,0)
        self.assertEqual(report.excluded_occurrences,2)
        self.assertEqual(report.decisions[0].occurrences,2)
        self.assertIn('duplicate_observation_no_selection',report.decisions[0].reason_codes)

    def test_strong_duplicate_uses_explicit_evidence_single_representative(self):
        report=self.prepare().report
        group=next(g for g in report.groups if g.classification=='strong_duplicate')
        self.assertEqual(set(group.observation_ids),{'synthetic-observation-10','synthetic-observation-11'})
        self.assertEqual(group.evidence_category,'explicit_synthetic_identity')
        self.assertEqual(group.selected_observation_id,'synthetic-observation-10')
        self.assertIn('duplicate_physical_property_representative',self.decision(report,11).reason_codes)

    def test_weak_matches_never_merge_or_supply_probabilities(self):
        report=self.prepare().report
        self.assertEqual(self.decision(report,12).decision,'review_required')
        self.assertEqual(self.decision(report,13).decision,'review_required')
        self.assertNotIn('probability',json.dumps(report.model_dump(mode='json')))
        a=candidate(1,identity=False,floor=None);b=candidate(2,identity=False,floor=None)
        report=self.prepare(register([a,b])).report
        self.assertEqual(report.included_count,0)
        self.assertTrue(all(g.classification=='insufficient_evidence' for g in report.groups))

    def test_conflicting_identity_and_distinct_similar_properties(self):
        report=self.prepare().report
        for n in (14,15):
            self.assertEqual(self.decision(report,n).decision,'review_required')
            self.assertIn('conflicting_property_identity_or_material',self.decision(report,n).reason_codes)
        for n in (16,17):self.assertEqual(self.decision(report,n).decision,'included')
        self.assertNotEqual(self.decision(report,16).property_group_id,self.decision(report,17).property_group_id)
        a=candidate(1);b=candidate(2)
        a['property_evidence']=proof(1,[1,2]);b['property_evidence']=deepcopy(a['property_evidence']);b['property_evidence']['version']='2.0.0'
        self.assertEqual(self.prepare(register([a,b])).report.included_count,0)

    def test_verified_geography_is_optional_and_never_property_identity(self):
        from backend.app.datasets.synthetic_geometry_fixtures import coordinate
        c=candidate(1,identity=False);c['coordinate']=coordinate(40.18,44.51)
        report=self.prepare(register([c])).report
        self.assertEqual(report.included_count,0)
        self.assertEqual(report.groups[0].classification,'insufficient_evidence')
        c=candidate(1);c['coordinate']=coordinate(40.18,44.51,verified=False)
        report=self.prepare(register([c])).report
        self.assertEqual(report.included_count,1)
        self.assertEqual(report.rows[0].coordinate_state,'unverified')
        self.assertIsNone(report.rows[0].coordinate_sha256)
        self.assertFalse(report.coordinate_valuation_enabled)

    def test_expired_property_evidence_invalidates_reuse(self):
        c=candidate(1);c['property_evidence']['valid_until']='2026-11-15T00:00:00Z'
        data=register([c]);preparer=DatasetPreparer();first=preparer.prepare(data,evaluated_at=EVALUATED_AT)
        self.assertEqual(first.report.included_count,1)
        later=deepcopy(data)
        for context in later['contexts']:context['request']['evaluated_at']='2026-11-20T00:00:00Z'
        reused=preparer.reuse(first.lease,later,evaluated_at='2026-11-20T00:00:00Z')
        self.assertEqual(reused['state'],'invalid')
        self.assertIsNone(reused['report'])

    def test_reuse_fresh_authorization_and_immutable_original_snapshot(self):
        data=fixture('eligible');preparer=DatasetPreparer();first=preparer.prepare(data,evaluated_at=EVALUATED_AT)
        original=first.report
        later=deepcopy(data)
        for context in later['contexts']:context['request']['evaluated_at']='2026-11-11T00:00:00Z'
        reused=preparer.reuse(first.lease,later,evaluated_at='2026-11-11T00:00:00Z')
        self.assertEqual(reused['state'],'valid_synthetic_snapshot')
        self.assertEqual(reused['report'],original.model_dump(mode='json'))
        self.assertNotEqual(reused['revalidation']['authorizations'][0]['decision_sha256'],original.authorizations[0].decision_sha256)
        self.assertTrue(verify_prepared_report(first.report))

    def test_revocation_withdrawal_and_content_changes_invalidate_reuse(self):
        for scenario in ('withdrawn','revoked_observation','changed_hash','source_mismatch','run_mismatch','membership_mismatch'):
            data=fixture();preparer=DatasetPreparer();first=preparer.prepare(data,evaluated_at=EVALUATED_AT)
            reused=preparer.reuse(first.lease,fixture(scenario),evaluated_at=EVALUATED_AT)
            self.assertEqual(reused['state'],'invalid',scenario)
            self.assertIsNone(reused['report'])
            self.assertIsNone(reused['revalidation'])
            restored=preparer.reuse(first.lease,data,evaluated_at=EVALUATED_AT)
            self.assertEqual(restored['state'],'invalid')
        data=fixture('eligible');preparer=DatasetPreparer();first=preparer.prepare(data,evaluated_at=EVALUATED_AT)
        updated=deepcopy(data)
        for context in updated['contexts']:
            previous=deepcopy(context['manifest'])
            context['manifest']['observation_events']=[dict(id='synthetic-revoke',observation_id='synthetic-observation-1',event_type='revoked',
                effective_at='2026-11-09T00:00:00Z',recorded_at='2026-11-09T00:00:00Z')]
            context['manifest'].update(revision=2,previous_sha256=manifest_sha256(previous))
            context['previous_manifest']=previous;context['request']['grant_revision']=2
        self.assertEqual(preparer.reuse(first.lease,updated,evaluated_at=EVALUATED_AT)['state'],'invalid')

    def test_membership_hash_rules_and_identity_changes_invalidate(self):
        for change in ('rules','source_membership_hash','identity'):
            data=fixture('eligible');preparer=DatasetPreparer();first=preparer.prepare(data,evaluated_at=EVALUATED_AT)
            updated=deepcopy(data)
            if change=='rules':updated['rules']['freshness_days']=29
            elif change=='source_membership_hash':updated['contexts'][0]['manifest']['cohorts'][0]['membership_sha256']='c'*64
            else:updated['candidates'][0]['property_evidence']['property_key']='synthetic-conflicting-identity'
            invalid=preparer.reuse(first.lease,updated,evaluated_at=EVALUATED_AT)
            self.assertEqual(invalid['state'],'invalid')
            self.assertIsNone(invalid['report'])
            self.assertIsNone(invalid['revalidation'])
        original=self.prepare(fixture('eligible')).report
        forged=original.model_copy(update=dict(membership_sha256='c'*64))
        self.assertFalse(verify_prepared_report(forged))

    def test_deterministic_order_counts_hashes_and_no_mutation(self):
        data=fixture();before=deepcopy(data)
        report=self.prepare(data).report
        self.assertEqual(data,before)
        data['candidates'].reverse();data['contexts'].reverse()
        for context in data['contexts']:
            context['request']['members'].reverse()
            for field in ('runs','observations','verifications','authorizations','cohorts'):context['manifest'][field].reverse()
        self.assertEqual(report,self.prepare(data).report)
        json.dumps(report.model_dump(mode='json'),allow_nan=False)

    def test_strict_privacy_invalid_data_and_empty_batch(self):
        for field in ('phone','owner_name','address','description','source_url'):
            data=fixture('eligible');data['candidates'][0][field]='private-secret'
            report=self.prepare(data).report
            self.assertEqual(report.status,'invalid_input')
            self.assertNotIn('private-secret',json.dumps(report.model_dump(mode='json')))
        for field,value in [('area_sqm',float('nan')),('monthly_rent_amd',float('inf')),('floor',True)]:
            data=fixture('eligible');data['candidates'][0][field]=value
            self.assertEqual(self.prepare(data).report.status,'invalid_input')
        report=self.prepare(fixture('empty')).report
        self.assertEqual(report.status,'empty')
        self.assertEqual(report.included_count,0)

    def test_no_io_no_currency_conversion_or_real_models(self):
        with patch('builtins.open',side_effect=AssertionError('file')),patch('sqlite3.connect',side_effect=AssertionError('database')),\
             patch('requests.Session.request',side_effect=AssertionError('network')),patch('socket.socket.connect',side_effect=AssertionError('network')),\
             patch.object(Path,'open',side_effect=AssertionError('reference')),patch.object(Path,'read_text',side_effect=AssertionError('reference')),\
             patch.object(Path,'read_bytes',side_effect=AssertionError('model')):
            for scenario in SCENARIOS:self.prepare(fixture(scenario))
            stream=io.StringIO()
            with redirect_stdout(stream):self.assertEqual(main(['--scenario','demonstration']),0)
        self.assertIn('included=6',stream.getvalue())
        self.assertIn('real_data_eligible=false',stream.getvalue())
        code='from backend.app.datasets.synthetic_preparation import fixture; import sys; assert not any(n.startswith(("sklearn","rdflib","backend.app.analytics.rental_ml")) for n in sys.modules); print("isolated")'
        self.assertEqual(subprocess.check_output([sys.executable,'-B','-c',code]).strip(),b'isolated')

    def test_cli_json_cross_process_determinism(self):
        outputs=[subprocess.check_output([sys.executable,'-B','scripts/preview_dataset_preparation.py','--json'],
                   env=dict(os.environ,PYTHONHASHSEED=seed)) for seed in ('1','42')]
        self.assertEqual(outputs[0],outputs[1])
        report=json.loads(outputs[0])['demonstration']
        self.assertEqual(report['included_count'],6)
        self.assertEqual(report['review_occurrences'],5)
