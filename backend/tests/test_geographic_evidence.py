"""Offline invented evidence and approvals; no checked-in geography is read."""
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

from backend.app.governance.geographic_evidence import (evaluate_geographic_dataset,integrate_geographic_readiness,
    append_review,append_event,dependency_hashes,bundle_sha256,asset_content_sha256)
from backend.app.governance.geographic_evidence_contracts import EvidenceBundle
from backend.app.governance.synthetic_geographic_evidence import fixture,initial,EVALUATED_AT,REVIEW,SCENARIOS
from scripts.preview_geographic_evidence import main


class TestGeographicEvidence(unittest.TestCase):
    def data(self,scenario='approved'):
        return fixture(scenario)

    def report(self,data=None,**kw):
        data=self.data() if data is None else data
        return evaluate_geographic_dataset(data['value'],data['requirements'],previous_bundle=data['previous_bundle'],
            **(dict(evaluated_at=EVALUATED_AT,purpose='public_prediction_serving')|kw))

    def integrated(self,data=None,**kw):
        return integrate_geographic_readiness(**(self.data() if data is None else data),**(dict(evaluated_at=EVALUATED_AT)|kw))

    def root(self):
        data=self.data()
        data['value'].update(revision=1,previous_sha256=None)
        data['previous_bundle']=None
        return data

    def test_complete_synthetic_workflow_and_separate_dimensions(self):
        report=self.report()
        self.assertEqual(report['state'],'approved')
        self.assertEqual(report['readiness_state'],'eligible')
        self.assertEqual(report['reason_codes'],[])
        self.assertEqual(report['expected_count'],5)
        for record in report['records']:
            self.assertTrue(record['evidence_complete'])
            self.assertEqual(record['source_authentication'],'synthetic_evidence_asserted')
            self.assertTrue(record['synthetic_independent_verification_passed'])
            self.assertTrue(record['license_authorized'])
            self.assertTrue(record['reviewer_approved'])
            self.assertFalse(record['operational_eligibility'])
        for flag in ('real_data_eligible','operational_authorization','coordinate_valuation_enabled','real_coordinates_verified'):
            self.assertIs(report[flag],False)

    def test_initial_evidence_never_automatically_approved(self):
        bundle,requirements,_=initial()
        report=evaluate_geographic_dataset(bundle,requirements,evaluated_at=EVALUATED_AT,purpose='public_prediction_serving')
        self.assertEqual(report['state'],'pending_review')
        self.assertTrue(all(not r['reviewer_approved'] for r in report['records']))
        updated=append_review(bundle,review_id='synthetic-explicit-review',asset_id=bundle['assets'][0]['id'],
            reviewer_id='synthetic-explicit-reviewer',decision='approved',purpose='public_prediction_serving',decided_at=REVIEW)
        self.assertEqual(len(bundle['reviews']),0)
        self.assertEqual(len(updated.reviews),1)
        self.assertEqual(updated.revision,2)
        self.assertEqual(updated.previous_sha256,bundle_sha256(bundle))

    def test_missing_source_and_authority_looking_url_is_not_proof(self):
        for field in ('identity_evidence_sha256','authority_evidence_sha256'):
            data=self.root()
            data['value']['assets'][2]['source'][field]=None
            data['value']['assets'][2]['source']['authoritative_url']='https://official-looking.example.invalid/authority'
            report=self.report(data)
            self.assertNotEqual(report['state'],'approved')
            self.assertIn('missing_source_identity_or_authority_evidence',report['reason_codes'])
        self.assertEqual(self.report(self.data('missing_source'))['state'],'pending_evidence')

    def test_missing_license_and_evidence(self):
        self.assertIn('missing_license_evidence',self.report(self.data('missing_license'))['reason_codes'])
        data=self.root()
        data['value']['assets'][2]['license']['evidence_sha256']=None
        self.assertEqual(self.report(data)['state'],'pending_evidence')

    def test_invalid_coordinates_crs_and_semantics(self):
        for changes in (dict(coordinate={'latitude':91.,'longitude':20.}),dict(coordinate={'latitude':float('nan'),'longitude':20.}),
                        dict(coordinate={'latitude':True,'longitude':20.}),dict(crs='EPSG:3857'),dict(semantics='project_defined_center')):
            data=self.root()
            data['value']['assets'][2].update(changes)
            self.assertEqual(self.report(data)['state'],'rejected')
        data=self.root()
        data['value']['assets'][2]['coordinate']['longitude']=21.
        self.assertIn('content_hash_mismatch',self.report(data)['reason_codes'])

    def test_independent_coordinate_comparison_must_match(self):
        data=self.root()
        data['value']['verifications'][2]['coordinate']['latitude']=10.6
        self.assertIn('independent_coordinate_mismatch',self.report(data)['reason_codes'])
        data=self.root();data['value']['verifications'][2]['crs']='EPSG:3857'
        self.assertIn('independent_crs_or_axis_mismatch',self.report(data)['reason_codes'])
        data=self.root()
        data['value']['verifications'][2]['independence_evidence_sha256']=None
        self.assertIn('missing_independent_source_evidence',self.report(data)['reason_codes'])

    def test_source_and_reviewer_independence(self):
        for key,value in [('authority_id','synthetic-authority-primary-3')]:
            data=self.root()
            data['value']['verifications'][2]['source'][key]=value
            self.assertIn('independent_verification_not_independent',self.report(data)['reason_codes'])
        bundle,_,_=initial()
        with self.assertRaises(ValueError):
            append_review(bundle,review_id='synthetic-review',asset_id=bundle['assets'][0]['id'],reviewer_id='synthetic-independent-reviewer',
                          decision='approved',purpose='public_prediction_serving',decided_at=REVIEW)

    def test_unsupported_administrative_boundary(self):
        data=self.root()
        data['value']['assets'][0]['boundary']['districts'][0]['id']='synthetic-wrong-district'
        self.assertIn('unsupported_administrative_boundary',self.report(data)['reason_codes'])
        data=self.root()
        data['value']['assets'][0]['boundary']['districts'][0]['components'][0]['exterior']['vertices'].pop()
        self.assertEqual(self.report(data)['state'],'rejected')

    def test_boundary_independent_comparison_and_version_hash(self):
        data=self.root()
        data['value']['verifications'][0]['boundary']['version']='2.0.0'
        self.assertIn('independent_boundary_mismatch',self.report(data)['reason_codes'])
        for field,value in [('dataset_version','2.0.0'),('content_sha256','b'*64),('record_version','2.0.0')]:
            data=self.root()
            data['value']['verifications'][2][field]=value
            self.assertIn('verification_version_or_hash_mismatch',self.report(data)['reason_codes'])

    def test_missing_stale_or_future_verification(self):
        self.assertEqual(self.report(self.data('unverified'))['state'],'pending_verification')
        report=self.report(self.data('stale_verification'))
        self.assertEqual(report['readiness_state'],'expired')
        data=self.root()
        data['value']['verifications'][2]['verified_at']='2026-11-11T00:00:00Z'
        self.assertIn('verification_missing_stale_or_future',self.report(data)['reason_codes'])
        data=self.root();data['value']['verifications'][2]['source']['retrieved_at']='2026-11-11T00:00:00Z'
        self.assertIn('independent_source_retrieval_after_verification',self.report(data)['reason_codes'])

    def test_missing_reviewer_approval_and_explicit_rejection(self):
        self.assertEqual(self.report(self.data('pending_review'))['state'],'pending_review')
        bundle,requirements,_=initial()
        updated=append_review(bundle,review_id='synthetic-rejection',asset_id=bundle['assets'][0]['id'],
            reviewer_id='synthetic-human-reviewer',decision='rejected',purpose='public_prediction_serving',decided_at=REVIEW)
        report=evaluate_geographic_dataset(updated,requirements,previous_bundle=bundle,evaluated_at=EVALUATED_AT,purpose='public_prediction_serving')
        self.assertEqual(report['state'],'rejected')
        self.assertIn('reviewer_rejected',report['reason_codes'])
        bundle['verifications']=[]
        rejected=append_review(bundle,review_id='synthetic-reject-incomplete',asset_id=bundle['assets'][0]['id'],
            reviewer_id='synthetic-human-reviewer',decision='rejected',purpose='public_prediction_serving',decided_at=REVIEW)
        self.assertIsNone(rejected.reviews[0].verification_id)

    def test_approval_refuses_incomplete_or_invalid_evidence(self):
        for field in ('source','license'):
            bundle,_,_=initial()
            bundle['assets'][0][field]=None
            with self.assertRaises(ValueError):
                append_review(bundle,review_id='synthetic-review',asset_id=bundle['assets'][0]['id'],reviewer_id='synthetic-human-reviewer',
                    decision='approved',purpose='public_prediction_serving',decided_at=REVIEW)

    def test_withdrawal_and_supersession_invalidate_dependencies(self):
        for scenario,state in [('withdrawn','withdrawn'),('superseded','superseded')]:
            report=self.report(self.data(scenario))
            self.assertEqual(report['state'],state)
            self.assertIn('evidence_'+state,report['reason_codes'])
        self.assertEqual(self.integrated(self.data('withdrawn'))['state'],'withdrawn')
        self.assertEqual(self.integrated(self.data('superseded'))['state'],'stale_dependency')

    def test_future_events_do_not_apply_and_known_effective_events_do(self):
        data=self.root()
        event=dict(id='synthetic-event',target_kind='asset',target_id=data['value']['assets'][2]['id'],event_type='withdrawn',
            effective_at='2026-11-11T00:00:00Z',recorded_at='2026-11-09T00:00:00Z',actor_id='synthetic-operator',replacement_id=None)
        data['value']['events']=[event]
        self.assertEqual(self.report(data)['state'],'approved')
        event['effective_at']='2026-11-09T00:00:00Z';event['recorded_at']='2026-11-11T00:00:00Z'
        self.assertEqual(self.report(data)['state'],'withdrawn')

    def test_append_only_history_rejects_rewrite_and_deletion(self):
        data=self.data('withdrawn')
        self.assertEqual(self.report(data)['state'],'withdrawn')
        data['value']['assets'][2]['source']['snapshot_sha256']='b'*64
        self.assertEqual(self.report(data)['reason_codes'],['append_only_history_changed'])
        data=self.data()
        data['value']['previous_sha256']='b'*64
        self.assertEqual(self.report(data)['reason_codes'],['invalid_history_link'])
        data=self.data();data['previous_bundle']=None
        self.assertEqual(self.report(data)['reason_codes'],['history_predecessor_required'])

    def test_invalid_events_and_duplicate_identity_conflicts(self):
        data=self.root();data['value']['assets'].append(deepcopy(data['value']['assets'][0]))
        self.assertEqual(self.report(data)['reason_codes'],['duplicate_record_identity'])
        data=self.root();conflict=deepcopy(data['value']['assets'][2]);conflict['id']='synthetic-other-asset'
        data['value']['assets'].append(conflict)
        self.assertIn('conflicting_active_reference_ids',self.report(data)['reason_codes'])
        data=self.root();data['value']['events']=[dict(id='synthetic-event',target_kind='asset',target_id='synthetic-absent',
            event_type='withdrawn',effective_at=REVIEW,recorded_at=REVIEW,actor_id='synthetic-actor',replacement_id=None)]
        self.assertEqual(self.report(data)['reason_codes'],['orphan_lifecycle_event'])

    def test_dataset_and_requirement_version_and_hash_mismatch(self):
        for field,value in [('dataset_version','2.0.0'),('record_version','2.0.0'),('content_sha256','b'*64)]:
            data=self.root();data['value']['assets'][2][field]=value
            self.assertIn('dataset_record_version_or_hash_mismatch',self.report(data)['reason_codes'])
        data=self.data();data['requirements']['reference_artifact']['sha256']='b'*64
        self.assertIn('dependency_reference_version_or_hash_mismatch',self.report(data)['reason_codes'])

    def test_missing_district_coverage_blocks_resolution_feature(self):
        report=self.report(self.data('missing_district'))
        self.assertIn('missing_required_reference',report['reason_codes'])
        feature=next(f for f in report['features'] if f['name']=='administrative_district')
        self.assertEqual(feature['state'],'blocked')
        self.assertEqual(feature['blocked_reference_ids'],['synthetic-district-alpha'])

    def test_university_coverage_comes_from_explicit_versioned_requirements(self):
        data=self.data()
        missing=deepcopy(data['requirements']['expected'][3])
        missing.update(reference_id='synthetic-university-beta',asset_id='synthetic-required-university-2')
        data['requirements']['expected'].append(missing)
        next(f for f in data['requirements']['features'] if f['name']=='nearest_university')['reference_ids'].append(missing['reference_id'])
        report=self.report(data)
        self.assertEqual(report['expected_count'],6)
        self.assertIn('missing_required_reference',report['reason_codes'])
        feature=next(f for f in report['features'] if f['name']=='nearest_university')
        self.assertIn(missing['reference_id'],feature['blocked_reference_ids'])
        self.assertEqual(self.report()['expected_count'],5) # No global university quota.

    def test_license_purpose_and_expiry_are_independent_of_review(self):
        self.assertIn('license_purpose_incompatible',self.report(self.data('license_incompatible'))['reason_codes'])
        data=self.root();data['value']['assets'][2]['license']['expires_at']=EVALUATED_AT
        self.assertEqual(self.report(data)['readiness_state'],'expired')
        self.assertIn('requirement_purpose_mismatch',self.report(purpose='ml_training')['reason_codes'])

    def test_dataset_feature_scope_requires_complete_explicit_ids(self):
        data=self.data();data['requirements']['features'][0]['reference_ids'].pop()
        self.assertEqual(self.report(data)['reason_codes'],['incompatible_feature_coverage'])
        data=self.data();data['requirements']['features'].append(deepcopy(data['requirements']['features'][0]))
        self.assertEqual(self.report(data)['reason_codes'],['duplicate_feature_requirement'])

    def test_adapter_preserves_readiness_checks_and_disables_real_use(self):
        report=self.integrated()
        self.assertEqual(report['state'],'eligible')
        self.assertEqual(report['dependency_state'],'eligible')
        for flag in ('real_data_eligible','operational_authorization','coordinate_valuation_enabled','real_coordinates_verified'):
            self.assertIs(report[flag],False)
        data=self.data();data['readiness_manifest']['permissions'][0]['expires_at']='2026-11-09T00:00:00Z'
        self.assertEqual(self.integrated(data)['state'],'expired')
        data=self.data();data['readiness_manifest']['boundaries'][0]['sha256']='b'*64
        self.assertEqual(self.integrated(data)['state'],'stale_dependency')

    def test_approval_chronology_cannot_postdate_training_dependencies(self):
        data=self.data();data['readiness_manifest']['boundaries'][0]['verified_at']='2026-11-01T00:00:00Z'
        self.assertIn('geographic_approval_chronology_mismatch',self.integrated(data)['reason_codes'])

    def test_input_immutability_and_deterministic_order(self):
        data=self.data();before=deepcopy(data)
        report=self.integrated(data)
        self.assertEqual(data,before)
        for name in ('assets','verifications','reviews','events'):data['value'][name].reverse()
        data['requirements']['expected'].reverse();data['requirements']['features'].reverse()
        for feature in data['requirements']['features']:feature['reference_ids'].reverse()
        self.assertEqual(report,self.integrated(data))
        json.dumps(report,allow_nan=False)

    def test_unknown_schema_and_private_values_sanitized(self):
        for field,value in [('schema_version','2.0.0'),('input_kind','real'),('phone','private-contact')]:
            data=self.root();data['value'][field]=value
            report=self.report(data)
            self.assertEqual(report['state'],'rejected')
            self.assertNotIn('private-contact',json.dumps(report))
        data=self.root();data['value']['assets'][2]['source']['authoritative_url']='https://private@example.invalid/x'
        self.assertEqual(self.report(data)['state'],'rejected')

    def test_frozen_records_revalidate_nested_mutation(self):
        data=self.data();bundle=EvidenceBundle.model_validate(data['value'])
        bundle.assets.clear();data['value']=bundle
        self.assertEqual(self.report(data)['state'],'rejected')

    def test_offline_io_guards_and_no_data_dependency_imports(self):
        with patch('builtins.open',side_effect=AssertionError('file')),patch('sqlite3.connect',side_effect=AssertionError('db')),\
             patch('socket.socket.connect',side_effect=AssertionError('network')),patch.object(Path,'open',side_effect=AssertionError('reference')),\
             patch.object(Path,'read_text',side_effect=AssertionError('reference')),patch.object(Path,'read_bytes',side_effect=AssertionError('artifact')):
            for scenario in SCENARIOS:self.integrated(self.data(scenario))
            stream=io.StringIO()
            with redirect_stdout(stream):self.assertEqual(main(['--scenario','all']),0)
        self.assertIn('coordinate_valuation_enabled=false',stream.getvalue())
        code='from backend.app.governance.synthetic_geographic_evidence import fixture; import sys; assert not any(n.startswith(("sklearn","rdflib","backend.app.db","backend.app.datasets.geography")) for n in sys.modules); print("isolated")'
        self.assertEqual(subprocess.check_output([sys.executable,'-B','-c',code]).strip(),b'isolated')

    def test_cli_deterministic_approved_and_blocked_examples(self):
        outputs=[subprocess.check_output([sys.executable,'-B','scripts/preview_geographic_evidence.py','--json'],
                    env=dict(os.environ,PYTHONHASHSEED=seed)) for seed in ('1','42')]
        self.assertEqual(outputs[0],outputs[1])
        reports=json.loads(outputs[0])
        self.assertEqual(reports['approved']['geographic_report']['state'],'approved')
        self.assertEqual(reports['withdrawn']['state'],'withdrawn')
