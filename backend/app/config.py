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
