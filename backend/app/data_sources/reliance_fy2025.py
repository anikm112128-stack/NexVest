"""Curated historical issuer facts from Reliance Industries' FY2024–25 report.

This is a frozen disclosure snapshot, not a live market-data feed. Keep the
source URL and reporting scope attached to every evidence record derived here.
"""

SYMBOL = "NSE:RELIANCE"
COMPANY = "Reliance Industries Limited"
SOURCE = "Reliance Industries FY2024–25 · Financial Performance and Review"
SOURCE_URL = "https://www.ril.com/ar2024-25/financial-performance-and-review.html"
SOURCE_DATE = "FY2024–25 · year ended 31 Mar 2025"

PACKET = {
    "case_id": "reliance_fy2025",
    "symbol": SYMBOL,
    "company": COMPANY,
    "sector": "Diversified",
    "data_mode": "historical_snapshot",
    "metrics": {
        "consolidated_revenue_growth_pct": 7.1,
        "consolidated_revenue_crore": 1_071_174,
        "consolidated_revenue_prior_crore": 1_000_122,
        "consolidated_ebitda_growth_pct": 2.9,
        "consolidated_ebitda_crore": 183_422,
        "consolidated_ebitda_prior_crore": 178_290,
        "consolidated_pat_growth_pct": 2.9,
        "consolidated_pat_crore": 81_309,
        "standalone_revenue_growth_pct": -3.1,
        "standalone_revenue_crore": 557_163,
        "standalone_revenue_prior_crore": 574_956,
        "standalone_ebitda_growth_pct": -14.2,
        "standalone_ebitda_crore": 74_163,
        "standalone_ebitda_prior_crore": 86_393,
        "standalone_pat_growth_pct": -16.1,
        "standalone_pat_crore": 35_262,
        "standalone_pat_prior_crore": 42_042,
        "standalone_operating_margin_pct": 7.2,
        "standalone_operating_margin_prior_pct": 9.8,
    },
}

EVIDENCE = [
    {
        "key": "consolidated_revenue",
        "label": "Consolidated revenue · +7.1% YoY",
        "metric_value": "₹10,71,174 crore",
        "type": "metric",
        "status": "verified",
        "detail": "Consolidated value of sales and services was ₹10,71,174 crore in FY2024–25 versus ₹10,00,122 crore in FY2023–24, an increase of 7.1%.",
    },
    {
        "key": "consolidated_ebitda",
        "label": "Consolidated EBITDA · +2.9% YoY",
        "metric_value": "₹1,83,422 crore",
        "type": "metric",
        "status": "verified",
        "detail": "Consolidated EBITDA was ₹1,83,422 crore in FY2024–25 versus ₹1,78,290 crore in FY2023–24, an increase of 2.9%.",
    },
    {
        "key": "consolidated_pat",
        "label": "Consolidated PAT · +2.9% YoY",
        "metric_value": "₹81,309 crore",
        "type": "metric",
        "status": "verified",
        "detail": "Consolidated profit after tax was ₹81,309 crore in FY2024–25, up 2.9% year over year.",
    },
    {
        "key": "standalone_revenue",
        "label": "Standalone revenue · −3.1% YoY",
        "metric_value": "₹5,57,163 crore",
        "type": "metric",
        "status": "verified",
        "detail": "Standalone value of sales and services was ₹5,57,163 crore in FY2024–25 versus ₹5,74,956 crore in FY2023–24, a decline of 3.1%.",
    },
    {
        "key": "standalone_ebitda",
        "label": "Standalone EBITDA · −14.2% YoY",
        "metric_value": "₹74,163 crore",
        "type": "metric",
        "status": "verified",
        "detail": "Standalone EBITDA was ₹74,163 crore in FY2024–25 versus ₹86,393 crore in FY2023–24, a decline of 14.2%.",
    },
    {
        "key": "standalone_pat",
        "label": "Standalone PAT · −16.1% YoY",
        "metric_value": "₹35,262 crore",
        "type": "metric",
        "status": "verified",
        "detail": "Standalone profit after tax was ₹35,262 crore in FY2024–25 versus ₹42,042 crore in FY2023–24, a decline of 16.1%.",
    },
    {
        "key": "standalone_margin",
        "label": "Standalone operating margin · 7.2%",
        "metric_value": "−2.6 percentage points",
        "type": "risk",
        "status": "verified",
        "detail": "The report states that the standalone operating margin declined to 7.2% from 9.8% in FY2023–24.",
    },
]
