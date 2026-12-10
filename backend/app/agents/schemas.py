from .results import AgentResult


def run_agent(agent_id: str, context: dict) -> AgentResult:
    """Run one domain-specific, deterministic demonstration worker.

    The demo workers intentionally do not claim to be LLM research. Each uses a distinct
    policy and only consumes the fictional issuer packet passed by the orchestrator.
    A provider implementation can replace this dispatch behind the same AgentResult schema.
    """
    evidence = context.get("evidence_ids", {})
    business_evidence = {key: value for key, value in evidence.items() if key != "market_model"}
    limitations = ["Synthetic demonstration packet; no live NSE/BSE data or official filing was accessed."]
    if agent_id == "forecast":
        model = context.get("market_model") or {}
        model_ref = evidence.get("market_model")
        test = model.get("test_metrics") or {}
        model_summary = (
            f"A separate {model.get('model')} classifier was trained on {model.get('training_sample_count')} examples across "
            f"{model.get('training_ticker_count')} sample tickers and tested chronologically from {model.get('test_issue_from')} "
            f"to {model.get('test_issue_to')}. Holdout accuracy was {test.get('accuracy')} vs {test.get('baseline_accuracy')} "
            f"for the class-frequency baseline; Brier score was {test.get('brier')} vs {test.get('baseline_brier')}. "
            f"Its sample ends {model.get('dataset_last_observation')}; probabilities are not calibrated."
        ) if model else "No trained NSE/BSE market model is available."
        if context.get("case_id") == "reliance_fy2025":
            status = context.get("market_prediction_status") or {}
            if status.get("status") == "stale_data":
                finding = "Current Reliance forecast withheld · sample price data is stale"
                freshness = f"The latest Reliance observation is {status.get('latest_observation')} ({status.get('age_days')} calendar days old); NexVest blocks the forecast after its 10-day freshness limit."
            elif status.get("status") == "forecast_ready":
                finding = "Historical model output available; no live stance"
                freshness = "The available model output is tied to its dated sample observation and is not presented as a live quote."
            else:
                finding = "No Reliance forecast emitted"
                freshness = "No sufficiently fresh, source-valid Reliance return history is available."
            return AgentResult(agent_id="forecast", finding=finding, rationale=f"{model_summary} {freshness} No current price probabilities are emitted.", evidence_ids=[model_ref] if model_ref else [], confidence=None, limitations=["Training sample is a 99-symbol research slice and is stale for current-market forecasts.", "The held-out test windows overlap and the model probabilities are not calibrated.", "The unrelated synthetic SIM:NVST return sample is not applied to Reliance."])
        demo_summary = "Probabilities are calculated by the quantitative service from the paired synthetic asset and NIFTY sample; the NSE/BSE classifier is evaluated separately and is not applied to fictional SIM:NVST."
        return AgentResult(agent_id="forecast", finding="Synthetic scenario distribution calculated; trained market model evaluated separately", rationale=f"{demo_summary} {model_summary} The judge item is not treated as a price observation.", evidence_ids=[model_ref] if model_ref else [], confidence=None, limitations=["Shown probabilities use synthetic returns only; they are not a real-market forecast.", "The separate real-data model is uncalibrated and the underlying price sample is stale."])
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
        supplemental = [row for row in context.get("evidence", []) if row.get("type") == "financial_statement"]
        latest_supplement = max((row.get("date", "") for row in supplemental), default="")
        supplemental_note = f" The packet also includes {len(supplemental)} point-in-time secondary financial rows with announcements through {latest_supplement}; they remain unverified until matched to issuer filings." if supplemental else ""
        historical_limitations = ["Historical FY2024–25 disclosure snapshot plus secondary as-reported rows; not live data.", "The secondary fundamentals sample is not independently reconciled to original issuer filings.", "No current valuation, market quote, or fresh price-return series was supplied."]
        outputs = {
            "research": ("FY2024–25 issuer disclosure and dated secondary rows indexed", "The linked company report records consolidated revenue of ₹10,71,174 crore (+7.1%), EBITDA of ₹1,83,422 crore (+2.9%), and PAT of ₹81,309 crore (+2.9%). Standalone revenue, EBITDA, and PAT declined 3.1%, 14.2%, and 16.1%, respectively. These scopes are kept separate." + supplemental_note, .98, list(business_evidence.values())),
            "bull": ("Consolidated growth is the strongest positive signal", "Consolidated revenue grew 7.1%, while consolidated EBITDA and PAT each grew 2.9% in FY2024–25. That supports a positive group-level growth argument, subject to segment durability and valuation evidence that this snapshot does not provide.", .72, [evidence.get("consolidated_revenue", ""), evidence.get("consolidated_ebitda", ""), evidence.get("consolidated_pat", "")]),
            "bear": ("Standalone contraction warrants scrutiny", "Standalone revenue declined 3.1%, EBITDA declined 14.2%, PAT declined 16.1%, and operating margin fell from 9.8% to 7.2%. These are standalone results; they do not contradict the separate consolidated growth figures, but they weaken any unqualified growth claim.", .83, [evidence.get("standalone_revenue", ""), evidence.get("standalone_ebitda", ""), evidence.get("standalone_pat", ""), evidence.get("standalone_margin", "")]),
            "forensic": ("Issuer figures checked; secondary rows remain unverified", "The curated FY2024–25 figures match the cited company financial review. Consolidated and standalone metrics refer to different reporting scopes and are not treated as contradictory. The additional as-reported sample rows carry announcement dates, but no original filing links were supplied to reconcile them; those rows remain unverified. The issuer figures are a single-source check, not independent second-source verification.", .98, list(business_evidence.values())),
            "red_team": ("Do not convert a historical growth summary into a current buy case", "A headline built from consolidated growth omits material standalone declines. The reverse headline would also be incomplete. The report supplies no current share price, valuation, return history, or subsequent-period performance, so neither direction supports a current price forecast or trade.", .91, [evidence.get("consolidated_revenue", ""), evidence.get("standalone_ebitda", ""), evidence.get("standalone_margin", "")]),
            "portfolio": ("No allocation; market-price gate is closed", "The paper portfolio only supports the fictional SIM:NVST security. Reliance has no current quote or valuation in this historical packet, so position sizing would be unsupported. No trade is proposed or executed.", .99, [evidence.get("standalone_revenue", ""), evidence.get("consolidated_revenue", "")]),
            "cio": ("Historical findings are mixed; current investment decision withheld", "FY2024–25 consolidated growth is positive, while standalone revenue, earnings, and margin contracted. Supplemental quarterly rows offer dated context but remain unverified pending original filings. The market-data sample is stale and supplies no current quote or valuation, so NexVest withholds a current stance and price forecast.", .98, list(business_evidence.values())),
        }
        finding, rationale, confidence, refs = outputs[agent_id]
        return AgentResult(agent_id=agent_id, finding=finding, rationale=rationale, evidence_ids=[value for value in refs if value], confidence=confidence, limitations=historical_limitations)
    outputs = {
        "research": ("Dossier assembled", "Synthetic packet shows 11% year-over-year revenue growth, a 1.4 percentage-point operating-margin contraction, and 0.74x cash conversion. The backlog is 17% higher year-over-year, but conversion is not independently evidenced.", .86, [evidence.get("financials", "")]),
        "bull": ("Moderate upside case", "If the 17% backlog increase converts to orders and revenue growth persists, scale benefits could support future earnings. The packet's revenue trend is the strongest positive signal.", .61, [evidence.get("financials", ""), evidence.get("backlog", "")]),
        "bear": ("Downside case remains material", "Revenue growth is lower quality while operating margin contracts and cash conversion trails reported earnings. A 38% top-customer exposure in the synthetic packet increases execution risk.", .66, [evidence.get("financials", ""), evidence.get("concentration", "")]),
        "forensic": ("Internally consistent; externally unverified", "The supplied synthetic figures reconcile to the demo packet. No primary exchange filing or official company disclosure was retrieved, so the figures are not verified facts about a real issuer.", .98, list(business_evidence.values())),
        "red_team": ("Consensus challenged", "Both theses depend on a backlog-conversion assumption with no independent confirmation. Similar wording repeated across four synthetic posts has no traceable origin; repetition alone does not establish coordination or falsity.", .9, [evidence.get("backlog", ""), evidence.get("rumour", "")]),
        "portfolio": ("Watchlist; no automatic trade", "The committee evidence is incomplete and the packet's margin and customer-concentration risks remain unresolved. The decision is watchlist only; a paper trade requires an explicit user action and a completed investigation.", .82, [evidence.get("financials", ""), evidence.get("concentration", "")]),
        "cio": ("Hold at evidence gate", "Evidence quality and portfolio constraints outweigh the directional arguments. Keep the company on the watchlist and request an independent primary-source filing before any paper allocation.", .84, list(business_evidence.values())),
    }
    finding, rationale, confidence, refs = outputs[agent_id]
    return AgentResult(agent_id=agent_id, finding=finding, rationale=rationale, evidence_ids=[x for x in refs if x], confidence=confidence, limitations=limitations)
