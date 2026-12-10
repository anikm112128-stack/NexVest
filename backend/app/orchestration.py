import asyncio
import logging
import random
from uuid import uuid4

from .agents.handbook_audit import audit_handbook_compliance
from .agents.provider import execute_agent
from .agents.registry import AGENT_BY_ID
from .config import AGENT_STEP_DELAY_SECONDS, DEMO_COMPANY, DEMO_SECTOR, DEMO_SYMBOL, VECTOR_SEARCH_ENABLED
from .database import engine
from .explain import plain_language_brief
from .forecasting import SYNTHETIC_RETURNS, compute_forecast, daily_returns
from .research.claims import build_claims_ledger
from .research.embeddings import embed_texts
from .research.price_metrics import price_metrics
from .rumour_detection import DEMO_RUMOUR_POSTS, analyze_rumour_demo
from .scenario import describe_shock
from .store import now_iso
from .verification.manipulation import scan_text

log = logging.getLogger("nexvest.orchestration")

# Small pause between agent stages so the event stream reads like a real
# orchestration. Configurable via AGENT_STEP_DELAY_SECONDS; tests set it to zero.
STEP_DELAY_SECONDS = AGENT_STEP_DELAY_SECONDS

DEMO_PACKET = {
    "symbol": DEMO_SYMBOL, "company": DEMO_COMPANY, "sector": DEMO_SECTOR,
    "metrics": {"revenue_growth_yoy_pct": 11.0, "operating_margin_change_pp": -1.4, "cash_conversion": 0.74, "backlog_growth_yoy_pct": 17.0, "top_customer_concentration_pct": 38.0},
}
EVIDENCE_SEEDS = [
    ("financials", "Revenue +11%; operating margin −1.4 pp; cash conversion 0.74×", "metric", "Synthetic demo dataset · financial worksheet", "2025-09-30", "Fictional scenario figures; internally coherent sample only. Not an official filing or real issuer data."),
    ("backlog", "Reported demo backlog growth of 17% YoY", "claim", "Synthetic demo dataset · order book worksheet", "2025-09-30", "The demo packet provides no independent backlog conversion evidence."),
    ("concentration", "Top-customer exposure of 38% in the demo packet", "risk", "Synthetic demo dataset · customer mix worksheet", "2025-09-30", "Concentration statistic is synthetic and is not verified against a real source."),
    ("rumour", "Repeated demo posts claim a large unannounced contract", "rumour", "Synthetic demo posts · fictional propagation sample", "2025-10-01", "Four similarly worded demo posts lack an origin and independent corroboration. No conclusion of coordinated activity is warranted."),
    ("source", "No official exchange disclosure supplied", "source", "Source availability record", "2025-10-01", "Primary-source retrieval is unavailable in demo mode; financial claims remain externally unverified."),
]
SHOCK_NAMES = {"rbi_rate_hike": "Unexpected RBI rate hike", "crude_spike": "Crude oil price spike", "earnings_miss": "Major earnings miss", "market_drawdown": "Sudden broad market drawdown", "regulatory_change": "Unexpected regulatory change"}


class Orchestrator:
    def __init__(self, store):
        self.store = store

    def _emit(self, investigation_id: str, kind: str, message: str, agent_id: str | None = None, data: dict | None = None):
        event = {"id": str(uuid4()), "investigation_id": investigation_id, "kind": kind, "agent_id": agent_id, "agent_name": AGENT_BY_ID.get(agent_id, {}).get("name") if agent_id else None, "message": message, "timestamp": now_iso(), "data": data or {}}
        self.store.bus.publish(investigation_id, event)
        investigation = self.store.investigations.get(investigation_id)
        if investigation is not None:
            investigation.setdefault("events", []).append(event)
            investigation["updated_at"] = event["timestamp"]
        return event

    async def _agent(self, investigation_id: str, agent_id: str, task: str, context: dict):
        agent = AGENT_BY_ID[agent_id]
        self.store.agent_states[agent_id] = "working"
        started_at = now_iso()
        self._emit(investigation_id, "agent.started", f"{agent['name']} started: {task}", agent_id, {"task": task, "started_at": started_at})
        await asyncio.sleep(STEP_DELAY_SECONDS)
        result = await execute_agent(agent_id, context)
        self.store.agent_states[agent_id] = "complete"
        self.store.agent_outputs[f"{investigation_id}:{agent_id}"] = result
        self.store.save_agent_execution(investigation_id, agent_id, task, result, started_at)
        self._emit(investigation_id, "agent.completed", f"{agent['name']}: {result['finding']}", agent_id, {"task": task, "result": result})
        return result

    async def _seed_evidence(self, investigation_id: str, item: dict | None = None, metrics: dict | None = None) -> dict:
        evidence_refs = {}
        item = item or self.store.investigations[investigation_id]
        if item.get("data_mode") == "live_delayed" and item.get("price_history"):
            seeds = self._live_evidence_seeds(item, metrics or price_metrics(item["price_history"]))
        else:
            seeds = EVIDENCE_SEEDS
        for key, label, kind, source, date, detail in seeds:
            record = {"id": str(uuid4()), "label": label, "type": kind, "status": "unverified", "source": source, "date": date, "detail": detail, "agent": "research", "data_mode": "live_delayed" if item.get("data_mode") == "live_delayed" else "synthetic_demo"}
            self.store.add_evidence(investigation_id, record)
            evidence_refs[key] = record["id"]
            self._emit(investigation_id, "evidence.added", f"Research packet added: {label}", "research", {"evidence": record})
        return evidence_refs

    @staticmethod
    def _live_evidence_seeds(item: dict, metrics: dict) -> list[tuple]:
        """Price-derived evidence only. Missing fundamentals are stated, never invented."""
        market = item.get("market") or {}
        source = market.get("provenance", "Unofficial delayed public market data")
        as_of = (market.get("as_of") or now_iso())[:10]
        volatility = metrics.get("volatility_annualized_pct")
        seeds = [
            ("price", f"Last traded {item['symbol']} price ₹{metrics['last_price']:,.2f} · day change {metrics['day_change_pct']:+.2f}%", "metric", source, as_of, "Delayed public quote. Not an official NSE/BSE price and not executable."),
            ("trend", f"Six-month price change {metrics['momentum_6m_pct']:+.2f}%; one-month {metrics['momentum_1m_pct']:+.2f}%", "metric", source, as_of, f"Price is {'above' if metrics['above_sma50'] else 'below'} its 50-session average of ₹{metrics['sma50']:,.2f}."),
            ("volatility", f"Annualised volatility {volatility:.1f}%" if volatility is not None else "Annualised volatility unavailable (insufficient history)", "risk", source, as_of, "Standard deviation of daily returns scaled by √252; a description of past variability, not a risk guarantee."),
            ("drawdown", f"Worst peak-to-trough drawdown in the window: {metrics['max_drawdown_pct']:.2f}%", "risk", source, as_of, f"Window range ₹{metrics['period_low']:,.2f} – ₹{metrics['period_high']:,.2f} over {metrics['sessions']} sessions."),
            ("limitation", "No fundamentals, exchange filing, or news retrieval for this issuer", "source", "Source availability record", as_of, "Only price history was retrieved. Revenue, margins, and governance cannot be assessed, so claims about them remain unverified."),
        ]
        return seeds

    def _live_returns(self, item: dict) -> list[float] | None:
        history = item.get("price_history") or []
        return daily_returns(history) if len(history) > 21 else None

    def _handbook_audit(self, investigation_id: str, report: dict, forecast: dict | None, data_mode: str) -> dict:
        """Run the visible handbook checks over this case's recorded outputs."""
        prefix = f"{investigation_id}:"
        results = {key[len(prefix):]: value for key, value in self.store.agent_outputs.items() if key.startswith(prefix)}
        return audit_handbook_compliance(agent_results=results, evidence=self.store.evidence.get(investigation_id, []), forecast=forecast, report=report, data_mode=data_mode)

    async def _embed_evidence(self, investigation_id: str):
        if not (VECTOR_SEARCH_ENABLED and engine.dialect.name == "postgresql"):
            return
        try:
            indexed = await embed_texts([f"{row['label']} {row['detail']}" for row in self.store.evidence[investigation_id]])
        except Exception:
            log.exception("Evidence embedding failed; continuing with source-linked lexical evidence")
            return
        if indexed:
            model, vectors = indexed
            for record, vector in zip(self.store.evidence[investigation_id], vectors, strict=False):
                self.store.save_embedding(record["id"], vector, model)

    async def run(self, investigation_id: str):
        item = self.store.investigations[investigation_id]
        live = item.get("data_mode") == "live_delayed"
        self.store.update_investigation(investigation_id, status="running")
        try:
            self._emit(investigation_id, "investigation.started", f"{'Live-market' if live else 'Demo'} investigation started. Events below are emitted by backend agent executions.", "cio", {"mode": item.get("data_mode", "synthetic_demo")})
            await self._agent(investigation_id, "cio", "Set evidence-first research plan", {"evidence_ids": {}})

            metrics = price_metrics(item["price_history"]) if live else DEMO_PACKET["metrics"]
            evidence_refs = await self._seed_evidence(investigation_id, item, metrics)
            await self._embed_evidence(investigation_id)
            packet_context = {"company": item["company"], "symbol": item["symbol"], "packet": DEMO_PACKET if not live else {"symbol": item["symbol"], "price_history_sessions": metrics.get("sessions"), "market": item.get("market", {})}, "metrics": metrics, "data_mode": item.get("data_mode", "synthetic_demo"), "evidence_ids": evidence_refs}
            research = await self._agent(investigation_id, "research", "Assemble sourced company dossier", packet_context)
            bull, bear = await asyncio.gather(
                self._agent(investigation_id, "bull", "Develop an evidence-led upside thesis", {**packet_context, "research": research}),
                self._agent(investigation_id, "bear", "Stress-test downside risks and earnings quality", {**packet_context, "research": research}),
            )
            self._emit(investigation_id, "debate.opened", "Bull and Bear submissions are in; evidence-linked challenge round opened.", "cio", {"bull": bull, "bear": bear})
            self.store.save_debate(investigation_id, "bull", bull["rationale"], bull["evidence_ids"])
            self.store.save_debate(investigation_id, "bear", bear["rationale"], bear["evidence_ids"])
            forensic = await self._agent(investigation_id, "forensic", "Reconcile claims with the supplied source record", {**packet_context, "arguments": [bull, bear]})
            red = await self._agent(investigation_id, "red_team", "Challenge assumptions and source integrity", {**packet_context, "arguments": [research, bull, bear]})
            rumour = analyze_rumour_demo()
            self._emit(investigation_id, "rumour.scored", f"Rumour pattern score {rumour['score']}/100 · unverified, not a coordination finding.", "red_team", {"rumour": rumour})
            scan_input = " ".join(DEMO_RUMOUR_POSTS) if not live else " ".join(f"{row['label']} {row['detail']}" for row in self.store.evidence.get(investigation_id, []))
            manipulation = scan_text(scan_input)
            self._emit(investigation_id, "manipulation.screened", f"Manipulation screen: {manipulation['verdict']} (score {manipulation['score']}/100). {manipulation['action']}", "red_team", {"manipulation": manipulation})
            returns = self._live_returns(item) if live else None
            forecast = compute_forecast(item["symbol"], investigation_id, returns=returns, data_mode=item.get("data_mode", "synthetic_demo"))
            self.store.save_forecast(forecast)
            forecast_agent = await self._agent(investigation_id, "forecast", "Review the quantitative scenario distribution", {**packet_context, "forecast": forecast})
            self._emit(investigation_id, "forecast.recorded", f"A pre-outcome empirical scenario forecast was recorded from {forecast['sample_description'].split(';')[0]}.", "forecast", {"forecast": forecast})
            portfolio = await self._agent(investigation_id, "portfolio", "Apply demo risk limits; do not route an order", {**packet_context, "forecast": forecast})
            cio = await self._agent(investigation_id, "cio", "Resolve the review on evidence quality and risk gates", {**packet_context, "arguments": [bull, bear, red, portfolio], "forecast": forecast})
            decision = "WATCHLIST · PRICE-ONLY EVIDENCE" if live else "WATCHLIST · PRIMARY-SOURCE GATE"
            limitations = [
                "No live quote, filing, financial statement, or news source was accessed." if not live else "Only delayed public price history was retrieved; no filing, fundamental or news source was accessed.",
                f"The issuer packet is {'synthetic and fictional' if not live else 'price-derived and incomplete'}.",
                "Forecast estimates scenario frequencies from the disclosed return sample, not real-world expected returns.",
            ]
            report = {"summary": cio["rationale"], "decision": decision, "sentiment": "Neutral / evidence incomplete", "quality": "Low external verification", "bull": bull, "bear": bear, "forensic": forensic, "red_team": red, "portfolio": portfolio, "research": research, "cio": cio, "forecast_agent": forecast_agent, "forecast": forecast, "rumour": rumour, "manipulation": manipulation, "metrics": metrics, "data_mode": item.get("data_mode", "synthetic_demo"), "limitations": limitations}
            report["plain_language"] = plain_language_brief(report, company=item["company"], symbol=item["symbol"])
            report["claims_ledger"] = build_claims_ledger(report, self.store.evidence.get(investigation_id, []))
            report["handbook_audit"] = self._handbook_audit(investigation_id, report, forecast, item.get("data_mode", "synthetic_demo"))
            self.store.update_investigation(investigation_id, status="completed", report=report, forecast=forecast, evidence_count=len(self.store.evidence.get(investigation_id, [])), sentiment=report["sentiment"])
            self._emit(investigation_id, "investigation.completed", "Evidence review complete. Final state: watchlist; verification required.", "cio", {"report": report, "evidence_count": len(self.store.evidence[investigation_id])})
            log.info("Investigation %s completed", investigation_id)
        except Exception:
            log.exception("Investigation %s failed", investigation_id)
            self.store.agent_states["cio"] = "failed"
            self.store.update_investigation(investigation_id, status="failed")
            self._emit(investigation_id, "investigation.failed", "Investigation stopped. Review backend service logs for details.", "cio", {"error": "backend_execution_failed"})
        finally:
            for agent_id in self.store.agent_states:
                if self.store.agent_states[agent_id] in {"working", "complete"}:
                    self.store.agent_states[agent_id] = "idle"

    async def rerun_with_feed_item(self, investigation_id: str, feed_item: dict):
        """Reopen a completed case with a judge-supplied, untrusted scenario."""
        item = self.store.investigations[investigation_id]
        previous_report = dict(item.get("report") or {})
        previous_forecast = item.get("forecast")
        self.store.update_investigation(investigation_id, status="running")
        try:
            self._emit(investigation_id, "scenario.received", f"Judge feed item received: {feed_item['title']}", "cio", {"feed_item": feed_item})
            manipulation = scan_text(f"{feed_item['title']} {feed_item['content']}")
            self._emit(investigation_id, "manipulation.screened", f"Manipulation screen: {manipulation['verdict']} (score {manipulation['score']}/100). {manipulation['action']}", "red_team", {"manipulation": manipulation})
            evidence = {
                "id": str(uuid4()), "label": feed_item["title"],
                "type": "rumour" if feed_item["kind"] == "unverified_claim" else "risk",
                "status": "untrusted" if feed_item["kind"] == "poisoned_document" else "unverified",
                "source": "Judge-supplied scenario · hypothetical / unverified",
                "date": feed_item["created_at"], "detail": feed_item["content"], "agent": "research",
                "data_mode": "user_supplied_simulation",
            }
            self.store.add_evidence(investigation_id, evidence)
            refs = {"judge_event": evidence["id"]}
            for record in self.store.evidence.get(investigation_id, []):
                kind = record.get("type")
                if kind == "metric":
                    refs.setdefault("financials", record["id"])
                elif kind == "claim":
                    refs.setdefault("backlog", record["id"])
                elif kind == "risk":
                    refs.setdefault("concentration", record["id"])
                elif kind == "rumour":
                    refs.setdefault("rumour", record["id"])
            context = {"company": item["company"], "symbol": item["symbol"], "packet": {"market": item.get("market", {})}, "metrics": previous_report.get("metrics", {}), "data_mode": item.get("data_mode", "synthetic_demo"), "evidence_ids": refs, "judge_item": feed_item, "manipulation": manipulation}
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
            forecast = previous_forecast
            if feed_item["kind"] in SHOCK_NAMES:
                forecast = (await self.shock(investigation_id, feed_item["kind"], 2))["after"]
            else:
                await self._agent(investigation_id, "forecast", "Re-check the recorded distribution without treating text as price data", {**context, "forecast": forecast})
            base_report = dict(self.store.investigations[investigation_id].get("report") or previous_report)
            portfolio = await self._agent(investigation_id, "portfolio", "Apply the existing paper risk gate; do not place an order", {**context, "forecast": forecast})
            cio = await self._agent(investigation_id, "cio", "Resolve the update using source quality and portfolio constraints", {**context, "arguments": [bull, bear, forensic, red, portfolio], "forecast": forecast})
            history = list(base_report.get("review_history", []))
            history.append({"reviewed_at": now_iso(), "feed_item_id": feed_item["id"], "previous_decision": previous_report.get("decision"), "previous_forecast_id": (previous_forecast or {}).get("id"), "summary": previous_report.get("summary")})
            report = {**base_report, "summary": cio["rationale"], "bull": bull, "bear": bear, "forensic": forensic, "red_team": red, "portfolio": portfolio, "research": research, "cio": cio, "forecast": forecast, "review_history": history, "scenario_review": {"item": feed_item, "verification": "unverified", "injection_detected": red["finding"] == "Prompt-like content isolated", "manipulation": manipulation, "forecast_method": "Hypothetical stress applied to the return sample only; judge text never becomes a numeric observation." if feed_item["kind"] in SHOCK_NAMES else "Unverified text evidence only; the recorded forecast is unchanged.", "decision": "No trade; primary-source verification remains required."}}
            report["plain_language"] = plain_language_brief(report, company=item["company"], symbol=item["symbol"])
            report["claims_ledger"] = build_claims_ledger(report, self.store.evidence.get(investigation_id, []))
            report["handbook_audit"] = self._handbook_audit(investigation_id, report, forecast, item.get("data_mode", "synthetic_demo"))
            self.store.update_investigation(investigation_id, status="completed", report=report, forecast=forecast, evidence_count=len(self.store.evidence.get(investigation_id, [])), sentiment=report.get("sentiment"))
            self._emit(investigation_id, "scenario.reviewed", "The judge item was reviewed; unsupported claims stayed outside verified thesis inputs.", "cio", {"report": report, "feed_item_id": feed_item["id"]})
            self._emit(investigation_id, "investigation.completed", "The updated investigation completed with the verification gate intact.", "cio", {"report": report, "evidence_count": len(self.store.evidence.get(investigation_id, []))})
        except Exception:
            log.exception("Judge-feed rerun failed for investigation %s", investigation_id)
            self.store.update_investigation(investigation_id, status="failed")
            self._emit(investigation_id, "investigation.failed", "Rerun stopped; the previous report and forecasts remain available.", "cio", {"error": "backend_execution_failed"})
        finally:
            for agent_id, status in tuple(self.store.agent_states.items()):
                if status in {"working", "complete"}:
                    self.store.agent_states[agent_id] = "idle"

    async def shock(self, investigation_id: str, kind: str = "surprise", severity: int = 2):
        item = self.store.investigations[investigation_id]
        before = item.get("forecast")
        if before is None:
            raise ValueError("A completed investigation forecast is required before a shock can be applied.")
        severity = max(1, min(3, int(severity)))
        drawn = random.choice(list(SHOCK_NAMES)) if kind == "surprise" else kind
        if drawn not in SHOCK_NAMES:
            raise ValueError("Unknown shock scenario.")
        scale = {1: .5, 2: 1.0, 3: 1.75}[severity]
        names = SHOCK_NAMES
        self._emit(investigation_id, "shock.started", f"SIMULATION ONLY: applying {names[drawn]} (severity {severity}) to the disclosed return history.", "cio", {"shock": drawn, "severity": severity, "before": before})
        result = await self._agent(investigation_id, "forecast", "Recalculate scenarios under a hypothetical shock", {"shock": drawn, "severity": severity, "prior_forecast": before})
        returns = self._live_returns(item)
        after = compute_forecast(item["symbol"], investigation_id, shock=drawn, returns=returns, data_mode=item.get("data_mode", "synthetic_demo"), shock_scale=scale)
        after["shock"] = drawn
        after["severity"] = severity
        after["model"] = "empirical-window-frequency-v1 + hypothetical stress shift"
        self.store.save_forecast(after)
        snapshot = self.store.portfolio_snapshot()
        brief = describe_shock(shock=drawn, shock_name=names[drawn], severity=severity, before=before, after=after, returns=returns or SYNTHETIC_RETURNS.tolist(), invested=snapshot["invested"], market={**item.get("market", {}), "symbol": item["symbol"]})
        impact = {"previous": before["probabilities"], "updated": after["probabilities"], "probability_delta": brief["probability_delta"], "model_note": "Return sample with an explicit per-session stress shift; not a real market repricing", "portfolio_value_at_risk_demo": brief["portfolio_impact"]["one_day_var_95"], "severity": severity}
        previous_report = dict(item.get("report") or {})
        history = list(previous_report.get("review_history", []))
        history.append({"reviewed_at": now_iso(), "kind": "market_shock", "previous_forecast_id": (before or {}).get("id"), "previous_decision": previous_report.get("decision"), "summary": previous_report.get("summary")})
        updated_report = {**previous_report, "forecast": after, "review_history": history, "scenario_review": {"kind": drawn, "verification": "hypothetical simulation", "forecast_method": impact["model_note"], "decision": previous_report.get("decision", "WATCHLIST")}}
        updated_report["handbook_audit"] = self._handbook_audit(investigation_id, updated_report, after, item.get("data_mode", "synthetic_demo"))
        self.store.update_investigation(investigation_id, report=updated_report, forecast=after)
        self._emit(investigation_id, "shock.completed", f"Hypothetical shock recalculated the {after['horizon_days']}-session scenario distribution.", "forecast", {"shock": drawn, "severity": severity, "before": before, "after": after, "impact": impact, "brief": brief, "agent_result": result})
        return {"before": before, "after": after, "drawn_kind": drawn, "severity": severity, "impact": impact, "brief": brief, "data_mode": item.get("data_mode", "synthetic_demo"), "label": "SIMULATION ONLY"}
