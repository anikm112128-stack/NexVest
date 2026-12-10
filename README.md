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
8. **Takes judge input live.** A judge can inject a scenario - a hypothetical
   shock, an unverified fraud claim, or a poisoned document - and the case is
   reopened: the text is screened, recorded as untrusted evidence, and reviewed
   by the agents. Prompt-like instructions are isolated, never obeyed.
9. **Audits itself.** A handbook audit checks agent coverage, policy traces,
   evidence traceability, source provenance, red-team review, forecast
   integrity, the paper-portfolio boundary and plain-language limits - grouped
   by review category and never collapsed into a made-up score.
10. **Trains a market model.** A point-in-time NSE/BSE return classifier
    (multinomial logistic regression) is trained from an attributed 99-symbol
    sample, evaluated on a chronological holdout, and gated on data freshness
    before it may inform anything.

## Honest by design

- **Demo issuer (`SIM:NVST`)** - entirely synthetic and fictional, clearly
  labelled. Financial figures are a coherent sandbox packet, not a real company.
- **Live issuer (any NSE/BSE symbol)** - real *delayed* price history from a
  public endpoint, never represented as an official exchange feed. NexVest only
  claims what price data can support; fundamentals that were not retrieved are
  marked unverified rather than invented.
- If a data provider fails, the API returns an explicit error. It never
  substitutes a made-up price.
- **Market training sample** - attributed point-in-time NSE/BSE data (CC BY
  4.0) covering 99 symbols through 2026-06-10. It is a sample, not the whole
  universe, its probabilities are uncalibrated, and the freshness gate
  deliberately withholds current predictions because the sample is stale.

## Architecture

```
backend/
  app/
    main.py            FastAPI routes, streaming, request guards
    orchestration.py   multi-agent workflow, shock rounds, judge reruns
    forecasting.py     empirical scenario probabilities
    market_model.py   point-in-time NSE/BSE return classifier + freshness gate
    train_market_model.py  reproducible training CLI
    explain.py         first-time investor brief
    scenario.py        shock impact briefs
    store.py           SQLAlchemy persistence + in-memory session state
    data_sources/      live market provider (Yahoo public), provider status
    data_sources/market_training/  attributed dataset, model artifact, ATTRIBUTION.md
    research/          claims ledger, price metrics, retrieval, embeddings
    verification/      manipulation screen, claim classification
    portfolio/         risk limits, historical VaR
    agents/            registry, provider, handbook policy + audit
  tests/               end-to-end workflow tests (unittest)
frontend/
  src/
    pages/             dashboard, investigations, intelligence, settings
    MarketPage.tsx     surprise shock round + judge feed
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
| `AGENT_STEP_DELAY_SECONDS` | `0.28` | pause between agent stages (`0` for fastest) |
| `FRONTEND_DIST_DIR` | unset | serve a built SPA from FastAPI (single container) |
| `VECTOR_SEARCH_ENABLED` | `false` | pgvector evidence retrieval |

The frontend reads `VITE_API_URL` at build time: leave it empty to use the Vite
proxy, or set it to an absolute backend URL when deploying the two separately.

API keys are read on the backend only and are never sent to the browser.

## API highlights

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | service, database and data-source status |
| GET | `/api/dashboard` | indices, stats, news, activity |
| GET | `/api/market/indices` | live delayed index quotes |
| GET | `/api/market/history/{symbol}` | daily closes for an Indian ticker |
| GET | `/api/market/model` | point-in-time return model card |
| GET | `/api/market/model/prediction/{symbol}` | freshness-gated model status |
| GET | `/api/market/fundamentals/{symbol}` | attributed as-reported fundamentals |
| GET | `/api/companies/search?q=` | resolve a company to NSE/BSE symbols |
| POST | `/api/investigations` | start a research case |
| GET | `/api/investigations/{id}/claims` | claims ledger |
| GET | `/api/investigations/{id}/plain-language` | investor brief |
| GET | `/api/investigations/{id}/audit` | handbook compliance checks |
| GET / POST | `/api/feed/items` | judge feed: read / submit a scenario and rerun |
| POST | `/api/market-shock` | named or surprise shock round |
| POST | `/api/verify/manipulation` | screen untrusted text |
| POST | `/api/portfolio/risk-check` | dry-run the trade risk checks |
| POST | `/api/portfolio/trades` | execute a paper trade |

FastAPI's interactive docs are at `/docs` when the backend is running.

## Deploy

The included `Dockerfile` builds the frontend and serves it from FastAPI in one
container (set `FRONTEND_DIST_DIR`; the image does this for you):

```powershell
docker build -t nexvest .
docker run -p 10000:10000 nexvest
```

`render.yaml` describes the same service for Render (Docker runtime, health
check on `/api/health`). For a split deployment, host the frontend separately and
set `VITE_API_URL` to the backend URL at build time.

## Market training subsystem

`backend/app/data_sources/market_training/` holds an attributed point-in-time
dataset (CC BY 4.0): 359,852 daily observations across 99 NSE/BSE symbols
(2010-06-10 → 2026-06-10), a 3,838-name survivorship universe, as-reported
quarterly fundamentals for 17 symbols, and the trained model artifact. Source
and revision are recorded in `ATTRIBUTION.md`.

`market_model.py` builds lagged-return, volatility and drawdown features and
predicts the next 20-session total-return bucket with a multinomial logistic
regression. The model card records a chronological holdout (2023 onward, never
used for fitting or regularization), leakage controls, class frequencies and
whether probabilities are calibrated (they are not).

Retrain reproducibly - the committed artifact is reproduced exactly:

```powershell
cd backend
.venv\Scripts\python -m app.train_market_model
```

Predictions are gated: if the latest observation is older than the freshness
window, the API returns `stale_data` instead of a number. The Market
intelligence page shows the card, the gate and the attributed fundamentals for
the selected symbol.

## Tests

```powershell
cd backend
.venv\Scripts\python -m unittest discover -s tests -v
```

The suite drives the full demo workflow, a live-symbol workflow with a mocked
quote, a judge-feed rerun with a poisoned document, forecasting and VaR maths,
the manipulation firewall, the claims ledger, the handbook audit, the drawdown
gate and the request guards. `tests/test_units.py` pins the smaller contracts:
forecast edge cases (including NumPy return arrays), nearest-rank VaR, drawdown
maths, the manipulation verdict bands, non-finite quote filtering, bounded event
replay, shock deltas and the metrics-driven plain-language brief. The frontend is
checked with TypeScript in strict mode (`npm run build`) and Vitest (`npm test`;
CI uses pnpm against the committed lockfile).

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

Market training data: [Finance-broski point-in-time NSE/BSE
sample](https://github.com/Finance-broski/pit-data-sample), licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Full attribution is
kept in `backend/app/data_sources/market_training/ATTRIBUTION.md`.

## AI assistance

Parts of this codebase were written with AI coding assistance, and every change
was reviewed, run and tested (backend unit tests, frontend Vitest suite, strict
TypeScript build, Lighthouse) before submission. Research outputs, prices and
judge scenarios are clearly labelled as synthetic, delayed or untrusted - the
system never presents generated text as a verified market fact.
