from datetime import datetime, timezone
from uuid import uuid4

import numpy as np

# Fixed synthetic returns, oldest to newest. Two contrasting synthetic regimes and
# a small neutral tail make the demo distribution inspectable; this is not market history.
SYNTHETIC_RETURNS = np.array([.004] * 20 + [-.004] * 20 + [
    .001, 0.0, -.001, .002, -.002, .001, 0.0, .001, -.001, .001,
], dtype=float)
MODEL = "empirical-window-frequency-v1"
HORIZON = 20
MOVE_THRESHOLD = .05
SHOCK_SHIFTS = {"rbi_rate_hike": -.0010, "crude_spike": -.0012, "earnings_miss": -.0018, "market_drawdown": -.0030, "regulatory_change": -.0010}
MIN_WINDOWS = 12


def daily_returns(closes: list[float]) -> list[float]:
    """Simple close-to-close returns, dropping non-positive or missing prices."""
    clean = [value for value in (float(item) for item in closes if item is not None) if value > 0]
    return [current / previous - 1 for previous, current in zip(clean, clean[1:])]


def scenario_probabilities(shock: str | None = None, returns: list[float] | None = None, shock_scale: float = 1.0) -> tuple[dict, int, str]:
    """Empirical frequency of up/flat/down outcomes over overlapping windows.

    ``returns`` may be a real daily return series; it is never relabelled as a
    forecast of the future - only as the frequency of past overlapping windows.
    Returns ``(probabilities, window_count, sample_label)``.
    """
    # `returns` may be a NumPy array, whose truth value is ambiguous; test for
    # presence explicitly so an array is accepted like a list.
    if returns is not None and len(returns) >= HORIZON + MIN_WINDOWS:
        sample = np.asarray(returns, dtype=float)
        label = f"{len(sample)} observed daily returns"
    else:
        sample = SYNTHETIC_RETURNS.copy()
        label = f"{len(SYNTHETIC_RETURNS)} fixed synthetic daily returns"
    if shock:
        # Explicit scenario stress applied to the sample; never represented as a price prediction.
        sample = sample + SHOCK_SHIFTS.get(shock, 0) * shock_scale
    windows = np.prod(np.lib.stride_tricks.sliding_window_view(1 + sample, HORIZON), axis=1) - 1
    counts = {
        "up_5": int(np.sum(windows >= MOVE_THRESHOLD)),
        "range_5": int(np.sum(np.abs(windows) < MOVE_THRESHOLD)),
        "down_5": int(np.sum(windows <= -MOVE_THRESHOLD)),
    }
    total = max(1, len(windows))
    probabilities = {key: round(count / total, 4) for key, count in counts.items()}
    # Assign the rounding residue to the largest bucket so the displayed
    # distribution is exactly 100% without distorting the smaller categories.
    largest = max(counts, key=counts.get)
    probabilities[largest] = round(1.0 - sum(value for key, value in probabilities.items() if key != largest), 4)
    if not np.isclose(sum(probabilities.values()), 1.0, atol=1e-8) or any(value < 0 for value in probabilities.values()):
        raise ArithmeticError("Forecast probabilities must be non-negative and sum to one.")
    return probabilities, len(windows), label


def compute_forecast(symbol: str, investigation_id: str, shock: str | None = None, returns: list[float] | None = None, data_mode: str = "synthetic_demo", shock_scale: float = 1.0) -> dict:
    """Empirical 20-observation scenario frequencies from a disclosed return sample."""
    probabilities, sample_size, sample_label = scenario_probabilities(shock, returns, shock_scale)
    return {"id": str(uuid4()), "investigation_id": investigation_id, "symbol": symbol, "horizon_days": HORIZON, "probabilities": probabilities, "model": MODEL, "sample_size": sample_size, "issued_at": datetime.now(timezone.utc).isoformat(), "data_mode": data_mode, "sample_description": f"{sample_label}; {HORIZON}-observation overlapping windows; empirical frequency; no future observations"}
