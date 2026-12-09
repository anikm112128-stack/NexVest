import unittest

from app.forecasting import SYNTHETIC_RETURNS, compute_forecast


class ForecastingTests(unittest.TestCase):
    def test_probabilities_are_valid_and_sum_to_one(self):
        forecast = compute_forecast("SIM:NVST", "case-1")
        probabilities = forecast["probabilities"]

        self.assertEqual(forecast["data_mode"], "synthetic_demo")
        self.assertEqual(forecast["sample_size"], len(SYNTHETIC_RETURNS) - 20 + 1)
        self.assertAlmostEqual(sum(probabilities.values()), 1.0)
        for probability in probabilities.values():
            self.assertGreaterEqual(probability, 0)
            self.assertLessEqual(probability, 1)

    def test_shock_creates_a_new_forecast_without_mutating_baseline(self):
        original_sample = SYNTHETIC_RETURNS.copy()
        baseline = compute_forecast("SIM:NVST", "case-1")
        shocked = compute_forecast("SIM:NVST", "case-1", shock="market_drawdown")

        self.assertNotEqual(baseline["id"], shocked["id"])
        self.assertLess(shocked["probabilities"]["up_5"], baseline["probabilities"]["up_5"])
        self.assertGreater(shocked["probabilities"]["down_5"], baseline["probabilities"]["down_5"])
        self.assertEqual(SYNTHETIC_RETURNS.tolist(), original_sample.tolist())

    def test_each_supported_shock_is_deterministic(self):
        shocks = ("rbi_rate_hike", "crude_spike", "earnings_miss", "market_drawdown", "regulatory_change")
        for shock in shocks:
            with self.subTest(shock=shock):
                first = compute_forecast("SIM:NVST", "case-1", shock=shock)
                second = compute_forecast("SIM:NVST", "case-1", shock=shock)
                self.assertEqual(first["probabilities"], second["probabilities"])


if __name__ == "__main__":
    unittest.main()
