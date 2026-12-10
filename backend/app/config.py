import os

from dotenv import load_dotenv

load_dotenv()


def _env_bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() == "true"


DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./nexvest.db")
DEMO_SYMBOL = "SIM:NVST"
DEMO_COMPANY = "NexVest Demo Industries"
DEMO_SECTOR = "Industrials"
DEMO_PRICE = 1284.5
AI_PROVIDER = os.getenv("AI_PROVIDER", "demo").strip().lower()
VECTOR_SEARCH_ENABLED = _env_bool("VECTOR_SEARCH_ENABLED", False)
# Live Indian market data is best-effort and clearly labelled as delayed and
# unofficial. When the public endpoint is unreachable the app falls back to the
# disclosed synthetic demo snapshot instead of pretending to be live.
LIVE_MARKET_DATA = _env_bool("LIVE_MARKET_DATA", True)
MARKET_HTTP_TIMEOUT = float(os.getenv("MARKET_HTTP_TIMEOUT", "6"))
MARKET_CACHE_TTL = int(os.getenv("MARKET_CACHE_TTL", "30"))
# Comma-separated browser origins allowed to call the API and open event
# sockets. Localhost dev ports are allowed by default; tighten in production.
FRONTEND_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174",
    ).split(",")
    if origin.strip()
]
# Pause between agent stages so the event stream reads like a real orchestration.
# Set to 0 for the fastest possible demo or tests.
AGENT_STEP_DELAY_SECONDS = max(0.0, float(os.getenv("AGENT_STEP_DELAY_SECONDS", "0.28")))
# Optional directory of a built frontend. When set, FastAPI serves the SPA too,
# which allows a single-container deployment.
FRONTEND_DIST_DIR = os.getenv("FRONTEND_DIST_DIR", "").strip()
