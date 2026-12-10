import math
import os
from dotenv import load_dotenv

load_dotenv()

APP_NAME = "NexVest"
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./nexvest.db")
DEMO_SYMBOL = "SIM:NVST"
DEMO_COMPANY = "NexVest Demo Industries"
RELIANCE_SYMBOL = "NSE:RELIANCE"
RELIANCE_COMPANY = "Reliance Industries Limited"
DEMO_MODE = True
AI_PROVIDER = os.getenv("AI_PROVIDER", "demo").strip().lower()
VECTOR_SEARCH_ENABLED = os.getenv("VECTOR_SEARCH_ENABLED", "false").lower() == "true"
CORS_ORIGINS = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if origin.strip()]


def _agent_step_delay() -> float:
    try:
        value = float(os.getenv("AGENT_STEP_DELAY_SECONDS", "0"))
    except ValueError:
        return 0.0
    if not math.isfinite(value):
        return 0.0
    return min(5.0, max(0.0, value))


AGENT_STEP_DELAY_SECONDS = _agent_step_delay()
