import asyncio
import hashlib
import json
import logging
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select, text

from .agents.registry import AGENTS
from .config import DEMO_COMPANY, DEMO_PRICE, DEMO_SECTOR, DEMO_SYMBOL, VECTOR_SEARCH_ENABLED
from .database import Base, SessionLocal, engine
from .models import (
    AgentExecution,
    Claim,
    Company,
    Debate,
    Evidence as EvidenceRow,
    Forecast as ForecastRow,
    Holding,
    Investigation as InvestigationRow,
    MarketEvent,
    Portfolio as PortfolioRow,
    PortfolioMark,
    Source as SourceRow,
    Transaction,
)
from .portfolio.risk import assess_buy, current_drawdown_pct, suggested_order_value
from .verification.checker import classify_demo_claim

log = logging.getLogger("nexvest.store")

PORTFOLIO_NAME = "NexVest paper demo"
DEFAULT_CAPITAL = 1_000_000
DEFAULT_RISK = {"cash_reserve_pct": 15, "max_position_pct": 10, "max_drawdown_pct": 12}


def now_iso():
    return datetime.now(timezone.utc).isoformat()


class EventBus:
    MAX_REPLAY_EVENTS = 500

    def __init__(self):
        self.events: dict[str, list[dict]] = {}
        self.subscribers: dict[str, set[asyncio.Queue]] = {}

    def publish(self, investigation_id: str, event: dict):
        replay = self.events.setdefault(investigation_id, [])
        replay.append(event)
        # Replay is for reconnecting clients; keep the newest window so a long
        # session cannot grow memory without bound.
        if len(replay) > self.MAX_REPLAY_EVENTS:
            del replay[: len(replay) - self.MAX_REPLAY_EVENTS]
        for queue in tuple(self.subscribers.get(investigation_id, set())):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                log.warning("Dropping delayed websocket event for %s", investigation_id)

    def subscribe(self, investigation_id: str):
        queue = asyncio.Queue(maxsize=256)
        self.subscribers.setdefault(investigation_id, set()).add(queue)
        return queue

    def replay(self, investigation_id: str) -> list[dict]:
        """Recorded events for a reconnecting client, oldest first (bounded copy)."""
        return list(self.events.get(investigation_id, []))

    def unsubscribe(self, investigation_id: str, queue: asyncio.Queue):
        queues = self.subscribers.get(investigation_id)
        if queues is not None:
            queues.discard(queue)
            if not queues:
                self.subscribers.pop(investigation_id, None)


class Store:
    def __init__(self):
        self.bus = EventBus()
        self.investigations: dict[str, dict] = {}
        self.evidence: dict[str, list[dict]] = {}
        self.forecasts: list[dict] = []
        self.agent_states = {agent["id"]: "idle" for agent in AGENTS}
        self.agent_outputs: dict[str, dict] = {}
        self.market_feed: list[dict] = []
        self.database_status = "starting"

    def initialize(self):
        try:
            if engine.dialect.name == "postgresql" and VECTOR_SEARCH_ENABLED:
                with engine.begin() as connection:
                    connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            Base.metadata.create_all(engine)
            with SessionLocal() as db:
                self._seed_reference_rows(db)
                self._load_persisted_state(db)
            self.database_status = "connected"
        except Exception:
            log.exception("Database initialization failed; REST demo remains available in memory")
            self.database_status = "unavailable"

    def _seed_reference_rows(self, db):
        if db.scalar(select(Company).where(Company.symbol == DEMO_SYMBOL)) is None:
            db.add(Company(symbol=DEMO_SYMBOL, name=DEMO_COMPANY, exchange="SIM", sector=DEMO_SECTOR, data_mode="synthetic_demo"))
        if db.scalar(select(PortfolioRow).where(PortfolioRow.name == PORTFOLIO_NAME)) is None:
            db.add(PortfolioRow(name=PORTFOLIO_NAME, initial_capital=DEFAULT_CAPITAL, cash=DEFAULT_CAPITAL, risk_json=json.dumps(DEFAULT_RISK)))
        db.commit()
        portfolio = self._paper_portfolio(db)
        mark_exists = db.scalar(select(PortfolioMark.id).where(PortfolioMark.portfolio_id == portfolio.id).limit(1)) if portfolio else None
        if portfolio and mark_exists is None:
            db.add(PortfolioMark(id=str(uuid4()), portfolio_id=portfolio.id, value=portfolio.cash, cash=portfolio.cash, invested=0, reason="initial capital"))
            db.commit()

    def _load_persisted_state(self, db):
        self.investigations.clear()
        self.evidence.clear()
        self.forecasts.clear()
        self.market_feed.clear()
        for row in db.scalars(select(MarketEvent).where(MarketEvent.event_type.like("judge_feed:%")).order_by(MarketEvent.created_at.desc()).limit(50)).all():
            try:
                self.market_feed.append(json.loads(row.payload_json))
            except json.JSONDecodeError:
                log.warning("Skipping malformed judge feed record %s", row.id)
        company_modes = {row.symbol: row.data_mode for row in db.scalars(select(Company)).all()}
        for row in db.scalars(select(InvestigationRow).order_by(InvestigationRow.created_at.desc())).all():
            try:
                report = json.loads(row.output_json or "{}")
            except json.JSONDecodeError:
                report = {}
            self.investigations[row.id] = {"id": row.id, "symbol": row.symbol, "company": row.company, "status": row.status, "data_mode": company_modes.get(row.symbol, "synthetic_demo"), "created_at": row.created_at.isoformat(), "updated_at": row.updated_at.isoformat(), "evidence_count": 0, "sentiment": report.get("sentiment"), "report": report or None, "forecast": report.get("forecast"), "events": []}
            self.evidence[row.id] = []
        sources = {source.id: source for source in db.scalars(select(SourceRow)).all()}
        for row in db.scalars(select(EvidenceRow).order_by(EvidenceRow.created_at)).all():
            source = sources.get(row.source_id) if row.source_id else None
            evidence = {"id": row.id, "label": row.label, "type": row.evidence_type, "status": row.verification_status, "source": source.label if source else "Source unavailable", "date": source.source_date if source else "Unknown", "detail": row.detail, "agent": row.agent_id, "data_mode": self.investigations.get(row.investigation_id, {}).get("data_mode", "synthetic_demo")}
            self.evidence.setdefault(row.investigation_id, []).append(evidence)
        for item in self.investigations.values():
            item["evidence_count"] = len(self.evidence.get(item["id"], []))
        for row in db.scalars(select(ForecastRow).order_by(ForecastRow.issued_at.desc())).all():
            self.forecasts.append({"id": row.id, "investigation_id": row.investigation_id, "symbol": row.symbol, "horizon_days": row.horizon_days, "probabilities": {"up_5": row.up_5, "range_5": row.range_5, "down_5": row.down_5}, "model": row.model, "sample_size": row.sample_size, "issued_at": row.issued_at.isoformat(), "data_mode": "synthetic_demo", "brier_score": row.brier_score})

    @staticmethod
    def _paper_portfolio(db) -> PortfolioRow | None:
        return db.scalar(select(PortfolioRow).where(PortfolioRow.name == PORTFOLIO_NAME))

    def create_investigation(self, investigation: dict):
        self.investigations[investigation["id"]] = investigation
        self.evidence[investigation["id"]] = []
        if self.database_status == "connected":
            try:
                with SessionLocal() as db:
                    if db.scalar(select(Company).where(Company.symbol == investigation["symbol"])) is None:
                        db.add(Company(symbol=investigation["symbol"], name=investigation["company"], exchange=investigation.get("exchange", "SIM"), sector=investigation.get("sector", DEMO_SECTOR), data_mode=investigation.get("data_mode", "synthetic_demo")))
                    db.add(InvestigationRow(id=investigation["id"], symbol=investigation["symbol"], company=investigation["company"], status=investigation["status"], created_at=datetime.fromisoformat(investigation["created_at"]), updated_at=datetime.fromisoformat(investigation["updated_at"])))
                    db.commit()
            except Exception:
                log.exception("Could not persist investigation %s", investigation["id"])

    def add_feed_item(self, item: dict):
        """Record a judge-supplied scenario in memory (capped) and in the database."""
        self.market_feed.insert(0, item)
        del self.market_feed[50:]
        if self.database_status != "connected":
            return
        try:
            with SessionLocal() as db:
                db.add(MarketEvent(id=item["id"], investigation_id=item["investigation_id"], event_type=f"judge_feed:{item['kind']}", payload_json=json.dumps(item)))
                db.commit()
        except Exception:
            log.exception("Could not persist judge feed item")

    def update_investigation(self, investigation_id: str, **changes):
        item = self.investigations[investigation_id]
        item.update(changes)
        item["updated_at"] = now_iso()
        if self.database_status == "connected":
            try:
                with SessionLocal() as db:
                    row = db.get(InvestigationRow, investigation_id)
                    if row:
                        row.status = item["status"]
                        row.updated_at = datetime.now(timezone.utc)
                        row.output_json = json.dumps(item.get("report", {}), default=str)
                        db.commit()
            except Exception:
                log.exception("Could not persist investigation update %s", investigation_id)

    def add_evidence(self, investigation_id: str, evidence: dict):
        self.evidence.setdefault(investigation_id, []).append(evidence)
        if self.database_status != "connected":
            return
        try:
            with SessionLocal() as db:
                source_id = str(uuid4())
                db.add(SourceRow(id=source_id, investigation_id=investigation_id, label=evidence["source"], source_type=evidence["type"], source_date=evidence["date"], provenance="synthetic_demo", content_hash=hashlib.sha256(evidence["detail"].encode("utf-8")).hexdigest()))
                db.add(EvidenceRow(id=evidence["id"], investigation_id=investigation_id, label=evidence["label"], evidence_type=evidence["type"], verification_status=evidence["status"], source_id=source_id, detail=evidence["detail"], agent_id=evidence.get("agent")))
                if evidence["type"] in {"claim", "metric", "risk"}:
                    classification = classify_demo_claim({"provenance": "synthetic_demo"}, source_available=source_id is not None)
                    db.add(Claim(id=str(uuid4()), investigation_id=investigation_id, statement=evidence["label"], source_id=source_id, status=classification["status"], observed_fact=False))
                db.commit()
        except Exception:
            log.exception("Could not persist evidence")

    def save_agent_execution(self, investigation_id: str, agent_id: str, task: str, result: dict, started_at: str):
        if self.database_status != "connected":
            return
        try:
            with SessionLocal() as db:
                db.add(AgentExecution(id=str(uuid4()), investigation_id=investigation_id, agent_id=agent_id, status="completed", task=task, input_json="{}", output_json=json.dumps(result), confidence=result["confidence"], started_at=datetime.fromisoformat(started_at), finished_at=datetime.now(timezone.utc)))
                db.commit()
        except Exception:
            log.exception("Could not persist agent execution")

    def save_debate(self, investigation_id: str, agent_id: str, argument: str, evidence_ids: list[str]):
        if self.database_status != "connected":
            return
        try:
            with SessionLocal() as db:
                db.add(Debate(id=str(uuid4()), investigation_id=investigation_id, agent_id=agent_id, argument=argument, evidence_ids_json=json.dumps(evidence_ids)))
                db.commit()
        except Exception:
            log.exception("Could not persist debate record")

    def save_forecast(self, forecast: dict):
        self.forecasts.insert(0, forecast)
        if self.database_status != "connected":
            return
        try:
            with SessionLocal() as db:
                p = forecast["probabilities"]
                db.add(ForecastRow(id=forecast["id"], investigation_id=forecast["investigation_id"], symbol=forecast["symbol"], horizon_days=forecast["horizon_days"], up_5=p["up_5"], range_5=p["range_5"], down_5=p["down_5"], model=forecast["model"], sample_size=forecast["sample_size"], issued_at=datetime.fromisoformat(forecast["issued_at"])))
                db.commit()
        except Exception:
            log.exception("Could not persist forecast")

    def save_embedding(self, evidence_id: str, vector: list[float], model: str):
        if self.database_status != "connected":
            return
        try:
            from .research.vector_store import upsert_evidence_vector
            with SessionLocal() as db:
                upsert_evidence_vector(db, evidence_id, vector, model)
                db.commit()
        except Exception:
            log.exception("Could not persist evidence embedding")

    def forecasts_for(self, investigation_id: str | None = None):
        if investigation_id:
            return [f for f in self.forecasts if f["investigation_id"] == investigation_id]
        return self.forecasts[:]

    def record_forecast_outcome(self, forecast_id: str, outcome: str) -> dict:
        forecast = next((f for f in self.forecasts if f["id"] == forecast_id), None)
        if forecast is None:
            raise KeyError(forecast_id)
        if forecast.get("outcome"):
            raise ValueError("This forecast already has a recorded outcome.")
        probabilities = forecast["probabilities"]
        observed = {"up": {"up_5"}, "range": {"range_5"}, "down": {"down_5"}}[outcome]
        brier = sum((probabilities[key] - (1 if key in observed else 0)) ** 2 for key in ("up_5", "range_5", "down_5"))
        forecast["outcome"] = outcome
        forecast["brier_score"] = round(brier, 4)
        if self.database_status == "connected":
            try:
                with SessionLocal() as db:
                    row = db.get(ForecastRow, forecast_id)
                    if row:
                        row.outcome = outcome
                        row.brier_score = forecast["brier_score"]
                        db.commit()
            except Exception:
                log.exception("Could not persist forecast outcome")
        return forecast

    def portfolio_snapshot(self):
        with SessionLocal() as db:
            portfolio = self._paper_portfolio(db)
            if portfolio is None:
                return empty_portfolio()
            rows = db.scalars(select(Holding).where(Holding.portfolio_id == portfolio.id)).all()
            txns = db.scalars(select(Transaction).where(Transaction.portfolio_id == portfolio.id).order_by(Transaction.timestamp.desc())).all()
            marks = db.scalars(select(PortfolioMark).where(PortfolioMark.portfolio_id == portfolio.id).order_by(PortfolioMark.timestamp)).all()
            holdings = [self._holding_snapshot(row) for row in rows]
            invested = sum(h["value"] for h in holdings)
            total_value = portfolio.cash + invested
            largest_position = max((h["value"] for h in holdings), default=0)
            allocation = [{"symbol": "CASH", "label": "Available cash", "value": portfolio.cash}] + [{"symbol": h["symbol"], "label": h["company"], "value": h["value"]} for h in holdings]
            risk = json.loads(portfolio.risk_json)
            mark_values = [mark.value for mark in marks]
            drawdown = current_drawdown_pct(mark_values)
            largest_pct = (largest_position / total_value * 100) if total_value else 0
            return {
                "initial_capital": portfolio.initial_capital,
                "cash": portfolio.cash,
                "invested": invested,
                "value": total_value,
                "realized_pnl": portfolio.realized_pnl,
                "unrealized_pnl": sum(h["pnl"] for h in holdings),
                "return_pct": (total_value - portfolio.initial_capital) / portfolio.initial_capital * 100,
                "daily_return_pct": None,
                "max_drawdown_pct": max_drawdown_pct(mark_values),
                "largest_position_pct": largest_pct,
                "allocation": allocation,
                "history": [{"timestamp": mark.timestamp.isoformat(), "value": mark.value, "cash": mark.cash, "invested": mark.invested, "reason": mark.reason} for mark in marks],
                "holdings": holdings,
                "transactions": [{"id": t.id, "symbol": t.symbol, "side": t.side, "quantity": t.quantity, "price": t.price, "timestamp": t.timestamp.isoformat(), "investigation_id": t.investigation_id, "reasoning": t.reasoning} for t in txns],
                "risk": risk,
                "risk_status": {
                    "current_drawdown_pct": drawdown,
                    "max_drawdown_pct": risk.get("max_drawdown_pct", 12),
                    "breached": drawdown is not None and drawdown >= risk.get("max_drawdown_pct", 12),
                    "largest_position_pct": round(largest_pct, 2),
                },
                "data_mode": "synthetic_demo",
            }

    def _mark_for(self, symbol: str, investigation_id: str, fallback: float | None) -> tuple[float | None, bool]:
        """Price for a paper position: the recorded investigation mark, else the cost basis."""
        if symbol == DEMO_SYMBOL:
            return DEMO_PRICE, False
        investigation = self.investigations.get(investigation_id) or next((item for item in self.investigations.values() if item["symbol"] == symbol), None)
        market_price = ((investigation or {}).get("market") or {}).get("price")
        if market_price:
            return float(market_price), False
        return fallback, True

    def _holding_snapshot(self, row) -> dict:
        price, stale = self._mark_for(row.symbol, row.investigation_id, row.average_price)
        price = price if price is not None else row.average_price
        value = row.quantity * price
        investigation = self.investigations.get(row.investigation_id)
        company = investigation["company"] if investigation else (DEMO_COMPANY if row.symbol == DEMO_SYMBOL else row.symbol)
        return {"symbol": row.symbol, "company": company, "quantity": row.quantity, "average_price": row.average_price, "price": price, "value": value, "pnl": value - row.quantity * row.average_price, "sector": row.sector, "investigation_id": row.investigation_id, "mark_stale": stale}

    def _risk_assessment(self, db, portfolio, investigation: dict, payload: dict):
        """Shared pre-trade checks for execution and preview - one source of truth."""
        symbol, side, quantity = payload["symbol"], payload["side"], payload["quantity"]
        holding = db.scalar(select(Holding).where(Holding.portfolio_id == portfolio.id, Holding.symbol == symbol))
        price, stale = self._mark_for(symbol, investigation["id"], holding.average_price if holding else None)
        if price is None:
            raise ValueError("No usable mark for this issuer. Re-run the investigation to refresh its market packet.")
        amount = round(price * quantity, 2)
        risk = json.loads(portfolio.risk_json)
        marks = db.scalars(select(PortfolioMark).where(PortfolioMark.portfolio_id == portfolio.id).order_by(PortfolioMark.timestamp)).all()
        drawdown = current_drawdown_pct([mark.value for mark in marks])
        issues: list[str] = []
        if side == "BUY":
            current_value = holding.quantity * price if holding else 0
            issues.extend(assess_buy(cash=portfolio.cash, initial_capital=portfolio.initial_capital, current_position_value=current_value, order_value=amount, cash_reserve_pct=risk.get("cash_reserve_pct", 15), max_position_pct=risk.get("max_position_pct", 10)))
            if drawdown is not None and drawdown >= risk.get("max_drawdown_pct", 12):
                issues.append(f"Drawdown gate: portfolio is {drawdown:.2f}% below its peak, at or beyond the {risk['max_drawdown_pct']}% limit.")
        elif not holding or holding.quantity < quantity:
            issues.append("Sell quantity exceeds the available paper position.")
        limits = {
            "max_position_value": round(portfolio.initial_capital * risk.get("max_position_pct", 10) / 100, 2),
            "cash_reserve_value": round(portfolio.initial_capital * risk.get("cash_reserve_pct", 15) / 100, 2),
            "remaining_position_capacity": suggested_order_value(initial_capital=portfolio.initial_capital, current_position_value=(holding.quantity * price if holding else 0), cash=portfolio.cash, cash_reserve_pct=risk.get("cash_reserve_pct", 15), max_position_pct=risk.get("max_position_pct", 10)),
            "current_drawdown_pct": drawdown,
            "max_drawdown_pct": risk.get("max_drawdown_pct", 12),
            "cash_reserve_pct": risk.get("cash_reserve_pct", 15),
            "max_position_pct": risk.get("max_position_pct", 10),
        }
        return holding, price, amount, issues, limits, stale

    def preview_trade(self, payload: dict) -> dict:
        if self.database_status != "connected":
            raise RuntimeError("Paper-trade storage is unavailable; reconnect the configured database first.")
        investigation = self.investigations.get(payload["investigation_id"])
        if investigation is None:
            raise ValueError("A completed research investigation is required for every paper trade.")
        if payload["symbol"] != investigation["symbol"]:
            raise ValueError(f"The trade symbol must match the investigated issuer ({investigation['symbol']}).")
        with SessionLocal() as db:
            portfolio = self._paper_portfolio(db)
            if portfolio is None:
                raise RuntimeError("Paper portfolio is unavailable.")
            _, price, amount, issues, limits, stale = self._risk_assessment(db, portfolio, investigation, payload)
        return {"allowed": not issues, "issues": issues, "price": price, "order_value": amount, "mark_stale": stale, "limits": limits, "side": payload["side"], "quantity": payload["quantity"], "symbol": payload["symbol"]}

    def execute_trade(self, payload: dict):
        if self.database_status != "connected":
            raise RuntimeError("Paper-trade storage is unavailable; reconnect the configured database first.")
        investigation = self.investigations.get(payload["investigation_id"])
        if investigation is None:
            raise ValueError("A completed research investigation is required for every paper trade.")
        if payload["symbol"] != investigation["symbol"]:
            raise ValueError(f"The trade symbol must match the investigated issuer ({investigation['symbol']}).")
        with SessionLocal() as db:
            portfolio = self._paper_portfolio(db)
            if portfolio is None:
                raise RuntimeError("Paper portfolio is unavailable.")
            side, symbol, quantity = payload["side"], payload["symbol"], payload["quantity"]
            holding, price, amount, issues, _, _ = self._risk_assessment(db, portfolio, investigation, payload)
            if issues:
                raise ValueError(" ".join(issues))
            if side == "BUY":
                next_qty = quantity + (holding.quantity if holding else 0)
                avg = ((holding.average_price * holding.quantity if holding else 0) + amount) / next_qty
                if holding:
                    holding.quantity = next_qty
                    holding.average_price = avg
                    holding.investigation_id = payload["investigation_id"]
                else:
                    db.add(Holding(portfolio_id=portfolio.id, symbol=symbol, quantity=quantity, average_price=price, sector=investigation.get("sector", DEMO_SECTOR), investigation_id=payload["investigation_id"]))
                portfolio.cash -= amount
            else:
                portfolio.realized_pnl += (price - holding.average_price) * quantity
                holding.quantity -= quantity
                portfolio.cash += amount
                if holding.quantity == 0:
                    db.delete(holding)
            reasoning = "User-requested paper trade linked to a completed investigation. No brokerage or real order routing is connected."
            db.add(Transaction(id=str(uuid4()), portfolio_id=portfolio.id, investigation_id=payload["investigation_id"], symbol=symbol, side=side, quantity=quantity, price=price, reasoning=reasoning))
            db.flush()
            positions = db.scalars(select(Holding).where(Holding.portfolio_id == portfolio.id)).all()
            invested_after = sum(self._holding_snapshot(position)["value"] for position in positions)
            db.add(PortfolioMark(id=str(uuid4()), portfolio_id=portfolio.id, value=portfolio.cash + invested_after, cash=portfolio.cash, invested=invested_after, reason=f"paper {side.lower()}"))
            db.commit()
        return self.portfolio_snapshot()

    def update_portfolio_config(self, values: dict):
        if self.database_status != "connected":
            raise RuntimeError("Paper portfolio storage is unavailable; reconnect the configured database first.")
        with SessionLocal() as db:
            portfolio = self._paper_portfolio(db)
            if portfolio is None:
                raise RuntimeError("Paper portfolio is unavailable.")
            tx_count = db.scalar(select(Transaction.id).where(Transaction.portfolio_id == portfolio.id).limit(1))
            if values["initial_capital"] != portfolio.initial_capital:
                if tx_count:
                    raise ValueError("Initial capital is locked after the first paper trade to preserve portfolio history.")
                portfolio.initial_capital = values["initial_capital"]
                portfolio.cash = values["initial_capital"]
            portfolio.risk_json = json.dumps({"cash_reserve_pct": values["cash_reserve_pct"], "max_position_pct": values["max_position_pct"], "max_drawdown_pct": values["max_drawdown_pct"]})
            latest_mark = db.scalar(select(PortfolioMark).where(PortfolioMark.portfolio_id == portfolio.id).order_by(PortfolioMark.timestamp.desc()).limit(1))
            if not tx_count and latest_mark:
                latest_mark.value = portfolio.initial_capital
                latest_mark.cash = portfolio.cash
                latest_mark.invested = 0
            elif not latest_mark:
                db.add(PortfolioMark(id=str(uuid4()), portfolio_id=portfolio.id, value=portfolio.cash, cash=portfolio.cash, invested=0, reason="capital configuration"))
            db.commit()
        return self.portfolio_snapshot()


def max_drawdown_pct(values: list[float]) -> float | None:
    """Largest peak-to-trough decline across recorded values, as a positive percentage."""
    if len(values) < 2:
        return None
    peak = values[0]
    worst = 0.0
    for value in values[1:]:
        peak = max(peak, value)
        if peak > 0:
            worst = min(worst, (value - peak) / peak)
    return round(-worst * 100, 2)


def empty_portfolio():
    return {"initial_capital": DEFAULT_CAPITAL, "cash": DEFAULT_CAPITAL, "invested": 0, "value": DEFAULT_CAPITAL, "realized_pnl": 0, "unrealized_pnl": 0, "return_pct": 0, "daily_return_pct": None, "max_drawdown_pct": None, "largest_position_pct": 0, "allocation": [{"symbol": "CASH", "label": "Available cash", "value": DEFAULT_CAPITAL}], "history": [], "holdings": [], "transactions": [], "risk": dict(DEFAULT_RISK), "risk_status": {"current_drawdown_pct": None, "max_drawdown_pct": DEFAULT_RISK["max_drawdown_pct"], "breached": False, "largest_position_pct": 0}, "data_mode": "synthetic_demo"}
