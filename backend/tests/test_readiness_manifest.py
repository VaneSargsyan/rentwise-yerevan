"""Pure invented evidence only; no source data, coordinates, DBs or model artifacts."""
from copy import deepcopy
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import random
import subprocess
import sys
import unittest
from unittest.mock import patch

from backend.app.governance.readiness import evaluate_readiness,fingerprint,manifest_sha256,membership_sha256,USES
from backend.app.governance.readiness_manifest import Manifest
from backend.app.governance.synthetic_readiness import fixture,EVALUATED_AT,SCENARIOS
from scripts.preview_readiness_manifest import main


class TestReadinessManifest(unittest.TestCase):
    def evaluate(self,data=None,**changes):
        return evaluate_readiness(fixture() if data is None else data,**(dict(evaluated_at=EVALUATED_AT)|changes))

    def node(self,report,key):
        return next(n for n in report['dependencies'] if n['key']==key)

    def test_eligible_is_synthetic_consistency_not_operational_approval(self):
        report=self.evaluate()
        self.assertEqual(report['state'],'eligible')
        self.assertEqual(report['reason_codes'],[])
        for key in ('real_data_eligible','operational_authorization','real_coordinates_verified','models_loaded_or_trained'):
            self.assertIs(report[key],False)
        model=self.node(report,'model')
        self.assertEqual(model['state'],'eligible')
        self.assertIn('cohort',model['depends_on'])

    def test_all_demonstration_states(self):
        expected={'eligible':'eligible','missing_permission':'insufficient_evidence','expired':'expired',
            'withdrawn':'withdrawn','superseded':'stale_dependency','revoked_observation':'withdrawn',
            'stale_verification':'stale_dependency','unverified_geography':'unsupported_geography',
            'missing_boundary':'unsupported_geography','purpose_mismatch':'denied','invalid_model':'stale_dependency'}
        for scenario,state in expected.items():
            with self.subTest(scenario=scenario):
                self.assertEqual(self.evaluate(fixture(scenario))['state'],state)

    def test_missing_permission_evidence_fails_closed(self):
        data=fixture()
        data['evidence']=[r for r in data['evidence'] if r['kind']!='permission']
        report=self.evaluate(data)
        self.assertEqual(report['state'],'insufficient_evidence')
        self.assertIn('missing_permission_evidence',report['reason_codes'])

    def test_expiry_exclusive_and_observation_coverage_inclusive(self):
        data=fixture()
        data['permissions'][0]['expires_at']=EVALUATED_AT
        self.assertEqual(self.evaluate(data)['state'],'expired')
        data=fixture()
        observed=data['runs'][0]['observed_at']
        data['permissions'][0].update(coverage_start=observed,coverage_end=observed)
        self.assertEqual(self.evaluate(data)['state'],'eligible')
        data['permissions'][0]['coverage_end']='2026-11-01T23:59:59Z'
        self.assertIn('outside_observation_coverage',self.evaluate(data)['reason_codes'])

    def test_future_denied_and_ambiguous_permissions(self):
        for change,code in [(dict(effective_at='2026-11-11T00:00:00Z'),'permission_not_yet_effective'),
                            (dict(outcome='denied'),'permission_decision_denied')]:
            data=fixture()
            data['permissions'][0].update(change)
            self.assertNotEqual(self.evaluate(data)['state'],'eligible')
            self.assertIn(code,self.evaluate(data)['reason_codes'])
        data=fixture()
        duplicate=dict(data['permissions'][0],id='synthetic-grant-2')
        data['permissions'].append(duplicate)
        self.assertEqual(self.evaluate(data)['state'],'denied')
        self.assertIn('ambiguous_permission_grants',self.evaluate(data)['reason_codes'])

    def test_withdrawal_propagates_and_retains_records(self):
        data=fixture('withdrawn')
        before=deepcopy(data)
        report=self.evaluate(data)
        self.assertEqual(data,before)
        for key in ('observation:synthetic-observation-1','cohort','model'):
            self.assertEqual(self.node(report,key)['state'],'withdrawn')
        self.assertIn('permission_withdrawn',report['reason_codes'])

    def test_supersession_does_not_substitute_replacement_grant(self):
        data=fixture('superseded')
        data['permissions'][1]['effective_at']='2026-11-09T00:00:00Z'
        report=self.evaluate(data)
        self.assertNotEqual(report['state'],'eligible')
        self.assertIn('bound_permission_superseded',report['reason_codes'])
        self.assertIn('authorization_grant_not_current',report['reason_codes'])

    def test_distinct_purposes_never_imply_public_serving(self):
        data=fixture()
        data['permissions'][0]['uses'].remove('public_prediction_serving')
        self.assertEqual(self.evaluate(data,purpose='ml_training')['state'],'eligible')
        report=self.evaluate(data)
        self.assertEqual(report['state'],'insufficient_evidence')
        self.assertIn('missing_permission_for_public_prediction_serving',report['reason_codes'])
        for use in USES[:4]:
            changed=fixture()
            changed['permissions'][0]['uses'].remove(use)
            self.assertNotEqual(self.evaluate(changed)['state'],'eligible')
        self.assertNotEqual(self.evaluate(purpose='statistical_analysis')['state'],'eligible')
        self.assertEqual(self.evaluate(purpose='educational_presentation')['reason_codes'],['invalid_evaluation_context'])

    def test_feature_authorization_purpose_and_exact_pair(self):
        for key,value in [('purpose','statistical_analysis'),('run_id','synthetic-another-run'),('outcome','denied')]:
            data=fixture()
            data['authorizations'][0][key]=value
            self.assertEqual(self.evaluate(data)['state'],'denied')
        data=fixture()
        data['authorizations'][0]['members'][0]['verification_id']='synthetic-wrong-decision'
        self.assertIn('exact_authorization_membership_mismatch',self.evaluate(data)['reason_codes'])

    def test_hash_syntax_material_change_and_run_hash_binding(self):
        data=fixture()
        data['observations'][0]['material_sha256']='invalid-private-hash'
        report=self.evaluate(data)
        self.assertEqual(report['reason_codes'],['manifest_schema_invalid'])
        self.assertNotIn('private',json.dumps(report))
        for key in ('material_sha256','current_material_sha256'):
            data=fixture()
            data['observations'][0][key]='a'*64
            self.assertIn('observation_material_mismatch',self.evaluate(data)['reason_codes'])
        data=fixture()
        data['runs'][0]['accepted_members'][0]['material_sha256']='b'*64
        self.assertIn('observation_material_mismatch',self.evaluate(data)['reason_codes'])

    def test_cross_run_membership_and_source_substitution(self):
        for section,key,value in [('observations','run_id','synthetic-other-run'),
                                  ('verifications','run_id','synthetic-other-run'),
                                  ('observations','source_id','3')]:
            data=fixture()
            data[section][0][key]=value
            self.assertNotEqual(self.evaluate(data)['state'],'eligible')
        data=fixture()
        data['cohorts'][0]['members'][0]['run_id']='synthetic-other-run'
        self.assertNotEqual(self.evaluate(data)['state'],'eligible')

    def test_verification_staleness_failures_and_supersession(self):
        for changes in (dict(outcome='failed'),dict(checks_passed=False),dict(valid_until=EVALUATED_AT),
                        dict(decided_at='2026-11-11T00:00:00Z'),dict(material_sha256='b'*64)):
            data=fixture()
            data['verifications'][0].update(changes)
            self.assertNotEqual(self.evaluate(data)['state'],'eligible')
        data=fixture()
        data['verifications'].append(dict(data['verifications'][0],id='synthetic-new-verification',
            supersedes_id='synthetic-verification-1',outcome='failed',decided_at='2026-11-09T00:00:00Z'))
        self.assertIn('superseded_or_ambiguous_verification',self.evaluate(data)['reason_codes'])

    def test_revoked_observation_invalidates_cohort_and_model(self):
        report=self.evaluate(fixture('revoked_observation'))
        for key in ('cohort','model'):
            self.assertEqual(self.node(report,key)['state'],'withdrawn')
            self.assertIn('observation_revoked',self.node(report,key)['reason_codes'])
        self.assertEqual(report['operations']['public_api_collection']['state'],'eligible')

    def test_rejected_quarantined_and_duplicate_records(self):
        for outcome in ('rejected','quarantined'):
            data=fixture()
            data['observations'][0]['outcome']=outcome
            self.assertIn('rejected_or_quarantined_observation',self.evaluate(data)['reason_codes'])
        data=fixture()
        data['observations'].append(deepcopy(data['observations'][0]))
        self.assertEqual(self.evaluate(data)['reason_codes'],['ambiguous_dependency_identity'])
        data=fixture()
        data['cohorts'][0]['members'].append(deepcopy(data['cohorts'][0]['members'][0]))
        self.assertIn('duplicate_cohort_member',self.evaluate(data)['reason_codes'])

    def test_cohort_fingerprint_and_model_provenance(self):
        for section,key in [('cohorts','membership_sha256'),('models','dataset_sha256'),('models','cohort_membership_sha256')]:
            data=fixture()
            data[section][0][key]='b'*64
            self.assertEqual(self.evaluate(data)['state'],'stale_dependency')
        data=fixture()
        data['models'][0]['cohort_id']='synthetic-wrong-cohort'
        self.assertIn('model_cohort_or_purpose_mismatch',self.evaluate(data)['reason_codes'])

    def test_unverified_reference_or_boundary_cannot_value_coordinates(self):
        for section in ('references','boundaries'):
            data=fixture()
            data[section][0].update(coordinate_status='unverified',verified_at=None)
            report=self.evaluate(data)
            self.assertEqual(report['state'],'unsupported_geography')
        data=fixture()
        data['references'][0]['coordinate_status']='independently_verified'
        self.assertEqual(self.evaluate(data)['reason_codes'],['manifest_schema_invalid'])

    def test_geography_evidence_version_expiry_and_binding(self):
        for section,key,value in [('references','version','2.0.0'),('boundaries','sha256','b'*64),
                                  ('references','valid_until',EVALUATED_AT),
                                  ('references','verified_at','2026-11-05T00:00:00Z')]:
            data=fixture()
            data[section][0][key]=value
            self.assertNotEqual(self.evaluate(data)['state'],'eligible')
        data=fixture()
        data['evidence']=[r for r in data['evidence'] if r['kind']!='boundary']
        self.assertIn('missing_boundary_evidence',self.evaluate(data)['reason_codes'])

    def test_coordinate_request_cannot_bypass_geography(self):
        data=fixture()
        data['cohorts'][0]['geography']=None
        data['models'][0]['geography']=None
        self.assertEqual(self.evaluate(data)['state'],'unsupported_geography')
        self.assertEqual(self.evaluate(data,coordinate_based=False)['state'],'eligible')
        self.assertEqual(self.evaluate(fixture('unverified_geography'),coordinate_based=False)['state'],'unsupported_geography')

    def test_missing_nodes_and_empty_memberships(self):
        for field in ('runs','observations','verifications','authorizations','cohorts','models'):
            data=fixture()
            data[field]=[]
            self.assertNotEqual(self.evaluate(data)['state'],'eligible')
        data=fixture()
        data['cohorts'][0]['members']=[]
        data['cohorts'][0]['membership_sha256']=membership_sha256([])
        self.assertNotEqual(self.evaluate(data)['state'],'eligible')

    def test_append_only_revision_events_and_no_mutation(self):
        previous=fixture()
        current=fixture('withdrawn')
        current.update(revision=2,previous_sha256=manifest_sha256(previous))
        before=deepcopy(previous)
        report=self.evaluate(current,previous_manifest=previous)
        self.assertEqual(report['state'],'withdrawn')
        self.assertEqual(previous,before)
        current['observations'][0]['current_material_sha256']='b'*64
        self.assertEqual(self.evaluate(current,previous_manifest=previous)['reason_codes'],['append_only_history_changed'])
        current=fixture('withdrawn')
        current.update(revision=2,previous_sha256='b'*64)
        self.assertEqual(self.evaluate(current,previous_manifest=previous)['reason_codes'],['invalid_history_link'])
        self.assertEqual(self.evaluate(current)['reason_codes'],['history_predecessor_required'])

    def test_frozen_schema_versions_synthetic_and_privacy_boundaries(self):
        for key,value in [('schema_version','2.0.0'),('input_kind','real'),('contact','secret'),('id','real-id')]:
            data=fixture()
            data[key]=value
            self.assertEqual(self.evaluate(data)['reason_codes'],['manifest_schema_invalid'])
        for field in ('policy_version','noncommercial_only','excludes_personal_data'):
            data=fixture()
            data['permissions'][0][field]=True if field=='policy_version' else 1
            self.assertEqual(self.evaluate(data)['reason_codes'],['manifest_schema_invalid'])
        data=fixture()
        data['observations'][0]['description']='private-description'
        self.assertNotIn('private-description',json.dumps(self.evaluate(data)))
        manifest=Manifest.model_validate(fixture())
        self.assertEqual(self.evaluate(manifest)['state'],'eligible')
        # Nested container changes are revalidated at the evaluator boundary.
        manifest.permissions.clear()
        self.assertNotEqual(self.evaluate(manifest)['state'],'eligible')

    def test_deterministic_order_timezones_and_fingerprints(self):
        data=fixture()
        before=deepcopy(data)
        report=self.evaluate(data)
        rng=random.Random(42)
        for value in data.values():
            if isinstance(value,list):rng.shuffle(value)
        data['runs'][0]['accepted_members'].reverse()
        data['cohorts'][0]['members'].reverse()
        data['authorizations'][0]['members'].reverse()
        data['permissions'][0]['uses'].reverse()
        self.assertEqual(report,self.evaluate(data))
        self.assertEqual(report,self.evaluate(before,evaluated_at='2026-11-10T04:00:00+04:00'))
        json.dumps(report,allow_nan=False)

    def test_event_integrity_and_effective_times(self):
        data=fixture('withdrawn')
        data['permission_events'][0]['grant_id']='synthetic-missing-grant'
        self.assertEqual(self.evaluate(data)['reason_codes'],['invalid_permission_event'])
        data=fixture('withdrawn')
        data['permission_events'][0]['effective_at']='2026-11-11T00:00:00Z'
        self.assertEqual(self.evaluate(data)['state'],'eligible')
        data=fixture('withdrawn')
        data['permission_events'][0]['recorded_at']='2026-11-11T00:00:00Z'
        self.assertEqual(self.evaluate(data)['state'],'withdrawn') # All known effective events apply.

    def test_invalid_context_is_sanitized(self):
        for changes in (dict(evaluated_at='bad-private-date'),dict(purpose='unknown'),dict(cohort_id='private id'),dict(coordinate_based='true')):
            report=self.evaluate(**changes)
            self.assertEqual(report['reason_codes'],['invalid_evaluation_context'])
            self.assertNotIn('private',json.dumps(report))

    def test_no_io_no_models_and_cli(self):
        with patch('builtins.open',side_effect=AssertionError('file')),patch('sqlite3.connect',side_effect=AssertionError('db')),\
             patch('socket.socket.connect',side_effect=AssertionError('network')),patch.object(Path,'read_text',side_effect=AssertionError('reference')),\
             patch.object(Path,'read_bytes',side_effect=AssertionError('artifact')),patch.object(Path,'open',side_effect=AssertionError('file')):
            for scenario in SCENARIOS:self.evaluate(fixture(scenario))
            stream=io.StringIO()
            with redirect_stdout(stream):self.assertEqual(main(['--scenario','all']),0)
        self.assertIn('operational_authorization=false',stream.getvalue())
        self.assertIn('withdrawn: withdrawn',stream.getvalue())
        isolated='from backend.app.governance.synthetic_readiness import fixture; from backend.app.governance.readiness import evaluate_readiness; import sys; assert not any(k.startswith(("sklearn","rdflib","backend.app.analytics")) for k in sys.modules); print(evaluate_readiness(fixture(),evaluated_at="2026-11-10T00:00:00Z")["state"])'
        self.assertEqual(subprocess.check_output([sys.executable,'-B','-c',isolated]).strip(),b'eligible')
        output=subprocess.check_output([sys.executable,'-B','scripts/preview_readiness_manifest.py','--scenario','eligible','--json'])
        self.assertEqual(json.loads(output)['eligible']['state'],'eligible')
