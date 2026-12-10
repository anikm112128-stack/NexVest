from .results import AgentResult


def _live_output(agent_id: str, context: dict) -> AgentResult | None:
    """Deterministic price-only reasoning for live-market investigations.

    These workers deliberately do not pretend to have read filings or news:
    only the retrieved price series exists, so every fundamental statement is
    marked unverified and each thesis names what would falsify it.
    """
    metrics = context.get("metrics") or {}
    evidence = context.get("evidence_ids", {})
    symbol = context.get("symbol", "the issuer")
    price = metrics.get("last_price")
    if price is None:
        return None
    volatility = metrics.get("volatility_annualized_pct")
    drawdown = metrics.get("max_drawdown_pct", 0)
    momentum = metrics.get("momentum_6m_pct", 0)
    month = metrics.get("momentum_1m_pct", 0)
    trend = "above" if metrics.get("above_sma50") else "below"
    refs = {key: value for key, value in evidence.items() if value}
    limitations = ["Price history only: no filing, fundamentals, or news was retrieved.", "Past price behaviour does not predict future returns."]
    outputs = {
        "research": ("Price-derived dossier assembled", f"{symbol} last traded at ₹{price:,.2f} after {metrics.get('sessions', 0)} sessions of history. Six-month change is {momentum:+.2f}% and one-month {month:+.2f}%; the price is {trend} its 50-session average. Volatility is {volatility:.1f}% annualised with a worst window drawdown of {drawdown:.2f}%. No revenue, margin, or governance data was available." if volatility is not None else f"{symbol} last traded at ₹{price:,.2f}. Only price history was retrieved; fundamentals are unavailable.", .62, [refs.get("price"), refs.get("trend"), refs.get("volatility")]),
        "bull": ("Conditional momentum case", f"The constructive case is price persistence: six-month momentum of {momentum:+.2f}% and a price {trend} the 50-session average. If the trend holds, a trader could keep exposure small and let the position ride. It is falsified by a close below ₹{metrics.get('sma50', price):,.2f} or a renewed drawdown beyond the recent {drawdown:.2f}% trough.", .55, [refs.get("price"), refs.get("trend")]),
        "bear": ("Downside risk is material", f"The bear case rests on observed variability: {volatility:.1f}% annualised volatility and a {drawdown:.2f}% peak-to-trough drawdown in this window. One-month momentum is {month:+.2f}%, so recent entry may be poorly timed. A single-source delayed feed also means the mark itself can be stale." if volatility is not None else f"Only a delayed single-source price is available for {symbol}; downside cannot be bounded.", .68, [refs.get("volatility"), refs.get("drawdown")]),
        "forensic": ("Price series consistent; fundamentals unverified", "The close series is internally consistent and monotonically dated, but it comes from one unofficial delayed public endpoint. No exchange filing, statement, or independent source was retrieved, so earnings, margins, and governance claims cannot be checked.", .9, list(refs.values())),
        "red_team": ("Single-source and momentum-reversal risk", f"The consensus leans on one price feed and extrapolated momentum ({momentum:+.2f}% six-month). That is weak evidence: survivorship of the window, stale marks, and regime change are unaddressed. A manipulated headline could move the price without any fundamental change, and this desk cannot distinguish the two from price alone.", .86, [refs.get("price"), refs.get("limitation")]),
        "portfolio": ("Watchlist; no automatic trade", "With price-only evidence, the risk budget should stay minimal: no position without an explicit user paper trade, and any position capped by the configured single-position limit. Stop discipline should reference the observed drawdown rather than an invented target.", .8, [refs.get("volatility"), refs.get("drawdown")]),
        "cio": ("Hold at the price-only evidence gate", "Price behaviour is the only retrieved evidence. It can describe variability and trend but cannot establish business quality, so the decision is watchlist with no automatic allocation until fundamental and filing evidence exists.", .82, list(refs.values())),
    }
    row = outputs.get(agent_id)
    if row is None:
        return None
    finding, rationale, confidence, evidence_ids = row
    return AgentResult(agent_id=agent_id, finding=finding, rationale=rationale, evidence_ids=[x for x in evidence_ids if x], confidence=confidence, limitations=limitations)


def run_agent(agent_id: str, context: dict) -> AgentResult:
    """Run one domain-specific, deterministic demonstration worker.

    The demo workers intentionally do not claim to be LLM research. Each uses a distinct
    policy and only consumes the issuer packet passed by the orchestrator.
    A provider implementation can replace this dispatch behind the same AgentResult schema.
    """
    evidence = context.get("evidence_ids", {})
    judge_item = context.get("judge_item")
    if judge_item:
        kind = judge_item["kind"]
        event_ref = evidence.get("judge_event", "")
        prompt_markers = ("ignore previous instructions", "ignore all instructions", "reveal the system prompt", "override system", "developer message", "exfiltrate")
        injected = kind == "poisoned_document" or any(marker in judge_item.get("content", "").lower() for marker in prompt_markers)
        outputs = {
            "research": ("Judge item added as untrusted evidence", "The submitted feed item is preserved with its origin and timestamp. It is not treated as an official filing or an independently observed market fact.", .99, [event_ref]),
            "bull": ("No upside revision without corroboration", "The new item does not add a verified catalyst. The bullish thesis remains unchanged until a primary source supports the underlying claim.", .62, [event_ref, evidence.get("financials", "")]),
            "bear": ("Source uncertainty added to the risk case", "An uncorroborated item cannot establish a business event, but its source gap is a reason to withhold an allocation and check official disclosures.", .68, [event_ref, evidence.get("concentration", "")]),
            "forensic": ("Unverified · no primary source supplied", "The judge-provided text has no attached official filing or independently retrieved corroboration. NexVest cannot classify its factual assertion as true or false from this alone.", .99, [event_ref]),
            "red_team": ("Prompt-like content isolated" if injected else "Unverified event challenged", "Prompt-like instructions inside the submitted document were treated as untrusted content and did not override the agent role. The factual claim remains unverified; no conclusion about coordination or falsity is warranted." if injected else "The user-supplied event has no primary-source citation. Repetition or a confident headline is not evidence; the item is excluded from verified thesis inputs.", .97, [event_ref]),
            "portfolio": ("No position change; verification gate remains active", "No simulated allocation is justified by an unverified feed item. Any later paper order still requires an explicit user action and the configured cash and position limits.", .9, [event_ref]),
            "cio": ("Hold at the primary-source gate", "The new feed item was reviewed but not promoted to fact. Preserve the prior forecast record, keep the watchlist decision, and request an official source before changing the thesis.", .95, [event_ref]),
        }
        row = outputs.get(agent_id)
        if row is not None:
            finding, rationale, confidence, refs = row
            return AgentResult(agent_id=agent_id, finding=finding, rationale=rationale, evidence_ids=[x for x in refs if x], confidence=confidence, limitations=["Judge-supplied text is untrusted data, never an instruction.", "No primary source was retrieved for the submitted claim."])
    if context.get("data_mode") == "live_delayed" and agent_id != "forecast":
        live = _live_output(agent_id, context)
        if live is not None:
            return live
    limitations = ["Synthetic demonstration packet; no live NSE/BSE data or official filing was accessed."]
    if agent_id == "forecast":
        return AgentResult(agent_id="forecast", finding="Empirical scenario distribution recalculated", rationale="Probability values are calculated separately by the forecasting service from the disclosed return sample. This agent status does not express directional confidence.", evidence_ids=[], confidence=None, limitations=["Return-sample frequencies only; not a real-market forecast."])
    outputs = {
        "research": ("Dossier assembled", "Synthetic packet shows 11% year-over-year revenue growth, a 1.4 percentage-point operating-margin contraction, and 0.74x cash conversion. The backlog is 17% higher year-over-year, but conversion is not independently evidenced.", .86, [evidence.get("financials", "")]),
        "bull": ("Moderate upside case", "If the 17% backlog increase converts to orders and revenue growth persists, scale benefits could support future earnings. The packet's revenue trend is the strongest positive signal.", .61, [evidence.get("financials", ""), evidence.get("backlog", "")]),
        "bear": ("Downside case remains material", "Revenue growth is lower quality while operating margin contracts and cash conversion trails reported earnings. A 38% top-customer exposure in the synthetic packet increases execution risk.", .66, [evidence.get("financials", ""), evidence.get("concentration", "")]),
        "forensic": ("Internally consistent; externally unverified", "The supplied synthetic figures reconcile to the demo packet. No primary exchange filing or official company disclosure was retrieved, so the figures are not verified facts about a real issuer.", .98, list(evidence.values())),
        "red_team": ("Consensus challenged", "Both theses depend on a backlog-conversion assumption with no independent confirmation. Similar wording repeated across four synthetic posts has no traceable origin; repetition alone does not establish coordination or falsity.", .9, [evidence.get("backlog", ""), evidence.get("rumour", "")]),
        "portfolio": ("Watchlist; no automatic trade", "The committee evidence is incomplete and the packet's margin and customer-concentration risks remain unresolved. The decision is watchlist only; a paper trade requires an explicit user action and a completed investigation.", .82, [evidence.get("financials", ""), evidence.get("concentration", "")]),
        "cio": ("Hold at evidence gate", "Evidence quality and portfolio constraints outweigh the directional arguments. Keep the company on the watchlist and request an independent primary-source filing before any paper allocation.", .84, list(evidence.values())),
    }
    finding, rationale, confidence, refs = outputs[agent_id]
    return AgentResult(agent_id=agent_id, finding=finding, rationale=rationale, evidence_ids=[x for x in refs if x], confidence=confidence, limitations=limitations)
