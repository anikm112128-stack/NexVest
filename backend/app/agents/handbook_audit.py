"""Machine-checkable review gates for a completed investigation.

This is an evaluation layer, not a model-training routine and not a weighted
grade. Each check is grouped under one of the submission review categories and
returns a pass/fail with a plain reason.
"""

from datetime import datetime
from math import isclose, isfinite

from .handbook_policy import POLICY_VERSION
from .registry import AGENTS

REQUIRED_AGENT_IDS = tuple(agent["id"] for agent in AGENTS)
_CATEGORY_BY_CHECK = {
    "agent_coverage": "problem_statement_alignment",
    "policy_trace": "code_quality",
    "evidence_traceability": "code_quality",
    "source_provenance": "security",
    "red_team_review": "security",
    "forecast_integrity": "problem_statement_alignment",
    "paper_portfolio_boundary": "problem_statement_alignment",
    "plain_language_limits": "accessibility",
}


def _timestamp_is_valid(value) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def _result(check_id: str, passed: bool, detail: str, status: str | None = None) -> dict:
    return {
        "id": check_id,
        "category": _CATEGORY_BY_CHECK[check_id],
        "status": status or ("pass" if passed else "fail"),
        "passed": passed,
        "detail": detail,
    }


def audit_handbook_compliance(*, agent_results: dict[str, dict], evidence: list[dict], forecast: dict | None, report: dict, data_mode: str) -> dict:
    """Return visible rule checks, with each failure and withheld forecast explicit."""
    results = agent_results or {}
    present = [
        agent_id
        for agent_id in REQUIRED_AGENT_IDS
        if isinstance(results.get(agent_id), dict)
        and isinstance(results[agent_id].get("finding"), str)
        and results[agent_id]["finding"].strip()
        and isinstance(results[agent_id].get("rationale"), str)
        and results[agent_id]["rationale"].strip()
    ]
    coverage_ok = len(present) == len(REQUIRED_AGENT_IDS)
    checks = [_result("agent_coverage", coverage_ok, f"Completed specialist outputs: {len(present)} of {len(REQUIRED_AGENT_IDS)}.")]

    policy_ok = coverage_ok and all(
        results[agent_id].get("policy_version") == POLICY_VERSION
        and results[agent_id].get("policy_mode") in {"deterministic_rules", "prompt_conditioned"}
        for agent_id in present
    )
    modes = sorted({results[agent_id].get("policy_mode", "unknown") for agent_id in present})
    checks.append(_result("policy_trace", policy_ok, f"Policy {POLICY_VERSION}; execution modes: {', '.join(modes) if modes else 'none recorded'}."))

    evidence_ids = {row.get("id") for row in evidence if row.get("id")}
    references = {
        evidence_id
        for result in results.values()
        if isinstance(result, dict)
        for evidence_id in result.get("evidence_ids", [])
        if isinstance(evidence_id, str)
    }
    invalid_references = sorted(references - evidence_ids)
    checks.append(_result("evidence_traceability", not invalid_references, "All agent citations resolve to this case's evidence." if not invalid_references else f"Unknown evidence IDs: {', '.join(invalid_references[:5])}."))

    provenance_ok = bool(evidence) and all(
        all(isinstance(row.get(field), str) and row[field].strip() for field in ("source", "date", "detail", "data_mode"))
        for row in evidence
    )
    checks.append(_result("source_provenance", provenance_ok, f"{len(evidence)} evidence records carry a source label, date, detail, and data mode." if provenance_ok else "At least one evidence record is missing its source label, date, detail, or data mode."))

    red_team_result = results.get("red_team") or {}
    red_team_ok = bool(red_team_result.get("finding") and red_team_result.get("rationale"))
    scenario = report.get("scenario_review") if isinstance(report, dict) else None
    scenario_item = scenario.get("item", {}) if isinstance(scenario, dict) else {}
    if scenario_item.get("kind") == "poisoned_document":
        red_team_ok = red_team_ok and scenario.get("injection_detected") is True
        red_detail = "Red Team isolated the poisoned-document instructions and preserved them as untrusted input."
    else:
        red_detail = "Red Team returned an adversarial review. No poisoned-document test was supplied in this run."
    checks.append(_result("red_team_review", red_team_ok, red_detail))

    if forecast is None:
        forecast_result = results.get("forecast") or {}
        finding = str(forecast_result.get("finding", "")).lower()
        finding_words = set(finding.split())
        withheld = "withheld" in finding_words or "unavailable" in finding_words or ("no" in finding_words and "forecast" in finding_words)
        checks.append(_result("forecast_integrity", withheld, "Forecast withheld because a valid issuer return series is unavailable." if withheld else "No forecast record exists, but the Forecasting Agent did not record an explicit data-availability reason.", "withheld" if withheld else None))
    else:
        probabilities = forecast.get("probabilities")
        distribution_valid = (
            isinstance(probabilities, dict)
            and bool(probabilities)
            and all(isinstance(value, (int, float)) and isfinite(value) and 0 <= value <= 1 for value in probabilities.values())
            and isclose(sum(probabilities.values()), 1.0, abs_tol=1e-6)
        )
        forecast_valid = (
            bool(forecast.get("model"))
            and bool(forecast.get("sample_description"))
            and forecast.get("data_mode") in {"synthetic_demo", "live_delayed"}
            and isinstance(forecast.get("sample_size"), int)
            and forecast["sample_size"] > 0
            and isinstance(forecast.get("horizon_days"), int)
            and forecast["horizon_days"] > 0
            and _timestamp_is_valid(forecast.get("issued_at"))
            and distribution_valid
        )
        checks.append(_result("forecast_integrity", forecast_valid, "Forecast has a recorded model, sample, horizon, issue time, and normalized probabilities." if forecast_valid else "Forecast provenance or probability distribution failed validation."))

    portfolio = results.get("portfolio") or {}
    portfolio_text = f"{portfolio.get('finding', '')} {portfolio.get('rationale', '')}".lower()
    paper_only = bool(portfolio.get("finding")) and any(term in portfolio_text for term in ("paper", "simulated", "no allocation", "no position"))
    checks.append(_result("paper_portfolio_boundary", paper_only, "Portfolio output is a paper/simulated decision and does not route a real order." if paper_only else "Portfolio output did not state a paper-only decision boundary."))

    limitations = report.get("limitations", []) if isinstance(report, dict) else []
    summary = report.get("summary") if isinstance(report, dict) else None
    explainable = isinstance(summary, str) and len(summary.strip()) >= 20 and isinstance(limitations, list) and bool(limitations)
    mode_disclosed = any(token in " ".join(map(str, limitations)).lower() for token in ("synthetic", "delayed", "unavailable", "price-derived"))
    explainable = explainable and mode_disclosed and data_mode in {"synthetic_demo", "live_delayed"}
    checks.append(_result("plain_language_limits", explainable, "Report includes a readable conclusion, limitations, and the dataset context." if explainable else "Report is missing its conclusion, limitations, or data-mode disclosure."))

    return {
        "policy_version": POLICY_VERSION,
        "data_mode": data_mode,
        "status": "pass" if all(check["passed"] for check in checks) else "review_required",
        "checks": checks,
        "note": "These are visible rule checks grouped by review category. NexVest does not convert them into an overall score.",
    }
