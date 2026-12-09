import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./nexvest.db")
DEMO_SYMBOL = "SIM:NVST"
DEMO_COMPANY = "NexVest Demo Industries"
DEMO_SECTOR = "Industrials"
DEMO_PRICE = 1284.5
AI_PROVIDER = os.getenv("AI_PROVIDER", "demo").strip().lower()
VECTOR_SEARCH_ENABLED = os.getenv("VECTOR_SEARCH_ENABLED", "false").lower() == "true"
