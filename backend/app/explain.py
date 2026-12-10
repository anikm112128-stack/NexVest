"""Plain-language investor brief.

Turns a completed research report into short, jargon-light sentences for a
first-time investor, with a glossary for every technical term that survives.
Deterministic and derived only from the report - it never adds a new claim.
"""

from __future__ import annotations


def _pct(value, digits: int = 1) -> str:
    return f"{float(value) * 100:.{digits}f}%"


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in text.replace("\n", " ").split(".") if part.strip()]


def plain_language_brief(report: dict, *, company: str, symbol: str) -> dict:
    """Build a structured brief for someone new to investing."""
    metrics = report.get("metrics") or {}
    forecast = report.get("forecast") or {}
    probabilities = forecast.get("probabilities") or {}
    live = report.get("data_mode") == "live_delayed"
    decision = str(report.get("decision") or "WATCHLIST")
    glossary: list[dict] = []
    sections: list[dict] = []

    if live:
        changed = metrics.get("momentum_6m_pct")
        volatility = metrics.get("volatility_annualized_pct")
        drawdown = metrics.get("max_drawdown_pct")
        trend = "above" if metrics.get("above_sma50") else "below"
        looked_at = f"We pulled about a year of daily prices for {company} ({symbol}) from a free public data source. We did not read its annual report, filings or financial statements."
        found_parts = []
        if changed is not None:
            found_parts.append(f"Over that year the price changed {float(changed):+.1f}% and is currently {trend} its 50-day average price.")
        if volatility is not None:
            found_parts.append(f"Its price swings around a lot: about {float(volatility):.0f}% annualised volatility.")
            glossary.append({"term": "Volatility", "meaning": "How much a price jumps around. Higher volatility means bigger ups and downs."})
        if drawdown is not None:
            found_parts.append(f"At its worst stretch it fell {float(drawdown):.1f}% from a peak before recovering.")
            glossary.append({"term": "Drawdown", "meaning": "The drop from the highest value to the lowest point after it."})
        found = " ".join(found_parts) or "We only retrieved price history, which is not enough to judge the business."
        could_go_wrong = "Price history says nothing about whether the company earns money, has debt problems, or is well run. One delayed data source can also be wrong or stale. A cheap-looking price can keep falling."
    else:
        looked_at = f"We examined a practice case for {company} ({symbol}). Every number in it is made up for the exercise: sales growth, profit margin, cash conversion, customer concentration and a repeated rumour. No real company was studied."
        # Derive the narrative from the same metrics the case recorded so the
        # brief can never drift from the demo packet.
        found_parts = []
        if metrics.get("revenue_growth_yoy_pct") is not None:
            found_parts.append(f"grew sales {float(metrics['revenue_growth_yoy_pct']):.0f}%")
        if metrics.get("operating_margin_change_pp") is not None:
            margin = float(metrics["operating_margin_change_pp"])
            found_parts.append(f"its operating margin {'fell' if margin < 0 else 'rose'} {abs(margin):.1f} points")
        if metrics.get("cash_conversion") is not None:
            found_parts.append(f"it converted {float(metrics['cash_conversion']):.0%} of reported profit into cash")
        if metrics.get("top_customer_concentration_pct") is not None:
            found_parts.append(f"one customer is {float(metrics['top_customer_concentration_pct']):.0f}% of the business")
        found = f"The pretend company {'; '.join(found_parts)}." if found_parts else "The pretend company's figures are a practice packet; nothing here describes a real business."
        could_go_wrong = "The biggest customer could leave, margins could keep shrinking, and the rumour about a big new contract has no source we could check. Repetition of a claim is not proof."
        glossary.extend([
            {"term": "Operating margin", "meaning": "How much profit is left from sales after running the business. A falling margin means costs are eating more of each rupee."},
            {"term": "Cash conversion", "meaning": "How much of the profit a company reports actually shows up as cash."},
            {"term": "Customer concentration", "meaning": "How much of the business depends on its biggest customer. High concentration is risky."},
        ])
    sections.append({"heading": "What we looked at", "body": looked_at})
    sections.append({"heading": "What we found", "body": found})
    sections.append({"heading": "What could go wrong", "body": could_go_wrong})

    decision_body = f"Our conclusion was “{decision}”. "
    if "WATCHLIST" in decision.upper():
        decision_body += "A watchlist is not a buy or a sell signal. It means we are keeping an eye on it until better evidence exists."
        glossary.append({"term": "Watchlist", "meaning": "Kept under observation with no position taken."})
    sections.append({"heading": "What we decided", "body": decision_body})

    if probabilities:
        down = probabilities.get("down_5", 0)
        up = probabilities.get("up_5", 0)
        forecast_line = f"If the next 20 trading sessions look like our sample, there was a {_pct(down)} chance of a fall of 5% or more and a {_pct(up)} chance of a rise of 5% or more."
        glossary.append({"term": "Empirical probability", "meaning": "How often something happened in the past sample we looked at. It is not a promise about the future."})
    else:
        forecast_line = "No probability forecast was recorded for this case."
    sections.append({"heading": "The odds we recorded", "body": forecast_line})

    brier = forecast.get("brier_score")
    scored = f" A later outcome has been recorded and the forecast scored {brier} (lower is better)." if brier is not None else ""
    if brier is not None:
        glossary.append({"term": "Brier score", "meaning": "A way to grade probability guesses. Lower is better; 0 is perfect."})
    sections.append({"heading": "What you could do next", "body": "If you are new to investing, do not act on one screen. Read the company's official filings, check whether the price you see is delayed, and ask yourself whether you could hold through the kind of fall shown above." + scored})

    one_liner = f"{company}: {decision.lower().replace('·', '–')}. " + ("Only price data was reviewed, so this is not a judgment on the business." if live else "This is a practice case with made-up numbers, not a real investment view.")
    all_text = " ".join(section["body"] for section in sections)
    sentences = _sentences(all_text)
    return {
        "title": "The same conclusion, without the jargon",
        "one_liner": one_liner,
        "sections": sections,
        "glossary": glossary,
        "readability": {
            "avg_words_per_sentence": round(sum(len(sentence.split()) for sentence in sentences) / max(len(sentences), 1), 1),
            "jargon_terms_defined": len(glossary),
        },
        "note": "Explained for a first-time investor. This is a research demonstration, not financial advice.",
    }
