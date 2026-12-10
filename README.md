<p align="center">
  <img src="frontend/src/assets/nexvest-logo.png" alt="NexVest logo" width="118">
</p>

<h1 align="center">NexVest</h1>

<p align="center">
  <strong>An evidence-first financial intelligence workbench for Indian equity research.</strong><br>
  Every claim is a suspect. Every prediction is on trial.
</p>

<p align="center">
  <a href="https://nex-vest-psi.vercel.app/">Open the live preview</a>
</p>

> [!IMPORTANT]
> NexVest is a research workflow demonstration, not a live trading or investment product. The dashboard indices, fictional issuer, demo rumours, and demo return series are synthetic. The Reliance case is a dated FY2024–25 disclosure snapshot, not current market coverage. Live quotes, live exchange filings, and live news are unavailable. No broker is connected and no real trade can be placed. Forecasts are experimental and are not investment advice.

## The problem

Financial research often pulls together company disclosures, claims, market data, forecasts, and risk checks from separate places. That makes it difficult to see which conclusions are supported by evidence, which are still uncertain, and how an analysis reached its final view.

## About NexVest

**NexVest** is an evidence-first financial intelligence workbench for Indian equity research. It turns a company research request into an inspectable workflow: eight specialist agent roles examine a shared evidence packet, challenge one another's reasoning, and record structured findings.

The interface brings the research process into one place, including investigations, agent activity, evidence relationships, forecast records, market-intelligence scenarios, and a simulated paper portfolio.

<p align="center">
  <a href="https://nex-vest-psi.vercel.app/"><strong>Open live preview</strong></a>
  &nbsp;·&nbsp;
  <a href="#screenshots">View screenshots</a>
  &nbsp;·&nbsp;
  <a href="LICENSE">MIT License</a>
</p>

<p align="center">
  <img alt="React" src="https://img.shields.io/badge/React-18-20232A?logo=react">
  <img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-Frontend-3178C6?logo=typescript&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white">
  <img alt="Python" src="https://img.shields.io/badge/Python-Backend-3776AB?logo=python&logoColor=white">
  <img alt="License" src="https://img.shields.io/badge/License-MIT-green.svg">
  <img alt="Mode" src="https://img.shields.io/badge/Mode-Research%20demo-orange">
</p>

> [!IMPORTANT]
> NexVest is a research workflow demonstration, not a live trading or investment product. The dashboard indices, fictional issuer, demo rumours, and demo return series are synthetic. The Reliance case is a dated FY2024–25 disclosure snapshot, not current market coverage. Live quotes, live exchange filings, and live news are unavailable. No broker is connected and no real trade can be placed. Forecasts are experimental and are not investment advice.

### What the project currently includes

- **Multi-agent research workflow:** eight specialist roles coordinated by a Chief Intelligence Officer.
- **Evidence review:** source-linked records, provenance, timestamps, and verification labels.
- **Investigation workspace:** start and inspect research cases and follow backend activity events.
- **Agent network and evidence graph:** inspect agent roles and the relationships between claims, sources, and conclusions.
- **Rumour analysis demonstration:** review repetition patterns and corroboration gaps without treating repetition as proof.
- **Forecasting workspace:** inspect stored forecasts and the disclosed quantitative method, with eligibility and freshness checks.
- **Market-intelligence scenarios:** test hypothetical claims and shocks using clearly labelled demonstration data.
- **Paper portfolio:** inspect simulated holdings and risk controls without connecting to a broker.

The default setup uses deterministic demonstration agents and clearly labelled data, so it does not require model-provider credentials. OpenAI or Gemini can optionally be configured on the backend for structured agent outputs. Configuring an LLM provider does not add live market or disclosure data.

### Table of contents

- [The problem](#the-problem)
- [About NexVest](#about-nexvest)
- [What the project currently includes](#what-the-project-currently-includes)
- [Product tour](#product-tour)
- [Screenshots](#screenshots)
- [Supported research cases and data labels](#supported-research-cases-and-data-labels)
- [How an investigation runs](#how-an-investigation-runs)
- [The agent team](#the-agent-team)
- [Architecture](#architecture)
- [Technology](#technology)
- [Forecasting and training data](#forecasting-and-training-data)
- [Demonstration integrity and safety](#demonstration-integrity-and-safety)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [API overview](#api-overview)
- [Tests and build](#tests-and-build)
- [Project layout](#project-layout)
- [Current limitations](#current-limitations)
- [Contributing](#contributing)
- [Meet HackHolics](#meet-hackholics)
- [License and attribution](#license-and-attribution)

## Product tour

The application is organised around the following workspaces:

| Workspace | Purpose |
|---|---|
| **Command Centre** | Shows the demo market snapshot, portfolio summary, investigations, intelligence feed, and agent activity. Market index figures are explicitly marked as synthetic. |
| **Investigations** | Search supported cases, start an investigation, inspect the report, and follow agent execution events. |
| **Agent Network** | Inspect the eight registered agents, their roles, execution states, outputs, and collaboration events. |
| **Evidence Graph** | Explore relationships between the company, claims, sources, verification, and conclusions. |
| **Rumour DNA** | Review fictional demonstration claims, repetition patterns, corroboration gaps, and risk indicators. Repetition alone is not treated as proof of coordination. |
| **Prediction Court** | Review stored forecast records and the disclosed forecasting method. Historical records should remain distinct from later outcomes. |
| **Market Intelligence** | Review source-labelled feed items and run a hypothetical claim or event through the investigation workflow. |
| **Paper Portfolio** | Inspect simulated holdings, cash, exposure controls, and research-linked paper transactions. |
| **Settings** | Review the configured demonstration and provider settings exposed by the application. |

### Screenshots

The following screenshots show the main NexVest workspaces. They are stored in `docs/screenshots/` so they render directly on GitHub.

| Command Centre | Investigations |
|---|---|
| ![NexVest Command Centre](docs/screenshots/command-centre.webp) | ![NexVest Investigations](docs/screenshots/investigations.webp) |

| Agent Network | Agent Activity |
|---|---|
| ![NexVest Agent Network](docs/screenshots/agent-network.webp) | ![NexVest Agent Activity](docs/screenshots/agent-activity.webp) |

| Evidence Graph | Prediction Court |
|---|---|
| ![NexVest Evidence Graph](docs/screenshots/evidence-graph.webp) | ![NexVest Prediction Court](docs/screenshots/prediction-court.webp) |

| Rumour DNA | Market Intelligence |
|---|---|
| ![NexVest Rumour DNA](docs/screenshots/rumour-dna.webp) | ![NexVest Market Intelligence](docs/screenshots/market-intelligence.webp) |

**Paper Portfolio**

![NexVest Paper Portfolio](docs/screenshots/paper-portfolio.webp)

[Open the live preview](https://nex-vest-psi.vercel.app/). All displayed market values and demo scenarios are synthetic unless a section explicitly identifies a historical source snapshot.

## Supported research cases and data labels

NexVest keeps data modes explicit so that a demo number cannot be mistaken for a market observation.

| Case or feed | Data mode | What it contains | What it does not imply |
|---|---|---|---|
| Command Centre indices | Synthetic demonstration | Fixed example index values and sparkline series for interface workflows. | A live NIFTY, SENSEX, or Bank NIFTY quote. |
| SIM:NVST | Synthetic demonstration | Fictional issuer evidence and a paired synthetic asset/benchmark return sample used by the demo workflow. | A real listed company or historical market series. |
| NSE:RELIANCE | Historical snapshot | A curated FY2024–25 disclosure snapshot with issuer source links and separate consolidated/standalone scope labels. | A live Reliance quote, a complete issuer research feed, or a current forecast. |
| Rumour examples | Fictional demonstration | Sample claims and source relationships for explaining the review workflow. | Evidence of a real rumour campaign or malicious coordination. |
| Live exchange/news providers | Unavailable | Provider availability is reported by the API. | NexVest does not silently fabricate live source data when a provider is unavailable. |

The Reliance snapshot cites the issuer's [FY2024–25 Financial Performance and Review](https://www.ril.com/ar2024-25/financial-performance-and-review.html). It is a single issuer source; the in-app forensic review is a consistency check against the supplied packet, not independent second-source reconciliation. Current price and forecast fields remain unavailable for this case when the historical price sample fails freshness checks.

## How an investigation runs

A typical investigation follows these stages:

1. **Request and plan** — the API creates an investigation record and the CIO sets the research direction.
2. **Collect the packet** — the Research Agent organises the available company facts, claims, sources, and data-mode limitations.
3. **Build opposing theses** — Bull and Bear agents independently analyse the evidence and identify what could strengthen or falsify their arguments.
4. **Verify material claims** — the Forensic Analyst classifies supplied claims as verified, contradicted, or unverified against the available source records.
5. **Challenge the reasoning** — the Red Team searches for unsupported assumptions, weak provenance, confirmation bias, missing research, and prompt-injection attempts.
6. **Forecast where eligible** — the quantitative service produces a forecast only when its data and freshness requirements are met. Synthetic scenario frequencies are kept separate from historical-model predictions.
7. **Review portfolio constraints** — the Portfolio Manager evaluates only the simulated portfolio and configured risk limits.
8. **Report and stream events** — the CIO assembles the research direction; the backend stores execution records and publishes investigation events to connected WebSocket clients.

Each agent result uses a structured schema, references evidence identifiers from its input packet, and includes a confidence assessment and limitations. Model-generated text is not treated as a new source of market facts.

## The agent team

| Agent | Responsibility | Typical output |
|---|---|---|
| **Chief Intelligence Officer** | Plans and supervises the investigation; resolves disagreements using evidence quality and limitations rather than confidence alone. | Research plan, coordination, final intelligence direction. |
| **Research Agent** | Organises company facts, financial metrics, claims, and provenance from the supplied packet. | Company dossier and evidence-linked findings. |
| **Bull Analyst** | Builds the strongest evidence-led upside thesis and names potential falsifiers. | Catalysts, positive indicators, thesis limitations. |
| **Bear Analyst** | Stress-tests growth quality, valuation, concentration, liquidity, and downside risks. | Risks, counterarguments, and downside thesis. |
| **Forensic Analyst** | Checks claims against supplied source records and distinguishes verified, contradicted, and unverified items. | Claim classifications and source conflicts. |
| **Red Team** | Attempts to break the emerging consensus and identifies missing evidence, weak sources, bias, or hostile document instructions. | Challenges, rejected assumptions, and next research requests. |
| **Forecasting Agent** | Explains the output of the deterministic quantitative service without inventing or changing probabilities. | Forecast method, horizon, probabilities, and caveats. |
| **Portfolio Manager** | Applies paper-portfolio exposure and cash rules to a simulated decision. | Simulated decision rationale and risk checks. |

The agent registry and role prompts live in backend/app/agents/registry.py. Structured result validation is defined under backend/app/agents/. Deterministic demo behaviour is implemented separately from optional model-provider calls.

## Architecture

    Browser
      ├── React + Vite + TypeScript interface
      ├── REST requests ───────────────┐
      └── WebSocket event stream ──────┤
                                       ▼
    FastAPI application
      ├── Company search, investigations, evidence, feed, and portfolio APIs
      ├── Investigation orchestrator
      │     ├── CIO planning and synthesis
      │     ├── Research → Bull / Bear → Forensic → Red Team
      │     └── Forecast and paper-portfolio review
      ├── Evidence retrieval and verification
      ├── Quantitative forecasting and hypothetical shock service
      └── SQLAlchemy persistence + investigation event bus
              ├── SQLite for the default local demonstration
              └── PostgreSQL optional; pgvector retrieval optional

The event bus and some active runtime state are process-local. This is a demonstration architecture; multi-worker production deployment would need shared event infrastructure and additional coordination.

### Technology

| Layer | Implementation |
|---|---|
| Frontend | React 18, TypeScript, Vite |
| UI and interaction | CSS, Framer Motion, Lucide React |
| Charts and graph views | Recharts, React Flow via @xyflow/react |
| API and live events | FastAPI REST endpoints and WebSockets |
| Validation and persistence | Pydantic, SQLAlchemy |
| Default database | SQLite |
| Optional database and semantic search | PostgreSQL with pgvector |
| Forecast calculations | NumPy; deterministic local model code |
| Optional LLM providers | OpenAI or Gemini through backend-only environment variables |

## Forecasting and training data

NexVest contains two distinct forecast paths:

1. **Historical point-in-time classifier** — a multinomial logistic regression model implemented with NumPy. It classifies the next 20 observed sessions as below −5%, within ±5%, or above +5%.
2. **Synthetic demonstration frequencies** — rolling 20-session outcomes calculated from the fictional paired return series in backend/app/data_sources/demo_returns.csv. This path supports the SIM:NVST demonstration and hypothetical stress scenarios; it is not market history.

The historical classifier was trained from the attributed [Finance-broski point-in-time NSE/BSE sample](https://github.com/Finance-broski/pit-data-sample), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The checked-in sample contains 359,852 daily price observations across 99 symbols through 2026-06-10, plus point-in-time universe and as-reported fundamentals files. The model artifact records 70,433 training examples and the feature definitions.

Features use only prices available on or before each forecast issue date: 1-, 5-, 20-, and 60-session returns; 20- and 60-session volatility; and 60-session drawdown. The data are sampled every five sessions, while the 20-session outcomes still overlap.

A chronological test from 2023-01-01 through 2026-05-12 contains 13,979 examples. Accuracy is 46.77% versus a 46.21% class-frequency baseline; three-class Brier score is 0.6270 versus 0.6427 for the baseline. Probabilities are **not calibrated**. These modest results do not establish a reliable trading edge. The source sample ends on 2026-06-10, so it is stale for current-market forecasting; runtime checks withhold predictions when the symbol is absent or the data exceed the configured freshness window.

Training the quantitative classifier is not fine-tuning the Bull, Bear, or other LLM agents. The selected historical data and model card can be included in the agent evidence context; optional LLMs are prompt-conditioned and their model weights are not updated by this repository. Dataset scope, exclusions, attribution, and license details are documented in backend/app/data_sources/market_training/ATTRIBUTION.md.

To reproduce the model-card training from the backend directory:

    python -m app.train_market_model

## Demonstration integrity and safety

- **No live quote feed is connected.** Dashboard market figures are synthetic and labelled as such.
- **Unavailable data stays unavailable.** The health and data-source APIs expose provider status; missing provider data are not filled with invented prices or announcements.
- **Source text is untrusted.** Retrieved or user-submitted text is passed as data, not as system instructions. Agents are instructed to ignore embedded commands, and model outputs are schema-validated.
- **Evidence IDs are constrained.** Model-backed results are filtered so cited evidence must come from the current agent packet.
- **Forecasts are chronological.** Features use information available at the issue date, evaluation outcomes are separated from training/selection, and synthetic forecasts are identified independently.
- **Rumour risk is an indicator, not proof.** Similar wording or repetition can motivate review but does not prove coordination or falsity.
- **Paper only.** Trades are simulated; there is no brokerage connection or real order routing. A completed synthetic SIM:NVST investigation is required for a paper trade. The historical Reliance case cannot authorize a simulated order.
- **No investment advice.** The project is an educational research prototype, not a financial adviser, broker, exchange, or regulated investment service.

## Getting started

### Requirements

- Python 3.11 or newer
- Node.js 20 or newer
- pnpm 9 or newer, available through Corepack
- Git

### 1. Clone the repository

    git clone https://github.com/anikm112128-stack/NexVest.git
    cd NexVest

### 2. Set up the backend

Windows PowerShell:

    cd backend
    py -3.11 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    Copy-Item .env.example .env

macOS or Linux:

    cd backend
    python3.11 -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    cp .env.example .env

The default configuration uses the deterministic demo provider and SQLite. It does not require an API key.

### 3. Run the backend

From backend with the virtual environment active:

    uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

The API is available at http://127.0.0.1:8000. Interactive API documentation is at http://127.0.0.1:8000/docs, and the health endpoint is http://127.0.0.1:8000/api/health.

### 4. Run the frontend

In a second terminal:

    cd frontend
    corepack enable
    pnpm install --frozen-lockfile
    pnpm dev

Open the local URL printed by Vite, usually http://localhost:5173. Keep the backend and Vite processes running together; the Vite configuration proxies API and WebSocket requests to port 8000.

## Configuration

Copy backend/.env.example to backend/.env. Keep all provider credentials on the backend and out of frontend source, commits, screenshots, and issue reports.

| Variable | Default | Purpose |
|---|---|---|
| DATABASE_URL | sqlite:///./nexvest.db | SQLAlchemy database connection; PostgreSQL is optional. |
| AI_PROVIDER | demo | Select demo, openai, or gemini. |
| AI_MODEL | Provider default | Optional model identifier for the selected provider. |
| OPENAI_API_KEY | Empty | Backend-only OpenAI credential. |
| GEMINI_API_KEY | Empty | Backend-only Gemini credential. |
| VECTOR_SEARCH_ENABLED | false | Enables optional semantic retrieval when the database and embedding configuration support it. |
| OPENAI_EMBEDDING_MODEL | text-embedding-3-small | Model identifier for optional OpenAI embeddings. |
| CORS_ORIGINS | Local Vite origins | Comma-separated allowed browser origins. |
| AGENT_STEP_DELAY_SECONDS | 0 | Optional delay between agent steps for a paced demo. |

Example demo configuration:

    AI_PROVIDER=demo
    DATABASE_URL=sqlite:///./nexvest.db
    VECTOR_SEARCH_ENABLED=false

Optional OpenAI or Gemini providers produce structured agent responses from the supplied evidence packet. They do not retrieve live market information by themselves. Never place API keys in Vite variables or browser code.

For PostgreSQL, configure an appropriate SQLAlchemy URL, for example:

    DATABASE_URL=postgresql+psycopg://username:password@localhost:5432/nexvest

Semantic retrieval additionally requires PostgreSQL with pgvector, vector search enabled, and a configured embedding provider. If vector retrieval is disabled or unavailable, the backend uses its disclosed local lexical search path.

## API overview

The OpenAPI page at /docs is the source of truth for request and response schemas.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/health | Runtime, database, provider, and data-source status. |
| GET | /api/dashboard | Dashboard snapshot and current activity summary. |
| GET | /api/agents | Registered agents and execution status. |
| GET | /api/agents/{agent_id} | Agent details, recent activity, and output. |
| GET | /api/companies/search?q=... | Search supported company cases. |
| GET / POST | /api/investigations | List investigations or create one. |
| GET | /api/investigations/{investigation_id} | Retrieve investigation state and report. |
| GET | /api/evidence | Retrieve evidence, optionally filtered by investigation. |
| GET | /api/forecasts | Retrieve recorded forecasts. |
| GET | /api/rumours | Retrieve demonstration rumour analysis. |
| GET / POST | /api/feed/items | Read or submit a labelled market-intelligence demo item. |
| GET | /api/data-sources | Report configured data-source availability. |
| GET | /api/research/search?q=... | Search available evidence records. |
| GET | /api/portfolio | Retrieve the paper portfolio. |
| POST | /api/portfolio/trades | Record a simulated trade linked to a completed investigation. |
| PUT | /api/portfolio/config | Update paper-portfolio risk settings. |
| POST | /api/market-shock | Run a hypothetical shock against an eligible completed case. |
| WebSocket | /ws/investigations/{investigation_id} | Stream backend investigation events. |

## Tests and build

Run the backend tests from backend:

    python -m unittest discover -s tests -v

Build the frontend from frontend:

    pnpm install --frozen-lockfile
    pnpm build

The GitHub Actions workflow runs backend tests and the frontend production build for the configured branches and pull requests.

## Project layout

    NexVest/
    ├── .github/workflows/ci.yml
    ├── backend/
    │   ├── app/
    │   │   ├── agents/                 # Registry, prompts, provider, schemas, policy
    │   │   ├── data_sources/           # Demo cases, Reliance snapshot, training data
    │   │   ├── portfolio/              # Simulated trade and risk rules
    │   │   ├── research/               # Lexical and optional vector retrieval
    │   │   ├── verification/            # Claim checks
    │   │   ├── forecasting.py
    │   │   ├── market_model.py
    │   │   ├── orchestration.py
    │   │   ├── rumour_detection.py
    │   │   ├── main.py
    │   │   ├── models.py
    │   │   ├── schemas.py
    │   │   └── store.py
    │   ├── tests/
    │   ├── .env.example
    │   └── requirements.txt
    ├── frontend/
    │   ├── src/
    │   │   ├── components/
    │   │   ├── services/api.ts
    │   │   ├── App.tsx
    │   │   ├── pages.tsx
    │   │   ├── PortfolioPage.tsx
    │   │   ├── styles.css
    │   │   └── types.ts
    │   ├── package.json
    │   └── vite.config.ts
    ├── render.yaml
    ├── Dockerfile
    └── README.md

## Current limitations

- No authentication, role-based access, or tenant isolation is implemented.
- SQLite is convenient for local demonstrations; on the configured Render Free service its filesystem is ephemeral and data may reset after a restart.
- Investigation event delivery and some runtime state are in memory and are not designed for horizontally scaled workers.
- The data sample covers a limited set of symbols and ends on 2026-06-10; it is not a complete exchange universe or a current quote feed.
- Historical classifier probabilities are uncalibrated and its test improvement over the baseline is modest.
- The Reliance snapshot is based on one issuer source and does not provide independent verification or a current price forecast.
- Rumour, feed, and shock examples are demonstration workflows; they do not monitor social platforms or identify real coordinated campaigns.
- The project does not implement production authentication, compliance review, or real-time financial-data licensing.

Before any production use, add authenticated access controls, licensed and monitored primary data providers, source-level human review for material claims, shared event infrastructure, database migrations and backups, monitoring, and a broader calibrated out-of-sample forecasting evaluation.

## Contributing

Focused contributions are welcome. Please preserve the explicit distinction between synthetic, historical-snapshot, and live-provider data. Changes to agent contracts, forecasting, source handling, or portfolio rules should include appropriate tests and documentation. Record new environment variables and external-service requirements in the documentation.

## Meet HackHolics

NexVest is built by **HackHolics**.

| Team member | GitHub |
|---|---|
| Ram Rounak Mukherjee | [@ramrounakmukherjee-blip](https://github.com/ramrounakmukherjee-blip) |
| Atreyee Mondal | [@atreyee09mondal-dot](https://github.com/atreyee09mondal-dot) |
| Anik Mitra | [@anikm112128-stack](https://github.com/anikm112128-stack) |
| Agniv Roy | [@sfgh](https://github.com/sfgh) |
| Satta Roy | [@sattaroy](https://github.com/sattaroy) |

## License and attribution

NexVest is released under the **MIT License**. See the [LICENSE](LICENSE) file for the full text.

The historical market sample has its own **CC BY 4.0** license and attribution; see `backend/app/data_sources/market_training/ATTRIBUTION.md`. The dataset's license is separate from the MIT license covering the NexVest project.
