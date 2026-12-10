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
    clean = [float(value) for value in closes if value is not None and float(value) > 0]
    return [clean[index] / clean[index - 1] - 1 for index in range(1, len(clean))]


def scenario_probabilities(shock: str | None = None, returns: list[float] | None = None, shock_scale: float = 1.0) -> tuple[dict, int, str]:
    """Empirical frequency of up/flat/down outcomes over overlapping windows.

    ``returns`` may be a real daily return series; it is never relabelled as a
    forecast of the future - only as the frequency of past overlapping windows.
    Returns ``(probabilities, window_count, sample_label)``.
    """
    if returns and len(returns) >= HORIZON + MIN_WINDOWS:
        sample = np.asarray(returns, dtype=float)
        label = f"{len(sample)} observed daily returns"
    else:
        sample = SYNTHETIC_RETURNS.copy()
        label = f"{len(SYNTHETIC_RETURNS)} fixed synthetic daily returns"
    if shock:
        # Explicit scenario stress applied to the sample; never represented as a price prediction.
        sample = sample + SHOCK_SHIFTS.get(shock, 0) * shock_scale
    windows = np.prod(np.lib.stride_tricks.sliding_window_view(1 + sample, HORIZON), axis=1) - 1
    up = round(int(np.sum(windows >= MOVE_THRESHOLD)) / len(windows), 4)
    down = round(int(np.sum(windows <= -MOVE_THRESHOLD)) / len(windows), 4)
    # The middle bucket is the complement so the three scenarios always sum to exactly 1.
    probabilities = {"up_5": up, "range_5": round(1 - up - down, 4), "down_5": down}
    return probabilities, len(windows), label


def compute_forecast(symbol: str, investigation_id: str, shock: str | None = None, returns: list[float] | None = None, data_mode: str = "synthetic_demo", shock_scale: float = 1.0) -> dict:
    """Empirical 20-observation scenario frequencies from a disclosed return sample."""
    probabilities, sample_size, sample_label = scenario_probabilities(shock, returns, shock_scale)
    return {"id": str(uuid4()), "investigation_id": investigation_id, "symbol": symbol, "horizon_days": HORIZON, "probabilities": probabilities, "model": MODEL, "sample_size": sample_size, "issued_at": datetime.now(timezone.utc).isoformat(), "data_mode": data_mode, "sample_description": f"{sample_label}; {HORIZON}-observation overlapping windows; empirical frequency; no future observations"}
