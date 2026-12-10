import unittest

from app.forecasting import HORIZON, NIFTY_RETURNS, SYNTHETIC_RETURNS, compute_forecast


class ForecastingTests(unittest.TestCase):
    def test_probabilities_are_valid_and_sum_to_one(self):
        forecast = compute_forecast("SIM:NVST", "case-1")
        probabilities = forecast["probabilities"]
        benchmark_probabilities = forecast["benchmark_probabilities"]

        self.assertEqual(forecast["data_mode"], "synthetic_demo")
        self.assertEqual(forecast["sample_size"], len(SYNTHETIC_RETURNS) - HORIZON + 1)
        self.assertEqual(len(SYNTHETIC_RETURNS), len(NIFTY_RETURNS))
        self.assertAlmostEqual(sum(probabilities.values()), 1.0)
        self.assertAlmostEqual(sum(benchmark_probabilities.values()), 1.0)
        self.assertIn("demo_returns.csv", forecast["dataset"])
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

    def test_unknown_shock_is_rejected(self):
        with self.assertRaises(ValueError):
            compute_forecast("SIM:NVST", "case-1", shock="made_up_event")


if __name__ == "__main__":
    unittest.main()
