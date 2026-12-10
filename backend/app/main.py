import asyncio
import json
import logging
import re
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .agents.registry import AGENTS
from .config import AI_PROVIDER, DEMO_COMPANY, DEMO_PRICE, DEMO_SYMBOL, FRONTEND_DIST_DIR, FRONTEND_ORIGINS, LIVE_MARKET_DATA, VECTOR_SEARCH_ENABLED
from .data_sources import market
from .data_sources.market_fundamentals import DATASET_SOURCE as FUNDAMENTALS_SOURCE
from .data_sources.market_fundamentals import evidence_for_symbol as fundamental_evidence
from .data_sources.status import provider_status
from .database import SessionLocal, engine
from .market_model import model_overview, prediction_status
from .models import MarketEvent
from .orchestration import Orchestrator
from .research.embeddings import embed_texts
from .research.retrieval import lexical_evidence_search
from .research.vector_store import pgvector_search
from .rumour_detection import analyze_rumour_demo
from .schemas import ForecastOutcome, InvestigationCreate, JudgeFeedItemCreate, ManipulationScan, PortfolioConfig, ShockCreate, TradeCreate
from .store import Store
from .verification.manipulation import scan_text

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("nexvest.api")
store = Store()
orchestrator = Orchestrator(store)


@asynccontextmanager
async def lifespan(_: FastAPI):
    store.initialize()
    yield


app = FastAPI(title="NexVest Financial Intelligence API", version="0.1.0", lifespan=lifespan)
ALLOWED_ORIGINS = FRONTEND_ORIGINS
_frontend_dist = Path(FRONTEND_DIST_DIR) if FRONTEND_DIST_DIR else None
FRONTEND_SERVED = bool(_frontend_dist and _frontend_dist.is_dir())
SPA_CSP = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self' ws: wss:; frame-ancestors 'none'"
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["GET", "POST", "PUT"], allow_headers=["Content-Type"])


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
    if request.url.path.startswith("/api"):
        response.headers.setdefault("Cache-Control", "no-store")
    if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
        # API responses get the strictest policy; a served SPA needs its own
        # assets, fonts and WebSocket connection.
        strict = request.url.path.startswith(("/api", "/ws")) or not FRONTEND_SERVED
        response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'" if strict else SPA_CSP)
    return response


MAX_BODY_BYTES = 1_000_000
RATE_LIMIT_PER_MINUTE = 120
MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_rate_buckets: dict[str, list[float]] = {}


@app.middleware("http")
async def request_guard(request, call_next):
    """Bound request bodies and mutation rate before work reaches a handler."""
    if request.method in MUTATING_METHODS:
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
            return JSONResponse(status_code=413, content={"detail": f"Request body exceeds the {MAX_BODY_BYTES} byte limit."})
        client = request.client.host if request.client else "unknown"
        now = time.monotonic()
        bucket = [stamp for stamp in _rate_buckets.get(client, []) if now - stamp < 60]
        if len(bucket) >= RATE_LIMIT_PER_MINUTE:
            return JSONResponse(status_code=429, content={"detail": "Too many mutating requests. Retry in a minute."}, headers={"Retry-After": "60"})
        bucket.append(now)
        _rate_buckets[client] = bucket
        if len(_rate_buckets) > 512:
            for key in [key for key, stamps in _rate_buckets.items() if not stamps or now - stamps[-1] > 60]:
                _rate_buckets.pop(key, None)
    return await call_next(request)

INDEX_SNAPSHOT = [
    {"name": "NIFTY 50", "symbol": "NIFTY", "value": 24682.4, "change_pct": .42, "previous_close": 24579.2, "history": [24290, 24380, 24310, 24440, 24410, 24570, 24510, 24620, 24580, 24682], "provenance": "Synthetic demo sample — not a market quote"},
    {"name": "SENSEX", "symbol": "SENSEX", "value": 81128.6, "change_pct": .36, "previous_close": 80837.5, "history": [79980, 80120, 80050, 80380, 80210, 80550, 80400, 80720, 80630, 81128], "provenance": "Synthetic demo sample — not a market quote"},
    {"name": "BANK NIFTY", "symbol": "BANKNIFTY", "value": 52840.2, "change_pct": -.18, "previous_close": 52935.5, "history": [53220, 53120, 53310, 53050, 53240, 52980, 53100, 52880, 53010, 52840], "provenance": "Synthetic demo sample — not a market quote"},
]
DEMO_NEWS = [
    {"title": "DEMO CASE · Backlog growth claim circulated without primary-source citation", "source": "Fictional scenario record", "time": "Scenario · T+00:04", "relevance": 91, "status": "UNVERIFIED", "kind": "rumour"},
    {"title": "DEMO CASE · Synthetic margin compression flagged against revenue growth", "source": "NexVest demo dataset", "time": "Scenario · T+00:02", "relevance": 84, "status": "INTERNAL CHECK ONLY", "kind": "forensic"},
    {"title": "DEMO CASE · Primary exchange disclosure unavailable in offline mode", "source": "Source availability monitor", "time": "Scenario · T+00:01", "relevance": 76, "status": "UNAVAILABLE", "kind": "system"},
]


def _investigation_public(item: dict):
    # Price history can be hundreds of points; keep it server-side. The market
    # summary (price, change, provenance) is enough for the UI.
    public = {key: value for key, value in item.items() if key != "price_history"}
    public["events"] = item.get("events", [])
    return public


def _latest_agent_output(agent_id: str):
    return next((output for key, output in reversed(list(store.agent_outputs.items())) if key.endswith(f":{agent_id}")), None)


def _agent_public(agent: dict):
    state = store.agent_states.get(agent["id"], "idle")
    return {**agent, "status": state, "task": "Executing a backend research step" if state == "working" else "Awaiting investigation", "last_output": _latest_agent_output(agent["id"])}


def _evidence_rows(investigation_id: str | None = None) -> list[dict]:
    if investigation_id:
        return store.evidence.get(investigation_id, [])
    return [row for values in store.evidence.values() for row in values]


@app.get("/api/health")
def health():
    return {"status": "ok", "mode": "synthetic_demo", "database": store.database_status, "live_market_data": "yahoo_finance_delayed" if LIVE_MARKET_DATA else "unavailable", "market_provider": market.status(), "llm_provider": AI_PROVIDER, "agent_mode": "deterministic demonstration workers" if AI_PROVIDER == "demo" else "configured structured model provider", "data_sources": provider_status(engine.dialect.name, store.database_status == "connected")}


@app.get("/api/dashboard")
async def dashboard():
    all_items = sorted(store.investigations.values(), key=lambda x: x["created_at"], reverse=True)
    activities = sorted((event for item in all_items for event in item.get("events", [])), key=lambda e: e["timestamp"], reverse=True)[:12]
    portfolio = store.portfolio_snapshot()
    active_investigations = sum(item["status"] in {"queued", "running"} for item in all_items)
    active_agents = sum(status == "working" for status in store.agent_states.values())
    latest_report = next((item.get("report") for item in all_items if item.get("report")), None)
    latest_confidence = latest_report.get("cio", {}).get("confidence", 0) if latest_report else 0
    live_indices = await market.fetch_indices()
    judge_news = [{"id": row["id"], "investigation_id": row["investigation_id"], "title": row["title"], "source": row["source"], "time": row["time"], "relevance": row["relevance"], "status": row["status"], "kind": "judge"} for row in store.market_feed[:5]]
    return {
        "mode": "SYNTHETIC DEMONSTRATION",
        "market_status": "LIVE · DELAYED PUBLIC FEED" if live_indices else "NO LIVE FEED · SIMULATION ONLY",
        "indices": live_indices or INDEX_SNAPSHOT,
        "indices_source": "live_delayed" if live_indices else "synthetic_demo",
        "stats": {"active_investigations": active_investigations, "active_agents": active_agents, "portfolio_value": portfolio["value"], "portfolio_pnl": portfolio["unrealized_pnl"] + portfolio["realized_pnl"], "research_confidence": latest_confidence},
        "news": judge_news + DEMO_NEWS,
        "investigations": [_investigation_public(item) for item in all_items[:6]],
        "activity": activities,
        "note": "Live index quotes are unofficial and delayed when available; company research inputs and scenario records remain synthetic and clearly labelled." if live_indices else "All dashboard values and scenario records are synthetic. Live market feeds and official company disclosures are not connected.",
    }


@app.get("/api/agents")
def agents():
    return [_agent_public(agent) for agent in AGENTS]


@app.get("/api/agents/{agent_id}")
def agent_detail(agent_id: str):
    agent = next((agent for agent in AGENTS if agent["id"] == agent_id), None)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    output = _latest_agent_output(agent_id)
    events = [e for item in store.investigations.values() for e in item.get("events", []) if e.get("agent_id") == agent_id][-12:]
    return {**_agent_public(agent), "output": output, "activity": events}


@app.get("/api/companies/search")
async def company_search(q: str = Query(default="", max_length=80)):
    query = q.strip()
    demo_row = {"symbol": DEMO_SYMBOL, "name": DEMO_COMPANY, "exchange": "SIM", "sector": "Industrials", "data_mode": "synthetic_demo", "price": DEMO_PRICE, "change_pct": .82}
    if query:
        live_rows = await market.search_companies(query)
        if live_rows:
            return {"results": live_rows, "status": "live_delayed", "message": market.PROVENANCE}
    if not query or query.lower() in {DEMO_SYMBOL.lower(), "nvst", "nexvest", DEMO_COMPANY.lower()}:
        return {"results": [demo_row], "status": "synthetic_demo", "message": "Fictional demo issuer. No real security is represented."}
    return {"results": [], "status": "unavailable", "message": "No matching Indian equity found. Try another company name or the fictional SIM:NVST issuer."}


SYMBOL_PATTERN = re.compile(r"^[A-Za-z0-9.^=-]{1,24}$")


@app.get("/api/market/indices")
async def market_indices():
    live_indices = await market.fetch_indices()
    return {
        "indices": live_indices or INDEX_SNAPSHOT,
        "data_mode": "live_delayed" if live_indices else "synthetic_demo",
        "provenance": market.PROVENANCE if live_indices else "Synthetic demo sample - not a market quote",
        "provider": market.status(),
    }


@app.get("/api/market/quote/{symbol}")
async def market_quote(symbol: str):
    if not SYMBOL_PATTERN.match(symbol):
        raise HTTPException(status_code=422, detail="Symbol must be 1-24 characters of letters, digits, '.', '^', '=', or '-'.")
    quote = await market.fetch_chart(symbol.upper())
    if quote is None:
        raise HTTPException(status_code=503, detail="Live quote unavailable. The public data provider did not respond; no price was invented.")
    return quote


@app.get("/api/market/history/{symbol}")
async def market_history(symbol: str, range: str = Query(default="1y", pattern="^(1mo|3mo|6mo|1y|2y|5y)$")):
    if not SYMBOL_PATTERN.match(symbol):
        raise HTTPException(status_code=422, detail="Symbol must be 1-24 characters of letters, digits, '.', '^', '=', or '-'.")
    history = await market.fetch_history(symbol.upper(), range)
    if history is None:
        raise HTTPException(status_code=503, detail="Historical data unavailable. The public data provider did not respond; no series was invented.")
    return history


@app.get("/api/market/model")
def market_model():
    """Public card for the point-in-time NSE/BSE return classifier."""
    overview = model_overview()
    if overview is None:
        raise HTTPException(status_code=503, detail="The point-in-time return model has not been trained. Run 'python -m app.train_market_model' in the backend.")
    return overview


@app.get("/api/market/model/prediction/{symbol}")
def market_model_prediction(symbol: str):
    if not SYMBOL_PATTERN.match(symbol):
        raise HTTPException(status_code=422, detail="Symbol must be 1-24 characters of letters, digits, '.', '^', '=', or '-'.")
    return prediction_status(symbol)


@app.get("/api/market/fundamentals/{symbol}")
def market_fundamentals(symbol: str, limit: int = Query(default=40, ge=1, le=100)):
    """Attributed as-reported fundamentals from the point-in-time sample."""
    if not SYMBOL_PATTERN.match(symbol):
        raise HTTPException(status_code=422, detail="Symbol must be 1-24 characters of letters, digits, '.', '^', '=', or '-'.")
    normalized = symbol.upper().replace(".NS", "").replace(".BO", "")
    records = fundamental_evidence(normalized)
    return {"symbol": normalized, "count": len(records), "records": records[:limit], "source": FUNDAMENTALS_SOURCE, "data_mode": "historical_training", "note": "Secondary point-in-time sample, not the original issuer filing."}


@app.get("/api/investigations")
def investigations():
    return [_investigation_public(item) for item in sorted(store.investigations.values(), key=lambda x: x["created_at"], reverse=True)]


@app.post("/api/investigations", status_code=202)
async def create_investigation(payload: InvestigationCreate):
    symbol = payload.symbol.strip().upper()
    if symbol in {"NVST", "NEXVEST", DEMO_COMPANY.upper()}:
        symbol = DEMO_SYMBOL
    timestamp = datetime.now(timezone.utc).isoformat()
    if symbol == DEMO_SYMBOL:
        item = {"id": str(uuid4()), "symbol": DEMO_SYMBOL, "company": DEMO_COMPANY, "exchange": "SIM", "sector": "Industrials", "status": "queued", "data_mode": "synthetic_demo", "created_at": timestamp, "updated_at": timestamp, "evidence_count": 0, "sentiment": None, "report": None, "forecast": None, "events": []}
    else:
        if not LIVE_MARKET_DATA:
            raise HTTPException(status_code=503, detail="Live issuer research is disabled. Enable LIVE_MARKET_DATA or use the fictional SIM:NVST issuer.")
        if not SYMBOL_PATTERN.match(symbol):
            raise HTTPException(status_code=422, detail="Symbol must be 1-24 characters of letters, digits, '.', '^', '=', or '-'.")
        lookup = symbol if symbol.startswith("^") or "." in symbol else f"{symbol}.NS"
        chart = await market.fetch_history(lookup, "1y")
        if chart is None or len(chart.get("history") or []) < 22:
            raise HTTPException(status_code=503, detail=f"No usable live price history for {lookup}. The public provider did not respond; no synthetic price was substituted.")
        item = {"id": str(uuid4()), "symbol": chart["symbol"], "company": chart.get("name") or lookup, "exchange": chart.get("exchange") or "NSE", "sector": "Unclassified (no fundamentals retrieved)", "status": "queued", "data_mode": "live_delayed", "created_at": timestamp, "updated_at": timestamp, "evidence_count": 0, "sentiment": None, "report": None, "forecast": None, "market": {"price": chart["price"], "change_pct": chart["change_pct"], "as_of": chart["as_of"], "provenance": chart["provenance"]}, "price_history": chart["history"], "events": []}
    store.create_investigation(item)
    asyncio.create_task(orchestrator.run(item["id"]))
    return _investigation_public(item)


@app.get("/api/investigations/{investigation_id}")
def investigation_detail(investigation_id: str):
    item = store.investigations.get(investigation_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Investigation not found in this session")
    return _investigation_public(item)


@app.get("/api/investigations/{investigation_id}/plain-language")
def investigation_plain_language(investigation_id: str):
    item = store.investigations.get(investigation_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Investigation not found in this session")
    brief = (item.get("report") or {}).get("plain_language")
    if not brief:
        raise HTTPException(status_code=409, detail="The plain-language brief is available after the investigation completes.")
    return brief


@app.get("/api/investigations/{investigation_id}/claims")
def investigation_claims(investigation_id: str):
    item = store.investigations.get(investigation_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Investigation not found in this session")
    ledger = (item.get("report") or {}).get("claims_ledger")
    if not ledger:
        raise HTTPException(status_code=409, detail="The claims ledger is available after the investigation completes.")
    return ledger


@app.get("/api/investigations/{investigation_id}/audit")
def investigation_audit(investigation_id: str):
    item = store.investigations.get(investigation_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Investigation not found in this session")
    audit = (item.get("report") or {}).get("handbook_audit")
    if not audit:
        raise HTTPException(status_code=409, detail="The handbook audit is available after the investigation completes.")
    return audit


@app.get("/api/evidence")
def evidence(investigation_id: str | None = Query(default=None, max_length=64)):
    return _evidence_rows(investigation_id)


@app.get("/api/forecasts")
def forecasts(investigation_id: str | None = Query(default=None, max_length=64)):
    return store.forecasts_for(investigation_id)


@app.post("/api/forecasts/{forecast_id}/outcome")
def resolve_forecast(forecast_id: str, payload: ForecastOutcome):
    try:
        return store.record_forecast_outcome(forecast_id, payload.outcome)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Forecast not found in this session.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/rumours")
def rumours():
    return analyze_rumour_demo()


@app.post("/api/verify/manipulation")
def verify_manipulation(payload: ManipulationScan):
    """Screen untrusted text for manipulation and prompt-injection patterns."""
    return scan_text(payload.text)


@app.get("/api/feed/items")
def feed_items():
    return store.market_feed[:50]


@app.post("/api/feed/items", status_code=202)
async def add_judge_feed_item(payload: JudgeFeedItemCreate):
    """Accept a judge scenario as untrusted input and rerun the selected case."""
    investigation = store.investigations.get(payload.investigation_id)
    if investigation is None:
        raise HTTPException(status_code=404, detail="Select an existing investigation before adding a judge feed item.")
    if investigation["status"] != "completed":
        raise HTTPException(status_code=409, detail="The selected investigation must be complete before it can be rerun.")
    now = datetime.now(timezone.utc)
    simulation_kinds = {"rbi_rate_hike", "crude_spike", "earnings_miss", "market_drawdown", "regulatory_change"}
    status = "SIMULATION ONLY" if payload.kind in simulation_kinds else ("UNTRUSTED INPUT" if payload.kind == "poisoned_document" else "UNVERIFIED")
    item = {
        "id": str(uuid4()),
        "investigation_id": payload.investigation_id,
        "kind": payload.kind,
        "title": payload.title.strip(),
        "content": payload.content.strip(),
        "source": "Judge-supplied · hypothetical / unverified",
        "created_at": now.isoformat(),
        "time": now.strftime("%H:%M:%S UTC"),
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
async def research_search(q: str = Query(min_length=1, max_length=200), investigation_id: str | None = Query(default=None, max_length=64)):
    rows = _evidence_rows(investigation_id)
    if VECTOR_SEARCH_ENABLED and engine.dialect.name == "postgresql":
        try:
            embedded = await embed_texts([q])
            if embedded:
                _, vectors = embedded
                with SessionLocal() as db:
                    results = pgvector_search(db, vectors[0], limit=8, investigation_id=investigation_id)
                return {"query": q, "results": results, "retrieval_mode": "pgvector_cosine_distance", "vector_store": "connected", "data_mode": "synthetic_demo"}
        except Exception:
            log.exception("Vector retrieval failed; using the disclosed local lexical search")
    return {"query": q, "results": lexical_evidence_search(q, rows), "retrieval_mode": "demo_lexical", "vector_store": "not_configured", "data_mode": "synthetic_demo"}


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
    try:
        return store.execute_trade(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/portfolio/risk-check")
def portfolio_risk_check(payload: TradeCreate):
    """Dry-run the exact risk checks used by paper execution - no mutation."""
    investigation = store.investigations.get(payload.investigation_id)
    if investigation is None or investigation["status"] != "completed":
        raise HTTPException(status_code=409, detail="A completed research investigation is required for a risk check.")
    try:
        return store.preview_trade(payload.model_dump())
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
        result = await orchestrator.shock(payload.investigation_id, payload.kind, payload.severity)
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
    host = websocket.headers.get("host")
    # Allow the configured dev origins and any same-origin deployment (the
    # Docker image serves the SPA from this same host).
    same_origin = bool(origin and host and urlparse(origin).netloc == host)
    if origin and origin not in ALLOWED_ORIGINS and not same_origin:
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


# Optional single-container deployment: serve the built SPA after the API and
# WebSocket routes, which keep precedence over the static mount.
if FRONTEND_SERVED:
    app.mount("/", StaticFiles(directory=_frontend_dist, html=True), name="frontend")
