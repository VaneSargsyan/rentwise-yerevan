"""Approval resolver tests use invented temporary CSVs, never WSE source data."""
from contextlib import redirect_stdout
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import socket
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from backend.app.ingestion import wse_file_approval as gate
from backend.tests.test_wse_aggregate_csv import metadata, HEADER, ROW
from scripts.inspect_approved_wse_csv import main

AT = '2026-11-21T12:00:00Z'


class WseFileApprovalTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='rentwise-exact-file-test-')
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name).resolve() / 'invented.csv'
        self.data = (HEADER + ROW).encode(); self.path.write_bytes(self.data)
        self.meta = metadata(self.data); self.meta['input_kind'] = 'real_aggregate'
        # Exercising the real-input contract with INVENTED bytes and approvals only.
        # This is not a real dataset, owner decision or successful real integration.
        self.approval = dict(approval_reference='invented-owner-instruction', owner_approved=True,
            approval_basis='explicit_owner_local_read_instruction', source_url=gate.CSV_URL,
            index_url=gate.adapter.SOURCE_URL, local_path=str(self.path),
            file_sha256=hashlib.sha256(self.data).hexdigest(), dataset_type='aggregate', dataset_version='invented-v1',
            publication_date='2026-11-02', publication_date_evidence='invented-publication-evidence',
            acquisition_receipt_reference='invented-receipt', license_id='CC-BY-4.0',
            license_url=gate.adapter.LICENSE_URL, license_evidence_url=gate.adapter.SOURCE_URL,
            attribution='WSE.AM Yerevan Rent and Sale Index, November 2026',
            purpose='aggregate_schema_validation', operation='local_csv_read_only_dry_run', read_only=True,
            approved_at='2026-11-21T11:00:00Z', valid_until='2026-11-21T13:00:00Z', withdrawn=False)

    def inspect(self, approval=None, **kwargs):
        return gate.inspect_approved_file(str(self.path), self.meta,
            self.approval if approval is None else approval, evaluated_at=AT, **kwargs)

    def test_approved_exact_file(self):
        r = self.inspect(); self.assertTrue(r['file_read']); self.assertTrue(r['file_hash_verified'])
        self.assertEqual(r['actual_header'], list(gate.adapter.HEADER))
        self.assertEqual(r['counts'], {'valid_for_preview': 1})
        self.assertFalse(r['import_executed']); self.assertEqual(r['operational_acquisition'], 'DENY')

    def test_wrong_file_bytes_hash(self):
        self.path.write_bytes(self.data + b'\n')
        r = self.inspect(); self.assertEqual(r['decision'], 'deny'); self.assertFalse(r['actual_headers_verified'])

    def test_wrong_hash_binding_before_read(self):
        self.approval['file_sha256'] = '0' * 64
        with patch.object(gate, '_read_exact', side_effect=AssertionError):
            self.assertIn('approval_binding_mismatch', self.inspect()['reason_codes'])

    def test_missing_approval_before_any_read(self):
        with patch.object(gate, '_read_exact', side_effect=AssertionError):
            r = gate.inspect_approved_file(str(self.path), self.meta, None, evaluated_at=AT)
        self.assertFalse(r['file_read']); self.assertIn('missing_owner_file_approval', r['reason_codes'])

    def test_expired_boundary(self):
        self.approval['valid_until'] = AT
        self.assertIn('expired_approval', self.inspect()['reason_codes'])

    def test_not_yet_valid(self):
        self.approval.update(approved_at='2026-11-21T12:30:00Z')
        self.assertIn('approval_not_yet_valid', self.inspect()['reason_codes'])

    def test_withdrawn(self):
        self.approval['withdrawn'] = True
        self.assertIn('withdrawn_approval', self.inspect()['reason_codes'])

    def test_path_mismatch(self):
        self.approval['local_path'] = str(self.path.parent / 'other.csv')
        self.assertIn('file_path_mismatch', self.inspect()['reason_codes'])

    def test_source_mismatch(self):
        self.approval['source_url'] = 'https://wse.am/listings'
        self.assertEqual(self.inspect()['decision'], 'deny')

    def test_no_operation_inheritance(self):
        for operation in ('download', 'import', 'ml_training', 'weekly_collection', 'public_presentation'):
            with patch.object(gate, '_read_exact', side_effect=AssertionError):
                self.assertIn('unauthorized_operation', self.inspect(operation=operation)['reason_codes'])

    def test_missing_owner_consent_or_evidence(self):
        for field in ('owner_approved', 'approval_basis', 'publication_date_evidence', 'acquisition_receipt_reference'):
            a = deepcopy(self.approval); del a[field]
            self.assertEqual(self.inspect(a)['decision'], 'deny')

    def test_false_owner_consent(self):
        self.approval['owner_approved'] = False
        self.assertEqual(self.inspect()['decision'], 'deny')

    def test_consent_requires_boolean_not_numeric_or_text(self):
        for field in ('owner_approved', 'read_only'):
            for value in (1, 1.0, 'true'):
                self.assertEqual(self.inspect(dict(self.approval, **{field: value}))['decision'], 'deny')

    def test_publication_and_version_mismatch(self):
        for key, value in (('publication_date', '2026-11-03'), ('dataset_version', 'other-v1'), ('publication_date_evidence', 'other-evidence')):
            a = dict(self.approval, **{key: value})
            self.assertIn('approval_binding_mismatch', self.inspect(a)['reason_codes'])

    def test_no_wildcards_relative_paths_or_protected_paths(self):
        for path in ('relative.csv', '/tmp/*.csv', '/tmp/../x.csv', '/tmp/staging/x.csv', '/tmp/x.csv/../x.csv'):
            self.assertEqual(self.inspect(dict(self.approval, local_path=path))['decision'], 'deny')

    def test_symlink_file_and_parent_rejected(self):
        alias = self.path.parent / 'alias.csv'; alias.symlink_to(self.path)
        a = dict(self.approval, local_path=str(alias))
        self.assertEqual(gate.inspect_approved_file(str(alias), self.meta, a, evaluated_at=AT)['decision'], 'deny')
        directory_alias = self.path.parent / 'alias-dir'; directory_alias.symlink_to(self.path.parent, target_is_directory=True)
        target = directory_alias / self.path.name; a['local_path'] = str(target)
        self.assertEqual(gate.inspect_approved_file(str(target), self.meta, a, evaluated_at=AT)['decision'], 'deny')

    def test_fresh_evaluation_no_cached_decision(self):
        self.assertEqual(self.inspect()['decision'], 'approved_local_read_only')
        self.approval['withdrawn'] = True
        self.assertEqual(self.inspect()['decision'], 'deny')
        self.approval['withdrawn'] = False
        r = gate.inspect_approved_file(str(self.path), self.meta, self.approval, evaluated_at='2026-11-21T14:00:00Z')
        self.assertEqual(r['decision'], 'deny')

    def test_no_network_or_database_mutation(self):
        with patch.object(socket, 'socket', side_effect=AssertionError), patch.object(sqlite3, 'connect', side_effect=AssertionError):
            self.inspect()
        self.assertEqual(self.path.read_bytes(), self.data)
        self.assertEqual([p.name for p in self.path.parent.iterdir()], ['invented.csv'])

    def test_deterministic_report_and_input_immutability(self):
        a, m = deepcopy(self.approval), deepcopy(self.meta)
        self.assertEqual(self.inspect(), self.inspect()); self.assertEqual(a, self.approval); self.assertEqual(m, self.meta)

    def test_unknown_schema_stops_mapping(self):
        data = b'unknown;headers\nPRIVATE_SENTINEL;123\n'
        self.path.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        self.meta['expected_file_sha256'] = digest; self.approval['file_sha256'] = digest
        r = self.inspect(); self.assertEqual(r['schema_status'], 'unsupported_source_schema')
        self.assertEqual(r['records'], []); self.assertNotIn('PRIVATE_SENTINEL', json.dumps(r))

    def test_quarantine_bad_district_currency_and_units(self):
        data = (HEADER + ROW.replace('Avan', 'unknown').replace(';AMD;', ';EUR;').replace('monthly', 'daily')).encode()
        self.path.write_bytes(data); digest = hashlib.sha256(data).hexdigest()
        self.meta['expected_file_sha256'] = digest; self.approval['file_sha256'] = digest
        r = self.inspect(); self.assertEqual(r['counts'], {'quarantined': 1})
        self.assertEqual(r['records'][0]['reason_codes'], ['currency_mismatch', 'invalid_district', 'invalid_rent_period'])

    def test_license_scope_and_dataset_type(self):
        for change in ({'license_id': 'unknown'}, {'dataset_type': 'listing'}, {'read_only': False}, {'purpose': 'ml_training'}):
            self.assertEqual(self.inspect(dict(self.approval, **change))['decision'], 'deny')

    def test_cli_missing_confirmation_reads_nothing(self):
        args = ['--input', str(self.path), '--approval', '/never.json', '--metadata', '/never2.json', '--evaluated-at', AT]
        out = io.StringIO()
        with patch('scripts.inspect_approved_wse_csv._document', side_effect=AssertionError), redirect_stdout(out):
            self.assertEqual(main(args), 1)
        self.assertFalse(json.loads(out.getvalue())['file_read'])

    def test_cli_exact_approved_file(self):
        approval = self.path.parent / 'approval.json'; approval.write_text(json.dumps(self.approval))
        meta = self.path.parent / 'metadata.json'; meta.write_text(json.dumps(self.meta))
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(['--input', str(self.path), '--approval', str(approval), '--metadata', str(meta), '--evaluated-at', AT, '--confirm-owner-approval']), 0)
        self.assertTrue(json.loads(out.getvalue())['file_read'])
