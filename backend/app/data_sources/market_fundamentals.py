"""As-reported point-in-time fundamental rows from the attributed research sample."""

import csv
from pathlib import Path

DATASET_PATH = Path(__file__).resolve().parent / "market_training" / "fundamentals_sample.csv"
DATASET_URL = "https://github.com/Finance-broski/pit-data-sample/tree/main/sample_data"
DATASET_SOURCE = "Finance-broski point-in-time fundamentals sample · CC BY 4.0"


def evidence_for_symbol(symbol: str) -> list[dict]:
    normalized = symbol.upper().replace("NSE:", "").replace("BSE:", "").strip()
    if not DATASET_PATH.exists():
        return []
    with DATASET_PATH.open(newline="", encoding="utf-8") as source:
        rows = [row for row in csv.DictReader(source) if row.get("symbol", "").upper() == normalized]
    rows.sort(key=lambda row: (row.get("announce_date", ""), row.get("period_end", "")))
    evidence = []
    for index, row in enumerate(rows, start=1):
        scope = row.get("consolidated", "Unknown scope").strip() or "Unknown scope"
        period_end = row.get("period_end", "Unknown period")
        announce_date = row.get("announce_date", "Unknown date")
        revenue = row.get("revenue_cr", "")
        profit = row.get("pat_cr", "")
        eps = row.get("eps_basic", "")
        income = row.get("total_income_cr", "")
        evidence.append({
            "key": f"sample_fundamental_{index:02d}",
            "label": f"{normalized} {scope.lower()} as-reported fundamentals · period ended {period_end}",
            "type": "financial_statement",
            "source": DATASET_SOURCE,
            "source_url": DATASET_URL,
            "date": announce_date,
            "detail": (
                f"Attributed point-in-time sample row for {normalized}; period_end={period_end}; "
                f"announce_date={announce_date}; scope={scope}; revenue={revenue} crore; "
                f"PAT={profit} crore; basic EPS={eps} rupees/share; total income={income} crore. "
                "This is a secondary dataset record, not the original issuer filing; verify against the primary disclosure."
            ),
            "metric_value": f"Revenue ₹{revenue} cr · PAT ₹{profit} cr · EPS ₹{eps}",
            "status": "unverified",
            "agent": "research",
            "data_mode": "historical_training",
        })
    return evidence
