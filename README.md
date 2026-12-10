# NexVest

**An evidence-led research desk for Indian equities.** NexVest is a multi-agent
workbench that researches a company, debates it, commits to a probability
forecast, traces every claim to a source, screens for manipulation, and manages a
risk-limited paper portfolio - then explains the result to a first-time investor.

Built for the *autonomous AI research desk* problem statement: **right, sourced
and hard to fool.**

## What the desk actually does

1. **Researches.** Eight specialist agents (`cio`, `research`, `bull`, `bear`,
   `forensic`, `red_team`, `forecast`, `portfolio`) run a real backend
   orchestration. Events stream to the UI over a WebSocket as each stage runs.
2. **Debates.** Bull and Bear produce independent theses; the forensic agent
   reconciles them against the source record and the red team attacks the
   consensus.
3. **Commits to a forecast.** Scenario probabilities (rise ≥ 5% / within ±5% /
   fall ≥ 5% over 20 sessions) are empirical frequencies from overlapping
   windows of a disclosed return sample, time-stamped before any outcome.
4. **Cites every claim.** The claims ledger resolves each specialist finding to
   evidence records and reports citation coverage plus dangling references.
5. **Rejects manipulation.** Every untrusted text is screened for prompt
   injection, pump language, fake authority and hidden characters, with a
   per-signal score and an ACCEPT / QUARANTINE / REJECT verdict.
6. **Survives the shock round.** A judge can apply a named or *surprise* market
   shock at three severities; the desk recomputes the distribution, appends a new
   forecast, and explains the before/after in plain language with a historical
   value-at-risk estimate.
7. **Explains it simply.** A first-time investor brief translates the result,
   defines every technical term it uses, and reports its own readability.

## Honest by design

- **Demo issuer (`SIM:NVST`)** - entirely synthetic and fictional, clearly
  labelled. Financial figures are a coherent sandbox packet, not a real company.
- **Live issuer (any NSE/BSE symbol)** - real *delayed* price history from a
  public endpoint, never represented as an official exchange feed. NexVest only
  claims what price data can support; fundamentals that were not retrieved are
  marked unverified rather than invented.
- If a data provider fails, the API returns an explicit error. It never
  substitutes a made-up price.

## Architecture

```
backend/
  app/
    main.py            FastAPI routes, streaming, request guards
    orchestration.py   multi-agent workflow, shock rounds
    forecasting.py     empirical scenario probabilities
    explain.py         first-time investor brief
    scenario.py        shock impact briefs
    store.py           SQLAlchemy persistence + in-memory session state
    data_sources/      live market provider (Yahoo public), provider status
    research/          claims ledger, price metrics, retrieval, embeddings
    verification/      manipulation screen, claim classification
    portfolio/         risk limits, historical VaR
  tests/               end-to-end workflow tests (unittest)
frontend/
  src/
    pages.tsx          dashboard, investigations, evidence, forecast pages
    MarketPage.tsx     surprise shock round
    PortfolioPage.tsx  paper portfolio and order ticket
    components/        agent network, evidence graph, claims, scanner, brief
```

SQLite is the default store; any SQLAlchemy URL (PostgreSQL + pgvector) works.

## Run locally

Requires Node 22+ (CI runs Node 24) and Python 3.11+.

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL. The frontend proxies `/api` and `/ws` to the backend (override
with `VITE_API_TARGET`). If the backend runs on another port:

```powershell
$env:VITE_API_TARGET='http://127.0.0.1:8001'; npm run dev
```

## Configuration

Backend environment variables (see `backend/.env.example`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./nexvest.db` | SQLAlchemy database URL |
| `AI_PROVIDER` | `demo` | `demo`, `openai` or `gemini` |
| `OPENAI_API_KEY` / `GEMINI_API_KEY` | - | backend-only model keys |
| `LIVE_MARKET_DATA` | `true` | delayed public quotes; falls back to demo snapshot |
| `MARKET_HTTP_TIMEOUT` | `6` | seconds per upstream request |
| `MARKET_CACHE_TTL` | `30` | quote cache seconds |
| `FRONTEND_ORIGINS` | localhost 5173/5174 | CORS + WebSocket origins |
| `VECTOR_SEARCH_ENABLED` | `false` | pgvector evidence retrieval |

API keys are read on the backend only and are never sent to the browser.

## API highlights

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | service, database and data-source status |
| GET | `/api/dashboard` | indices, stats, news, activity |
| GET | `/api/market/indices` | live delayed index quotes |
| GET | `/api/market/history/{symbol}` | daily closes for an Indian ticker |
| GET | `/api/companies/search?q=` | resolve a company to NSE/BSE symbols |
| POST | `/api/investigations` | start a research case |
| GET | `/api/investigations/{id}/claims` | claims ledger |
| GET | `/api/investigations/{id}/plain-language` | investor brief |
| POST | `/api/market-shock` | named or surprise shock round |
| POST | `/api/verify/manipulation` | screen untrusted text |
| POST | `/api/portfolio/risk-check` | dry-run the trade risk checks |
| POST | `/api/portfolio/trades` | execute a paper trade |

FastAPI's interactive docs are at `/docs` when the backend is running.

## Tests

```powershell
cd backend
.venv\Scripts\python -m unittest tests.test_primary_flows -v
```

The suite drives the full demo workflow, a live-symbol workflow with a mocked
quote, forecasting and VaR maths, the manipulation firewall, the claims ledger,
the drawdown gate and the request guards. The frontend build runs TypeScript in
strict mode: `npm run build`.

CI (`.github/workflows/ci.yml`) runs both on every push.

## Accessibility & security

- Keyboard skip link, semantic navigation with `aria-current`, labelled charts,
  modal drawer semantics, AA contrast and reduced-motion support. Lighthouse on
  the running app reports 100 for accessibility, best practices and SEO.
- Origin-checked CORS and WebSockets, security headers, 1 MB request cap,
  per-client mutation rate limiting, strict input validation and no secrets in
  the frontend. See [SECURITY.md](SECURITY.md).

## Limitations

This is a research demonstration, not financial advice or brokerage software.
No order ever leaves the paper portfolio. Forecasts describe frequencies in a
disclosed sample - they are not promises about the future. See
[METHODOLOGY.md](METHODOLOGY.md).

Fonts: Fraunces, Source Sans 3 and IBM Plex Mono, self-hosted under the SIL Open
Font License.
