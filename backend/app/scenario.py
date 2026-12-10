"""Transparent briefs for the Market Shock round.

Every number here is derived from the recorded forecast distributions and the
disclosed return sample. The brief is an explanation of a hypothetical
scenario, never a prediction or a trade instruction.
"""

from __future__ import annotations

from .portfolio.risk import historical_var_amount

SEVERITY_LABELS = {1: "mild", 2: "standard", 3: "severe"}


def probability_delta(before: dict, after: dict) -> dict:
    """Signed change per bucket, keeping buckets that exist on either side."""
    keys = list(before) + [key for key in after if key not in before]
    return {key: round(after.get(key, 0) - before.get(key, 0), 4) for key in keys}


def describe_shock(*, shock: str, shock_name: str, severity: int, before: dict, after: dict, returns: list[float] | None, invested: float, market: dict | None = None) -> dict:
    """Human-readable impact of one hypothetical shock session."""
    delta = probability_delta(before["probabilities"], after["probabilities"])
    var = historical_var_amount(returns or [], invested)
    down_before, down_after = before["probabilities"]["down_5"], after["probabilities"]["down_5"]
    horizon = after["horizon_days"]
    severity_label = SEVERITY_LABELS.get(severity, "standard")
    headline = f"{shock_name} ({severity_label}) shifts the {horizon}-session downside estimate from {down_before:.1%} to {down_after:.1%}."
    plain_language = [
        f"Think of this as a what-if, not a prediction: we re-ran the same historical sample with a hypothetical {shock_name} applied.",
        f"The chance of losing 5% or more over the next {horizon} sessions moved from {down_before:.1%} to {down_after:.1%}.",
        f"The chance of staying within ±5% is now {after['probabilities']['range_5']:.1%}.",
    ]
    if var is not None and invested > 0:
        plain_language.append(f"The paper portfolio has ₹{invested:,.0f} invested. A one-day bad case (95% historical VaR) is roughly ₹{var:,.0f}.")
    elif var is not None:
        plain_language.append("No paper capital is invested, so the rupee risk is ₹0. The probability shift still informs position sizing.")
    else:
        plain_language.append("The return sample is too small for a meaningful value-at-risk estimate, so no rupee risk figure is shown.")
    if market and market.get("price") is not None:
        plain_language.append(f"For context, {market.get('symbol', 'the issuer')} last marked at ₹{market['price']:,.0f} ({market.get('change_pct', 0):+.2f}% on the day).")
    return {
        "headline": headline,
        "severity": severity,
        "severity_label": severity_label,
        "probability_delta": delta,
        "plain_language": plain_language,
        "portfolio_impact": {"invested": round(invested, 2), "one_day_var_95": var, "downside_probability": down_after},
        "recommended_action": "No automatic trade. Re-check the thesis against the new distribution, then decide explicitly.",
        "caveat": "Hypothetical stress on a historical sample. Not a forecast of the future and not investment advice.",
    }
