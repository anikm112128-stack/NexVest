import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy import select

from .agents.registry import AGENTS
from .config import CORS_ORIGINS, DEMO_COMPANY, DEMO_SYMBOL, RELIANCE_COMPANY, RELIANCE_SYMBOL, VECTOR_SEARCH_ENABLED
from .data_sources.status import provider_status
from .forecasting import compute_forecast
from .models import MarketEvent
from .orchestration import Orchestrator
from .rumour_detection import analyze_rumour_demo
from .schemas import InvestigationCreate, JudgeFeedItemCreate, PortfolioConfig, ShockCreate, TradeCreate
from .store import Store
from .research.retrieval import lexical_evidence_search
from .research.embeddings import embed_texts
from .research.vector_store import pgvector_search
from .database import SessionLocal, engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("nexvest.api")
store = Store()
orchestrator = Orchestrator(store)


@asynccontextmanager
async def lifespan(_: FastAPI):
    store.initialize()
    yield


app = FastAPI(title="NexVest Financial Intelligence API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["GET", "POST", "PUT", "OPTIONS"], allow_headers=["Content-Type", "Authorization"])


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    elif request.url.path not in {"/docs", "/redoc", "/openapi.json"}:
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com data:; img-src 'self' data: blob:; connect-src 'self' ws: wss:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    return response


def _investigation_public(item: dict):
    return {**item, "events": item.get("events", [])}


def _agent_public(agent: dict):
    status = store.agent_status(agent["id"])
    return {**agent, "status": status, "task": "Executing a backend research step" if status == "working" else "Awaiting investigation", "last_output": next((v.get("finding") for k, v in reversed(list(store.agent_outputs.items())) if k.endswith(":" + agent["id"])), None)}


@app.get("/api/health")
def health():
    from .config import AI_PROVIDER
    return {"status": "ok", "mode": "synthetic_demo", "database": store.database_status, "live_market_data": "unavailable", "historical_case": RELIANCE_SYMBOL, "llm_provider": AI_PROVIDER, "agent_mode": "deterministic demonstration workers" if AI_PROVIDER == "demo" else "configured structured model provider", "data_sources": provider_status(engine.dialect.name, store.database_status == "connected")}


@app.get("/api/dashboard")
def dashboard():
    all_items = sorted(store.investigations.values(), key=lambda x: x["created_at"], reverse=True)
    activities = sorted((event for item in all_items for event in item.get("events", [])), key=lambda e: e["timestamp"], reverse=True)[:12]
    portfolio = store.portfolio_snapshot()
    active_investigations = sum(item["status"] in {"queued", "running"} for item in all_items)
    active_agents = sum(store.agent_status(agent["id"]) == "working" for agent in AGENTS)
    latest_report = next((item.get("report") for item in all_items if item.get("report")), None)
    latest_confidence = latest_report.get("cio", {}).get("confidence", 0) if latest_report else 0
    return {
        "mode": "SYNTHETIC DEMONSTRATION",
        "market_status": "NO LIVE FEED · SIMULATION ONLY",
        "indices": [
            {"name": "NIFTY 50", "symbol": "NIFTY", "value": 24682.4, "change_pct": .42, "previous_close": 24579.2, "history": [24290, 24380, 24310, 24440, 24410, 24570, 24510, 24620, 24580, 24682], "provenance": "Synthetic demo sample — not a market quote"},
            {"name": "SENSEX", "symbol": "SENSEX", "value": 81128.6, "change_pct": .36, "previous_close": 80837.5, "history": [79980, 80120, 80050, 80380, 80210, 80550, 80400, 80720, 80630, 81128], "provenance": "Synthetic demo sample — not a market quote"},
            {"name": "BANK NIFTY", "symbol": "BANKNIFTY", "value": 52840.2, "change_pct": -.18, "previous_close": 52935.5, "history": [53220, 53120, 53310, 53050, 53240, 52980, 53100, 52880, 53010, 52840], "provenance": "Synthetic demo sample — not a market quote"},
        ],
        "stats": {"active_investigations": active_investigations, "active_agents": active_agents, "portfolio_value": portfolio["value"], "portfolio_pnl": portfolio["unrealized_pnl"] + portfolio["realized_pnl"], "research_confidence": latest_confidence},
        "news": (store.market_feed[:5] + [
            {"title": "DEMO CASE · Backlog growth claim circulated without primary-source citation", "source": "Fictional scenario record", "time": "Scenario · T+00:04", "relevance": 91, "status": "UNVERIFIED", "kind": "rumour"},
            {"title": "DEMO CASE · Synthetic margin compression flagged against revenue growth", "source": "NexVest demo dataset", "time": "Scenario · T+00:02", "relevance": 84, "status": "INTERNAL CHECK ONLY", "kind": "forensic"},
            {"title": "DEMO CASE · Primary exchange disclosure unavailable in offline mode", "source": "Source availability monitor", "time": "Scenario · T+00:01", "relevance": 76, "status": "UNAVAILABLE", "kind": "system"},
        ])[:8],
        "investigations": [_investigation_public(item) for item in all_items[:6]],
        "activity": activities,
        "note": "Dashboard indices and scenario records are synthetic. The RELIANCE case is a dated FY2024–25 issuer disclosure snapshot; live quotes and current-market data are unavailable.",
    }


@app.get("/api/agents")
def agents():
    return [_agent_public(agent) for agent in AGENTS]


@app.get("/api/agents/{agent_id}")
def agent_detail(agent_id: str):
    agent = next((agent for agent in AGENTS if agent["id"] == agent_id), None)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    output = next((v for k, v in reversed(list(store.agent_outputs.items())) if k.endswith(":" + agent_id)), None)
    events = [e for item in store.investigations.values() for e in item.get("events", []) if e.get("agent_id") == agent_id][-12:]
    return {**_agent_public(agent), "output": output, "activity": events}


@app.get("/api/companies/search")
def company_search(q: str = Query(default="", max_length=80)):
    normalized = q.strip().lower()
    if normalized in {"reliance", "reliance industries", "reliance industries limited", "nse:reliance"}:
        return {"results": [{"symbol": RELIANCE_SYMBOL, "name": RELIANCE_COMPANY, "exchange": "NSE", "sector": "Diversified", "data_mode": "historical_snapshot", "price": None, "change_pct": None, "source": "FY2024–25 company disclosure snapshot"}], "status": "historical_snapshot"}
    if q and normalized not in {DEMO_SYMBOL.lower(), "nvst", "nexvest", DEMO_COMPANY.lower()}:
        return {"results": [], "status": "unavailable", "message": "Live company discovery is disconnected. Supported cases are the historical NSE:RELIANCE disclosure snapshot and fictional SIM:NVST scenario."}
    return {"results": [{"symbol": DEMO_SYMBOL, "name": DEMO_COMPANY, "exchange": "SIM", "sector": "Industrials", "data_mode": "synthetic_demo", "price": 1284.5, "change_pct": .82}], "status": "synthetic_demo"}


@app.get("/api/investigations")
def investigations():
    return [_investigation_public(item) for item in sorted(store.investigations.values(), key=lambda x: x["created_at"], reverse=True)]


@app.post("/api/investigations", status_code=202)
async def create_investigation(payload: InvestigationCreate):
    symbol = payload.symbol.strip().upper()
    if symbol in {"NVST", "NEXVEST", DEMO_COMPANY.upper()}:
        symbol = DEMO_SYMBOL
    elif symbol in {"RELIANCE", "RELIANCE INDUSTRIES", "RELIANCE INDUSTRIES LIMITED"}:
        symbol = RELIANCE_SYMBOL
    if symbol not in {DEMO_SYMBOL, RELIANCE_SYMBOL}:
        raise HTTPException(status_code=503, detail="Live issuer research is unavailable. Use the historical NSE:RELIANCE snapshot or fictional SIM:NVST scenario.")
    is_historical = symbol == RELIANCE_SYMBOL
    timestamp = datetime.now(timezone.utc).isoformat()
    item = {"id": str(uuid4()), "symbol": symbol, "company": RELIANCE_COMPANY if is_historical else DEMO_COMPANY, "status": "queued", "data_mode": "historical_snapshot" if is_historical else "synthetic_demo", "created_at": timestamp, "updated_at": timestamp, "evidence_count": 0, "sentiment": None, "report": None, "forecast": None, "events": []}
    store.create_investigation(item)
    asyncio.create_task(orchestrator.run(item["id"]))
    return _investigation_public(item)


@app.get("/api/investigations/{investigation_id}")
def investigation_detail(investigation_id: str):
    item = store.investigations.get(investigation_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Investigation not found in this session")
    return _investigation_public(item)


@app.get("/api/evidence")
def evidence(investigation_id: str | None = Query(default=None, min_length=36, max_length=36)):
    if investigation_id:
        return store.evidence.get(investigation_id, [])
    rows = [row for values in store.evidence.values() for row in values]
    return rows


@app.get("/api/forecasts")
def forecasts(investigation_id: str | None = Query(default=None, min_length=36, max_length=36)):
    return store.forecasts_for(investigation_id)


@app.get("/api/rumours")
def rumours():
    return analyze_rumour_demo()


@app.get("/api/feed/items")
def feed_items():
    return store.market_feed[:50]


@app.post("/api/feed/items", status_code=202)
async def add_judge_feed_item(payload: JudgeFeedItemCreate):
    investigation = store.investigations.get(payload.investigation_id)
    if investigation is None:
        raise HTTPException(status_code=404, detail="Select an existing investigation before adding a judge feed item.")
    if investigation["status"] != "completed":
        raise HTTPException(status_code=409, detail="The selected investigation must be complete before it can be rerun.")
    now = datetime.now(timezone.utc).isoformat()
    status = "SIMULATION ONLY" if payload.kind in {"rbi_rate_hike", "crude_spike", "earnings_miss", "market_drawdown", "regulatory_change"} else ("UNTRUSTED INPUT" if payload.kind == "poisoned_document" else "UNVERIFIED")
    item = {
        "id": str(uuid4()),
        "investigation_id": payload.investigation_id,
        "kind": payload.kind,
        "title": payload.title.strip(),
        "content": payload.content.strip(),
        "source": "Judge-supplied · hypothetical / unverified",
        "created_at": now,
        "time": datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
        "relevance": 100,
        "status": status,
        "data_mode": "user_supplied_simulation",
    }
    store.add_feed_item(item)
    store.update_investigation(payload.investigation_id, status="running")
    asyncio.create_task(orchestrator.rerun_with_feed_item(payload.investigation_id, item))
    return {"item": item, "investigation_id": payload.investigation_id, "status": "running", "data_mode": "user_supplied_simulation"}


@app.get("/api/data-sources")
def data_sources():
    return provider_status(engine.dialect.name, store.database_status == "connected")


@app.get("/api/research/search")
async def research_search(q: str = Query(min_length=1, max_length=300), investigation_id: str | None = Query(default=None, min_length=36, max_length=36)):
    rows = store.evidence.get(investigation_id, []) if investigation_id else [row for values in store.evidence.values() for row in values]
    def provenance_mode(results):
        modes = {row.get("data_mode") for row in results if row.get("data_mode")}
        if len(modes) == 1:
            return next(iter(modes))
        if len(modes) > 1:
            return "mixed"
        if investigation_id in store.investigations:
            return store.investigations[investigation_id].get("data_mode", "unknown")
        return "mixed"

    if VECTOR_SEARCH_ENABLED and engine.dialect.name == "postgresql":
        try:
            embedded = await embed_texts([q])
            if embedded:
                _, vectors = embedded
                with SessionLocal() as db:
                    results = pgvector_search(db, vectors[0], limit=8, investigation_id=investigation_id)
                return {"query": q, "results": results, "retrieval_mode": "pgvector_cosine_distance", "vector_store": "connected", "data_mode": provenance_mode(results)}
        except Exception:
            log.exception("Vector retrieval failed; using the disclosed local lexical search")
    results = lexical_evidence_search(q, rows)
    return {"query": q, "results": results, "retrieval_mode": "demo_lexical", "vector_store": "not_configured", "data_mode": provenance_mode(results)}


@app.get("/api/portfolio")
def portfolio():
    try:
        return store.portfolio_snapshot()
    except Exception as exc:
        log.exception("Portfolio unavailable")
        raise HTTPException(status_code=503, detail="Paper portfolio storage is unavailable. Check the configured database.") from exc


@app.post("/api/portfolio/trades")
def paper_trade(payload: TradeCreate):
    investigation = store.investigations.get(payload.investigation_id)
    if investigation is None or investigation["status"] != "completed":
        raise HTTPException(status_code=409, detail="A completed research investigation is required for every paper trade.")
    if investigation.get("data_mode") != "synthetic_demo" or investigation.get("symbol") != payload.symbol:
        raise HTTPException(status_code=409, detail="Paper trades must use the same fictional SIM:NVST security as a completed synthetic investigation. Historical Reliance research cannot authorize an order.")
    try:
        return store.execute_trade(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.put("/api/portfolio/config")
def portfolio_config(payload: PortfolioConfig):
    try:
        return store.update_portfolio_config(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/market-shock")
async def market_shock(payload: ShockCreate):
    if not payload.investigation_id or payload.investigation_id not in store.investigations:
        raise HTTPException(status_code=409, detail="Select a completed investigation before running a shock simulation.")
    item = store.investigations[payload.investigation_id]
    if item["status"] != "completed":
        raise HTTPException(status_code=409, detail="Wait for the investigation forecast to be recorded before applying a shock.")
    try:
        result = await orchestrator.shock(payload.investigation_id, payload.kind)
        if store.database_status == "connected":
            try:
                with SessionLocal() as db:
                    db.add(MarketEvent(id=str(uuid4()), investigation_id=payload.investigation_id, event_type=payload.kind, payload_json=json.dumps(result)))
                    db.commit()
            except Exception:
                log.exception("Could not persist simulated market event")
        return result
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.websocket("/ws/investigations/{investigation_id}")
async def investigation_stream(websocket: WebSocket, investigation_id: str):
    origin = websocket.headers.get("origin")
    host = websocket.headers.get("host", "")
    same_origin = False
    if origin and host:
        try:
            parsed_origin = urlsplit(origin)
            same_origin = parsed_origin.scheme in {"http", "https"} and parsed_origin.netloc.casefold() == host.casefold()
        except ValueError:
            same_origin = False
    if origin not in CORS_ORIGINS and not same_origin:
        await websocket.close(code=4403, reason="Origin not allowed")
        return
    if investigation_id not in store.investigations:
        await websocket.close(code=4404, reason="Investigation not found")
        return
    await websocket.accept()
    queue = store.bus.subscribe(investigation_id)
    try:
        # Subscribe first, then replay; clients deduplicate by event ID to close the race safely.
        await websocket.send_json({"kind": "stream.ready", "investigation_id": investigation_id, "timestamp": datetime.now(timezone.utc).isoformat(), "message": "Backend event stream connected"})
        for event in store.bus.events.get(investigation_id, []):
            await websocket.send_json(event)
        while True:
            event = await queue.get()
            await websocket.send_json(event)
    except WebSocketDisconnect:
        pass
    finally:
        store.bus.unsubscribe(investigation_id, queue)


class SPAStaticFiles(StaticFiles):
    """Serve the Vite build while preserving direct navigation to SPA routes."""

    async def get_response(self, path: str, scope):
        if path == "api" or path.startswith("api/") or path == "ws" or path.startswith("ws/"):
            raise StarletteHTTPException(status_code=404)
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code != 404 or Path(path).suffix:
                raise
            return await super().get_response("index.html", scope)


frontend_dist = Path(os.getenv("FRONTEND_DIST_DIR", str(Path(__file__).resolve().parents[2] / "frontend" / "dist")))
if frontend_dist.is_dir():
    app.mount("/", SPAStaticFiles(directory=str(frontend_dist), html=True), name="frontend")
