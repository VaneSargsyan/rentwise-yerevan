"""Offline reference audit tests; mutations only touch synthetic temporary files."""
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from backend.app.datasets import reference_audit as audit
from backend.app.datasets.geography import load_references
from backend.tests.test_phase2_geography import bundle
from scripts.audit_geographic_references import main

DAY = '2026-11-13'


class TestReferenceAudit(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'references.json'
        self.audit_path = self.path.with_suffix('.audit.json')
        self.bundle = bundle()
        self.manifest = dict(audit_schema_version=1, audited_on=DAY, reference_sha256='',
            baseline_geometry_sha256=audit.fingerprint({k:self.bundle[k] for k in ('metro','universities','city_center')}),
            coverage_change='none', records=[], limitations=['Synthetic audit only.'])
        for category, rows in [('metro',self.bundle['metro']), ('universities',self.bundle['universities']), ('city_center',[self.bundle['city_center']])]:
            for point in rows:
                self.manifest['records'].append(dict(id=point['id'], category=category, point_sha256=audit.fingerprint(point),
                    original_local_source='synthetic fixture', original_acquired_on=None,
                    audit_evidence_acquired_on=DAY, identity_status='unverified', coordinate_status='unverified',
                    verified_on=None, verification_evidence=None, limitations=['Not externally verified.'],
                    sources=[dict(url='https://example.invalid/synthetic', kind='originating_osm', accessed_on=DAY,
                        access_method='web_tool_representation', access_result='unavailable', source_published_on=None,
                        summary='Synthetic inaccessible source.', coordinates=None)]))
        self.write()

    def write(self, *, rebind=True):
        self.path.write_text(json.dumps(self.bundle, ensure_ascii=False))
        if rebind:
            import hashlib
            self.manifest['reference_sha256'] = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.audit_path.write_text(json.dumps(self.manifest, ensure_ascii=False))

    def report(self):
        return audit.audit_references(self.path, self.audit_path)

    def test_complete_unknown_dates_unverified_and_read_only(self):
        before = (self.path.read_bytes(), self.audit_path.read_bytes())
        report = self.report()
        self.assertEqual(report['integrity'], 'passed')
        self.assertEqual(report['active_coordinate_status_counts'], {'unverified':3})
        self.assertFalse(report['coordinate_verification_complete'])
        self.assertFalse(report['database_accessed'])
        self.assertFalse(report['network_accessed'])
        self.assertEqual(before, (self.path.read_bytes(), self.audit_path.read_bytes()))
        self.assertEqual(report, self.report())
        self.assertTrue(all(row['original_acquired_on'] is None for row in report['records']))

    def test_checked_in_reference_inventory_and_manifest(self):
        # Read repository artifacts only; no network/database or source mutation.
        report = audit.audit_references()
        self.assertEqual(report['integrity'], 'passed')
        self.assertEqual(report['active_counts'], {'metro':10,'universities':23,'city_center':1})
        self.assertEqual(report['candidate_counts']['universities'], 26)
        self.assertEqual(report['active_coordinate_status_counts'], {'unverified':34})
        self.assertEqual(report['active_identity_status_counts'], {'confirmed':12,'unverified':22})
        self.assertEqual(len(report['records']), 37)
        self.assertEqual(report['duplicate_locations'], [])
        self.assertEqual(len(report['duplicate_names']), 1)
        self.assertEqual(report['coverage_change'], 'none')

    def test_point_and_reference_fingerprints_detect_drift(self):
        self.bundle['metro'][0]['latitude'] += .001
        self.write(rebind=False)
        report = self.report()
        self.assertEqual(report['integrity'], 'failed')
        self.assertIn('reference_fingerprint_mismatch', report['errors'])
        self.assertIn('invalid_provenance', report['errors'])
        self.assertIn('unreviewed_geometry_or_coverage_change', report['errors'])

    def test_missing_duplicate_and_orphan_provenance(self):
        self.manifest['records'].append(copy.deepcopy(self.manifest['records'][0]))
        self.manifest['records'][1]['id']='local:orphan'
        self.write()
        errors = self.report()['errors']
        self.assertIn('missing_or_duplicate_provenance', errors)
        self.assertIn('orphan_provenance', errors)

    def test_metadata_completeness_and_dates(self):
        original=copy.deepcopy(self.manifest)
        for mutation in (lambda r:r.pop('original_acquired_on'),
                         lambda r:r.update(audit_evidence_acquired_on='2026-11-14'),
                         lambda r:r.update(original_acquired_on='not a date'),
                         lambda r:r.update(limitations=[]),
                         lambda r:r['sources'][0].pop('accessed_on'),
                         lambda r:r['sources'][0].update(accessed_on='2026-11-14'),
                         lambda r:r['sources'][0].update(url='file:///private/source'),
                         lambda r:r['sources'][0].update(source_published_on='2026-11-14')):
            self.manifest=copy.deepcopy(original)
            mutation(self.manifest['records'][0])
            self.write()
            self.assertEqual(self.report()['integrity'], 'failed')

    def test_name_confirmation_is_not_coordinate_verification(self):
        row=self.manifest['records'][0]
        row['identity_status']='confirmed'
        row['sources'][0]['access_result']='identity_only'
        self.write()
        self.assertEqual(self.report()['integrity'],'passed')
        row['coordinate_status']='independently_verified'
        row['verified_on']=DAY
        self.write()
        self.assertEqual(self.report()['integrity'],'failed')

    def test_verified_requires_exact_independent_evidence(self):
        row=self.manifest['records'][0]
        row.update(coordinate_status='independently_verified', verified_on=DAY,
            verification_evidence=dict(source_index=0,method='independent_exact_numeric_match'))
        source=row['sources'][0]
        source.update(kind='operator',access_result='exact_coordinate_match',coordinates={'latitude':40.2,'longitude':44.5})
        self.write()
        self.assertEqual(self.report()['active_coordinate_status_counts']['independently_verified'],1)
        source['kind']='osm_derivative'
        self.write()
        self.assertEqual(self.report()['integrity'],'failed')
        source['kind']='operator'
        source['coordinates']['latitude']=40.21
        self.write()
        self.assertEqual(self.report()['integrity'],'failed')

    def test_invalid_coordinates_and_duplicates(self):
        self.bundle['universities'].append(copy.deepcopy(self.bundle['universities'][0]))
        self.bundle['metro'][0]['latitude']=44.5
        self.bundle['metro'][0]['longitude']=40.2
        self.write()
        report=self.report()
        self.assertEqual(report['integrity'],'failed')
        self.assertIn('invalid_or_conflicting_points',report['errors'])
        self.assertIn('duplicate_point_id',report['errors'])
        self.assertTrue(report['duplicate_locations'])

    def test_comparison_is_not_verification(self):
        source=self.manifest['records'][0]['sources'][0]
        source.update(access_result='coordinate_comparison',kind='osm_derivative',coordinates={'latitude':40.21,'longitude':44.5})
        self.write()
        report=self.report()
        self.assertEqual(report['integrity'],'passed')
        point=next(row for row in report['records'] if row['category']=='metro')
        self.assertEqual(point['coordinate_status'],'unverified')
        self.assertAlmostEqual(point['comparisons'][0]['separation_km'],1.111949,places=6)

    def test_existing_pipeline_compatibility(self):
        before,_=load_references(self.path)
        self.bundle['provenance']['audit_manifest']='synthetic.audit.json'
        self.write()
        after,_=load_references(self.path)
        self.assertEqual(before,after)

    def test_cli_report_only_and_error_status(self):
        args=['--references',str(self.path),'--audit',str(self.audit_path)]
        output=io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(args),0)
        self.assertEqual(json.loads(output.getvalue()),self.report())
        self.manifest['records'].pop()
        self.write()
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(args),2)

    def test_no_database_or_network_access(self):
        with patch('sqlite3.connect',side_effect=AssertionError('No SQLite')), patch('socket.create_connection',side_effect=AssertionError('No network')):
            self.assertEqual(self.report()['integrity'],'passed')


if __name__=='__main__':
    unittest.main()
