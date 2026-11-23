"""Constructed records only; no downloaded source data or project stores."""
import builtins
import json
import socket
import sqlite3
import unittest
from unittest.mock import Mock, patch
from backend.app.ingestion import dataset_readiness as d


class DatasetReadinessTests(unittest.TestCase):
    def preview(self, kind='aggregate', change=None, metadata=None):
        meta, rows = d.constructed_fixture(kind)
        if change: rows[0].update(change)
        if metadata: meta.update(metadata)
        return d.preview_contract(meta, json.dumps(rows))

    def test_aggregate_contract(self):
        r = self.preview()
        self.assertEqual(r['counts'], {'quarantined': 1})
        self.assertFalse(r['import_executed'])
        self.assertFalse(r['real_training_eligible'])

    def test_listing_contract(self):
        self.assertEqual(self.preview('listing')['counts'], {'quarantined': 1})

    def test_floor_zero_and_missing(self):
        a = self.preview('listing')['records'][0]['material_sha256']
        b = self.preview('listing', {'floor': None})['records'][0]['material_sha256']
        self.assertNotEqual(a, b)

    def test_missing_authorization(self):
        self.assertIn('missing_authorization_evidence', self.preview()['records'][0]['reason_codes'])

    def test_evidence_string_never_grants(self):
        r = self.preview(metadata={'authorization_evidence': 'claimed-grant', 'license_id': 'CC-BY-4.0'})
        self.assertFalse(r['operational_authorization'])
        self.assertEqual(r['counts'], {'quarantined': 1})

    def test_scope(self):
        self.assertIn('incorrect_license_scope', self.preview(metadata={'license_scope': 'listing'})['records'][0]['reason_codes'])

    def test_invalid_license(self):
        with self.assertRaises(ValueError): self.preview(metadata={'license_id': 'public-means-free'})

    def test_license_reference(self):
        with self.assertRaises(ValueError): self.preview(metadata={'license_reference': 'file:///secret'})

    def test_missing_provenance(self):
        meta, rows = d.constructed_fixture()
        del meta['dataset_version']
        with self.assertRaises(ValueError): d.preview_contract(meta, json.dumps(rows))

    def test_dates(self):
        for update in ({'publication_date': '2026-02-30'}, {'observation_end': '2027-01-01'}, {'publication_date': '20261102'}):
            with self.assertRaises(ValueError): self.preview(metadata=update)

    def test_observation_window(self):
        self.assertEqual(self.preview('listing', {'observed_on': '2025-01-01'})['counts'], {'rejected': 1})

    def test_duplicate_all_quarantined(self):
        for kind in ('aggregate', 'listing'):
            meta, rows = d.constructed_fixture(kind)
            report = d.preview_contract(meta, json.dumps(rows * 2))
            self.assertTrue(all('duplicate_dataset_identity' in r['reason_codes'] for r in report['records']))

    def test_malformed_json(self):
        meta, _ = d.constructed_fixture()
        for text in ('{', '{}', '[1]', '[{"value":NaN}]', '[{"a":1,"a":2}]'):
            with self.assertRaises(ValueError): d.preview_contract(meta, text)

    def test_malformed_csv(self):
        meta, _ = d.constructed_fixture()
        for text in ('a,a\n1,2', 'a,b\n1', 'a,b\n1,2,3', 'a\n"unterminated'):
            with self.assertRaises((ValueError, d.csv.Error)): d.preview_contract(meta, text, encoding='csv')

    def test_csv_mapping(self):
        meta, _ = d.constructed_fixture()
        text = 'data_type,district,currency,rent_period,statistic,value,sample_count\naggregate,Ավան,AMD,monthly,median_asking_monthly_rent,123456,7\n'
        self.assertEqual(d.preview_contract(meta, text, encoding='csv')['counts'], {'quarantined': 1})

    def test_currency_period_district(self):
        for update in ({'currency': 'EUR'}, {'rent_period': 'daily'}, {'district': ''}, {'value': 0}, {'value': True}):
            self.assertEqual(self.preview(change=update)['counts'], {'rejected': 1})

    def test_nonfinite_csv(self):
        meta, _ = d.constructed_fixture()
        text = 'data_type,district,currency,rent_period,statistic,value\naggregate,Ավան,AMD,monthly,median_asking_monthly_rent,inf\n'
        self.assertEqual(d.preview_contract(meta, text, encoding='csv')['counts'], {'rejected': 1})

    def test_aggregate_listing_separation(self):
        for kind, update in (('aggregate', {'source_listing_id': 'x'}), ('listing', {'statistic': 'median_asking_monthly_rent'})):
            self.assertEqual(self.preview(kind, update)['counts'], {'rejected': 1})

    def test_privacy(self):
        r = self.preview(change={'contact': 'PRIVATE_SENTINEL'})
        self.assertNotIn('PRIVATE_SENTINEL', json.dumps(r))
        self.assertIsNone(r['records'][0]['material_sha256'])

    def test_no_second_conversion(self):
        self.assertFalse(self.preview('listing', {'currency': 'USD'})['currency_conversion_performed'])
        self.assertEqual(self.preview('listing', {'monthly_rent_amd': 999})['counts'], {'rejected': 1})

    def test_determinism(self):
        self.assertEqual(self.preview(), self.preview())

    def test_denied_reader(self):
        reader = Mock(side_effect=AssertionError('unauthorized read'))
        self.assertEqual(d.deny_real_access(loader=reader)['decision'], 'deny')
        reader.assert_not_called()

    def test_no_io(self):
        with patch.object(builtins, 'open', side_effect=AssertionError), patch.object(socket, 'socket', side_effect=AssertionError), patch.object(sqlite3, 'connect', side_effect=AssertionError):
            self.preview(); d.deny_real_access()

    def test_empty(self):
        meta, _ = d.constructed_fixture()
        self.assertEqual(d.preview_contract(meta, '[]')['records'], [])

    def test_strict_metadata(self):
        for update in ({'input_kind': 'real'}, {'attribution': ''}, {'source_identity': 'wse/contact@example.org'}, {'unknown': 1}):
            with self.assertRaises(ValueError): self.preview(metadata=update)
