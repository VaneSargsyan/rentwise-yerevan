"""Prospective synthetic-only guard. No real authority/client/source is used."""
from copy import deepcopy
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import Mock, patch
from backend.app.governance.acquisition import (
    guard_acquisition, SyntheticDecisionProvider, InMemoryCollector)
from backend.app.governance.acquisition_contracts import AcquisitionRequest, AcquisitionContext
from backend.app.governance.synthetic_acquisition import fixture, preview, SCENARIOS, EVALUATED_AT
from scripts.preview_acquisition_authorization import main


class AcquisitionAuthorizationTests(unittest.TestCase):
    def execute(self, data=None, **changes):
        args=fixture() if data is None else data
        return guard_acquisition(**args, provider=changes.pop('provider',SyntheticDecisionProvider()),
                                 collector=changes.pop('collector',InMemoryCollector()), **changes)

    def assertDenied(self, data, **changes):
        factory=Mock(side_effect=AssertionError('network client created'))
        callback=Mock(side_effect=AssertionError('callback invoked'))
        with patch('requests.Session',factory), patch('sqlite3.connect',side_effect=AssertionError('database opened')):
            result=self.execute(data,collector=callback,**changes)
        self.assertEqual(result.decision,'deny')
        self.assertEqual(result.outcome,'denied')
        self.assertFalse(result.callback_executed)
        callback.assert_not_called();factory.assert_not_called()
        self.assertFalse(result.operational_authorization)
        self.assertFalse(result.real_data_eligible)
        self.assertFalse(result.permission_evidence_authenticated)
        return result

    def test_positive_is_in_memory_and_requires_no_completed_run(self):
        data=fixture();self.assertNotIn('runs',data['context']['manifest'])
        collector=InMemoryCollector()
        result=self.execute(data,collector=collector)
        self.assertEqual(result.decision,'allow');self.assertEqual(result.outcome,'executed_test_only')
        self.assertEqual(collector.calls,1);self.assertTrue(result.test_only_positive)
        self.assertFalse(result.operational_authorization)

    def test_all_negative_scenarios_never_construct_clients_or_call_collectors(self):
        for name in SCENARIOS:
            if name=='allowed_test_only':continue
            with self.subTest(name=name):
                options={'provider':None} if name=='untrusted_local_evidence' else {}
                self.assertDenied(fixture(name),**options)

    def test_absent_provider_denies_valid_looking_local_manifest(self):
        self.assertDenied(fixture(),provider=None)

    def test_arbitrary_provider_is_not_invoked(self):
        provider=Mock();self.assertDenied(fixture(),provider=provider)
        provider.verify.assert_not_called()

    def test_provider_failure_is_sanitized_and_denied(self):
        with patch.object(SyntheticDecisionProvider,'verify',side_effect=RuntimeError('PRIVATE_TOKEN')):
            result=self.assertDenied(fixture())
        self.assertIn('decision_provider_failed',result.reason_codes)
        self.assertNotIn('PRIVATE_TOKEN',result.model_dump_json())

    def test_real_source_cannot_be_authorized_by_test_provider(self):
        for source in ('wse','WSE','wse.am',' WSE.AM '):
            data=fixture();data['request']['source']=data['context']['source']=source
            with patch.object(SyntheticDecisionProvider,'verify',side_effect=AssertionError('provider invoked')) as verify:
                result=self.assertDenied(data)
            verify.assert_not_called()
            self.assertIn('real_source_authority_unavailable',result.reason_codes)

    def test_real_collector_callable_and_factory_rejected_even_with_test_allow(self):
        for collector in (Mock(name='wse collector'),lambda:None,Mock(name='collector factory')):
            result=self.execute(collector=collector)
            self.assertEqual(result.decision,'deny')
            self.assertFalse(result.callback_executed)
            if isinstance(collector,Mock):collector.assert_not_called()

    def test_subclasses_cannot_select_trust_or_execution(self):
        class Provider(SyntheticDecisionProvider):pass
        class Collector(InMemoryCollector):pass
        self.assertDenied(fixture(),provider=Provider())
        collector=Collector();self.assertEqual(self.execute(collector=collector).decision,'deny')
        self.assertEqual(collector.calls,0)

    def test_source_identity_binding_is_exact(self):
        for target in ('request','context'):
            data=fixture();data[target]['source_identity']='synthetic-unrelated-source'
            self.assertDenied(data)

    def test_all_non_acquisition_purposes_are_denied(self):
        for purpose in ('local_analytical_storage','cleaning_transformation','ml_training',
                        'statistical_analysis','educational_presentation','public_display',
                        'automated_recurring_collection'):
            data=fixture();data['request']['purpose']=data['context']['purpose']=purpose
            self.assertDenied(data)

    def test_operation_and_dataset_scope_must_match(self):
        for change in ('operation','scope'):
            data=fixture()
            if change=='operation':data['context']['permitted_operations']=[]
            else:data['request']['scope_id']='synthetic-other-scope'
            self.assertDenied(data)

    def test_expiry_is_exclusive_and_effective_start_inclusive(self):
        data=fixture();data['evaluated_at']='2026-12-01T00:00:00Z';self.assertDenied(data)
        data=fixture();data['evaluated_at']='2026-11-01T00:00:00Z'
        self.assertEqual(self.execute(data).decision,'allow')
        data['evaluated_at']='2026-10-31T23:59:59Z';self.assertDenied(data)

    def test_grant_expiry_independent_of_evidence_expiry(self):
        data=fixture();data['context']['manifest']['permissions'][0]['expires_at']=EVALUATED_AT
        result=self.assertDenied(data);self.assertIn('permission_expired',result.reason_codes)

    def test_missing_or_changed_evidence_hash_cannot_be_reused(self):
        for changes in ({'sha256':'0'*64},{'sha256':'not-a-hash'},{'review':'unreviewed'},{'kind':'boundary'}):
            data=fixture();data['context']['manifest']['evidence'][0].update(changes)
            self.assertDenied(data)

    def test_wrong_evidence_and_grant_links_are_denied(self):
        for field in ('grant_id','evidence_reference'):
            data=fixture();data['context'][field]='synthetic-other-evidence'
            self.assertDenied(data)

    def test_ambiguous_grants_are_denied(self):
        data=fixture();grant=data['context']['manifest']['permissions'][0]
        data['context']['manifest']['permissions'].append(dict(grant,id='synthetic-ambiguous-grant'))
        result=self.assertDenied(data);self.assertIn('ambiguous_permission_grants',result.reason_codes)

    def test_scope_permission_not_implied_by_other_uses(self):
        data=fixture();data['context']['manifest']['permissions'][0]['uses']=['ml_training']
        self.assertDenied(data)

    def test_future_evidence_and_decisions_are_denied(self):
        for table,field in (('evidence','recorded_at'),('permissions','decided_at'),('permissions','effective_at')):
            data=fixture();data['context']['manifest'][table][0][field]='2026-11-21T00:00:00Z'
            self.assertDenied(data)

    def test_coverage_is_checked_at_prospective_acquisition_time(self):
        data=fixture();data['context']['manifest']['permissions'][0]['coverage_end']='2026-11-19T00:00:00Z'
        self.assertDenied(data)

    def test_unknown_fields_malformed_values_and_secrets_are_not_echoed(self):
        for field,value in (('SECRET','PRIVATE_SECRET'),('source',True),('planned_run_id','../PRIVATE_SECRET'),
                            ('operation','PRIVATE_SECRET'),('schema_version','future')):
            data=fixture();data['request'][field]=value
            result=self.assertDenied(data);self.assertNotIn('PRIVATE_SECRET',result.model_dump_json())
        data=fixture();data['evaluated_at']='PRIVATE_SECRET';self.assertDenied(data)

    def test_default_context_decision_is_deny(self):
        data=fixture();del data['context']['current_decision']
        self.assertDenied(data)

    def test_no_cached_permission_after_revocation(self):
        collector=InMemoryCollector();self.assertEqual(self.execute(collector=collector).decision,'allow')
        result=self.execute(fixture('revoked'),collector=collector)
        self.assertEqual(result.decision,'deny');self.assertEqual(collector.calls,1)

    def test_no_mutation_and_deterministic_reports(self):
        data=fixture();before=deepcopy(data)
        self.assertEqual(self.execute(data),self.execute(data));self.assertEqual(data,before)

    def test_typed_records_have_same_result_as_dicts(self):
        data=fixture();data['request']=AcquisitionRequest.model_validate(data['request'])
        data['context']=AcquisitionContext.model_validate(data['context'])
        self.assertEqual(self.execute(data),self.execute())

    def test_only_actual_test_evidence_status_can_select_test_trust(self):
        data=fixture();data['context']['evidence_verification']='independently_verified'
        self.assertDenied(data)

    def test_bad_callback_cannot_be_reported_as_success(self):
        with patch.object(InMemoryCollector,'__call__',side_effect=RuntimeError('PRIVATE_SECRET')):
            result=self.execute()
        self.assertEqual(result.outcome,'collector_failed');self.assertTrue(result.callback_executed)
        self.assertNotIn('PRIVATE_SECRET',result.model_dump_json())

    def test_arbitrary_objects_are_not_serialized_or_called(self):
        fake=Mock();data=fixture();data['request']=fake
        self.assertDenied(data);fake.model_dump.assert_not_called()

    def test_entire_preview_is_offline_and_contains_no_real_authorization(self):
        with patch('requests.Session',side_effect=AssertionError('network client')), \
             patch('sqlite3.connect',side_effect=AssertionError('database')), \
             patch('socket.create_connection',side_effect=AssertionError('network')), \
             patch('builtins.open',side_effect=AssertionError('file read')), \
             patch('pathlib.Path.read_text',side_effect=AssertionError('file read')), \
             patch('pathlib.Path.read_bytes',side_effect=AssertionError('file read')):
            for scenario in SCENARIOS:
                report=preview(scenario)
                self.assertFalse(report['operational_authorization'])
                self.assertFalse(report['real_data_eligible'])

    def test_cli_deterministic_and_no_external_input_options(self):
        outputs=[]
        for _ in range(2):
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(['--scenario','all','--json']),0)
            outputs.append(out.getvalue())
        self.assertEqual(outputs[0],outputs[1]);self.assertEqual(len(json.loads(outputs[0])),len(SCENARIOS))

    def test_recurring_stays_disabled_even_if_local_manifest_lists_it(self):
        data=fixture();data['request']['operation']='recurring_snapshot'
        data['context']['permitted_operations'].append('recurring_snapshot')
        self.assertDenied(data)

    def test_duplicate_operation_claims_are_denied(self):
        data=fixture();data['context']['permitted_operations']*=2
        self.assertDenied(data)
