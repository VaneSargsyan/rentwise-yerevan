import tempfile
import unittest
from pathlib import Path

import pandas as pd

from backend.app.services.listing_statistics import calculate_listing_statistics


class TestPriceIndex(unittest.TestCase):
    def calculate(self, records):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rentals.csv"
            pd.DataFrame(
                records,
                columns=["district", "area_sqm", "monthly_rent_amd"]
            ).to_csv(path, index=False)
            return calculate_listing_statistics(path)

    def test_valid_statistics(self):
        result = self.calculate([
            {"district": "Arabkir", "area_sqm": 50, "monthly_rent_amd": 200000},
            {"district": "Arabkir", "area_sqm": 100, "monthly_rent_amd": 400000},
            {"district": "Arabkir", "area_sqm": 75, "monthly_rent_amd": 300000}
        ])

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["listing_count"], 3)
        self.assertEqual(result[0]["average_rent_amd"], 300000)
        self.assertEqual(result[0]["median_rent_amd"], 300000)
        self.assertEqual(result[0]["median_rent_per_sqm_amd"], 4000)
        self.assertAlmostEqual(result[0]["rent_std_amd"], 100000)

    def test_single_listing(self):
        result = self.calculate([
            {"district": "Erebuni", "area_sqm": 50, "monthly_rent_amd": 200000}
        ])

        self.assertIsNone(result[0]["rent_std_amd"])
        self.assertFalse(result[0]["reliable_market_index"])

    def test_invalid_values(self):
        result = self.calculate([
            {"district": "Arabkir", "area_sqm": 0, "monthly_rent_amd": 200000},
            {"district": "Kentron", "area_sqm": 50, "monthly_rent_amd": -1000},
            {"district": "Erebuni", "area_sqm": 60, "monthly_rent_amd": 240000}
        ])

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["district"], "Erebuni")

    def test_empty_dataset(self):
        self.assertEqual(self.calculate([]), [])


if __name__ == "__main__":
    unittest.main()
