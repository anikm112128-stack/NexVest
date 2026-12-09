import csv
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import numpy as np


DATASET_PATH = Path(__file__).resolve().parent / "data_sources" / "demo_returns.csv"
with DATASET_PATH.open(newline="", encoding="utf-8") as dataset_file:
    _rows = list(csv.DictReader(dataset_file))

ASSET_RETURNS = np.array([float(row["asset_daily_return"]) for row in _rows], dtype=float)
NIFTY_RETURNS = np.array([float(row["nifty_daily_return"]) for row in _rows], dtype=float)
# Backwards-compatible name for the asset leg used by the original demo forecast.
SYNTHETIC_RETURNS = ASSET_RETURNS
if not _rows or len(ASSET_RETURNS) != len(NIFTY_RETURNS) or len(ASSET_RETURNS) < 20:
    raise ValueError("The disclosed demo return dataset must contain at least 20 paired observations.")
if not np.isfinite(ASSET_RETURNS).all() or not np.isfinite(NIFTY_RETURNS).all():
    raise ValueError("The disclosed demo return dataset contains a non-finite value.")
if np.any(ASSET_RETURNS <= -1) or np.any(NIFTY_RETURNS <= -1):
    raise ValueError("Daily returns must be greater than -100%.")

PRICE_MODEL = "synthetic_rolling_return_frequency_v1"
RELATIVE_MODEL = "synthetic_rolling_excess_return_frequency_v1"
HORIZON = 20
TRACKING_BAND = 0.02
SHOCKS = {
    "rbi_rate_hike": -0.0010,
    "crude_spike": -0.0012,
    "earnings_miss": -0.0018,
    "market_drawdown": -0.0030,
    "regulatory_change": -0.0010,
}


def _rolling_compound(returns: np.ndarray) -> np.ndarray:
    if len(returns) < HORIZON:
        raise ValueError(f"At least {HORIZON} observations are required to forecast.")
    return np.array([np.prod(1 + returns[i:i + HORIZON]) - 1 for i in range(len(returns) - HORIZON + 1)])


def _probability_buckets(values: np.ndarray, upper: float, lower: float) -> dict[str, float]:
    n = len(values)
    if n == 0:
        raise ValueError("Cannot calculate forecast probabilities from an empty sample.")
    upper_count = int(np.sum(values > upper))
    lower_count = int(np.sum(values < lower))
    within_count = n - upper_count - lower_count
    result = {
        "above": round(upper_count / n, 4),
        "within": round(within_count / n, 4),
        "below": round(lower_count / n, 4),
    }
    largest = max(("above", "within", "below"), key=lambda key: result[key])
    result[largest] = round(result[largest] + 1 - sum(result.values()), 4)
    if not np.isclose(sum(result.values()), 1, atol=1e-8):
        raise ArithmeticError("Forecast probabilities must sum to one.")
    return result


def compute_forecast(symbol: str, investigation_id: str, shock: str | None = None) -> dict:
    """Calculate 20-session frequencies from the fixed, paired synthetic CSV sample."""
    asset = ASSET_RETURNS.copy()
    benchmark = NIFTY_RETURNS.copy()
    if shock:
        if shock not in SHOCKS:
            raise ValueError(f"Unknown hypothetical shock: {shock}")
        # The selected shock is a transparent stress to the fictional asset series.
        asset += SHOCKS[shock]

    asset_windows = _rolling_compound(asset)
    benchmark_windows = _rolling_compound(benchmark)
    excess = asset_windows - benchmark_windows
    absolute = _probability_buckets(asset_windows, 0.05, -0.05)
    relative = _probability_buckets(excess, TRACKING_BAND, -TRACKING_BAND)
    return {
        "id": str(uuid4()),
        "investigation_id": investigation_id,
        "symbol": symbol,
        "benchmark": "NIFTY 50 · synthetic comparison series",
        "horizon_days": HORIZON,
        "probabilities": {"up_5": absolute["above"], "range_5": absolute["within"], "down_5": absolute["below"]},
        "benchmark_probabilities": {"beat_index": relative["above"], "track_index": relative["within"], "lag_index": relative["below"]},
        "tracking_band_pct": TRACKING_BAND * 100,
        "model": f"{RELATIVE_MODEL}+hypothetical_stress_shift" if shock else RELATIVE_MODEL,
        "sample_size": len(excess),
        "issued_at": datetime.now(timezone.utc).isoformat(),
        "data_mode": "synthetic_demo",
        "dataset": "backend/app/data_sources/demo_returns.csv",
        "sample_description": f"{len(asset)} paired synthetic daily returns; {HORIZON}-session overlapping windows; benchmark-relative excess return; not market history",
        "shock": shock,
        "absolute_return_model": PRICE_MODEL,
    }
