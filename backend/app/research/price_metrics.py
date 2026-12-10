"""Transparent price-derived metrics for live market research packets."""

from __future__ import annotations

import math
import statistics


def max_drawdown(closes: list[float]) -> float:
    """Largest peak-to-trough decline in a close series, as a positive percentage."""
    if len(closes) < 2:
        return 0.0
    peak = closes[0]
    worst = 0.0
    for value in closes[1:]:
        peak = max(peak, value)
        if peak > 0:
            worst = min(worst, value / peak - 1)
    return round(-worst * 100, 2)


def price_metrics(closes: list[float]) -> dict:
    """Summarise a chronological close series without inventing fundamentals."""
    clean = [float(value) for value in closes if value is not None and float(value) > 0]
    if len(clean) < 2:
        return {"sessions": len(clean), "last_price": clean[-1] if clean else None}
    returns = [clean[index] / clean[index - 1] - 1 for index in range(1, len(clean))]
    last = clean[-1]
    sma_window = clean[-50:] if len(clean) >= 50 else clean
    sma50 = sum(sma_window) / len(sma_window)
    month_base = clean[-21] if len(clean) > 21 else clean[0]
    six_month_base = clean[-126] if len(clean) > 126 else clean[0]
    volatility = statistics.stdev(returns) * math.sqrt(252) * 100 if len(returns) > 2 else None
    return {
        "sessions": len(clean),
        "last_price": round(last, 2),
        "day_change_pct": round((clean[-1] / clean[-2] - 1) * 100, 2),
        "momentum_1m_pct": round((last / month_base - 1) * 100, 2),
        "momentum_6m_pct": round((last / six_month_base - 1) * 100, 2),
        "volatility_annualized_pct": round(volatility, 2) if volatility is not None else None,
        "max_drawdown_pct": max_drawdown(clean),
        "above_sma50": last >= sma50,
        "sma50": round(sma50, 2),
        "period_high": round(max(clean), 2),
        "period_low": round(min(clean), 2),
    }
