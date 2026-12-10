import asyncio
import logging
from datetime import datetime, timezone
from uuid import uuid4

from .agents.registry import AGENT_BY_ID
from .agents.provider import execute_agent
from .agents.handbook_audit import audit_handbook_compliance
from .config import AGENT_STEP_DELAY_SECONDS, RELIANCE_SYMBOL, VECTOR_SEARCH_ENABLED
from .data_sources.reliance_fy2025 import EVIDENCE as RELIANCE_EVIDENCE
from .data_sources.reliance_fy2025 import PACKET as RELIANCE_PACKET
from .data_sources.reliance_fy2025 import SOURCE as RELIANCE_SOURCE
from .data_sources.reliance_fy2025 import SOURCE_DATE as RELIANCE_SOURCE_DATE
from .data_sources.reliance_fy2025 import SOURCE_URL as RELIANCE_SOURCE_URL
from .data_sources.market_fundamentals import evidence_for_symbol
from .database import engine
from .forecasting import compute_forecast
from .market_model import load_model_card, prediction_status, public_model_summary
from .research.embeddings import embed_texts
from .rumour_detection import analyze_rumour_demo
from .store import MAX_EVENT_HISTORY, now_iso

log = logging.getLogger("nexvest.orchestration")

DEMO_PACKET = {
    "symbol": "SIM:NVST", "company": "NexVest Demo Industries", "sector": "Industrials",
    "metrics": {"revenue_growth_yoy_pct": 11.0, "operating_margin_change_pp": -1.4, "cash_conversion": 0.74, "backlog_growth_yoy_pct": 17.0, "top_customer_concentration_pct": 38.0},
}
EVIDENCE_SEEDS = [
    ("financials", "Revenue +11%; operating margin −1.4 pp; cash conversion 0.74×", "metric", "Synthetic demo dataset · financial worksheet", "2025-09-30", "Fictional scenario figures; internally coherent sample only. Not an official filing or real issuer data."),
    ("backlog", "Reported demo backlog growth of 17% YoY", "claim", "Synthetic demo dataset · order book worksheet", "2025-09-30", "The demo packet provides no independent backlog conversion evidence."),
    ("concentration", "Top-customer exposure of 38% in the demo packet", "risk", "Synthetic demo dataset · customer mix worksheet", "2025-09-30", "Concentration statistic is synthetic and is not verified against a real source."),
    ("rumour", "Repeated demo posts claim a large unannounced contract", "rumour", "Synthetic demo posts · fictional propagation sample", "2025-10-01", "Four similarly worded demo posts lack an origin and independent corroboration. No conclusion of coordinated activity is warranted."),
    ("source", "No official exchange disclosure supplied", "source", "Source availability record", "2025-10-01", "Primary-source retrieval is unavailable in demo mode; financial claims remain externally unverified."),
]


def _case_profile(item: dict) -> dict:
    if item.get("symbol") == RELIANCE_SYMBOL:
        evidence = [
            {**seed, "source": RELIANCE_SOURCE, "source_url": RELIANCE_SOURCE_URL, "date": RELIANCE_SOURCE_DATE, "agent": "research", "data_mode": "historical_snapshot"}
            for seed in RELIANCE_EVIDENCE
        ]
        return {"case_id": "reliance_fy2025", "data_mode": "historical_snapshot", "packet": RELIANCE_PACKET, "evidence": evidence, "rumour": None}

    evidence = [
        {"key": key, "label": label, "type": kind, "source": source, "date": date, "detail": detail, "status": "unverified", "agent": "research", "data_mode": "synthetic_demo"}
        for key, label, kind, source, date, detail in EVIDENCE_SEEDS
    ]
    return {"case_id": "synthetic_demo", "data_mode": "synthetic_demo", "packet": DEMO_PACKET, "evidence": evidence, "rumour": analyze_rumour_demo()}


def _market_model_evidence(card: dict, summary: dict) -> dict:
    metrics = summary["test_metrics"]
    return {
        "key": "market_model",
        "label": "NSE/BSE return classifier · chronological holdout evaluation",
        "type": "model",
        "source": summary["source"],
        "source_url": summary["source_url"],
        "date": summary["dataset_last_observation"],
        "detail": (
            f"Model {summary['model']} uses {summary['training_sample_count']} five-session-spaced training examples "
            f"across {summary['training_ticker_count']} tickers. The untouched test window {summary['test_issue_from']} "
            f"to {summary['test_issue_to']} contains {metrics['samples']} overlapping 20-session outcomes. "
            f"Accuracy was {metrics['accuracy']:.4f} vs class-frequency baseline {metrics['baseline_accuracy']:.4f}; "
            f"three-class Brier score was {metrics['brier']:.4f} vs baseline {metrics['baseline_brier']:.4f}. "
            f"Probabilities are not calibrated. Prices in this sample stop at {summary['dataset_last_observation']}; "
            "this evaluation is not a current market forecast."
        ),
        "status": "model_evaluation",
        "agent": "forecast",
        "data_mode": "historical_training",
    }


class Orchestrator:
    def __init__(self, store):
        self.store = store
        self._investigation_locks: dict[str, asyncio.Lock] = {}

    def _lock_for(self, investigation_id: str) -> asyncio.Lock:
        return self._investigation_locks.setdefault(investigation_id, asyncio.Lock())

    def _emit(self, investigation_id: str, kind: str, message: str, agent_id: str | None = None, data: dict | None = None):
        event = {"id": str(uuid4()), "investigation_id": investigation_id, "kind": kind, "agent_id": agent_id, "agent_name": AGENT_BY_ID.get(agent_id, {}).get("name") if agent_id else None, "message": message, "timestamp": now_iso(), "data": data or {}}
        self.store.bus.publish(investigation_id, event)
        investigation = self.store.investigations.get(investigation_id)
        if investigation is not None:
            history = investigation.setdefault("events", [])
            history.append(event)
            if len(history) > MAX_EVENT_HISTORY:
                del history[:-MAX_EVENT_HISTORY]
            investigation["updated_at"] = event["timestamp"]
        return event

    def _handbook_audit(self, investigation_id: str, report: dict, forecast: dict | None, data_mode: str) -> dict:
        agent_results = {
            agent_id: self.store.agent_outputs.get(f"{investigation_id}:{agent_id}", {})
            for agent_id in AGENT_BY_ID
        }
        return audit_handbook_compliance(
            agent_results=agent_results,
            evidence=self.store.evidence.get(investigation_id, []),
            forecast=forecast,
            report=report,
            data_mode=data_mode,
        )

    async def _agent(self, investigation_id: str, agent_id: str, task: str, context: dict):
        agent = AGENT_BY_ID[agent_id]
        state_key = f"{investigation_id}:{agent_id}"
        self.store.agent_states[state_key] = "working"
        started_at = now_iso()
        self._emit(investigation_id, "agent.started", f"{agent['name']} started: {task}", agent_id, {"task": task, "started_at": started_at})
        if AGENT_STEP_DELAY_SECONDS:
            await asyncio.sleep(AGENT_STEP_DELAY_SECONDS)
        result = await execute_agent(agent_id, context)
        self.store.agent_states[state_key] = "complete"
        output_key = f"{investigation_id}:{agent_id}"
        self.store.agent_outputs[output_key] = result
        while len(self.store.agent_outputs) > 200:
            self.store.agent_outputs.pop(next(iter(self.store.agent_outputs)))
        self.store.save_agent_execution(investigation_id, agent_id, task, result, started_at)
        self._emit(investigation_id, "agent.completed", f"{agent['name']}: {result['finding']}", agent_id, {"task": task, "result": result})
        return result

    async def run(self, investigation_id: str):
        async with self._lock_for(investigation_id):
            await self._run_locked(investigation_id)

    async def _run_locked(self, investigation_id: str):
        item = self.store.investigations[investigation_id]
        profile = _case_profile(item)
        model_card = load_model_card()
        market_model = public_model_summary(model_card)
        market_status = prediction_status(item["symbol"])
        profile["evidence"].extend(evidence_for_symbol(item["symbol"]))
        if model_card and market_model:
            profile["evidence"].append(_market_model_evidence(model_card, market_model))
        self.store.update_investigation(investigation_id, status="running")
        try:
            self._emit(investigation_id, "investigation.started", "Investigation started. Events below are emitted by backend agent executions.", "cio", {"mode": profile["data_mode"], "case_id": profile["case_id"]})
            await self._agent(investigation_id, "cio", "Set evidence-first research plan", {"evidence_ids": {}})

            evidence_refs = {}
            for seed in profile["evidence"]:
                key = seed["key"]
                record = {**seed, "id": str(uuid4())}
                self.store.add_evidence(investigation_id, record)
                evidence_refs[key] = record["id"]
                self._emit(investigation_id, "evidence.added", f"Research packet added: {record['label']}", "research", {"evidence": record})
            try:
                indexed = await embed_texts([f"{row['label']} {row['detail']}" for row in self.store.evidence[investigation_id]]) if VECTOR_SEARCH_ENABLED and engine.dialect.name == "postgresql" else None
            except Exception:
                log.exception("Evidence embedding failed; continuing with source-linked lexical evidence")
                indexed = None
            if indexed:
                model, vectors = indexed
                for record, vector in zip(self.store.evidence[investigation_id], vectors):
                    self.store.save_embedding(record["id"], vector, model)
            packet_context = {"company": item["company"], "symbol": item["symbol"], "packet": profile["packet"], "case_id": profile["case_id"], "evidence_ids": evidence_refs, "evidence": self.store.evidence.get(investigation_id, []), "market_model": market_model, "market_prediction_status": market_status}
            research = await self._agent(investigation_id, "research", "Assemble sourced company dossier", packet_context)
            bull, bear = await asyncio.gather(
                self._agent(investigation_id, "bull", "Develop an evidence-led upside thesis", {**packet_context, "research": research}),
                self._agent(investigation_id, "bear", "Stress-test downside risks and earnings quality", {**packet_context, "research": research}),
            )
            self._emit(investigation_id, "debate.opened", "Bull and Bear submissions are in; evidence-linked challenge round opened.", "cio", {"bull": bull, "bear": bear})
            self.store.save_debate(investigation_id, "bull", bull["rationale"], bull["evidence_ids"])
            self.store.save_debate(investigation_id, "bear", bear["rationale"], bear["evidence_ids"])
            await self._agent(investigation_id, "forensic", "Reconcile claims with the supplied source record", {**packet_context, "arguments": [bull, bear]})
            red = await self._agent(investigation_id, "red_team", "Challenge assumptions and source integrity", {**packet_context, "arguments": [research, bull, bear]})
            rumour = profile["rumour"]
            if rumour:
                self._emit(investigation_id, "rumour.scored", f"Rumour pattern score {rumour['score']}/100 · unverified, not a coordination finding.", "red_team", {"rumour": rumour})
            if profile["case_id"] == "reliance_fy2025":
                forecast = None
                forecast_agent = await self._agent(investigation_id, "forecast", "Check whether a source-valid issuer return history exists", packet_context)
            else:
                forecast = compute_forecast(item["symbol"], investigation_id)
                forecast_agent = await self._agent(investigation_id, "forecast", "Review the calculated 20-session benchmark-relative distribution", {**packet_context, "dataset": "demo_returns.csv", "quantitative_result": forecast})
                self.store.save_forecast(forecast)
                self._emit(investigation_id, "forecast.recorded", "A pre-outcome empirical scenario forecast was recorded from the disclosed synthetic return sample.", "forecast", {"forecast": forecast})
            portfolio = await self._agent(investigation_id, "portfolio", "Apply demo risk limits; do not route an order", {**packet_context, "forecast": forecast})
            cio = await self._agent(investigation_id, "cio", "Resolve the review on evidence quality and risk gates", {**packet_context, "arguments": [bull, bear, red, portfolio], "forecast": forecast})
            historical_case = profile["case_id"] == "reliance_fy2025"
            report = {"summary": cio["rationale"], "decision": "HISTORICAL RESEARCH ONLY · NO CURRENT STANCE" if historical_case else "WATCHLIST · PRIMARY-SOURCE GATE", "sentiment": "Mixed historical indicators" if historical_case else "Neutral / evidence incomplete", "quality": "Single-source historical disclosure snapshot" if historical_case else "Low external verification", "bull": bull, "bear": bear, "forensic": self.store.agent_outputs[f"{investigation_id}:forensic"], "red_team": red, "portfolio": portfolio, "research": research, "forecast_agent": forecast_agent, "cio": cio, "forecast": forecast, "forecast_model": market_model, "rumour": rumour, "limitations": (["Historical FY2024–25 issuer report plus supplemental as-reported records; the supplemental dataset is not independently reconciled to original filings.", "No current price or valuation was accessed; the price sample ends 2026-06-10 and fails the 10-day freshness gate.", "The trained NSE/BSE model passed a dated holdout comparison by a modest margin; probabilities are not calibrated and overlapping windows are not independent.", "No current investment recommendation or price forecast is produced."] if historical_case else ["Entire issuer packet is synthetic and fictional.", "No live quote, filing, financial statement, or news source was accessed.", "Scenario probabilities use only the disclosed synthetic return sample; the NSE/BSE classifier is evaluated separately and is not applied to fictional SIM:NVST.", "The real-data model uses a 99-symbol sample through 2026-06-10; its probabilities are uncalibrated and the current sample is stale."])}
            report["handbook_audit"] = self._handbook_audit(investigation_id, report, forecast, profile["data_mode"])
            self.store.update_investigation(investigation_id, status="completed", report=report, forecast=forecast, evidence_count=len(self.store.evidence.get(investigation_id, [])), sentiment=report["sentiment"])
            self._emit(investigation_id, "investigation.completed", "Evidence review complete. Final state: watchlist; primary-source verification required.", "cio", {"report": report, "evidence_count": len(self.store.evidence[investigation_id])})
            self.store.agent_states[f"{investigation_id}:cio"] = "complete"
            log.info("Investigation %s completed", investigation_id)
        except Exception as exc:
            log.exception("Investigation %s failed", investigation_id)
            self.store.agent_states[f"{investigation_id}:cio"] = "failed"
            self.store.update_investigation(investigation_id, status="failed")
            self._emit(investigation_id, "investigation.failed", "Investigation stopped. Review backend service logs for details.", "cio", {"error": "backend_execution_failed"})
        finally:
            prefix = f"{investigation_id}:"
            for key, status in tuple(self.store.agent_states.items()):
                if key.startswith(prefix) and status in {"working", "complete"}:
                    self.store.agent_states[key] = "idle"

    async def rerun_with_feed_item(self, investigation_id: str, feed_item: dict):
        async with self._lock_for(investigation_id):
            await self._rerun_with_feed_item_locked(investigation_id, feed_item)

    async def _rerun_with_feed_item_locked(self, investigation_id: str, feed_item: dict):
        item = self.store.investigations[investigation_id]
        profile = _case_profile(item)
        previous_report = item.get("report") or {}
        previous_forecast = item.get("forecast") or {}
        self.store.update_investigation(investigation_id, status="running")
        self._emit(investigation_id, "judge_feed.received", "Judge-supplied scenario added as untrusted input; specialist review is restarting.", "cio", {"feed_item": feed_item})
        evidence = {
            "id": str(uuid4()),
            "label": feed_item["title"],
            "type": "rumour" if feed_item["kind"] == "unverified_claim" else "risk",
            "status": "untrusted" if feed_item["kind"] == "poisoned_document" else "unverified",
            "source": "Judge-supplied scenario · hypothetical / unverified",
            "date": feed_item["created_at"],
            "detail": feed_item["content"],
            "agent": "research",
            "data_mode": "user_supplied_simulation",
        }
        self.store.add_evidence(investigation_id, evidence)
        refs = {}
        for record in self.store.evidence.get(investigation_id, []):
            if record["type"] == "metric": refs.setdefault("financials", record["id"])
            elif record["type"] == "claim": refs.setdefault("backlog", record["id"])
            elif record["type"] == "risk": refs.setdefault("concentration", record["id"])
            elif record["type"] == "rumour": refs.setdefault("rumour", record["id"])
            elif record["type"] == "model": refs.setdefault("market_model", record["id"])
            elif record["type"] == "financial_statement": refs.setdefault(record.get("key", "financial_statement"), record["id"])
        refs["judge_event"] = evidence["id"]
        model_card = load_model_card()
        market_model = public_model_summary(model_card)
        context = {"company": item["company"], "symbol": item["symbol"], "packet": profile["packet"], "case_id": profile["case_id"], "evidence_ids": refs, "evidence": self.store.evidence.get(investigation_id, []), "market_model": market_model, "market_prediction_status": prediction_status(item["symbol"]), "judge_item": feed_item}
        try:
            await self._agent(investigation_id, "cio", "Reopen the case and set a verification-first review plan", context)
            research = await self._agent(investigation_id, "research", "Re-index the new feed item as untrusted evidence", context)
            bull, bear = await asyncio.gather(
                self._agent(investigation_id, "bull", "Reassess upside without promoting unverified claims", {**context, "research": research}),
                self._agent(investigation_id, "bear", "Reassess downside and source risk", {**context, "research": research}),
            )
            self._emit(investigation_id, "debate.opened", "Bull and Bear re-submitted after the judge feed item.", "cio", {"bull": bull, "bear": bear, "feed_item_id": feed_item["id"]})
            self.store.save_debate(investigation_id, "bull", bull["rationale"], bull["evidence_ids"])
            self.store.save_debate(investigation_id, "bear", bear["rationale"], bear["evidence_ids"])
            forensic = await self._agent(investigation_id, "forensic", "Verify the user-supplied item against connected primary sources", {**context, "arguments": [bull, bear]})
            red = await self._agent(investigation_id, "red_team", "Check for manipulation, unsupported assertions, and injected instructions", {**context, "arguments": [research, bull, bear, forensic]})
            shock = feed_item["kind"] if feed_item["kind"] in {"rbi_rate_hike", "crude_spike", "earnings_miss", "market_drawdown", "regulatory_change"} else (previous_forecast.get("shock") if previous_forecast else None)
            historical_case = profile["case_id"] == "reliance_fy2025"
            if historical_case:
                forecast = None
                forecast_agent = await self._agent(investigation_id, "forecast", "Check for valid historical issuer price data; do not infer from the synthetic sample", context)
            else:
                forecast = compute_forecast(item["symbol"], investigation_id, shock=shock)
                forecast_agent = await self._agent(investigation_id, "forecast", "Review the recalculated benchmark-relative scenario without using text as price data", {**context, "quantitative_result": forecast})
                self.store.save_forecast(forecast)
                self._emit(investigation_id, "forecast.recorded", "A new benchmark-relative scenario record was appended; prior probabilities were preserved.", "forecast", {"forecast": forecast})
            portfolio = await self._agent(investigation_id, "portfolio", "Apply the existing paper risk gate; do not place an order", {**context, "forecast": forecast})
            cio = await self._agent(investigation_id, "cio", "Resolve the update using source quality and portfolio constraints", {**context, "arguments": [bull, bear, forensic, red, portfolio], "forecast": forecast})
            history = list(previous_report.get("review_history", []))
            history.append({"reviewed_at": now_iso(), "feed_item_id": feed_item["id"], "previous_decision": previous_report.get("decision"), "previous_forecast_id": previous_forecast.get("id"), "summary": previous_report.get("summary")})
            report = {**previous_report, "summary": cio["rationale"], "decision": "HISTORICAL REVIEW ONLY · NO CURRENT STANCE" if historical_case else "WATCHLIST · PRIMARY-SOURCE GATE", "sentiment": "Mixed historical indicators" if historical_case else "Neutral / evidence incomplete", "bull": bull, "bear": bear, "forensic": forensic, "red_team": red, "portfolio": portfolio, "research": research, "forecast_agent": forecast_agent, "cio": cio, "forecast": forecast, "forecast_model": market_model, "review_history": history, "scenario_review": {"item": feed_item, "verification": "unverified", "injection_detected": red["finding"] == "Prompt-like content isolated", "forecast_method": "No issuer forecast was emitted because the historical price sample fails the freshness gate." if historical_case else "The selected hypothetical stress changes only the synthetic asset-return sample; claim and document text never become numeric observations.", "decision": "No trade; primary-source verification remains required."}}
            report["handbook_audit"] = self._handbook_audit(investigation_id, report, forecast, profile["data_mode"])
            self.store.update_investigation(investigation_id, status="completed", report=report, forecast=forecast, evidence_count=len(self.store.evidence.get(investigation_id, [])), sentiment=report["sentiment"])
            self._emit(investigation_id, "scenario.reviewed", "The judge item was reviewed; unsupported claims remained outside verified thesis inputs.", "cio", {"report": report, "feed_item_id": feed_item["id"]})
            self._emit(investigation_id, "investigation.completed", "The updated investigation completed with the primary-source gate intact.", "cio", {"report": report, "evidence_count": len(self.store.evidence[investigation_id])})
        except Exception:
            log.exception("Judge-feed rerun failed for investigation %s", investigation_id)
            self.store.update_investigation(investigation_id, status="failed")
            self._emit(investigation_id, "investigation.failed", "Rerun stopped; the previous report and forecasts remain available.", "cio", {"error": "backend_execution_failed"})
        finally:
            prefix = f"{investigation_id}:"
            for key, status in tuple(self.store.agent_states.items()):
                if key.startswith(prefix) and status in {"working", "complete"}:
                    self.store.agent_states[key] = "idle"

    async def shock(self, investigation_id: str, kind: str):
        async with self._lock_for(investigation_id):
            return await self._shock_locked(investigation_id, kind)

    async def _shock_locked(self, investigation_id: str, kind: str):
        item = self.store.investigations[investigation_id]
        if item.get("status") != "completed":
            raise ValueError("A completed investigation is required before a shock can be applied.")
        if item.get("data_mode") != "synthetic_demo":
            raise ValueError("Hypothetical market shocks are available only for the SIM:NVST synthetic scenario; no Reliance price-return series is configured.")
        before = item.get("forecast")
        if before is None:
            raise ValueError("A completed investigation forecast is required before a shock can be applied.")
        names = {"rbi_rate_hike": "Unexpected RBI rate hike", "crude_spike": "Crude oil price spike", "earnings_miss": "Major earnings miss", "market_drawdown": "Sudden broad market drawdown", "regulatory_change": "Unexpected regulatory change"}
        self._emit(investigation_id, "shock.started", f"SIMULATION ONLY: applying {names[kind]} to the disclosed synthetic return history.", "cio", {"shock": kind, "before": before})
        result = await self._agent(investigation_id, "forecast", "Recalculate scenarios under a hypothetical shock", {"shock": kind, "prior_forecast": before})
        after = compute_forecast(item["symbol"], investigation_id, shock=kind)
        after["shock"] = kind
        self.store.save_forecast(after)
        impact = {"previous": before["probabilities"], "updated": after["probabilities"], "model_note": "Synthetic daily return sample with an explicit per-session stress shift; not a real market repricing.", "portfolio_value_at_risk_demo": self.store.portfolio_snapshot()["invested"] * {"rbi_rate_hike": .025, "crude_spike": .03, "earnings_miss": .045, "market_drawdown": .08, "regulatory_change": .035}[kind]}
        previous_report = item.get("report") or {}
        history = list(previous_report.get("review_history", []))
        history.append({"reviewed_at": now_iso(), "kind": "market_shock", "previous_forecast_id": before["id"], "previous_decision": previous_report.get("decision"), "summary": previous_report.get("summary")})
        updated_report = {**previous_report, "forecast": after, "review_history": history, "scenario_review": {"kind": kind, "verification": "hypothetical simulation", "forecast_method": impact["model_note"], "decision": previous_report.get("decision", "WATCHLIST · PRIMARY-SOURCE GATE")}}
        updated_report["handbook_audit"] = self._handbook_audit(investigation_id, updated_report, after, item["data_mode"])
        self.store.update_investigation(investigation_id, report=updated_report, forecast=after)
        self._emit(investigation_id, "shock.completed", f"Hypothetical shock recalculated the {after['horizon_days']}-session scenario distribution.", "forecast", {"shock": kind, "before": before, "after": after, "impact": impact, "agent_result": result})
        return {"before": before, "after": after, "impact": impact, "data_mode": "synthetic_demo", "label": "SIMULATION ONLY"}
