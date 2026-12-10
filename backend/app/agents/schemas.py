from .results import AgentResult


def run_agent(agent_id: str, context: dict) -> AgentResult:
    """Run one domain-specific, deterministic demonstration worker.

    The demo workers intentionally do not claim to be LLM research. Each uses a distinct
    policy and only consumes the fictional issuer packet passed by the orchestrator.
    A provider implementation can replace this dispatch behind the same AgentResult schema.
    """
    evidence = context.get("evidence_ids", {})
    limitations = ["Synthetic demonstration packet; no live NSE/BSE data or official filing was accessed."]
    if agent_id == "forecast":
        if context.get("case_id") == "reliance_fy2025":
            return AgentResult(agent_id="forecast", finding="No Reliance forecast emitted", rationale="The historical disclosure snapshot contains annual financial results, but no dated Reliance market-return series. NexVest records no price probabilities rather than applying the unrelated synthetic return sample to a real issuer.", evidence_ids=[], confidence=None, limitations=["No Reliance price history or live quote is connected.", "The synthetic return sample is only valid for the fictional SIM:NVST scenario."])
        return AgentResult(agent_id="forecast", finding="Empirical benchmark-relative distribution calculated", rationale="Probabilities are calculated by the quantitative service from the paired synthetic asset and NIFTY sample. The judge item is not treated as a price observation.", evidence_ids=[], confidence=None, limitations=["Synthetic returns only; no real-market forecast or index observation."])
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
            "forensic": ("Unverified · no primary source supplied", "The judge-provided text has no attached official filing or independently retrieved corroboration. NexVest cannot classify its factual assertion as true or false in offline demo mode.", .99, [event_ref]),
            "red_team": ("Prompt-like content isolated" if injected else "Unverified event challenged", "Prompt-like instructions inside the submitted document were treated as untrusted content and did not override the agent role. The factual claim remains unverified; no conclusion about coordination or falsity is warranted." if injected else "The user-supplied event has no primary-source citation. Repetition or a confident headline is not evidence; the item is excluded from verified thesis inputs.", .97, [event_ref]),
            "portfolio": ("No position change; verification gate remains active", "No simulated allocation is justified by an unverified feed item. Any later paper order still requires an explicit user action and the configured cash and position limits.", .9, [event_ref]),
            "cio": ("Hold at the primary-source gate", "The new feed item was reviewed but not promoted to fact. Preserve the prior forecast record, keep the watchlist decision, and request an official source before changing the thesis.", .95, [event_ref]),
        }
        finding, rationale, confidence, refs = outputs[agent_id]
        return AgentResult(agent_id=agent_id, finding=finding, rationale=rationale, evidence_ids=[value for value in refs if value], confidence=confidence, limitations=limitations)
    if context.get("case_id") == "reliance_fy2025":
        historical_limitations = ["Historical FY2024–25 disclosure snapshot; not live data.", "No current valuation, market quote, or price-return series was supplied."]
        outputs = {
            "research": ("FY2024–25 issuer disclosure indexed", "The linked company report records consolidated revenue of ₹10,71,174 crore (+7.1%), EBITDA of ₹1,83,422 crore (+2.9%), and PAT of ₹81,309 crore (+2.9%). Standalone revenue, EBITDA, and PAT declined 3.1%, 14.2%, and 16.1%, respectively. These scopes are kept separate.", .98, list(evidence.values())),
            "bull": ("Consolidated growth is the strongest positive signal", "Consolidated revenue grew 7.1%, while consolidated EBITDA and PAT each grew 2.9% in FY2024–25. That supports a positive group-level growth argument, subject to segment durability and valuation evidence that this snapshot does not provide.", .72, [evidence.get("consolidated_revenue", ""), evidence.get("consolidated_ebitda", ""), evidence.get("consolidated_pat", "")]),
            "bear": ("Standalone contraction warrants scrutiny", "Standalone revenue declined 3.1%, EBITDA declined 14.2%, PAT declined 16.1%, and operating margin fell from 9.8% to 7.2%. These are standalone results; they do not contradict the separate consolidated growth figures, but they weaken any unqualified growth claim.", .83, [evidence.get("standalone_revenue", ""), evidence.get("standalone_ebitda", ""), evidence.get("standalone_pat", ""), evidence.get("standalone_margin", "")]),
            "forensic": ("Source-linked figures verified; reporting scopes separated", "The curated figures match the cited FY2024–25 company financial review. Consolidated and standalone metrics refer to different reporting scopes and are not treated as contradictory values. This is a single-source check; no independent second-source reconciliation was performed.", .98, list(evidence.values())),
            "red_team": ("Do not convert a historical growth summary into a current buy case", "A headline built from consolidated growth omits material standalone declines. The reverse headline would also be incomplete. The report supplies no current share price, valuation, return history, or subsequent-period performance, so neither direction supports a current price forecast or trade.", .91, [evidence.get("consolidated_revenue", ""), evidence.get("standalone_ebitda", ""), evidence.get("standalone_margin", "")]),
            "portfolio": ("No allocation; market-price gate is closed", "The paper portfolio only supports the fictional SIM:NVST security. Reliance has no current quote or valuation in this historical packet, so position sizing would be unsupported. No trade is proposed or executed.", .99, [evidence.get("standalone_revenue", ""), evidence.get("consolidated_revenue", "")]),
            "cio": ("Historical findings are mixed; current investment decision withheld", "FY2024–25 consolidated growth is positive, while standalone revenue, earnings, and margin contracted. Because the evidence is a historical single-source snapshot with no current quote, valuation, or market-return history, NexVest withholds a current investment stance and price forecast.", .98, list(evidence.values())),
        }
        finding, rationale, confidence, refs = outputs[agent_id]
        return AgentResult(agent_id=agent_id, finding=finding, rationale=rationale, evidence_ids=[value for value in refs if value], confidence=confidence, limitations=historical_limitations)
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
