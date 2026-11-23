"""Only invented manifests and metadata callbacks; no operational integrations."""
from copy import deepcopy
from contextlib import redirect_stdout
from dataclasses import FrozenInstanceError
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock,patch

from backend.app.governance.enforcement import (EnforcementBoundary,SyntheticCallback,evaluate_enforcement,OPERATIONS)
from backend.app.governance.enforcement_contracts import AuthorizationDecision
from backend.app.governance.synthetic_enforcement import fixture,demo_callback,revocation_demo,SCENARIOS
from backend.app.governance.synthetic_readiness import fixture as ready_fixture
from backend.app.governance.readiness import manifest_sha256
from scripts.preview_permission_enforcement import main


class TestPermissionEnforcement(unittest.TestCase):
    def decision(self,data=None):
        data=fixture() if data is None else data
        return evaluate_enforcement(**data)

    def execute(self,data=None,callback=None,boundary=None,method='serving'):
        data=fixture() if data is None else data
        boundary=EnforcementBoundary() if boundary is None else boundary
        return getattr(boundary,method)(callback=SyntheticCallback(demo_callback) if callback is None else callback,**data)

    def test_complete_strict_decision_contract(self):
        decision=self.decision()
        self.assertEqual(decision.decision,'allow')
        self.assertEqual(decision.source,'synthetic')
        self.assertEqual(decision.source_identity,'synthetic-source-1')
        self.assertEqual(decision.operation,'serving')
        self.assertEqual(decision.purpose,'public_prediction_serving')
        self.assertEqual(decision.grant_id,'synthetic-grant-1')
        self.assertEqual(decision.grant_revision,1)
        self.assertEqual(decision.grant_revision_kind,'manifest_revision')
        self.assertEqual(decision.manifest_revision,1)
        self.assertEqual(len(decision.members),2)
        self.assertEqual(len(decision.input_sha256),64)
        self.assertEqual(len(decision.grant_sha256),64)
        self.assertLessEqual(decision.valid_from,decision.evaluated_at)
        self.assertGreater(decision.valid_until,decision.evaluated_at)
        self.assertTrue(any(d.kind=='model' and d.version=='synthetic-research-1.0.0' for d in decision.dependencies))
        AuthorizationDecision.model_validate(decision.model_dump())

    def test_all_synthetic_wrappers_and_purpose_mappings(self):
        for operation,purpose in OPERATIONS.items():
            result=self.execute(fixture(operation=operation),method=operation)
            self.assertEqual(result.report['outcome'],'executed',result.report)
            self.assertEqual(result.report['decision']['purpose'],purpose)
            self.assertTrue(result.report['callback_executed'])
            self.assertEqual(result.report['result']['processed_count'],0 if operation in ('collection','ingestion','public_api_collection') else 2)

    def test_all_blocked_scenarios_never_invoke_callbacks(self):
        for scenario in SCENARIOS:
            if scenario=='allowed':continue
            spy=Mock(side_effect=AssertionError('must not execute'))
            execution=self.execute(fixture(scenario),SyntheticCallback(spy))
            self.assertEqual(execution.report['decision']['decision'],'deny',scenario)
            self.assertFalse(execution.report['callback_executed'])
            self.assertIsNone(execution.report['result'])
            self.assertIsNone(execution.receipt)
            spy.assert_not_called()

    def test_unknown_operations_purposes_sources_and_raw_fields(self):
        for field,value in [('operation','unknown-private-operation'),('purpose','unknown-private-purpose'),('source','wse'),
                            ('owner_phone','private-phone'),('grant_revision',True),('input_kind','real')]:
            data=fixture();data['request'][field]=value
            execution=self.execute(data)
            self.assertEqual(execution.report['decision']['decision'],'deny')
            self.assertFalse(execution.report['callback_executed'])
            self.assertNotIn('private-',json.dumps(execution.report))

    def test_existing_presentation_scope_is_not_public_serving(self):
        data=fixture();data['request']['purpose']='educational_presentation'
        decision=self.decision(data)
        self.assertEqual(decision.decision,'deny')
        self.assertIn('operation_purpose_mismatch',decision.reason_codes)
        self.assertFalse(decision.operational_authorization)

    def test_general_permission_does_not_supply_other_purposes(self):
        for purpose in ('public_prediction_serving','ml_training','statistical_analysis','local_analytical_storage','public_api_collection'):
            data=fixture();data['manifest']['permissions'][0]['uses'].remove(purpose)
            self.assertEqual(self.decision(data).decision,'deny')

    def test_bound_source_and_evidence_identity(self):
        for field,value in [('manifest_id','synthetic-other-manifest'),('evidence_id','synthetic-other-evidence'),
                            ('source_identity','synthetic-other-source')]:
            data=fixture();data['source_binding'][field]=value
            self.assertEqual(self.decision(data).decision,'deny')
        data=fixture();data['manifest']['evidence']=[]
        self.assertEqual(self.decision(data).decision,'deny')

    def test_revision_and_manifest_history_checked(self):
        data=fixture();data['request']['grant_revision']=2
        self.assertIn('grant_revision_mismatch',self.decision(data).reason_codes)
        data=fixture('invalid_history')
        self.assertIn('history_predecessor_required',self.decision(data).reason_codes)
        original=fixture();data=fixture()
        data['manifest'].update(revision=2,previous_sha256=manifest_sha256(original['manifest']))
        data['manifest']['observations'][0]['current_material_sha256']='b'*64
        data['previous_manifest']=original['manifest'];data['request']['grant_revision']=2
        self.assertIn('append_only_history_changed',self.decision(data).reason_codes)

    def test_run_identity_completion_and_timestamp_checks(self):
        for field,value in [('status','incomplete'),('completed_at','2026-11-11T00:00:00Z'),('source','wse')]:
            data=fixture(operation='collection');data['manifest']['runs'][0][field]=value
            result=self.execute(data,method='collection')
            self.assertEqual(result.report['decision']['decision'],'deny')
            self.assertFalse(result.report['callback_executed'])

    def test_exact_membership_no_subsets_duplicates_or_cross_runs(self):
        for change in ('subset','duplicate','cross_run','wrong_verification'):
            data=fixture()
            if change=='subset':data['request']['members'].pop()
            elif change=='duplicate':data['request']['members'].append(deepcopy(data['request']['members'][0]))
            elif change=='cross_run':data['request']['members'][0]['run_id']='synthetic-other-run'
            else:data['request']['members'][0]['verification_id']='synthetic-other-verification'
            self.assertEqual(self.decision(data).decision,'deny')

    def test_collection_callbacks_cannot_receive_observation_payload(self):
        data=fixture(operation='collection')
        data['request']['members']=fixture()['request']['members']
        self.assertIn('collection_cannot_accept_observation_payloads',self.decision(data).reason_codes)

    def test_unverified_and_revoked_observations_and_stale_decisions(self):
        for field,value in [('outcome','failed'),('checks_passed',False),('valid_until','2026-11-09T00:00:00Z')]:
            data=fixture();data['manifest']['verifications'][0][field]=value
            self.assertEqual(self.decision(data).decision,'deny')
        self.assertIn('observation_revoked',self.decision(fixture('revoked_observation')).reason_codes)
        for operation in ('storage','analysis','training','serving'):
            for adverse in ('revoked','stale'):
                data=fixture(operation=operation)
                if adverse=='revoked':
                    data['manifest']['observation_events']=ready_fixture('revoked_observation')['observation_events']
                else:data['manifest']['verifications'][0]['valid_until']='2026-11-09T00:00:00Z'
                spy=Mock()
                result=self.execute(data,SyntheticCallback(spy),method=operation)
                self.assertEqual(result.report['decision']['decision'],'deny')
                spy.assert_not_called()

    def test_geographic_approval_cannot_replace_source_permission(self):
        data=fixture();data['manifest']['permissions']=[]
        self.assertEqual(self.decision(data).decision,'deny')
        data=fixture();data['manifest']['references'][0].update(coordinate_status='unverified',verified_at=None)
        self.assertEqual(self.decision(data).decision,'deny')

    def test_wrapper_operation_mismatch_is_denied(self):
        spy=Mock()
        result=self.execute(fixture(operation='storage'),SyntheticCallback(spy),method='training')
        self.assertIn('operation_boundary_mismatch',result.report['reason_codes'])
        spy.assert_not_called()

    def test_evaluator_exceptions_are_fail_closed_and_private(self):
        spy=Mock()
        with patch('backend.app.governance.enforcement.evaluate_readiness',side_effect=RuntimeError('private-path-owner')):
            result=self.execute(callback=SyntheticCallback(spy))
        self.assertIn('readiness_evaluation_failed',result.report['reason_codes'])
        self.assertFalse(result.report['callback_executed'])
        self.assertNotIn('private-path',json.dumps(result.report))
        spy.assert_not_called()
        with patch('backend.app.governance.enforcement.evaluate_enforcement',side_effect=RuntimeError('private-failure')):
            result=self.execute(callback=SyntheticCallback(spy))
        self.assertEqual(result.report['decision']['decision'],'deny')
        spy.assert_not_called()

    def test_callback_inputs_immutable_scoped_and_no_raw_records(self):
        seen=[]
        def callback(inputs):
            seen.append(inputs)
            self.assertIsInstance(inputs.members,tuple)
            self.assertFalse(hasattr(inputs,'manifest'))
            self.assertFalse(hasattr(inputs,'raw_records'))
            with self.assertRaises(FrozenInstanceError):inputs.run_id='synthetic-other-run'
            with self.assertRaises(Exception):inputs.members[0].observation_id='synthetic-other-observation'
            return demo_callback(inputs)
        result=self.execute(callback=SyntheticCallback(callback))
        self.assertEqual(result.report['outcome'],'executed')
        self.assertEqual([m.observation_id for m in seen[0].members],['synthetic-observation-1','synthetic-observation-2'])

    def test_unmarked_callbacks_never_called(self):
        callback=Mock()
        result=self.execute(callback=callback)
        self.assertIn('synthetic_callback_required',result.report['reason_codes'])
        self.assertFalse(result.report['callback_executed'])
        callback.assert_not_called()

    def test_callback_exceptions_and_unauthorized_results_sanitized(self):
        for callback,code in [(lambda inputs:(_ for _ in ()).throw(RuntimeError('private owner record')),'protected_callback_failed'),
                              (lambda inputs:dict(demo_callback(inputs),owner_name='private owner'),'protected_result_invalid'),
                              (lambda inputs:dict(demo_callback(inputs),observation_ids=['synthetic-unauthorized-observation']),'protected_result_invalid')]:
            result=self.execute(callback=SyntheticCallback(callback))
            self.assertIn(code,result.report['reason_codes'])
            self.assertTrue(result.report['callback_executed'])
            self.assertIsNone(result.report['result'])
            self.assertIsNone(result.receipt)
            self.assertNotIn('private owner',json.dumps(result.report))

    def test_valid_receipt_reuse_requires_fresh_evaluation_no_callback(self):
        data=fixture();boundary=EnforcementBoundary();spy=Mock(side_effect=demo_callback)
        first=self.execute(data,SyntheticCallback(spy),boundary)
        later=deepcopy(data);later['request']['evaluated_at']='2026-11-11T00:00:00Z'
        with patch('backend.app.governance.enforcement.evaluate_readiness',wraps=__import__('backend.app.governance.readiness',fromlist=['evaluate_readiness']).evaluate_readiness) as fresh:
            reuse=boundary.reuse(first.receipt,**later)
            fresh.assert_called_once()
        self.assertEqual(reuse.report['outcome'],'reused')
        self.assertFalse(reuse.report['callback_executed'])
        self.assertEqual(reuse.report['result'],first.report['result'])
        spy.assert_called_once()

    def test_expiration_blocks_receipt_and_future_reuse(self):
        data=fixture();boundary=EnforcementBoundary();first=self.execute(data,boundary=boundary)
        expired=deepcopy(data);expired['request']['evaluated_at']='2026-12-01T00:00:00Z'
        reuse=boundary.reuse(first.receipt,**expired)
        self.assertEqual(reuse.report['outcome'],'denied')
        self.assertIn('permission_expired',reuse.report['reason_codes'])
        self.assertIsNone(reuse.report['result'])
        self.assertIn('receipt_invalidated',boundary.reuse(first.receipt,**data).report['reason_codes'])

    def test_append_only_withdrawal_invalidates_old_result_and_fresh_operation(self):
        reports=revocation_demo()
        self.assertEqual(reports['before']['outcome'],'executed')
        self.assertEqual(reports['after_reuse']['outcome'],'denied')
        self.assertEqual(reports['after_fresh']['outcome'],'denied')
        self.assertIn('permission_withdrawn',reports['after_reuse']['reason_codes'])
        self.assertFalse(reports['after_fresh']['callback_executed'])

    def test_changed_dependencies_block_all_affected_receipts(self):
        for scenario in ('revoked_observation','stale_verification','hash_mismatch','changed_membership','changed_model'):
            data=fixture();boundary=EnforcementBoundary();first=self.execute(data,boundary=boundary)
            changed=fixture(scenario)
            reuse=boundary.reuse(first.receipt,**changed)
            self.assertEqual(reuse.report['outcome'],'denied')
            self.assertIsNone(reuse.report['result'])
            self.assertIn('receipt_invalidated',boundary.reuse(first.receipt,**data).report['reason_codes'])

    def test_manifest_rollback_and_conflicts_are_quarantined(self):
        data=fixture();boundary=EnforcementBoundary()
        first=self.execute(data,boundary=boundary);second=self.execute(data,boundary=boundary)
        conflict=deepcopy(data);conflict['manifest']['permissions'][0]['uses'].remove('public_prediction_serving')
        self.assertEqual(boundary.reuse(first.receipt,**conflict).report['outcome'],'denied')
        returned=boundary.reuse(second.receipt,**data)
        self.assertIn('manifest_conflict_requires_fresh_boundary',returned.report['reason_codes'])
        self.assertEqual(returned.report['outcome'],'denied')

    def test_input_operation_source_and_opaque_receipt_binding(self):
        data=fixture();boundary=EnforcementBoundary();first=self.execute(data,boundary=boundary)
        changed=deepcopy(data);changed['request']['id']='synthetic-another-request'
        self.assertIn('receipt_input_mismatch',boundary.reuse(first.receipt,**changed).report['reason_codes'])
        other=EnforcementBoundary()
        self.assertIn('unknown_receipt',other.reuse(first.receipt,**data).report['reason_codes'])
        self.assertIn('unknown_receipt',boundary.reuse(object(),**data).report['reason_codes'])

    def test_report_mutation_cannot_change_cached_result(self):
        data=fixture();boundary=EnforcementBoundary();first=self.execute(data,boundary=boundary)
        first.report['decision']['decision']='deny'
        first.report['result']['observation_ids']=['synthetic-unauthorized-observation']
        reused=boundary.reuse(first.receipt,**data)
        self.assertEqual(reused.report['outcome'],'reused')
        self.assertEqual(reused.report['result']['observation_ids'],['synthetic-observation-1','synthetic-observation-2'])

    def test_validity_interval_intersects_dependencies(self):
        data=fixture();data['manifest']['verifications'][0]['valid_until']='2026-11-12T00:00:00Z'
        decision=self.decision(data)
        self.assertEqual(decision.decision,'allow')
        self.assertEqual(decision.valid_until,'2026-11-12T00:00:00.000000+00:00')
        self.assertEqual(self.decision(fixture('expired')).decision,'deny')

    def test_determinism_order_immutability_and_disabled_flags(self):
        data=fixture();before=deepcopy(data);decision=self.decision(data)
        self.assertEqual(data,before)
        data['request']['members'].reverse();data['manifest']['observations'].reverse();data['manifest']['cohorts'][0]['members'].reverse()
        self.assertEqual(decision,self.decision(data))
        result=self.execute()
        for key in ('operational_authorization','real_data_eligible','coordinate_valuation_enabled'):
            self.assertIs(result.report[key],False)
            self.assertIs(result.report['decision'][key],False)
        self.assertIs(result.report['decision']['permission_evidence_authenticated'],False)
        json.dumps(result.report,allow_nan=False)

    def test_offline_callbacks_and_cli_have_no_unauthorized_io(self):
        with patch('builtins.open',side_effect=AssertionError('file')),patch('sqlite3.connect',side_effect=AssertionError('db')),\
             patch('socket.socket.connect',side_effect=AssertionError('network')),patch.object(Path,'open',side_effect=AssertionError('reference')),\
             patch.object(Path,'read_bytes',side_effect=AssertionError('artifact')),patch.object(Path,'read_text',side_effect=AssertionError('dataset')):
            for scenario in SCENARIOS:self.execute(fixture(scenario))
            revocation_demo()
            stream=io.StringIO()
            with redirect_stdout(stream):self.assertEqual(main(['--scenario','all']),0)
        self.assertIn('callback_executed=False',stream.getvalue())
        code='from backend.app.governance.synthetic_enforcement import fixture; import sys; assert not any(n.startswith(("sklearn","rdflib","backend.app.db","backend.app.datasets.geography","backend.app.analytics")) for n in sys.modules); print("isolated")'
        self.assertEqual(subprocess.check_output([sys.executable,'-B','-c',code]).strip(),b'isolated')

    def test_cli_decisions_and_invalidation_are_deterministic(self):
        outputs=[subprocess.check_output([sys.executable,'-B','scripts/preview_permission_enforcement.py','--json'],
                    env=dict(os.environ,PYTHONHASHSEED=seed)) for seed in ('1','42')]
        self.assertEqual(outputs[0],outputs[1])
        reports=json.loads(outputs[0])
        self.assertEqual(reports['allowed']['decision']['decision'],'allow')
        self.assertEqual(reports['withdrawn']['decision']['decision'],'deny')
        self.assertEqual(reports['revocation_demo']['after_reuse']['outcome'],'denied')
