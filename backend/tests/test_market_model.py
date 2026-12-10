"""Point-in-time market model checks (no network, no database mutation)."""

import os
import tempfile
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite:///./nexvest_test.db")
os.environ.setdefault("AI_PROVIDER", "demo")
os.environ.setdefault("LIVE_MARKET_DATA", "false")

import numpy as np

from app.data_sources.market_fundamentals import evidence_for_symbol
from app.market_model import CLASSES, MODEL_PATH, PRICE_PATH, _fit, _predict, _read_price_panel, load_model_card, prediction_status, public_model_summary


class MarketModelTests(unittest.TestCase):
    def test_attributed_artifacts_are_present(self):
        self.assertTrue(PRICE_PATH.exists())
        self.assertTrue(MODEL_PATH.exists())

    def test_model_card_is_honest_about_calibration_and_holdout(self):
        summary = public_model_summary(load_model_card())
        self.assertEqual(summary["model"], "nse_pit_multinomial_logit_v1")
        self.assertFalse(summary["probabilities_calibrated"])
        self.assertGreater(summary["training_sample_count"], 1000)
        self.assertIn("brier", summary["test_metrics"])
        self.assertIn("baseline_brier", summary["test_metrics"])

    def test_prediction_is_gated_by_data_freshness(self):
        panel = _read_price_panel()
        symbol = next(iter(panel))
        stale = prediction_status(symbol, today=date(2026, 12, 10))
        self.assertEqual(stale["status"], "stale_data")
        self.assertGreater(stale["age_days"], 10)
        self.assertEqual(prediction_status(f"{symbol}.NS", today=date(2026, 12, 10))["status"], "stale_data")
        unknown = prediction_status("NOTAREALSYMBOL", today=date(2026, 12, 10))
        self.assertEqual(unknown["status"], "symbol_not_in_sample")

    def test_price_panel_reader_groups_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "prices.csv"
            path.write_text("symbol,date,tr_close\nAAA,2026-01-01,100\nAAA,2026-01-02,101\nAAA,2026-01-02,101\nBBB,2026-01-01,50\n", encoding="utf-8")
            panel = _read_price_panel(path)
        self.assertEqual(sorted(panel), ["AAA", "BBB"])
        dates, closes = panel["AAA"]
        self.assertEqual(dates, ["2026-01-01", "2026-01-02"])
        self.assertEqual(closes.tolist(), [100.0, 101.0])

    def test_fundamentals_are_attributed_and_unverified(self):
        rows = evidence_for_symbol("ABAN")
        self.assertTrue(rows)
        self.assertEqual(rows[0]["status"], "unverified")
        self.assertIn("CC BY 4.0", rows[0]["source"])
        self.assertIn("not the original issuer filing", rows[0]["detail"])
        self.assertEqual(evidence_for_symbol("NOTASYMBOL"), [])

    def test_training_math_produces_normalized_probabilities(self):
        rng = np.random.RandomState(7)
        features = rng.rand(240, 7)
        labels = rng.randint(0, len(CLASSES), 240)
        model = _fit(features, labels, 0.1, max_iter=30)
        probabilities = _predict(features, model)
        self.assertEqual(probabilities.shape, (240, len(CLASSES)))
        self.assertTrue(np.allclose(probabilities.sum(axis=1), 1.0))


if __name__ == "__main__":
    unittest.main()
