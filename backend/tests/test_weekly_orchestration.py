"""Offline invented authority and listings only, no project datasets or databases."""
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
from backend.app.datasets.synthetic_weekly import fixture,preview
from backend.app.datasets.weekly_orchestration import WeeklyEngine,dependency_sha256,payload_sha256,job_sha256
from backend.app.datasets.weekly_contracts import WeeklyJob,SourceSnapshot
from backend.app.datasets.preparation_contracts import AuthorizationContext
from backend.app.datasets.weekly_schedule import next_weekly_run
from backend.app.datasets.review_lifecycle import status
from backend.app.governance.readiness import fingerprint,membership_sha256
from scripts.preview_weekly_update import main


def bind(job,authority):
    data=job.model_dump(mode='json')
    data['preparation_template']['contexts']=deepcopy(authority.contexts)
    data['dependency_sha256']=dependency_sha256(AuthorizationContext.model_validate(authority.snapshot(job.execution_at)[0]))
    return WeeklyJob.model_validate(data)


def bind_snapshot(job,source):
    data=job.model_dump(mode='json')
    data['source_snapshot_sha256']=fingerprint(SourceSnapshot.model_validate_json(json.dumps(source.snapshot)).model_dump(mode='json'))
    return WeeklyJob.model_validate(data)


class TestWeeklyOrchestration(unittest.TestCase):
    def first(self,**kwargs):
        engine=WeeklyEngine();j,s,a=fixture(**kwargs);r=engine.run(j,s,a)
        self.assertEqual(r['outcome'],'committed',r)
        return engine,j,s,a,r

    def blocked(self,r):
        self.assertIn(r['outcome'],('blocked','failed'));self.assertIsNone(r['publication'])
        for flag in ('operational_authorization','real_data_eligible','coordinate_valuation_enabled'):self.assertIs(r[flag],False)

    def test_first_complete_run_statistics_and_outliers(self):
        e,j,s,a,r=self.first();p=r['publication']
        self.assertEqual(p['inventory_after'],{'active':8});self.assertEqual(p['preparation']['included_count'],8)
        self.assertEqual(p['outliers']['classification_counts']['unusually_low'],1)
        self.assertEqual(p['outliers']['classification_counts']['unusually_high'],1)
        self.assertEqual(p['statistics']['reproducibility']['standard_deviation_ddof'],1)
        self.assertEqual(len(e.state.commits),1)

    def test_schedule_timezone_rollover_and_inclusive(self):
        j,_,_=fixture();p=j.schedule
        self.assertEqual(next_weekly_run(j.scheduled_at,p,inclusive=True)['scheduled_at'],j.scheduled_at)
        nxt=next_weekly_run(j.scheduled_at,p)
        self.assertTrue(nxt['scheduled_at'].startswith('2026-11-10T06:00:00'))
        self.assertTrue(nxt['local_scheduled_at'].endswith('+04:00'));self.assertFalse(nxt['operational_authorization'])
        with self.assertRaises(Exception):next_weekly_run('2026-11-03T06:00:00',p)

    def test_strict_job_versions_times_and_extra_fields(self):
        for field,value in [('schema_version','2.0.0'),('phone','private-secret'),('execution_at','2026-11-03T00:00:00Z'),('scheduled_at','2026-11-03T06:01:00Z')]:
            j,s,a=fixture();data=j.model_dump(mode='json');data[field]=value
            r=WeeklyEngine().run(data,s,a);self.blocked(r);self.assertEqual(s.read_count,0)
            self.assertNotIn('private-secret',json.dumps(r))

    def test_replay_is_fresh_idempotent_no_source_or_business_changes(self):
        e,j,s,a,first=self.first();before=e.state
        again=e.run(j,s,a)
        self.assertEqual(again['outcome'],'idempotent_replay');self.assertEqual(again['publication'],first['publication'])
        self.assertEqual(e.state,before);self.assertEqual(s.read_count,1);self.assertEqual(len(e.attempts),2)

    def test_replay_later_timestamp_and_expiry(self):
        e,j,s,a,_=self.first();raw=j.model_dump(mode='json');raw['execution_at']='2026-11-04T06:00:00Z'
        self.assertEqual(e.run(raw,s,a)['outcome'],'idempotent_replay')
        raw['execution_at']='2026-12-01T00:00:00Z';self.blocked(e.run(raw,s,a));self.assertEqual(s.read_count,1)

    def test_next_week_new_updates_duplicates_and_invalid_values(self):
        e,_,_,_,_=self.first();j,s,a=fixture(2);r=e.run(j,s,a);self.assertEqual(r['outcome'],'committed',r)
        p=r['publication'];self.assertEqual(p['preparation']['included_count'],8)
        entries={x.listing_id:x for x in e.state.inventory}
        self.assertEqual(entries['synthetic:9'].status,'active')
        for key in ('10','11','14','15'):self.assertEqual(entries['synthetic:'+key].status,'review_required')
        self.assertIn('updated_observation',{c for t in e.state.transitions if t.run_id==j.run_id for c in t.reason_codes})
        self.assertTrue(any(g['classification']=='strong_duplicate' for g in p['preparation']['groups']))
        self.assertTrue(any(g['classification']=='possible_duplicate' for g in p['preparation']['groups']))
        self.assertEqual(len({x['listing_id'] for x in p['outliers']['results']}),8)

    def test_first_absence_then_two_distinct_slots_retire(self):
        e,_,_,_,_=self.first()
        for week,expected in ((2,'missing_pending_retirement'),(3,'inactive')):
            j,s,a=fixture(week);self.assertEqual(e.run(j,s,a)['outcome'],'committed')
            entry=next(x for x in e.state.inventory if x.listing_id=='synthetic:3')
            self.assertEqual(entry.status,expected);self.assertEqual(len(entry.absence_slots),week-1)
        reasons=[t.reason_codes for t in e.state.transitions if t.listing_id=='synthetic:3']
        self.assertIn(('repeated_complete_authorized_absence',),reasons)

    def test_source_confirmed_removal_soft_retains_history(self):
        e,_,_,_,_=self.first();j,s,a=fixture(2);e.run(j,s,a)
        entry=next(x for x in e.state.inventory if x.listing_id=='synthetic:4')
        self.assertEqual(entry.status,'inactive');self.assertEqual(len(entry.absence_slots),0)
        self.assertTrue(entry.observation_ids);self.assertEqual(len([t for t in e.state.transitions if t.listing_id==entry.listing_id]),2)

    def test_incomplete_capture_no_state_or_counter_changes(self):
        e,_,_,_,_=self.first();before=e.state;j,s,a=fixture(2);s.snapshot['complete']=False
        r=e.run(j,s,a);self.blocked(r);self.assertIn('incomplete_source_coverage',r['reason_codes']);self.assertEqual(e.state,before)
        s.snapshot['complete']=True;self.assertEqual(e.run(j,s,a)['outcome'],'committed')
        j,s,a=fixture(3);s.snapshot['complete']=False;before=e.state;self.blocked(e.run(j,s,a));self.assertEqual(e.state,before)

    def test_source_failure_and_retry_same_run(self):
        j,s,a=fixture();e=WeeklyEngine();s.fail=True;self.blocked(e.run(j,s,a));self.assertEqual(e.state.version,0)
        s.fail=False;self.assertEqual(e.run(j,s,a)['outcome'],'committed');self.assertEqual(len(e.state.commits),1)

    def test_explicit_failed_coverage_is_not_complete(self):
        j,s,a=fixture();s.snapshot['outcome']='failed';r=WeeklyEngine().run(j,s,a)
        self.blocked(r);self.assertIn('synthetic_source_failure',r['reason_codes'])

    def test_failure_at_each_stage_atomic_and_retryable(self):
        for stage in ('after_source','after_preparation','before_commit','commit'):
            j,s,a=fixture();e=WeeklyEngine();before=e.state;r=e.run(j,s,a,fail_at=stage)
            self.blocked(r);self.assertEqual(e.state,before);self.assertEqual(r['audit']['before_state_sha256'],r['audit']['after_state_sha256'])
            self.assertEqual(e.run(j,s,a)['outcome'],'committed');self.assertEqual(len(e.state.commits),1)

    def test_failed_new_week_cannot_partially_publish_previous_state(self):
        e,_,_,_,_=self.first();before=e.state;j,s,a=fixture(2)
        self.blocked(e.run(j,s,a,fail_at='commit'));self.assertEqual(e.state,before)
        self.assertEqual(len(e.state.inventory),8);self.assertEqual(len(e.state.reviews),10)

    def test_run_id_conflict_after_success_and_failed_attempt(self):
        for fail in (False,True):
            j,s,a=fixture();e=WeeklyEngine();e.run(j,s,a,fail_at='commit' if fail else None)
            data=j.model_dump(mode='json');data['analytics']['score_threshold']=4.
            r=e.run(data,s,a);self.blocked(r);self.assertIn('run_id_conflict',r['reason_codes'])

    def test_separate_collection_storage_analysis_permissions(self):
        for purpose in ('public_api_collection','local_analytical_storage','statistical_analysis'):
            j,s,a=fixture();a.contexts[0]['manifest']['permissions'][0]['uses'].remove(purpose);j=bind(j,a)
            e=WeeklyEngine();self.blocked(e.run(j,s,a));self.assertEqual(e.state.version,0)
            if purpose=='public_api_collection':self.assertEqual(s.read_count,0)
        self.assertNotIn('ml_training',fixture()[2].contexts[0]['manifest']['permissions'][0]['uses'])
        self.assertNotIn('public_prediction_serving',fixture()[2].contexts[0]['manifest']['permissions'][0]['uses'])

    def test_missing_permission_stale_verification_and_wrong_membership(self):
        for change in ('permission','verification','membership','run'):
            j,s,a=fixture();c=a.contexts[0]
            if change=='permission':c['manifest']['permissions']=[]
            elif change=='verification':c['manifest']['verifications'][0]['valid_until']='2026-11-03T05:00:00Z'
            elif change=='membership':c['manifest']['cohorts'][0]['membership_sha256']='b'*64
            else:c['request']['members'][0]['run_id']='synthetic-other-run'
            j=bind(j,a);self.blocked(WeeklyEngine().run(j,s,a))

    def test_changed_job_membership_hash_and_cross_run_context_rejected(self):
        for change in ('hash','context'):
            j,s,a=fixture();data=j.model_dump(mode='json')
            if change=='hash':data['source_membership_sha256']='c'*64
            else:_,_,a=fixture(2)
            self.blocked(WeeklyEngine().run(data,s,a));self.assertEqual(s.read_count,0)

    def test_source_hashes_and_removal_evidence_bound(self):
        for field,value in [('monthly_rent_amd',500000.),('source_identity','synthetic-other-source')]:
            j,s,a=fixture();s.snapshot['candidates'][0][field]=value
            r=WeeklyEngine().run(j,s,a);self.blocked(r);self.assertIn('source_snapshot_hash_mismatch',r['reason_codes'])
        j,s,a=fixture(2);s.snapshot['removals']=[];self.blocked(WeeklyEngine().run(j,s,a))

    def test_withdrawal_before_commit_rolls_back_then_cannot_replay(self):
        j,s,a=fixture();e=WeeklyEngine();before=e.state
        r=e.run(j,s,a,before_commit=lambda:a.adverse_event(at=j.execution_at))
        self.blocked(r);self.assertTrue(any('withdraw' in c for c in r['reason_codes']));self.assertEqual(e.state,before)
        self.blocked(e.run(j,s,a));self.assertEqual(e.state,before)

    def test_revoked_observation_before_commit(self):
        j,s,a=fixture();e=WeeklyEngine()
        r=e.run(j,s,a,before_commit=lambda:a.adverse_event('revoked',at=j.execution_at))
        self.blocked(r);self.assertIn('observation_revoked',r['reason_codes']);self.assertEqual(e.state.version,0)

    def test_dependency_mutation_during_execution_no_publication(self):
        j,s,a=fixture();e=WeeklyEngine()
        def change():a.contexts[0]['manifest']['cohorts'][0]['membership_sha256']='d'*64
        r=e.run(j,s,a,before_commit=change);self.blocked(r);self.assertEqual(e.state.version,0)

    def test_cached_replay_withdrawal_and_explicit_review_invalidation(self):
        e,j,s,a,_=self.first();before=e.state;a.adverse_event(at=j.execution_at)
        r=e.run(j,s,a);self.blocked(r);self.assertEqual(e.state,before)
        control=e.invalidate_authorization(j,a);self.assertEqual(control['outcome'],'invalidated')
        self.assertTrue(all(status(entry)=='invalidated' for entry in e.state.reviews))
        self.assertTrue(all(entry.status=='review_required' for entry in e.state.inventory))
        self.blocked(e.run(j,s,a));self.assertEqual(s.read_count,1)

    def test_observation_revocation_recorded_separately_from_absence(self):
        e,j,s,a,_=self.first();a.adverse_event('revoked',at=j.execution_at);e.invalidate_authorization(j,a)
        self.assertTrue(any('observation_revoked' in t.reason_codes for t in e.state.transitions))
        self.assertTrue(all(len(x.absence_slots)==0 for x in e.state.inventory))

    def test_reviewer_acknowledge_resolve_and_no_authority_override(self):
        e,j,s,a,_=self.first();item=e.state.reviews[0];before=e.state.commits
        e.review_action(item.item.id,'acknowledge',actor_id='synthetic-reviewer',decided_at=j.execution_at)
        e.review_action(item.item.id,'resolve',actor_id='synthetic-reviewer',decided_at=j.execution_at)
        entry=next(x for x in e.state.reviews if x.item.id==item.item.id)
        self.assertEqual([d.action for d in entry.history],['acknowledge','resolve']);self.assertEqual(e.state.commits,before)
        a.adverse_event(at=j.execution_at);self.blocked(e.run(j,s,a))
        with self.assertRaises(ValueError):e.review_action(item.item.id,'approve_permission',actor_id='synthetic-reviewer',decided_at=j.execution_at)

    def test_new_evidence_reopens_and_supersedes_without_erasing_history(self):
        e,j,s,a,_=self.first();item=next(x for x in e.state.reviews if x.item.category=='price_anomaly')
        e.review_action(item.item.id,'resolve',actor_id='synthetic-reviewer',decided_at=j.execution_at)
        j,s,a=fixture(2);e.run(j,s,a)
        old=next(x for x in e.state.reviews if x.item.id==item.item.id)
        self.assertEqual([d.action for d in old.history],['resolve','supersede'])
        new=next(x for x in e.state.reviews if x.item.case_id==item.item.case_id and x.item.id!=item.item.id)
        self.assertEqual(status(new),'reopened');self.assertEqual(new.history[0].related_review_id,item.item.id)

    def test_repeated_observations_not_selected_arbitrarily(self):
        j,s,a=fixture(variant='repeated');e=WeeklyEngine();r=e.run(j,s,a)
        self.blocked(r);self.assertIn('duplicate_run_member',r['reason_codes']);self.assertEqual(e.state.version,0)

    def test_conflicting_property_identity_and_possible_duplicates_review(self):
        e,j,s,a,r=self.first(week=2,variant='identity_conflict')
        self.assertTrue(any(x.item.category=='identity_conflict' for x in e.state.reviews))
        self.assertTrue(any(x.item.category=='possible_duplicate' for x in e.state.reviews))
        self.assertNotIn('synthetic:12',[row['listing_id'] for row in r['publication']['preparation']['rows']])

    def test_inventory_presence_removal_conflict_never_silent_retirement(self):
        j,s,a=fixture();s.snapshot['removals']=[dict(listing_id='synthetic:1',evidence_id='synthetic-conflict-removal',reason='synthetic_source_confirmed_removal')]
        j=bind_snapshot(j,s);e=WeeklyEngine();r=e.run(j,s,a);self.assertEqual(r['outcome'],'committed',r)
        entry=next(x for x in e.state.inventory if x.listing_id=='synthetic:1');self.assertEqual(entry.status,'review_required')
        self.assertTrue(any(x.item.category=='inventory' and x.item.priority=='high' for x in e.state.reviews))

    def test_coverage_scope_change_does_not_retire_old_inventory(self):
        e,_,_,_,_=self.first();j,s,a=fixture(2);s.snapshot['coverage_version']='2.0.0'
        data=bind_snapshot(j,s).model_dump(mode='json');data['coverage_version']='2.0.0'
        r=e.run(data,s,a);self.assertEqual(r['outcome'],'committed',r)
        entry=next(x for x in e.state.inventory if x.listing_id=='synthetic:3')
        self.assertEqual(entry.status,'active');self.assertEqual(entry.absence_slots,())
        self.assertTrue(any('coverage_scope_changed_no_retirement' in x.item.reason_codes for x in e.state.reviews))

    def test_same_or_older_slot_cannot_count_again(self):
        e,_,_,_,_=self.first();j,s,a=fixture(2);e.run(j,s,a);before=e.state
        data=j.model_dump(mode='json');data['run_id']='synthetic-conflicting-slot-run';data['id']='synthetic-conflicting-slot-job'
        # Even with a separately matching request, an already counted slot is blocked.
        a.contexts[0]['request']['run_id']=data['run_id'];j2=bind(WeeklyJob.model_validate(data),a)
        r=e.run(j2,s,a);self.blocked(r);self.assertIn('coverage_slot_already_committed_or_out_of_order',r['reason_codes']);self.assertEqual(e.state,before)

    def test_small_sample_empty_districts_no_city_fallback(self):
        _,_,_,_,r=self.first(small=True);p=r['publication']
        self.assertEqual(p['outliers']['results'][0]['classification'],'insufficient_data')
        self.assertEqual(p['outliers']['results'][0]['reference_sample_size'],0)
        self.assertEqual(len(p['statistics']['districts']),12)
        for d in p['statistics']['districts']:self.assertIsNone(d['relative_rent_per_sqm_index'])

    def test_usd_provenance_ground_floor_and_nullable_floor(self):
        for variant in ('usd','missing_floor'):
            _,_,_,_,r=self.first(variant=variant);p=r['publication'];rows=p['preparation']['rows']
            self.assertFalse(p['statistics']['currency_conversion_performed'])
            if variant=='usd':
                usd=next(x for x in rows if x['currency_provenance']['original_currency']=='USD')
                self.assertEqual(usd['monthly_rent_amd'],190000.);self.assertEqual(usd['currency_provenance']['fx_rate'],'380')
                self.assertEqual(usd['floor'],0)
            else:self.assertIsNone(next(x for x in rows if x['listing_id']=='synthetic:1')['floor'])

    def test_review_deduplication_versions_and_no_fraud_score(self):
        e,j,s,a,_=self.first();before=e.state.reviews;e.run(j,s,a);self.assertEqual(e.state.reviews,before)
        self.assertEqual(len({x.item.id for x in before}),len(before))
        for entry in before:
            self.assertEqual(entry.item.rule_version,'1.0.0');self.assertEqual(len(entry.item.evidence_sha256),64)
            self.assertNotIn('fraud_score',entry.item.model_dump());self.assertNotIn('probability',entry.item.model_dump())
        self.assertTrue(any(x.item.category=='geographic_evidence' for x in before))

    def test_deterministic_input_order_and_independent_execution(self):
        j,s,a=fixture();first=WeeklyEngine().run(j,s,a)
        raw=j.model_dump(mode='json');raw['preparation_template']['candidates'].reverse();s.snapshot['candidates'].reverse()
        second=WeeklyEngine().run(raw,s,a);self.assertEqual(first,second)

    def test_privacy_strict_source_contract_and_no_error_echo(self):
        for field in ('phone','owner_name','description','contact','address'):
            j,s,a=fixture();s.snapshot['candidates'][0][field]='private-secret'
            r=WeeklyEngine().run(j,s,a);self.blocked(r);self.assertNotIn('private-secret',json.dumps(r))
        r=preview();text=json.dumps(r)
        self.assertNotIn('private-secret',text);self.assertNotIn('raw_description',text)
        self.assertFalse(r['real_data_eligible']);self.assertFalse(r['operational_authorization']);self.assertFalse(r['coordinate_valuation_enabled'])

    def test_no_io_or_scheduler_and_cli(self):
        with patch('builtins.open',side_effect=AssertionError('file')),patch.object(Path,'open',side_effect=AssertionError('reference')),\
             patch.object(Path,'read_text',side_effect=AssertionError('reference')),patch.object(Path,'read_bytes',side_effect=AssertionError('model')),\
             patch.object(sqlite3,'connect',side_effect=AssertionError('database')),patch.object(socket.socket,'connect',side_effect=AssertionError('network')),\
             patch('requests.Session.request',side_effect=AssertionError('network')),patch('threading.Thread.start',side_effect=AssertionError('worker')):
            report=preview();self.assertEqual(report['results'][0]['outcome'],'committed')
            stream=io.StringIO()
            with redirect_stdout(stream):self.assertEqual(main([]),0)
        self.assertIn('no scheduler activated',stream.getvalue())

    def test_known_withdrawal_cannot_disappear_in_an_older_week_manifest(self):
        e,first,source1,authority1,_=self.first()
        second,source2,authority2=fixture(2);self.assertEqual(e.run(second,source2,authority2)['outcome'],'committed')
        authority2.adverse_event(at=second.execution_at);self.blocked(e.run(second,source2,authority2))
        old=first.model_dump(mode='json');old['execution_at']=second.execution_at
        r=e.run(old,source1,authority1);self.blocked(r);self.assertIn('adverse_history_rollback',r['reason_codes'])

    def test_failed_intermediate_week_neither_counts_nor_resets_absence(self):
        e,_,_,_,_=self.first();j,s,a=fixture(2);e.run(j,s,a)
        j,s,a=fixture(3);s.snapshot['complete']=False;self.blocked(e.run(j,s,a))
        j,s,a=fixture(4);r=e.run(j,s,a);self.assertEqual(r['outcome'],'committed',r)
        entry=next(x for x in e.state.inventory if x.listing_id=='synthetic:3')
        self.assertEqual(entry.status,'inactive');self.assertEqual(len(entry.absence_slots),2)

    def test_retirement_threshold_configurable_and_bound_to_job(self):
        e,_,_,_,_=self.first()
        for week in (2,3):
            j,s,a=fixture(week);data=j.model_dump(mode='json');data['retirement']['minimum_complete_absences']=3
            self.assertEqual(e.run(data,s,a)['outcome'],'committed')
        entry=next(x for x in e.state.inventory if x.listing_id=='synthetic:3')
        self.assertEqual(entry.status,'missing_pending_retirement');self.assertEqual(len(entry.absence_slots),2)

    def test_exception_before_commit_sanitized_and_atomic(self):
        j,s,a=fixture();e=WeeklyEngine()
        def fault():raise RuntimeError('private-secret')
        r=e.run(j,s,a,before_commit=fault);self.blocked(r)
        self.assertEqual(e.state.version,0);self.assertNotIn('private-secret',json.dumps(r))

    def test_backdated_supersession_cannot_rewrite_future_review_history(self):
        e,j,s,a,_=self.first();item=next(x for x in e.state.reviews if x.item.category=='price_anomaly')
        e.review_action(item.item.id,'resolve',actor_id='synthetic-reviewer',decided_at='2026-11-24T06:00:00Z')
        before=e.state;j,s,a=fixture(2);r=e.run(j,s,a)
        self.blocked(r);self.assertEqual(e.state,before)

    def test_current_review_status_and_bound_rule_parameters(self):
        e,j,s,a,r=self.first();item=e.state.reviews[0]
        e.review_action(item.item.id,'resolve',actor_id='synthetic-reviewer',decided_at=j.execution_at)
        entry=next(x for x in e.audit()['state']['reviews'] if x['item']['id']==item.item.id)
        self.assertEqual(entry['current_status'],'resolved');self.assertEqual(len(entry['item']['rule_parameters_sha256']),64)
        price=next(x for x in e.state.reviews if x.item.category=='price_anomaly')
        self.assertEqual(price.item.evidence.minimum_peers,5);self.assertEqual(price.item.evidence.score_threshold,3.5)
        self.assertIsNotNone(price.item.evidence.upper_threshold)

    def test_cli_cross_process_determinism(self):
        outputs=[subprocess.check_output([sys.executable,'-B','scripts/preview_weekly_update.py','--json'],env=dict(os.environ,PYTHONHASHSEED=seed)) for seed in ('1','42')]
        self.assertEqual(outputs[0],outputs[1]);data=json.loads(outputs[0]);self.assertEqual(len(data['results']),6)

    def test_missing_fresh_authority_or_non_synthetic_adapter_fails_closed(self):
        j,s,a=fixture();self.blocked(WeeklyEngine().run(j,s,None));self.assertEqual(s.read_count,0)
        s.synthetic_only=False;self.blocked(WeeklyEngine().run(j,s,a));self.assertEqual(s.read_count,0)


if __name__=='__main__':unittest.main()
