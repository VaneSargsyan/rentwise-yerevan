import unittest

from backend.app.services.unfair_price import analyze_rental_price


class TestUnfairPrice(unittest.TestCase):
    def test_overpriced(self):
        result = analyze_rental_price(350000, 450000)
        self.assertEqual(result["status"], "potentially_overpriced")
        self.assertAlmostEqual(result["difference_percent"], 28.57)

    def test_underpriced(self):
        result = analyze_rental_price(350000, 250000)
        self.assertEqual(result["status"], "potentially_underpriced")
        self.assertAlmostEqual(result["difference_percent"], -28.57)

    def test_within_range(self):
        result = analyze_rental_price(350000, 350000)
        self.assertEqual(result["status"], "within_experimental_range")
        self.assertEqual(result["difference_amd"], 0)

    def test_invalid_price(self):
        with self.assertRaises(ValueError):
            analyze_rental_price(0, 350000)

        with self.assertRaises(ValueError):
            analyze_rental_price(350000, -100)

    def test_threshold_boundary(self):
        result = analyze_rental_price(100000, 120000)
        self.assertEqual(result["status"], "within_experimental_range")

    def test_experimental_status(self):
        result = analyze_rental_price(350000, 450000)
        self.assertFalse(result["reliable_market_estimate"])
        self.assertEqual(result["model_status"], "experimental")


if __name__ == "__main__":
    unittest.main()
