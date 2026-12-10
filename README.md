# NexVest

**An evidence-first financial intelligence workbench for Indian equity research.**

NexVest is a full-stack research demonstration built around a multi-agent investigation workflow. A user starts an investigation, the backend coordinates specialist research agents, evidence and execution events are recorded, and the frontend presents the findings in a live terminal-style workspace. The project also includes a synthetic forecasting workflow, hypothetical market-shock analysis, rumour review, and a paper-trading portfolio with basic exposure controls.

> [!IMPORTANT]
> **NexVest currently runs in synthetic demonstration mode by default.** It does not provide live NSE/BSE prices, verified company filings, real news intelligence, brokerage connectivity, or investment recommendations. Dashboard values and the built-in issuer are fictional sample data. Forecast probabilities describe frequencies in a fixed synthetic sample, not the likelihood of real market outcomes. Do not use this project to make financial decisions or place real trades.
NexVest is a full-stack research demonstration built around a multi-agent investigation workflow. A user starts an investigation, the backend coordinates specialist research agents, evidence and execution events are recorded, and the frontend presents the findings in a live terminal-style workspace. The project also includes a real-data-trained historical return classifier, a separate synthetic demonstration forecast, hypothetical market-shock analysis, rumour review, and a paper-trading portfolio with basic exposure controls.

> [!IMPORTANT]
> **NexVest runs without live market feeds by default.** Dashboard index values and the fictional `SIM:NVST` issuer are synthetic. A separate, curated Reliance Industries FY2024–25 case is linked to a historical issuer report; it is not live data and does not include a current quote or valuation. A quantitative classifier was trained and chronologically evaluated on an attributed NSE/BSE historical sample, but the sample ends 2026-06-10 and current forecasts are blocked by a freshness gate. Its probabilities are uncalibrated and its test advantage over a baseline is modest. The synthetic demo forecast is not a forecast for Reliance or real market outcomes. Paper trades never reach a broker. Do not use this project to make financial decisions or place real trades.

---

## Contents

- [What NexVest does](#what-nexvest-does)
- [Features](#features)
- [How an investigation works](#how-an-investigation-works)
- [Quantitative model training](#quantitative-model-training)
- [Agent team](#agent-team)
- [Architecture](#architecture)
- [Technology stack](#technology-stack)
- [Project structure](#project-structure)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [API overview](#api-overview)
- [Testing](#testing)
- [Data, security, and limitations](#data-security-and-limitations)
- [Development notes](#development-notes)
- [Use of Codex](#use-of-codex)
- [Contributing](#contributing)
- [License](#license)

## What NexVest does

NexVest is designed to make a research process easier to inspect. Instead of returning one unexplained AI-generated answer, it separates an investigation into specialist tasks and exposes the evidence, agent outputs, and execution events behind the resulting report.

The current demo centres on the fictional company **NexVest Demo Industries**, identified by the simulated symbol `SIM:NVST`. The demo packet contains a small set of synthetic financial and business claims. The system deliberately labels those claims as unverified and keeps the lack of primary-source data visible.
NexVest includes two separate research cases. **NSE:RELIANCE** is a frozen FY2024–25 disclosure snapshot with direct issuer-source links and consolidated/standalone scope labels. **SIM:NVST** is a fictional case used to demonstrate the complete forecast, shock, rumour, and paper-portfolio workflow. The app does not treat the fictional returns as Reliance market history.

## Features

### Research workspace
- Dashboard for investigation activity, agent status, portfolio information, and system health.
- Company and investigation views backed by the FastAPI API.
- Evidence records with labels, types, provenance, dates, details, and verification status.
- Search supports the curated `NSE:RELIANCE` historical case and fictional `SIM:NVST` scenario; other issuers are explicitly unavailable without a live provider.
- Evidence records include labels, reporting scope, provenance, dates, source links, details, and verification status.
- Evidence graph and agent-network visualisations.
- Investigation activity streamed from the backend over WebSockets.

### Multi-agent investigation
- Eight specialist roles with separate responsibilities.
- Bull and bear analysis to examine opposing interpretations.
- Forensic review to classify claims against the supplied evidence.
- Red-team review to challenge assumptions, weak sourcing, and unsupported conclusions.
- A CIO stage to coordinate the research process and produce the final research direction.
- Agent execution records and event history.

### Forecasting and scenario analysis
- Empirical scenario frequencies calculated from a fixed, disclosed synthetic return sample.
- A multinomial logistic classifier trained on attributed historical NSE/BSE price data, with a chronological holdout evaluation against a class-frequency baseline.
- Empirical demonstration scenario frequencies calculated separately from a fixed synthetic return sample.
- Current Reliance forecasts are withheld because the available price sample is stale; fresh price data and a valid symbol history are required.
- Three displayed outcome buckets: rise of at least 5%, within a 5% range, and fall of at least 5%.
- Hypothetical shocks for an RBI rate hike, crude-oil spike, earnings miss, broad market drawdown, and regulatory change.
- Before-and-after forecast records. A shock creates a new forecast rather than overwriting the earlier record.
- Probability values are checked to total 100%.

### Rumour and claim review
- A demonstration rumour-analysis workflow using fictional posts and source records.
- Explicit separation between repeated claims and independently corroborated facts.
- Missing primary sources remain visible as a limitation rather than being treated as proof.

### Paper portfolio
- Simulated starting capital and holdings.
- Buy and sell transactions linked to a completed investigation.
- Configurable cash reserve, maximum position size, and drawdown limit settings.
- Basic checks against the configured cash reserve and position exposure.
- No connection to a broker, exchange, or real order-routing system.

### Retrieval
- Local lexical evidence search is available in the default setup.
- Optional OpenAI embeddings and PostgreSQL pgvector similarity search can be enabled with the required configuration.
- Retrieved source text is treated as untrusted data by the model-provider adapter.

## How an investigation works

At a high level, the current backend workflow follows this sequence:

1. **Create an investigation.** The API accepts the demo symbol and creates an investigation record.
2. **Plan the research.** The CIO agent sets the initial research direction.
3. **Build the evidence packet.** The research stage adds the supplied synthetic evidence records and their provenance notes.
4. **Examine both sides.** Bull and bear agents develop opposing interpretations from the available packet.
5. **Check the claims.** The forensic stage checks whether claims are supported by the supplied sources. In demo mode, the source packet does not contain independent primary-source filings.
6. **Challenge the analysis.** The red team identifies assumptions, missing evidence, and weaknesses in the reasoning.
7. **Calculate a scenario forecast.** The quantitative service computes frequencies from the fixed synthetic return sample.
7. **Calculate or withhold a forecast.** The synthetic `SIM:NVST` case uses frequencies from its explicitly synthetic return sample. The real-data classifier is separately trained and evaluated; a real-symbol forecast is only eligible when its historical price series passes the freshness and coverage checks.
8. **Review portfolio implications.** The portfolio stage works with the simulated portfolio and its configured constraints.
9. **Produce the report.** The investigation is marked complete and the final report is made available to the frontend.

The backend publishes investigation and agent events as work progresses. The frontend subscribes to the investigation WebSocket endpoint so the activity view can update while the workflow is running.

The exact orchestration logic lives in `backend/app/orchestration.py`; agent definitions and provider execution live under `backend/app/agents/`.

### Historical Reliance case

The FY2024–25 Reliance snapshot is stored in `backend/app/data_sources/reliance_fy2025.py`. Its figures are attached to the issuer's [FY2024–25 financial performance review](https://www.ril.com/ar2024-25/financial-performance-and-review.html), with the reporting period and source URL visible in evidence details. Consolidated and standalone metrics are kept distinct. The Forensic Analyst performs a single-source consistency check; the UI states that it is not an independent second-source reconciliation. This case deliberately emits no Reliance price forecast, market shock, or paper order.

### Quantitative model training

NexVest includes a separately trained market forecaster. It is a multinomial logistic regression model implemented with NumPy; it is not an LLM fine-tune. The attributed [point-in-time NSE/BSE sample](https://github.com/Finance-broski/pit-data-sample) provides 359,852 daily observations across 99 tickers and dated fundamentals for 17 companies. The sample's price history ends on 2026-06-10, so the runtime freshness check currently withholds a Reliance forecast.

The model predicts whether a ticker's next 20 observed-session total return falls below −5%, stays within ±5%, or exceeds +5%. Its inputs are trailing returns, realized volatility, and drawdown, all computed using data available on the forecast date. Regularization is selected on 2021–2022; a chronological 2023–2026 holdout is kept out of that selection and evaluation-model fitting. The holdout contains 13,979 sampled examples. Accuracy was 46.77% versus a 46.21% class-frequency baseline; three-class Brier score was 0.6270 versus 0.6427. This is a modest result, not evidence of a reliable trading edge. Five-session sampling reduces the sample count, but 20-session target windows still overlap; the probabilities are uncalibrated.

The model artifact is `backend/app/data_sources/market_training/nse_return_model.json`. To reproduce training from the `backend` directory, run:

```bash
python -m app.train_market_model
```

The investigation orchestrator passes the model card, evaluation metrics, freshness status, and matching dated fundamentals into the specialist-agent evidence packet. The deterministic demo agents use fixed role logic; model-backed agents receive the attributed evidence as untrusted data through their structured provider prompts. This is data-grounded agent context, not fine-tuning of OpenAI/Gemini model weights. Supplemental quarterly fundamentals remain marked unverified until reconciled against original issuer filings. Source and license details are retained in `backend/app/data_sources/market_training/ATTRIBUTION.md`.

## Agent team

| Agent | Responsibility |
|---|---|
| Chief Intelligence Officer (CIO) | Coordinates the investigation and research plan. |
| Research Agent | Builds the company dossier and records supplied evidence with provenance. |
| Bull Analyst | Develops the strongest evidence-led upside thesis. |
| Bear Analyst | Examines downside risks, concentration, liquidity, and growth quality. |
| Forensic Analyst | Classifies claims against the available source records. |
| Red Team | Challenges assumptions, weak sources, confirmation bias, and unsupported conclusions. |
| Forecasting Agent | Uses the quantitative forecasting service to calculate scenario frequencies. |
| Portfolio Manager | Reviews simulated exposure and paper-portfolio constraints. |

The agent registry is in `backend/app/agents/registry.py`. The provider adapter is in `backend/app/agents/provider.py`. In demo mode, the project uses deterministic local agent functions rather than making external model calls.

The PromptWaves participant handbook is used as a versioned runtime policy in `backend/app/agents/handbook_policy.py`. Its citation, adversarial review, risk, forecasting, explainability, and guardrail requirements condition model-backed agent prompts. Deterministic demo agents follow the same role constraints in their separate rule-based implementations. Each completed report runs machine-checkable gates from `backend/app/agents/handbook_audit.py`; the UI shows the results without turning rubric weights into a fabricated aggregate score. This is policy conditioning and evaluation, not model-weight training; the handbook contains no market-data training dataset. Demo mode remains deterministic and uses the explicitly labeled case packets.

## Architecture

```text
┌──────────────────────────────────────────────────────────────┐
│                    React + Vite frontend                     │
│  Dashboard · Investigations · Evidence · Agents · Portfolio  │
│            Forecasts · Scenario Lab · Rumours                 │
└───────────────────────────┬──────────────────────────────────┘
                            │ HTTP / JSON
                            │ WebSocket events
┌───────────────────────────▼──────────────────────────────────┐
│                       FastAPI backend                        │
│                                                              │
│  API routes ── Orchestrator ── Agent registry/provider       │
│                     │                 │                       │
│                     │          CIO / Research / Bull / Bear   │
│                     │          Forensic / Red Team            │
│                     │          Forecast / Portfolio           │
│                     │                                         │
│  Forecasting · Rumour review · Verification · Risk checks    │
│  Lexical retrieval · Optional embeddings / pgvector          │
│                     │                                         │
│          SQLAlchemy models and persistence                    │
└───────────────────────────┬──────────────────────────────────┘
                            │
                 SQLite by default
                 PostgreSQL optional
```

### Frontend

The frontend is a single-page React application built with Vite and TypeScript. It uses:
- **React** for the application interface and component model.
- **TypeScript** for typed API data and UI logic.
- **Recharts** for charts.
- **React Flow** for graph-style visualisations.
- **Framer Motion** for interface animation.
- **Lucide React** for icons.

The Vite development server proxies `/api` requests to the FastAPI server on port `8000` and forwards `/ws` WebSocket connections to the same backend.

For a same-origin production-style demo, the root `Dockerfile` builds the Vite frontend and serves it from FastAPI alongside the REST API and WebSocket endpoint. `render.yaml` describes a Render Free web service. Its SQLite database is ephemeral and can reset on restart; the supported-case catalog and a fresh virtual portfolio are initialized at startup, while issuer evidence is created when an investigation runs. Live-service creation requires connecting this repository in Render.

### Backend

The backend uses:
- **FastAPI** for REST endpoints and WebSocket connections.
- **Pydantic** for request and structured agent-result validation.
- **SQLAlchemy** for database access and ORM models.
- **SQLite** as the default local database.
- **PostgreSQL** as an optional database.
- **NumPy** for the synthetic forecasting calculations.
- **NumPy** for the trained multinomial classifier and synthetic demonstration forecast.
- **httpx** for optional model-provider and embedding API requests.
- **pgvector** for optional vector similarity retrieval.

### Persistence and runtime state

Core entities such as investigations, evidence, forecasts, portfolio records, and agent executions use SQLAlchemy models. The event bus and some active runtime state are held in process memory. This is a demonstration architecture, not a horizontally scaled production event system.

## Technology stack

| Layer | Technologies |
|---|---|
| Frontend | React 18, TypeScript, Vite |
| UI and charts | CSS, Recharts, React Flow, Framer Motion, Lucide React |
| Backend | Python 3.11+, FastAPI, Pydantic |
| Database | SQLAlchemy, SQLite, optional PostgreSQL |
| Quantitative calculations | NumPy |
| Optional semantic retrieval | OpenAI embeddings, PostgreSQL pgvector |
| Optional model providers | OpenAI API or Gemini API |
| Live updates | WebSockets |
| CI | GitHub Actions |

## Project structure

```text
NexVest/
├── .github/
│   └── workflows/
│       └── ci.yml                 # Backend tests and frontend build
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   │   ├── provider.py        # Demo/OpenAI/Gemini provider adapter
│   │   │   ├── registry.py        # Agent roles and prompts
│   │   │   ├── results.py         # Structured agent result model
│   │   │   └── schemas.py         # Deterministic demo agent functions
│   │   ├── data_sources/          # Data-source availability status
│   │   ├── data_sources/          # Curated cases and attributed market sample
│   │   ├── market_model.py        # Training, evaluation, and freshness-gated prediction
│   │   ├── train_market_model.py  # Reproducible model training command
│   │   ├── portfolio/             # Portfolio risk checks
│   │   ├── research/              # Lexical and optional vector retrieval
│   │   ├── verification/          # Claim verification rules
│   │   ├── config.py              # Environment configuration
│   │   ├── database.py            # SQLAlchemy engine and sessions
│   │   ├── forecasting.py         # Synthetic scenario frequencies
│   │   ├── main.py                # FastAPI routes and WebSocket endpoint
│   │   ├── models.py              # SQLAlchemy models
│   │   ├── orchestration.py       # Investigation workflow
│   │   ├── rumour_detection.py    # Demo rumour analysis
│   │   ├── schemas.py             # API request/response schemas
│   │   └── store.py               # Persistence and runtime event bus
│   ├── tests/
│   │   ├── test_event_bus.py
│   │   ├── test_forecasting.py
│   │   └── test_primary_flows.py
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/            # Shared UI, evidence graph, agent network
│   │   ├── services/api.ts        # HTTP API and WebSocket helpers
│   │   ├── App.tsx                # Application shell and state
│   │   ├── pages.tsx              # Main application pages
│   │   ├── PortfolioPage.tsx      # Portfolio interface
│   │   ├── styles.css             # Main application styles
│   │   └── types.ts               # Frontend types
│   ├── index.html
│   ├── package.json
│   ├── pnpm-lock.yaml
│   ├── pnpm-workspace.yaml
│   └── vite.config.ts
└── README.md
```

## Getting started

### Prerequisites

Install the following before running the project:

- Python **3.11 or newer**
- Node.js **20 or newer**
- pnpm **9 or newer** (recommended for the checked-in lockfile)
- Git

### 1. Clone the repository

```bash
git clone https://github.com/anikm112128-stack/NexVest.git
cd NexVest
```

### 2. Configure the backend

Create a virtual environment and install the Python dependencies.

**Windows PowerShell**

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

**macOS / Linux**

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

The example environment file selects demo mode and SQLite. No model-provider key is required for the default workflow.

### 3. Start the backend

From the `backend` directory, with the virtual environment active:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The API is available at:

- API base: `http://127.0.0.1:8000`
- Interactive API documentation: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/api/health`

The database tables and initial demo portfolio are created during application startup.

### 4. Install and start the frontend

Open a second terminal:

```bash
cd frontend
corepack enable
pnpm install --frozen-lockfile
pnpm dev
```

Open the local URL printed by Vite, usually `http://localhost:5173`.

Keep both development servers running. The frontend uses the Vite proxy to reach the backend API and WebSocket endpoint.

## Configuration

Backend settings are read from `backend/.env`. Start from `backend/.env.example`.

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./nexvest.db` | SQLAlchemy database connection. |
| `AI_PROVIDER` | `demo` | Selects `demo`, `openai`, or `gemini`. |
| `AI_MODEL` | Provider default | Optional model name for OpenAI or Gemini. |
| `OPENAI_API_KEY` | Empty | Backend-only OpenAI API key. |
| `GEMINI_API_KEY` | Empty | Backend-only Gemini API key. |
| `VECTOR_SEARCH_ENABLED` | `false` | Enables optional vector retrieval when configured. |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | Model used for optional embeddings. |
| `CORS_ORIGINS` | Local Vite origins | Comma-separated allowed browser origins. |
| `AGENT_STEP_DELAY_SECONDS` | `0` | Optional delay between agent stages, useful for demonstrations. |

### Demo mode

```env
AI_PROVIDER=demo
DATABASE_URL=sqlite:///./nexvest.db
VECTOR_SEARCH_ENABLED=false
```

Demo mode uses deterministic local agent functions and synthetic research records. It does not need external API credentials.

### Optional OpenAI or Gemini provider

To use a model provider, set `AI_PROVIDER` to `openai` or `gemini`, add the corresponding API key to the backend environment, and optionally set `AI_MODEL`.

Example for OpenAI:

```env
AI_PROVIDER=openai
OPENAI_API_KEY=your_key_here
AI_MODEL=gpt-4o-mini
```

Example for Gemini:

```env
AI_PROVIDER=gemini
GEMINI_API_KEY=your_key_here
AI_MODEL=gemini-2.0-flash
```

Provider calls are made by the backend. Do not put API keys in frontend variables, source files, commits, screenshots, or public issue reports. Model-generated results are validated against a structured schema, and evidence IDs are restricted to the evidence supplied to that agent.

Changing the provider does **not** connect NexVest to live market data. The data packet and market-data limitations remain the same unless a separate, verified data-source integration is implemented.

### Optional PostgreSQL and vector search

For PostgreSQL, set `DATABASE_URL` to a SQLAlchemy PostgreSQL URL, for example:

```env
DATABASE_URL=postgresql+psycopg://username:password@localhost:5432/nexvest
```

To use semantic evidence retrieval, the PostgreSQL server must support the pgvector extension. Then configure:

```env
VECTOR_SEARCH_ENABLED=true
OPENAI_API_KEY=your_key_here
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

The backend can create the `vector` extension when vector search is enabled and the database user has permission to do so. If vector search is disabled or embeddings are unavailable, the application uses its local lexical retrieval path.

## API overview

The backend exposes the following main routes. Request and response schemas are defined in `backend/app/schemas.py`; the interactive OpenAPI page at `/docs` is the source of truth for exact payload shapes.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Service, database, and data-source status. |
| GET | `/api/dashboard` | Dashboard summary and demo market snapshot. |
| GET | `/api/agents` | List registered agents and their current state. |
| GET | `/api/agents/{agent_id}` | Agent details and recent output. |
| GET | `/api/companies/search?q=...` | Search the available company records. |
| GET | `/api/investigations` | List investigations. |
| POST | `/api/investigations` | Start an investigation. |
| GET | `/api/investigations/{investigation_id}` | Retrieve an investigation and its report. |
| GET | `/api/evidence` | Retrieve evidence, optionally filtered by investigation. |
| GET | `/api/forecasts` | Retrieve forecast records. |
| GET | `/api/rumours` | Retrieve demonstration rumour analysis. |
| GET | `/api/data-sources` | Report configured data-source availability. |
| GET | `/api/research/search` | Search the available evidence records. |
| GET | `/api/portfolio` | Retrieve the simulated portfolio. |
| POST | `/api/portfolio/trades` | Record a simulated paper trade. |
| PUT | `/api/portfolio/config` | Update portfolio risk settings. |
| POST | `/api/market-shock` | Run a hypothetical market-shock scenario. |
| WS | `/ws/investigations/{investigation_id}` | Stream investigation events. |

### Quick health check

```bash
curl http://127.0.0.1:8000/api/health
```

A successful response reports the service status and explicitly identifies the current synthetic demo mode and the availability of live market data.

## Testing

Run the backend test suite from the `backend` directory with the virtual environment active:

```bash
python -m unittest discover -s tests -v
```

The tests cover:
- The end-to-end deterministic demo investigation flow.
- Agent execution and emitted investigation events.
- Forecast probability validity and rounding.
- Supported hypothetical shock behaviour.
- Event history retention limits and subscriber cleanup.
- Paper-trade and portfolio risk constraints.

Run the frontend production type-check and build from the `frontend` directory:

```bash
pnpm install --frozen-lockfile
pnpm build
```

```

A successful response reports the service status and explicitly identifies the current synthetic demo mode and the availability of live market data.

## Testing

Run the backend test suite from the `backend` directory with the virtual environment active:

```bash
python -m unittest discover -s tests -v
```

The tests cover:
- The end-to-end deterministic demo investigation flow.
- Agent execution and emitted investigation events.
- Forecast probability validity and rounding.
- Supported hypothetical shock behaviour.
- Event history retention limits and subscriber cleanup.
- Paper-trade and portfolio risk constraints.

Run the frontend production type-check and build from the `frontend` directory:

```bash
pnpm install --frozen-lockfile
pnpm build
```

GitHub Actions runs the backend tests and frontend build for pushes to `main`, pushes to `codex/**` branches, and pull requests targeting `main`. Check the Actions tab for the latest run result.

## Data, security, and limitations

NexVest is a prototype and research workflow demonstration. The following limitations are intentional and should remain clear to anyone evaluating or extending the project:

- **No live market feed:** displayed index values and issuer information are synthetic examples.
- **No verified filings or live news:** the current demo packet does not retrieve official exchange disclosures or independently validate real-world claims.
- **No real trading:** all orders are paper transactions. There is no broker integration or order routing.
- **No predictive guarantee:** forecast values are empirical frequencies over a fixed synthetic sample. They are not trained or validated against a real historical market dataset.
- **No predictive guarantee:** the real-data classifier's chronological holdout improved only modestly over a class-frequency baseline; its probabilities are uncalibrated and overlapping windows are not independent. The model is stale for current-market forecasting. Synthetic scenario frequencies are separate and apply only to `SIM:NVST`.
- **No production identity layer:** the current application does not implement a complete user authentication, authorisation, or tenant-isolation system.
- **Single-process event state:** WebSocket subscribers and some active execution state are held in memory. A multi-worker deployment would need shared event infrastructure and additional coordination.
- **External provider costs:** enabling OpenAI, Gemini, embeddings, or a hosted database may incur charges under the relevant provider account.
- **Not investment advice:** NexVest is not a financial adviser, broker, exchange, or regulated investment service.

### Before a production deployment

A production version would need, at minimum:
- Authenticated users, role-based permissions, and per-user data isolation.
- Verified market-data and primary-source integrations with timestamps, provenance, licensing, and failure handling.
- Stronger source verification and human review for material claims.
- Persistent, shared event delivery for multiple backend workers.
- Database migrations, backups, retention policies, and operational monitoring.
- Rate limits, request validation, audit logs, secret management, and security review.
- Forecast evaluation against appropriate chronological real-world datasets, including calibration and out-of-sample testing.
- Expanding the market sample, reconciling as-reported fundamentals to original filings, and evaluating calibrated forecasts on fresh, broader chronological holdouts.
- Legal, compliance, and financial-domain review before any real-world use.

## Development notes

- Keep the default demo path runnable without external API credentials.
- Keep synthetic values visibly labelled; never silently present them as real market observations.
- Keep provider keys on the backend.
- Preserve source provenance when adding evidence or retrieval providers.
- Treat retrieved text as untrusted input. Do not promote text from a source into system instructions.
- Keep paper-trading behaviour separate from any future brokerage integration.
- Add or update tests when changing orchestration, forecasting, portfolio rules, or API contracts.

## Use of Codex

Codex was used as an AI coding assistant for **parts of the development and improvement work** on this project. Its assistance included selected implementation changes, code review/refinement, test additions, and documentation work. It was not used as a substitute for understanding the architecture or validating the result.

The project remains subject to human review. AI-assisted changes should be checked, tested, and reviewed before they are merged or deployed. The use of Codex does not mean every line of the project was generated by AI, and it does not imply that the software is free of defects.

## Contributing

Contributions and improvements are welcome. A useful contribution should:

1. Explain the problem or feature being addressed.
2. Keep changes focused and consistent with the existing architecture.
3. Preserve the distinction between synthetic demonstration data and verified external data.
4. Include tests for changed backend behaviour or API contracts.
5. Run the backend test suite and frontend production build before opening a pull request.
6. Document any new environment variables, external services, or operating requirements.

For substantial changes, open an issue or discussion first so the proposed approach can be considered before implementation.

## License

No license information is currently declared in this repository. Unless and until a license is added, do not assume that the source code is available for unrestricted reuse, redistribution, or commercial use.

No license information is currently declared in this repository. Unless and until a license is added, do not assume that the source code is available for unrestricted reuse, redistribution, or commercial use.

## Dataset and challenge disclosures

- The PromptWaves Participant Handbook provides requirements and an illustrative forecast sentence; it does not include a company or market dataset. Its “62% to beat the index in 4 weeks” example is not used as a forecast.
- `backend/app/data_sources/demo_returns.csv` is NexVest's explicitly synthetic 50-session example dataset. It pairs fictional asset returns with a fictional NIFTY comparison series. It is not market history.
- `backend/app/data_sources/market_training/` contains the attributed CC BY 4.0 point-in-time sample from Finance-broski and its derived classifier artifact. The sample is not a complete exchange universe; its coverage and known exclusions are documented in `ATTRIBUTION.md`.
- Training data informs the quantitative classifier and each investigation's evidence packet. The separate LLM providers are prompt-conditioned with that evidence; their model weights are not fine-tuned by this project.
- The forecasting service evaluates 20-session rolling windows and reports empirical probabilities of beating the comparison index by more than 2 percentage points, tracking within ±2 points, or trailing by more than 2 points. Hypothetical shocks affect only the fictional asset series and produce new forecast records.
- The handbook lists yfinance, Upstox, NSE MCP, and unofficial NSE packages as possible providers. None is connected in this build. Live market, filing, and news retrieval are reported as unavailable.
- The judging feed can add a hypothetical event, unverified claim, or poisoned document to a case and rerun its specialist review. Submitted text is untrusted and remains unverified without a primary source.
