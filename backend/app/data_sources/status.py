import os


def provider_status(database_dialect: str = "unknown", database_connected: bool = False) -> dict:
    vector_enabled = os.getenv("VECTOR_SEARCH_ENABLED", "false").lower() == "true"
    vector_available = vector_enabled and database_dialect == "postgresql" and database_connected
    return {
        "nse_bse_quotes": {"status": "unavailable", "mode": "no_provider_configured"},
        "official_disclosures": {"status": "unavailable", "mode": "no_provider_configured"},
        "curated_issuer_snapshot": {"status": "available", "mode": "reliance_fy2024_25_historical_single_source"},
        "financial_news": {"status": "unavailable", "mode": "no_provider_configured"},
        "historical_market_data": {"status": "synthetic_demo", "mode": "50_paired_rows_from_demo_returns_csv"},
        "pgvector": {"status": "configured" if vector_available else "unavailable", "mode": "postgresql_vector_extension" if vector_available else "not_enabled_or_database_unavailable"},
    }
