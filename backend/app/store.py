import asyncio
import hashlib
import json
import logging
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import inspect, select, text

from .config import DEMO_COMPANY, DEMO_SYMBOL, RELIANCE_COMPANY, RELIANCE_SYMBOL, VECTOR_SEARCH_ENABLED
from .database import SessionLocal
from .portfolio.risk import assess_buy
from .models import (
    AgentExecution, Company, Debate, Evidence as EvidenceRow, Forecast as ForecastRow,
    Holding, Investigation as InvestigationRow, MarketEvent, Portfolio as PortfolioRow,
    PortfolioMark, Source as SourceRow, Transaction, Claim,
)

log = logging.getLogger("nexvest.store")
MAX_EVENT_HISTORY = 500
MAX_FORECAST_HISTORY = 500


def now_iso():
    return datetime.now(timezone.utc).isoformat()


class EventBus:
    def __init__(self):
        self.events: dict[str, list[dict]] = {}
        self.subscribers: dict[str, set[asyncio.Queue]] = {}

    def publish(self, investigation_id: str, event: dict):
        history = self.events.setdefault(investigation_id, [])
        history.append(event)
        if len(history) > MAX_EVENT_HISTORY:
            del history[:-MAX_EVENT_HISTORY]
        for queue in tuple(self.subscribers.get(investigation_id, set())):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                log.warning("Dropping delayed websocket event for %s", investigation_id)

    def subscribe(self, investigation_id: str):
        queue = asyncio.Queue(maxsize=256)
        self.subscribers.setdefault(investigation_id, set()).add(queue)
        return queue

    def unsubscribe(self, investigation_id: str, queue: asyncio.Queue):
        subscribers = self.subscribers.get(investigation_id)
        if subscribers is None:
            return
        subscribers.discard(queue)
        if not subscribers:
            self.subscribers.pop(investigation_id, None)


class Store:
    def __init__(self):
        self.bus = EventBus()
        self.investigations: dict[str, dict] = {}
        self.evidence: dict[str, list[dict]] = {}
        self.forecasts: list[dict] = []
        self.market_feed: list[dict] = []
        # Statuses are scoped to a case so simultaneous investigations cannot overwrite one another.
        self.agent_states: dict[str, str] = {}
        self.agent_outputs: dict[str, dict] = {}
        self.database_status = "starting"

    def agent_status(self, agent_id: str, investigation_id: str | None = None) -> str:
        if investigation_id:
            return self.agent_states.get(f"{investigation_id}:{agent_id}", "idle")
        matching = [status for key, status in self.agent_states.items() if key.endswith(f":{agent_id}")]
        if "working" in matching:
            return "working"
        return matching[-1] if matching else "idle"

    def initialize(self):
        from .database import Base, engine
        from . import models  # noqa: F401 - register all tables before create_all
        try:
            if engine.dialect.name == "postgresql" and VECTOR_SEARCH_ENABLED:
                with engine.begin() as connection:
                    connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            Base.metadata.create_all(engine)
            # Add the newer relative-to-benchmark score columns without touching issued probabilities.
            forecast_columns = {column["name"] for column in inspect(engine).get_columns("forecasts")}
            with engine.begin() as connection:
                for column in ("beat_index", "track_index", "lag_index"):
                    if column not in forecast_columns:
                        connection.execute(text(f"ALTER TABLE forecasts ADD COLUMN {column} FLOAT"))
            source_columns = {column["name"] for column in inspect(engine).get_columns("sources")}
            if "source_url" not in source_columns:
                with engine.begin() as connection:
                    connection.execute(text("ALTER TABLE sources ADD COLUMN source_url VARCHAR(1000)"))
            if engine.dialect.name == "postgresql":
                source_date_column = next(column for column in inspect(engine).get_columns("sources") if column["name"] == "source_date")
                if getattr(source_date_column["type"], "length", None) is not None and source_date_column["type"].length < 64:
                    with engine.begin() as connection:
                        connection.execute(text("ALTER TABLE sources ALTER COLUMN source_date TYPE VARCHAR(64)"))
            evidence_columns = {column["name"] for column in inspect(engine).get_columns("evidence")}
            if "metric_value" not in evidence_columns:
                with engine.begin() as connection:
                    connection.execute(text("ALTER TABLE evidence ADD COLUMN metric_value VARCHAR(120)"))
            with SessionLocal() as db:
                companies = (
                    (DEMO_SYMBOL, DEMO_COMPANY, "SIM", "Industrials", "synthetic_demo"),
                    (RELIANCE_SYMBOL, RELIANCE_COMPANY, "NSE", "Diversified", "historical_snapshot"),
                )
                for symbol, name, exchange, sector, data_mode in companies:
                    company = db.scalar(select(Company).where(Company.symbol == symbol))
                    if company is None:
                        db.add(Company(symbol=symbol, name=name, exchange=exchange, sector=sector, data_mode=data_mode))
                portfolio = db.scalar(select(PortfolioRow).where(PortfolioRow.name == "NexVest paper demo"))
                if portfolio is None:
                    db.add(PortfolioRow(name="NexVest paper demo", initial_capital=1_000_000, cash=1_000_000, risk_json=json.dumps({"cash_reserve_pct": 15, "max_position_pct": 10, "max_drawdown_pct": 12})))
                db.commit()
                portfolio = db.scalar(select(PortfolioRow).where(PortfolioRow.name == "NexVest paper demo"))
                mark_exists = db.scalar(select(PortfolioMark.id).where(PortfolioMark.portfolio_id == portfolio.id).limit(1)) if portfolio else None
                if portfolio and mark_exists is None:
                    db.add(PortfolioMark(id=str(uuid4()), portfolio_id=portfolio.id, value=portfolio.cash, cash=portfolio.cash, invested=0, reason="initial capital"))
                    db.commit()
                for row in db.scalars(select(InvestigationRow).order_by(InvestigationRow.created_at.desc())).all():
                    try:
                        report = json.loads(row.output_json or "{}")
                    except json.JSONDecodeError:
                        report = {}
                    data_mode = "historical_snapshot" if row.symbol == RELIANCE_SYMBOL else "synthetic_demo"
                    self.investigations[row.id] = {"id": row.id, "symbol": row.symbol, "company": row.company, "status": row.status, "data_mode": data_mode, "created_at": row.created_at.isoformat(), "updated_at": row.updated_at.isoformat(), "evidence_count": 0, "sentiment": report.get("sentiment"), "report": report or None, "forecast": report.get("forecast"), "events": []}
                    self.evidence[row.id] = []
                for row in db.scalars(select(EvidenceRow).order_by(EvidenceRow.created_at)).all():
                    source = db.get(SourceRow, row.source_id) if row.source_id else None
                    evidence = {"id": row.id, "label": row.label, "type": row.evidence_type, "status": row.verification_status, "source": source.label if source else "Source unavailable", "source_url": source.source_url if source else None, "date": source.source_date if source else "Unknown", "detail": row.detail, "metric_value": row.metric_value, "agent": row.agent_id, "data_mode": source.provenance if source else "unknown"}
                    self.evidence.setdefault(row.investigation_id, []).append(evidence)
                for item in self.investigations.values():
                    item["evidence_count"] = len(self.evidence.get(item["id"], []))
                for row in db.scalars(select(ForecastRow).order_by(ForecastRow.issued_at.desc())).all():
                    benchmark_probabilities = None if row.beat_index is None else {"beat_index": row.beat_index, "track_index": row.track_index, "lag_index": row.lag_index}
                    self.forecasts.append({"id": row.id, "investigation_id": row.investigation_id, "symbol": row.symbol, "horizon_days": row.horizon_days, "probabilities": {"up_5": row.up_5, "range_5": row.range_5, "down_5": row.down_5}, "benchmark_probabilities": benchmark_probabilities, "benchmark": "NIFTY 50 · synthetic comparison series" if benchmark_probabilities else None, "model": row.model, "sample_size": row.sample_size, "issued_at": row.issued_at.isoformat(), "data_mode": "synthetic_demo", "brier_score": row.brier_score})
                for row in db.scalars(select(MarketEvent).where(MarketEvent.event_type == "judge_feed_item").order_by(MarketEvent.created_at.desc())).all():
                    try:
                        self.market_feed.append(json.loads(row.payload_json))
                    except json.JSONDecodeError:
                        log.warning("Skipping malformed judge feed record %s", row.id)
            self.database_status = "connected"
        except Exception:
            log.exception("Database initialization failed; REST demo remains available in memory")
            self.database_status = "unavailable"

    def create_investigation(self, investigation: dict):
        self.investigations[investigation["id"]] = investigation
        self.evidence[investigation["id"]] = []
        if self.database_status == "connected":
            try:
                with SessionLocal() as db:
                    db.add(InvestigationRow(id=investigation["id"], symbol=investigation["symbol"], company=investigation["company"], status=investigation["status"], created_at=datetime.fromisoformat(investigation["created_at"]), updated_at=datetime.fromisoformat(investigation["updated_at"])))
                    db.commit()
            except Exception:
                log.exception("Could not persist investigation %s", investigation["id"])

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
                provenance = evidence.get("data_mode", "synthetic_demo")
                db.add(SourceRow(id=source_id, investigation_id=investigation_id, label=evidence["source"], source_type=evidence["type"], source_date=evidence["date"], source_url=evidence.get("source_url"), provenance=provenance, content_hash=hashlib.sha256(evidence["detail"].encode("utf-8")).hexdigest()))
                db.add(EvidenceRow(id=evidence["id"], investigation_id=investigation_id, label=evidence["label"], evidence_type=evidence["type"], verification_status=evidence["status"], source_id=source_id, detail=evidence["detail"], metric_value=evidence.get("metric_value"), agent_id=evidence.get("agent")))
                if evidence["type"] in {"claim", "metric", "risk"}:
                    db.add(Claim(id=str(uuid4()), investigation_id=investigation_id, statement=evidence["label"], source_id=source_id, status=evidence["status"], observed_fact=provenance == "historical_snapshot"))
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
        del self.forecasts[MAX_FORECAST_HISTORY:]
        if self.database_status != "connected":
            return
        try:
            with SessionLocal() as db:
                p = forecast["probabilities"]
                relative = forecast.get("benchmark_probabilities") or {}
                db.add(ForecastRow(id=forecast["id"], investigation_id=forecast["investigation_id"], symbol=forecast["symbol"], horizon_days=forecast["horizon_days"], up_5=p["up_5"], range_5=p["range_5"], down_5=p["down_5"], beat_index=relative.get("beat_index"), track_index=relative.get("track_index"), lag_index=relative.get("lag_index"), model=forecast["model"], sample_size=forecast["sample_size"], issued_at=datetime.fromisoformat(forecast["issued_at"])))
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

    def add_feed_item(self, item: dict):
        self.market_feed.insert(0, item)
        if self.database_status != "connected":
            return
        try:
            with SessionLocal() as db:
                db.add(MarketEvent(id=item["id"], investigation_id=item["investigation_id"], event_type="judge_feed_item", payload_json=json.dumps(item)))
                db.commit()
        except Exception:
            log.exception("Could not persist judge feed item")

    def forecasts_for(self, investigation_id: str | None = None):
        if investigation_id:
            return [f for f in self.forecasts if f["investigation_id"] == investigation_id]
        return self.forecasts[:]

    def portfolio_snapshot(self):
        with SessionLocal() as db:
            portfolio = db.scalar(select(PortfolioRow).where(PortfolioRow.name == "NexVest paper demo"))
            if portfolio is None:
                return empty_portfolio()
            rows = db.scalars(select(Holding).where(Holding.portfolio_id == portfolio.id)).all()
            txns = db.scalars(select(Transaction).where(Transaction.portfolio_id == portfolio.id).order_by(Transaction.timestamp.desc())).all()
            marks = db.scalars(select(PortfolioMark).where(PortfolioMark.portfolio_id == portfolio.id).order_by(PortfolioMark.timestamp)).all()
            holdings = []
            for row in rows:
                price = 1284.5 if row.symbol == DEMO_SYMBOL else row.average_price
                value = row.quantity * price
                holdings.append({"symbol": row.symbol, "company": DEMO_COMPANY, "quantity": row.quantity, "average_price": row.average_price, "price": price, "value": value, "pnl": value - row.quantity * row.average_price, "sector": row.sector, "investigation_id": row.investigation_id})
            invested = sum(h["value"] for h in holdings)
            total_value = portfolio.cash + invested
            largest_position = max((h["value"] for h in holdings), default=0)
            allocation = [{"symbol": "CASH", "label": "Available cash", "value": portfolio.cash}] + [{"symbol": h["symbol"], "label": h["company"], "value": h["value"]} for h in holdings]
            return {"initial_capital": portfolio.initial_capital, "cash": portfolio.cash, "invested": invested, "value": total_value, "realized_pnl": portfolio.realized_pnl, "unrealized_pnl": sum(h["pnl"] for h in holdings), "return_pct": (total_value - portfolio.initial_capital) / portfolio.initial_capital * 100, "daily_return_pct": None, "max_drawdown_pct": None, "largest_position_pct": (largest_position / total_value * 100) if total_value else 0, "allocation": allocation, "history": [{"timestamp": mark.timestamp.isoformat(), "value": mark.value, "cash": mark.cash, "invested": mark.invested, "reason": mark.reason} for mark in marks], "holdings": holdings, "transactions": [{"id": t.id, "symbol": t.symbol, "side": t.side, "quantity": t.quantity, "price": t.price, "timestamp": t.timestamp.isoformat(), "investigation_id": t.investigation_id, "reasoning": t.reasoning} for t in txns], "risk": json.loads(portfolio.risk_json), "data_mode": "synthetic_demo"}

    def execute_trade(self, payload: dict):
        if self.database_status != "connected":
            raise RuntimeError("Paper-trade storage is unavailable; reconnect the configured database first.")
        with SessionLocal() as db:
            portfolio = db.scalar(select(PortfolioRow).where(PortfolioRow.name == "NexVest paper demo"))
            if portfolio is None:
                raise RuntimeError("Paper portfolio is unavailable.")
            side, symbol, quantity = payload["side"], payload["symbol"], payload["quantity"]
            if symbol != DEMO_SYMBOL:
                raise ValueError("Only the fictional SIM:NVST demo security can be paper traded in demo mode.")
            price = 1284.5
            amount = price * quantity
            holding = db.scalar(select(Holding).where(Holding.portfolio_id == portfolio.id, Holding.symbol == symbol))
            risk = json.loads(portfolio.risk_json)
            if side == "BUY":
                existing_value = (holding.quantity * price) if holding else 0
                issues = assess_buy(cash=portfolio.cash, initial_capital=portfolio.initial_capital, current_position_value=existing_value, order_value=amount, cash_reserve_pct=risk.get("cash_reserve_pct", 15), max_position_pct=risk.get("max_position_pct", 10))
                if issues:
                    raise ValueError(" ".join(issues))
                next_qty = quantity + (holding.quantity if holding else 0)
                avg = ((holding.average_price * holding.quantity if holding else 0) + amount) / next_qty
                if holding:
                    holding.quantity = next_qty
                    holding.average_price = avg
                    holding.investigation_id = payload["investigation_id"]
                else:
                    db.add(Holding(portfolio_id=portfolio.id, symbol=symbol, quantity=quantity, average_price=price, sector="Industrials", investigation_id=payload["investigation_id"]))
                portfolio.cash -= amount
            else:
                if not holding or holding.quantity < quantity:
                    raise ValueError("Sell quantity exceeds the available paper position.")
                portfolio.realized_pnl += (price - holding.average_price) * quantity
                holding.quantity -= quantity
                portfolio.cash += amount
                if holding.quantity == 0:
                    db.delete(holding)
            reasoning = "User-requested paper trade linked to a completed demo investigation. No brokerage or real order routing is connected."
            db.add(Transaction(id=str(uuid4()), portfolio_id=portfolio.id, investigation_id=payload["investigation_id"], symbol=symbol, side=side, quantity=quantity, price=price, reasoning=reasoning))
            db.flush()
            positions = db.scalars(select(Holding).where(Holding.portfolio_id == portfolio.id)).all()
            invested_after = sum(position.quantity * price for position in positions if position.symbol == DEMO_SYMBOL)
            db.add(PortfolioMark(id=str(uuid4()), portfolio_id=portfolio.id, value=portfolio.cash + invested_after, cash=portfolio.cash, invested=invested_after, reason=f"paper {side.lower()}"))
            db.commit()
        return self.portfolio_snapshot()

    def update_portfolio_config(self, values: dict):
        if self.database_status != "connected":
            raise RuntimeError("Paper portfolio storage is unavailable; reconnect the configured database first.")
        with SessionLocal() as db:
            portfolio = db.scalar(select(PortfolioRow).where(PortfolioRow.name == "NexVest paper demo"))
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


def empty_portfolio():
    return {"initial_capital": 1_000_000, "cash": 1_000_000, "invested": 0, "value": 1_000_000, "realized_pnl": 0, "unrealized_pnl": 0, "return_pct": 0, "daily_return_pct": None, "max_drawdown_pct": None, "largest_position_pct": 0, "allocation": [{"symbol": "CASH", "label": "Available cash", "value": 1_000_000}], "history": [], "holdings": [], "transactions": [], "risk": {"cash_reserve_pct": 15, "max_position_pct": 10, "max_drawdown_pct": 12}, "data_mode": "synthetic_demo"}
