import math


def assess_buy(*, cash: float, initial_capital: float, current_position_value: float, order_value: float, cash_reserve_pct: float, max_position_pct: float) -> list[str]:
    issues = []
    max_position = initial_capital * max_position_pct / 100
    reserve = initial_capital * cash_reserve_pct / 100
    if current_position_value + order_value > max_position:
        issues.append(f"Position limit: maximum demo exposure is ₹{max_position:,.0f}.")
    if cash - order_value < reserve:
        issues.append(f"Cash reserve: at least ₹{reserve:,.0f} must remain available.")
    return issues


def historical_var_pct(returns: list[float], confidence: float = 0.95) -> float | None:
    """One-period historical VaR as a positive percentage loss.

    Uses the empirical lower tail of the supplied return sample - no normal
    distribution assumption and no future data. Returns ``None`` when the
    sample is too small to be meaningful.
    """
    if len(returns) < 20:
        return None
    ordered = sorted(returns)
    # Nearest-rank percentile: the (1-confidence) lower tail, at least one point.
    # The epsilon keeps an exact 5% tail from rounding up to the next rank.
    rank = max(1, math.ceil((1 - confidence) * len(ordered) - 1e-9))
    return round(-ordered[rank - 1] * 100, 2)


def historical_var_amount(returns: list[float], invested: float, confidence: float = 0.95) -> float | None:
    """Rupee value of the one-period historical VaR for the invested amount."""
    pct = historical_var_pct(returns, confidence)
    if pct is None:
        return None
    return round(invested * pct / 100, 2)


def current_drawdown_pct(values: list[float]) -> float | None:
    """Fall from the highest recorded value to the latest one, as a percentage."""
    if len(values) < 2:
        return None
    peak = max(values)
    if peak <= 0:
        return None
    return round(max(0.0, (peak - values[-1]) / peak * 100), 2)


def suggested_order_value(*, initial_capital: float, current_position_value: float, cash: float, cash_reserve_pct: float, max_position_pct: float) -> float:
    """Largest additional buy that respects both the position cap and cash floor."""
    position_capacity = max(0.0, initial_capital * max_position_pct / 100 - current_position_value)
    cash_capacity = max(0.0, cash - initial_capital * cash_reserve_pct / 100)
    return round(min(position_capacity, cash_capacity), 2)
