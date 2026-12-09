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


def scenario_probabilities(shock: str | None = None) -> tuple[dict, int]:
    """Empirical frequency of up/flat/down outcomes over overlapping synthetic windows."""
    returns = SYNTHETIC_RETURNS.copy()
    if shock:
        # Explicit scenario stress applied to the synthetic sample; never represented as a price prediction.
        returns = returns + SHOCK_SHIFTS.get(shock, 0)
    windows = np.prod(np.lib.stride_tricks.sliding_window_view(1 + returns, HORIZON), axis=1) - 1
    up = round(int(np.sum(windows >= MOVE_THRESHOLD)) / len(windows), 4)
    down = round(int(np.sum(windows <= -MOVE_THRESHOLD)) / len(windows), 4)
    # The middle bucket is the complement so the three scenarios always sum to exactly 1.
    probabilities = {"up_5": up, "range_5": round(1 - up - down, 4), "down_5": down}
    return probabilities, len(windows)


def compute_forecast(symbol: str, investigation_id: str, shock: str | None = None) -> dict:
    """Empirical 20-observation scenario frequencies from a disclosed synthetic sample."""
    probabilities, sample_size = scenario_probabilities(shock)
    return {"id": str(uuid4()), "investigation_id": investigation_id, "symbol": symbol, "horizon_days": HORIZON, "probabilities": probabilities, "model": MODEL, "sample_size": sample_size, "issued_at": datetime.now(timezone.utc).isoformat(), "data_mode": "synthetic_demo", "sample_description": f"{len(SYNTHETIC_RETURNS)} fixed synthetic daily returns; {HORIZON}-observation overlapping windows; empirical frequency; no future observations"}
