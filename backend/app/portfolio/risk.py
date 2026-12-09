def assess_buy(*, cash: float, initial_capital: float, current_position_value: float, order_value: float, cash_reserve_pct: float, max_position_pct: float) -> list[str]:
    issues = []
    max_position = initial_capital * max_position_pct / 100
    reserve = initial_capital * cash_reserve_pct / 100
    if current_position_value + order_value > max_position:
        issues.append(f"Position limit: maximum demo exposure is ₹{max_position:,.0f}.")
    if cash - order_value < reserve:
        issues.append(f"Cash reserve: at least ₹{reserve:,.0f} must remain available.")
    return issues
