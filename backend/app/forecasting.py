from datetime import datetime, timezone
from uuid import uuid4

import numpy as np

# Fixed synthetic returns, oldest to newest. Two contrasting synthetic regimes and
# a small neutral tail make the demo distribution inspectable; this is not market history.
SYNTHETIC_RETURNS = np.array([.004] * 20 + [-.004] * 20 + [
    .001, 0.0, -.001, .002, -.002, .001, 0.0, .001, -.001, .001,
], dtype=float)
MODEL = "empirical-window-frequency-v1"


def compute_forecast(symbol: str, investigation_id: str, shock: str | None = None) -> dict:
    """Empirical 20-observation scenario frequencies from a disclosed synthetic sample."""
    returns = SYNTHETIC_RETURNS.copy()
    if shock:
        # Explicit scenario stress applied to the synthetic sample; never represented as a price prediction.
        shifts = {"rbi_rate_hike": -.0010, "crude_spike": -.0012, "earnings_miss": -.0018, "market_drawdown": -.0030, "regulatory_change": -.0010}
        returns = returns + shifts.get(shock, 0)
    horizon = 20
    windows = np.array([np.prod(1 + returns[i:i + horizon]) - 1 for i in range(len(returns) - horizon + 1)])
    up = int(np.sum(windows >= .05))
    down = int(np.sum(windows <= -.05))
    within = len(windows) - up - down
    n = max(1, len(windows))
    probs = {"up_5": round(up / n, 4), "range_5": round(within / n, 4), "down_5": round(down / n, 4)}
    assert abs(sum(probs.values()) - 1) < 1e-8
    return {"id": str(uuid4()), "investigation_id": investigation_id, "symbol": symbol, "horizon_days": horizon, "probabilities": probs, "model": MODEL, "sample_size": n, "issued_at": datetime.now(timezone.utc).isoformat(), "data_mode": "synthetic_demo", "sample_description": "50 fixed synthetic daily returns; 20-observation overlapping windows; empirical frequency; no future observations"}
