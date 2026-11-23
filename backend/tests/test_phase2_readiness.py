"""Readiness reporting uses synthetic temporary databases and reference fixtures."""
import hashlib
import io
import json
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

from backend.tests import test_phase2_extraction as extraction_tests
from backend.tests import test_reference_audit as audit_tests
from backend.app.datasets import readiness
from backend.app.datasets.geography import geographic_dataset
from backend.app.db.permission_repository import manage_permission
from backend.app.db.observation_repository import manage_observation
from backend.tests.test_observation_verification import TIME
from scripts.report_phase2_readiness import main


class TestPhase2Readiness(unittest.TestCase):
    sql=extraction_tests.TestPhase2Extraction.sql
    dump=extraction_tests.TestPhase2Extraction.dump
    capture_now=extraction_tests.TestPhase2Extraction.capture_now

    def setUp(self):
        extraction_tests.TestPhase2Extraction.setUp(self)
        self.references=audit_tests.TestReferenceAudit()
        self.references.setUp()
        self.addCleanup(self.references.doCleanups)

    def report(self,**changes):
        return readiness.readiness_report(self.path,reference_path=self.references.path,
            audit_path=self.references.audit_path,**dict(self.extract_request,**changes))

    def enriched(self):
        return geographic_dataset(self.path,reference_path=self.references.path,**self.extract_request)

    def test_ready_for_preliminary_research_only(self):
        report=self.report()
        self.assertEqual(report['structural_integrity']['status'],'passed')
        self.assertEqual(report['technical_readiness']['status'],'ready_for_preliminary_research_with_limitations')
        self.assertEqual(report['external_coordinate_accuracy']['status'],'unverified')
        self.assertFalse(report['production_valuation_ready'])
        self.assertEqual(report['data_quality']['authorized_record_count'],1)
        self.assertEqual(report['data_quality']['numeric_fields']['floor']['valid'],1)
        self.assertEqual(report['data_quality']['districts_represented'],1)
        self.assertEqual(len(report['data_quality']['district_counts']),12)
        self.assertEqual(report['data_quality']['apartment_coordinates']['valid'],1)
        self.assertIn('geographic_reference_coordinates_not_independently_verified',report['limitations'])

    def test_all_34_default_coordinates_explicitly_unverified(self):
        report=readiness.readiness_report(self.path,**self.extract_request)
        accuracy=report['external_coordinate_accuracy']
        self.assertEqual(accuracy['active_reference_count'],34)
        self.assertEqual(accuracy['coordinate_status_counts'],{'unverified':34})
        self.assertEqual(set(accuracy['coordinate_status_by_id'].values()),{'unverified'})
        self.assertEqual(accuracy['identity_confirmation_counts'],{'confirmed':12,'unverified':22})
        self.assertFalse(accuracy['verification_complete'])

    def test_deterministic_report_and_no_writes(self):
        files=(self.path,self.references.path,self.references.audit_path)
        before=[hashlib.sha256(p.read_bytes()).hexdigest() for p in files]
        first=self.report()
        self.assertEqual(first,self.report())
        self.assertEqual(json.dumps(first,sort_keys=True,allow_nan=False),json.dumps(self.report(),sort_keys=True,allow_nan=False))
        self.assertEqual(before,[hashlib.sha256(p.read_bytes()).hexdigest() for p in files])
        self.assertFalse(first['database_modified'])
        self.assertFalse(first['csv_exported'])

    def test_empty_missing_authorization_and_wrong_scope(self):
        for change in (dict(authorization_id='missing'),dict(ingestion_run_id='wrong'),dict(purpose='ml_training'),
                       dict(noncommercial=False),dict(excludes_personal_data=False)):
            report=self.report(**change)
            self.assertEqual(report['data_quality']['authorized_record_count'],0)
            self.assertEqual(report['technical_readiness']['status'],'blocked')
            self.assertIn('empty_authorized_dataset',report['technical_readiness']['reason_codes'])
            self.assertEqual(report['data_quality']['numeric_fields']['area_sqm']['valid'],0)
            self.assertEqual(report['external_coordinate_accuracy']['active_reference_count'],3)

    def test_withdrawn_permission_blocks_report_readiness(self):
        manage_permission(self.path,'event',dict(id='withdraw',grant_id='g1',event_type='withdrawn',
            effective_at=TIME,recorded_at=TIME,actor='synthetic'),commit=True)
        report=self.report()
        self.assertEqual(report['technical_readiness']['status'],'blocked')
        self.assertIn('permission_withdrawn',report['technical_readiness']['reason_codes'])
        self.assertEqual(report['data_quality']['authorized_record_count'],0)

    def test_superseded_membership_and_material_change(self):
        manage_observation(self.path,'verify',dict(self.verify,id='v2',supersedes_id='v1'),commit=True)
        report=self.report()
        self.assertEqual(report['data_quality']['authorized_record_count'],0)
        self.assertEqual(report['exclusions']['reason_counts']['membership_not_currently_eligible'],1)
        self.sql('UPDATE listings SET area_sqm=65')
        report=self.report()
        self.assertIn('selected_run_incompatible',report['technical_readiness']['reason_codes'])

    def test_missing_coordinates_and_invalid_numbers_aggregate_only(self):
        frame,pipeline=self.enriched()
        frame['latitude']=None
        frame['rooms']='PRIVATE_SENTINEL'
        quality=readiness._quality(frame)
        self.assertEqual(quality['numeric_fields']['latitude']['missing_required'],1)
        self.assertEqual(quality['numeric_fields']['rooms']['invalid'],1)
        self.assertEqual(quality['apartment_coordinates']['missing'],1)
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(quality))
        pipeline['dataset_sha256']=readiness.dataset_digest(frame)
        with patch.object(readiness,'geographic_dataset',return_value=(frame,pipeline)):
            report=self.report()
        self.assertIn('invalid_or_missing_required_numeric_fields',report['technical_readiness']['reason_codes'])
        self.assertIn('missing_or_invalid_apartment_coordinates',report['technical_readiness']['reason_codes'])
        self.assertEqual(report['technical_readiness']['status'],'blocked')

    def test_numeric_ranges_floor_zero_and_optional_fx(self):
        frame,_=self.enriched()
        frame['floor']=0
        quality=readiness._quality(frame)
        self.assertEqual(quality['numeric_problem_count'],0)
        self.assertEqual(quality['numeric_fields']['fx_rate']['missing'],1)
        self.assertEqual(quality['numeric_fields']['fx_rate']['missing_required'],0)
        for field,value in [('area_sqm',-1),('rooms',1.5),('total_floors',0),('monthly_rent_amd',float('inf'))]:
            damaged=frame.copy()
            damaged[field]=value
            self.assertGreater(readiness._quality(damaged)['numeric_problem_count'],0)

    def test_missing_geographic_features_block_technical_readiness(self):
        frame,pipeline=self.enriched()
        frame['distance_to_nearest_metro_km']=None
        frame['geographic_reason_codes']='["metro_reference_unavailable"]'
        pipeline['dataset_sha256']=readiness.dataset_digest(frame)
        with patch.object(readiness,'geographic_dataset',return_value=(frame,pipeline)):
            report=self.report()
        self.assertEqual(report['data_quality']['geographic_feature_coverage']['distance_to_nearest_metro_km']['incomplete'],1)
        self.assertIn('incomplete_geographic_features',report['technical_readiness']['reason_codes'])

    def test_reference_integrity_separate_from_accuracy(self):
        self.references.manifest['records'].pop()
        self.references.write()
        report=self.report()
        self.assertEqual(report['structural_integrity']['status'],'failed')
        self.assertEqual(report['technical_readiness']['status'],'blocked')
        self.assertEqual(report['external_coordinate_accuracy']['status'],'unverified')
        self.assertFalse(report['production_valuation_ready'])

    def test_reference_fingerprint_mismatch(self):
        real=readiness.audit_references
        def mismatched(*args):
            report=real(*args)
            report['reference_sha256']='0'*64
            return report
        with patch.object(readiness,'audit_references',side_effect=mismatched):
            report=self.report()
        self.assertFalse(report['structural_integrity']['reference_fingerprint_matches_enrichment'])
        self.assertEqual(report['technical_readiness']['status'],'blocked')

    def test_reference_change_during_report_and_dataset_mismatch(self):
        real=readiness.audit_references
        def changing(*args):
            result=real(*args)
            self.references.audit_path.write_text(self.references.audit_path.read_text()+' ')
            return result
        with patch.object(readiness,'audit_references',side_effect=changing):
            report=self.report()
        self.assertFalse(report['structural_integrity']['audit_manifest_unchanged'])
        self.assertEqual(report['technical_readiness']['status'],'blocked')
        frame,pipeline=self.enriched()
        pipeline['dataset_sha256']='0'*64
        with patch.object(readiness,'geographic_dataset',return_value=(frame,pipeline)):
            report=self.report()
        self.assertFalse(report['structural_integrity']['dataset_fingerprint_and_count_match'])
        self.assertIn('dataset_report_mismatch',report['technical_readiness']['reason_codes'])

    def test_invalid_current_coordinates_excluded_upstream(self):
        self.sql('UPDATE listings SET latitude=91')
        report=self.report()
        self.assertEqual(report['data_quality']['authorized_record_count'],0)
        self.assertEqual(report['technical_readiness']['status'],'blocked')
        self.assertTrue(report['exclusions']['upstream_invalid_field_values_not_inspected'])

    def test_privacy_and_cli_no_rows_or_paths(self):
        self.sql("UPDATE listings SET condition='PRIVATE_SENTINEL',source_url='https://example.invalid/PRIVATE_SENTINEL'")
        output=io.StringIO()
        real=readiness.readiness_report
        with patch('scripts.report_phase2_readiness.readiness_report',side_effect=lambda db,**req:real(db,reference_path=self.references.path,audit_path=self.references.audit_path,**req)):
            with redirect_stdout(output):
                result=main(['--db',str(self.path),'--run-id',self.run,'--authorization-id','build1',
                    '--purpose','statistical_analysis','--evaluated-at',self.request['evaluated_at'],
                    '--noncommercial','--exclude-personal-data'])
        self.assertEqual(result,0)
        text=output.getvalue()
        for value in ('PRIVATE_SENTINEL','private-evidence:','snapshot_json',str(self.path),'monthly_rent_amd": 200000'):
            self.assertNotIn(value,text)
        self.assertEqual(json.loads(text),self.report())

    def test_explicit_database_and_no_creation(self):
        with self.assertRaises(ValueError):
            readiness.readiness_report(None,**self.extract_request)
        path=self.path.parent/'missing.sqlite'
        with self.assertRaises(FileNotFoundError):
            readiness.readiness_report(path,**self.extract_request)
        self.assertFalse(path.exists())

    def test_unknown_columns_refused_and_district_text_not_exposed(self):
        frame,_=self.enriched()
        with self.assertRaises(ValueError):
            readiness._quality(frame.assign(phone='PRIVATE_SENTINEL'))
        frame['district']='PRIVATE_SENTINEL'
        quality=readiness._quality(frame)
        self.assertEqual(quality['unknown_district_count'],1)
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(quality))


if __name__=='__main__':
    unittest.main()
