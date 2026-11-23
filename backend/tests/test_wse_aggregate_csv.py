"""Invented local CSVs only. No source files, network, stores or ML artifacts."""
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

from backend.app.ingestion import wse_aggregate_csv as a
from scripts.preview_wse_aggregate_csv import main

HEADER = ';'.join(a.HEADER) + '\n'
ROW = 'Avan;all;AMD;123456.00;monthly;median_asking_rent;7\n'


def metadata(data):
    return dict(source='wse_published_rental_aggregate', source_url=a.SOURCE_URL,
                input_kind='constructed_fixture', dataset_version='invented-v1', publication_date='2026-11-02',
                publication_date_evidence='invented-publication-evidence', observation_date='2026-11-01',
                evaluated_on='2026-11-21', license_id='CC-BY-4.0', license_url=a.LICENSE_URL,
                license_scope='published_aggregate_only', license_evidence_url=a.SOURCE_URL,
                attribution='WSE.AM Yerevan Rent and Sale Index, November 2026',
                changes='Canonical district mapping; separate published currencies; no conversion',
                expected_file_sha256=hashlib.sha256(data).hexdigest())


class WseAggregateCsvTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='rentwise-aggregate-fixture-')
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'invented.csv'

    def preview(self, text=HEADER + ROW, update=None, approved=True):
        data = text.encode('utf-8'); self.path.write_bytes(data)
        meta = metadata(data); meta.update(update or {})
        before = self.path.read_bytes()
        report = a.preview_file(self.path, meta, approve_fixture_read=approved)
        self.assertEqual(before, self.path.read_bytes())
        return report

    def test_valid_fixture(self):
        r = self.preview(); self.assertEqual(r['counts'], {'valid_for_preview': 1})
        self.assertFalse(r['import_executed']); self.assertEqual(r['operational_acquisition'], 'DENY')
        self.assertFalse(r['upstream_csv_schema_verified'])

    def test_district_mapping(self):
        for district in ('Avan', 'Аван', 'Ավան'):
            self.assertEqual(self.preview(HEADER + ROW.replace('Avan', district))['records'][0]['record']['district'], 'Ավան')
        self.assertEqual(len(set(a.ENGLISH.values())), 12)

    def test_missing_required_columns(self):
        for text in ('district;price\nAvan;1\n', '', HEADER.replace('currency;', ''), HEADER + 'x;y\n'):
            if text == HEADER + 'x;y\n':
                self.assertEqual(self.preview(text)['counts'], {'quarantined': 1})
            else:
                with self.assertRaises(ValueError): self.preview(text)

    def test_invalid_district(self):
        self.assertIn('invalid_district', self.preview(HEADER + ROW.replace('Avan', 'unknown'))['records'][0]['reason_codes'])

    def test_missing_publication_date(self):
        self.path.write_bytes((HEADER + ROW).encode()); m = metadata(self.path.read_bytes()); del m['publication_date']
        with patch.object(a.os, 'open', side_effect=AssertionError('early read')):
            with self.assertRaises(ValueError): a.preview_file(self.path, m, approve_fixture_read=True)

    def test_invalid_dates(self):
        for change in ({'publication_date': '2026-02-30'}, {'publication_date': '20261102'}, {'publication_date': '2027-01-01'}):
            with self.assertRaises(ValueError): self.preview(update=change)

    def test_duplicates_include_invalid_rows(self):
        r = self.preview(HEADER + ROW + ROW.replace('123456.00', '-1'))
        self.assertTrue(all('duplicate_aggregate_identity' in row['reason_codes'] for row in r['records']))
        self.assertEqual(r['counts'], {'quarantined': 2})

    def test_currency_mismatch(self):
        for currency in ('amd', '', 'EUR', 'AMD/USD'):
            self.assertIn('currency_mismatch', self.preview(HEADER + ROW.replace(';AMD;', ';' + currency + ';'))['records'][0]['reason_codes'])

    def test_published_currencies_not_converted(self):
        r = self.preview(HEADER + ROW + ROW.replace(';AMD;', ';USD;').replace('123456.00', '321.125'))
        self.assertEqual(r['counts'], {'valid_for_preview': 2})
        self.assertEqual(r['records'][1]['record']['median_monthly_rent'], '321.125')
        self.assertFalse(r['currency_conversion_performed'])

    def test_invalid_prices(self):
        for price in ('0', '-1', 'NaN', 'inf', '1e6', '1,000', '9999999999999', '=1+1'):
            r = self.preview(HEADER + ROW.replace('123456.00', price))
            self.assertIn('invalid_price', r['records'][0]['reason_codes'])

    def test_suppression_null_count_and_decimal_precision(self):
        for price in ('', '-', '—'):
            self.assertIn('suppressed_or_missing_price', self.preview(HEADER + ROW.replace('123456.00', price))['records'][0]['reason_codes'])
        r = self.preview(HEADER + ROW.replace(';7\n', ';\n').replace('123456.00', '123456.123456'))
        self.assertIsNone(r['records'][0]['record']['sample_count'])
        self.assertEqual(r['records'][0]['record']['median_monthly_rent'], '123456.123456')

    def test_invalid_count_period_statistic(self):
        for old, new, code in ((';7\n', ';0\n', 'invalid_sample_count'), ('monthly', 'daily', 'invalid_rent_period'), ('median_asking_rent', 'sale_price', 'invalid_statistic')):
            self.assertIn(code, self.preview(HEADER + ROW.replace(old, new))['records'][0]['reason_codes'])

    def test_incorrect_license_metadata(self):
        for change in ({'license_id': 'CC0'}, {'license_scope': 'listings'}, {'license_evidence_url': 'https://example.invalid'}):
            with self.assertRaises(ValueError): self.preview(update=change)

    def test_missing_provenance(self):
        m = metadata(b'')
        for field in ('expected_file_sha256', 'source', 'dataset_version', 'publication_date_evidence'):
            altered = deepcopy(m); del altered[field]
            with self.assertRaises(ValueError): a.preview_file('never-open.csv', altered, approve_fixture_read=True)

    def test_unauthorized_read(self):
        with patch.object(a.os, 'open', side_effect=AssertionError('early read')):
            with self.assertRaises(a.PreviewDenied): a.preview_file('missing.csv', metadata(b''))

    def test_real_input_denied_before_filesystem(self):
        m = metadata(b''); m['input_kind'] = 'real_aggregate'
        with patch.object(a.os, 'open', side_effect=AssertionError), patch.object(Path, 'resolve', side_effect=AssertionError):
            with self.assertRaises(a.PreviewDenied): a.preview_file('real.csv', m, approve_fixture_read=True)

    def test_no_network_database_mutation(self):
        with patch.object(socket, 'socket', side_effect=AssertionError), patch.object(sqlite3, 'connect', side_effect=AssertionError):
            self.preview()
        self.assertEqual([p.name for p in Path(self.temp.name).iterdir()], ['invented.csv'])

    def test_hash_mismatch(self):
        with self.assertRaisesRegex(ValueError, 'file_hash_mismatch'): self.preview(update={'expected_file_sha256': '0' * 64})

    def test_determinism(self):
        self.assertEqual(self.preview(), self.preview())

    def test_privacy_and_unknown_columns(self):
        sentinel = 'PRIVATE_SENTINEL'
        with self.assertRaisesRegex(ValueError, 'unsupported_or_missing_columns'):
            self.preview(HEADER.rstrip() + ';contact\n' + ROW.rstrip() + ';' + sentinel + '\n')
        r = self.preview(HEADER + ROW.replace('Avan', sentinel))
        self.assertNotIn(sentinel, json.dumps(r))

    def test_malformed_csv_encoding_and_bom(self):
        with self.assertRaisesRegex(ValueError, 'malformed_csv'): self.preview(HEADER + '"unclosed')
        self.assertEqual(self.preview('\ufeff' + HEADER + ROW)['counts'], {'valid_for_preview': 1})

    def test_protected_paths_urls_and_symlinks(self):
        m = metadata(b'')
        for path in ('https://wse.am/data.csv', 'production.db', Path.cwd() / 'data' / 'raw' / 'real.csv'):
            with self.assertRaises(ValueError): a.preview_file(path, m, approve_fixture_read=True)
        self.preview(); link = Path(self.temp.name) / 'alias.csv'; link.symlink_to(self.path)
        with self.assertRaises(OSError): a.preview_file(link, metadata(self.path.read_bytes()), approve_fixture_read=True)

    def test_empty_dataset(self):
        self.assertEqual(self.preview(HEADER)['records'], [])

    def test_cli_success_and_sanitized_failure(self):
        self.preview(); digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        args = ['--input', str(self.path), '--publication-date', '2026-11-02', '--publication-date-evidence', 'invented-evidence', '--evaluated-on', '2026-11-21', '--dataset-version', 'invented-v1', '--expected-sha256', digest]
        out = io.StringIO()
        with redirect_stdout(out): self.assertEqual(main(args + ['--approve-fixture-read']), 0)
        self.assertEqual(json.loads(out.getvalue())['counts'], {'valid_for_preview': 1})
        out = io.StringIO()
        with redirect_stdout(out): self.assertEqual(main(args), 1)
        self.assertNotIn(str(self.path), out.getvalue())
