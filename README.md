# NexVest

NexVest is a financial intelligence workbench for Indian equities. It includes a React/Vite terminal UI and a modular FastAPI backend. Demo mode is the default: all market values and research records are synthetic, clearly labeled, and never represented as live prices or official filings. Starting an investigation runs the backend's distinct research, bull, bear, forensic, red-team, forecasting, portfolio, and CIO stages and publishes their actual execution events over WebSockets.

## Run locally

Requirements: Node.js 20+, Python 3.11+.

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL shown in the terminal. The UI reports backend connectivity; live events appear only when they arrive from the WebSocket. SQLite is the local default; set `DATABASE_URL` to a PostgreSQL SQLAlchemy URL to use PostgreSQL. OpenAI and Gemini model keys are optional and must remain in the backend environment. The default demo workflow is deterministic and does not call an LLM or claim to be live research. Optional vector retrieval requires PostgreSQL with the `vector` extension, `VECTOR_SEARCH_ENABLED=true`, and a backend `OPENAI_API_KEY`; otherwise NexVest uses local lexical evidence search.

## Core workflow check

```powershell
cd backend
python -m unittest tests.test_primary_flows -v
```

## Notes

- Synthetic quotes use the `SIM` exchange prefix and a visible demo watermark.
- The built-in demo issuer is fictional. It is not a listed NSE/BSE security.
- Paper trades require a completed investigation and remain in the simulated portfolio.
- The forecasting probabilities are calculated from a fixed, disclosed synthetic return sample, with no future observations.
- This project is a research demonstration, not financial advice or brokerage software.
