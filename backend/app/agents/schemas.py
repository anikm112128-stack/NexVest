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
        return AgentResult(agent_id="forecast", finding="Empirical scenario distribution recalculated", rationale="Probability values are calculated separately by the forecasting service from fixed synthetic returns. This agent status does not express directional confidence.", evidence_ids=[], confidence=None, limitations=["Synthetic returns only; not a real-market forecast."])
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
