"""Invented values in the owner-pasted format; never reads data/incoming."""
import hashlib
import json
import socket
import sqlite3
import unittest
from unittest.mock import patch
from backend.app.ingestion import wse_aggregate_csv as adapter, wse_file_approval as gate
from backend.tests import test_wse_file_approval as helpers

TITLE = ';'.join('"' + c + '"' for c in adapter.PUBLISHED_TITLE) + '\n'
HEADER = ';'.join(adapter.PUBLISHED_HEADER) + '\n'
ROW = 'Аван;1-комн.;321;123456\n'  # Invented values, not source-derived records.


class PublishedCsvTests(unittest.TestCase):
    def setUp(self):
        helpers.WseFileApprovalTests.setUp(self)

    def preview(self, text=TITLE + HEADER + ROW):
        data = text.encode(); self.path.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        self.meta['expected_file_sha256'] = digest; self.approval['file_sha256'] = digest
        return gate.inspect_approved_file(str(self.path), self.meta, self.approval, evaluated_at=helpers.AT)

    def test_metadata_and_header(self):
        r = self.preview()
        self.assertEqual(r['schema_status'], 'matches_published_russian_layout')
        self.assertEqual(r['actual_header'], list(adapter.PUBLISHED_HEADER))
        self.assertIsNone(r['source_metadata']['publication_date_from_file'])
        self.assertEqual(r['source_metadata']['observation_date'], '2026-11-01')

    def test_metadata_mismatch(self):
        for text in (TITLE.replace('ноябрь', 'октябрь') + HEADER + ROW, TITLE.replace('01.11', '02.11') + HEADER + ROW):
            self.assertNotEqual(self.preview(text).get('schema_status'), 'matches_published_russian_layout')

    def test_header_currency_columns_strict(self):
        for header in (HEADER.replace('usd', 'eur'), HEADER.replace('usd_мес', 'usd_день'), HEADER.replace(';', ',')):
            self.assertEqual(self.preview(TITLE + header + ROW)['decision'], 'deny')

    def test_all_twelve_districts(self):
        text = TITLE + HEADER + ''.join(ROW.replace('Аван', name) for name in adapter.DISTRICTS)
        r = self.preview(text)
        self.assertEqual(r['counts'], {'valid_for_preview': 12})
        self.assertEqual({x['record']['district'] for x in r['records']}, set(adapter.DISTRICTS.values()))

    def test_whole_city_separate(self):
        r = self.preview(TITLE + HEADER + ROW + ROW.replace('Аван', 'Весь Ереван'))
        self.assertEqual(r['counts'], {'valid_for_preview': 2})
        self.assertIsNone(r['records'][1]['record']['district'])
        self.assertEqual(r['records'][1]['record']['aggregate_scope'], 'city')

    def test_categories_preserved(self):
        for category, rooms in (('Все квартиры', None), ('1-комн.', 1), ('2-комн.', 2), ('3-комн.', 3)):
            record = self.preview(TITLE + HEADER + ROW.replace('1-комн.', category))['records'][0]['record']
            self.assertEqual(record['apartment_category'], category); self.assertEqual(record['rooms'], rooms)

    def test_invalid_categories_district_and_values(self):
        for old, new, code in (('1-комн.', 'studio-unknown', 'invalid_apartment_category'), ('Аван', 'unknown', 'invalid_district'), ('321', 'NaN', 'invalid_usd_rent'), ('123456', '-1', 'invalid_amd_rent')):
            r = self.preview(TITLE + HEADER + ROW.replace(old, new))
            self.assertEqual(r['counts'], {'quarantined': 1}); self.assertIn(code, r['records'][0]['reason_codes'])

    def test_duplicate_bad_price_collision(self):
        r = self.preview(TITLE + HEADER + ROW + ROW.replace('321', '0'))
        self.assertEqual(r['counts'], {'quarantined': 2})
        self.assertTrue(all('duplicate_aggregate_identity' in x['reason_codes'] for x in r['records']))

    def test_no_conversion_and_exact_decimal(self):
        r = self.preview(TITLE + HEADER + ROW.replace('321', '321.123456'))
        self.assertEqual(r['records'][0]['record']['rent_usd_month'], '321.123456')
        self.assertEqual(r['records'][0]['record']['rent_amd_month'], '123456')
        self.assertFalse(r['currency_conversion_performed'])

    def test_suppression_and_unknown_sample_count(self):
        r = self.preview(TITLE + HEADER + ROW.replace('321', '—'))
        self.assertIsNone(r['records'][0]['record']['rent_usd_month'])
        self.assertIsNone(r['records'][0]['record']['sample_count'])
        self.assertEqual(r['counts'], {'quarantined': 1})

    def test_sale_section_excluded_and_other_rows_quarantined(self):
        text = TITLE + HEADER + ROW + 'bad;row\n\n' + ';'.join(adapter.SALE_HEADER) + '\nАван;999;99999\n'
        r = self.preview(text)
        self.assertEqual(r['counts'], {'excluded': 3, 'quarantined': 1, 'valid_for_preview': 1})
        self.assertIn('sale_section_not_rental', r['records'][-1]['reason_codes'])

    def test_missing_approval_and_hash_mismatch(self):
        with patch.object(gate, '_read_exact', side_effect=AssertionError):
            r = gate.inspect_approved_file(str(self.path), self.meta, None, evaluated_at=helpers.AT)
        self.assertFalse(r['file_read'])
        self.preview(); self.path.write_bytes(b'changed')
        r = gate.inspect_approved_file(str(self.path), self.meta, self.approval, evaluated_at=helpers.AT)
        self.assertFalse(r['actual_headers_verified'])

    def test_no_network_database_writes_or_input_mutation(self):
        with patch.object(socket, 'socket', side_effect=AssertionError), patch.object(sqlite3, 'connect', side_effect=AssertionError):
            r = self.preview()
        self.assertEqual(self.path.read_bytes(), (TITLE + HEADER + ROW).encode())
        self.assertFalse(r['import_executed']); self.assertFalse(r['database_accessed'])
        self.assertEqual(r['attribution_receipt']['license_url'], adapter.LICENSE_URL)

    def test_deterministic_and_privacy_safe(self):
        self.assertEqual(self.preview(), self.preview())
        r = self.preview(TITLE + HEADER + 'PRIVATE_SENTINEL;1-комн.;321;123456\n')
        self.assertNotIn('PRIVATE_SENTINEL', json.dumps(r))
