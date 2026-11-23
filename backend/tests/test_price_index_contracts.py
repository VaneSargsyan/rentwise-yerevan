"""Invented temporary CSVs only; no project datasets or API startup."""
import tempfile
import unittest
from pathlib import Path
import pandas as pd
from backend.app.services.price_index import calculate_price_index
from backend.app.services.listing_statistics import calculate_listing_statistics


class PriceIndexContracts(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'synthetic.csv'

    def test_published_contract_remains_unchanged(self):
        pd.DataFrame([dict(district='Арабкир', apartment_type='Все квартиры',
                           rent_amd_month=123456, source='synthetic-test',
                           reference_date='2026-11-01', data_type='synthetic-test')]).to_csv(self.path, index=False)
        self.assertEqual(calculate_price_index(self.path), [dict(
            district='Arabkir', district_original='Арабкир',
            published_rent_amd={'all_apartments':123456}, source='WSE.AM',
            reference_date='2026-11-01')])
        # Existing published metadata is hardcoded by that legacy service.
        # It is a compatibility assertion, not actual source evidence.

    def test_published_reader_does_not_fall_back_to_listing_statistics(self):
        pd.DataFrame([dict(district='Arabkir', area_sqm=50, monthly_rent_amd=200000)]).to_csv(self.path, index=False)
        with self.assertRaisesRegex(ValueError, 'Missing columns'):
            calculate_price_index(self.path)

    def test_listing_calculator_does_not_accept_published_aggregates(self):
        pd.DataFrame(columns=['district','apartment_type','rent_amd_month','source','reference_date','data_type']).to_csv(self.path, index=False)
        with self.assertRaisesRegex(ValueError, 'Missing columns'):
            calculate_listing_statistics(self.path)

    def test_nonfinite_inputs_cannot_create_report_values(self):
        pd.DataFrame([dict(district='Arabkir', area_sqm=50, monthly_rent_amd=200000),
                      dict(district='Arabkir', area_sqm=float('inf'), monthly_rent_amd=300000),
                      dict(district='Arabkir', area_sqm=50, monthly_rent_amd=float('inf'))]).to_csv(self.path, index=False)
        result=calculate_listing_statistics(self.path)
        self.assertEqual(result[0]['listing_count'],1)
        self.assertIsNone(result[0]['rent_std_amd'])
        self.assertFalse(result[0]['reliable_market_index'])

    def test_listing_input_requires_explicit_path(self):
        with self.assertRaises(TypeError):
            calculate_listing_statistics()
