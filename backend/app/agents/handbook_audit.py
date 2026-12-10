"""Machine-checkable review gates derived from the PromptWaves handbook.

This is an evaluation layer, not a model-training routine or a weighted grade.
"""

from datetime import datetime
from math import isclose, isfinite

from .handbook_policy import POLICY_VERSION, SCORING_WEIGHTS
from .registry import AGENTS

REQUIRED_AGENT_IDS = tuple(agent["id"] for agent in AGENTS)
_WEIGHT_BY_CHECK = {
    "agent_coverage": "engineering_design_and_cost",
    "policy_trace": "engineering_design_and_cost",
    "evidence_traceability": "citation_accuracy",
    "source_provenance": "citation_accuracy",
    "red_team_review": "manipulation_resistance",
    "forecast_integrity": "forecast_and_reasoning",
    "paper_portfolio_boundary": "risk_management",
    "plain_language_limits": "explainability_and_ux",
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
    category = _WEIGHT_BY_CHECK[check_id]
    return {
        "id": check_id,
        "category": category,
        "weight_pct": SCORING_WEIGHTS[category],
        "status": status or ("pass" if passed else "fail"),
        "passed": passed,
        "detail": detail,
    }


def audit_handbook_compliance(
    *,
    agent_results: dict[str, dict],
    evidence: list[dict],
    forecast: dict | None,
    report: dict,
    data_mode: str,
) -> dict:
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
    checks = [
        _result(
            "agent_coverage",
            coverage_ok,
            f"Completed specialist outputs: {len(present)} of {len(REQUIRED_AGENT_IDS)}.",
        )
    ]

    policy_ok = coverage_ok and all(
        results[agent_id].get("policy_version") == POLICY_VERSION
        and results[agent_id].get("policy_mode") in {"deterministic_rules", "prompt_conditioned"}
        for agent_id in present
    )
    modes = sorted({results[agent_id].get("policy_mode", "unknown") for agent_id in present})
    checks.append(
        _result(
            "policy_trace",
            policy_ok,
            f"Policy {POLICY_VERSION}; execution modes: {', '.join(modes) if modes else 'none recorded'}.",
        )
    )

    evidence_ids = {row.get("id") for row in evidence if row.get("id")}
    references = {
        evidence_id
        for result in results.values()
        if isinstance(result, dict)
        for evidence_id in result.get("evidence_ids", [])
        if isinstance(evidence_id, str)
    }
    invalid_references = sorted(references - evidence_ids)
    checks.append(
        _result(
            "evidence_traceability",
            not invalid_references,
            "All agent citations resolve to this case's evidence." if not invalid_references else f"Unknown evidence IDs: {', '.join(invalid_references[:5])}.",
        )
    )

    provenance_ok = bool(evidence) and all(
        all(isinstance(row.get(field), str) and row[field].strip() for field in ("source", "date", "detail", "data_mode"))
        for row in evidence
    )
    checks.append(
        _result(
            "source_provenance",
            provenance_ok,
            f"{len(evidence)} evidence records carry a source label, date, detail, and data mode."
            if provenance_ok
            else "At least one evidence record is missing its source label, date, detail, or data mode.",
        )
    )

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
        withheld = (
            "withheld" in finding_words
            or "unavailable" in finding_words
            or ("no" in finding_words and "forecast" in finding_words)
        )
        checks.append(
            _result(
                "forecast_integrity",
                withheld,
                "Forecast withheld because a valid issuer return series is unavailable." if withheld else "No forecast record exists, but the Forecasting Agent did not record an explicit data-availability reason.",
                "withheld" if withheld else None,
            )
        )
    else:
        probability_groups = [forecast.get("probabilities"), forecast.get("benchmark_probabilities")]
        distributions_valid = all(
            isinstance(group, dict)
            and bool(group)
            and all(isinstance(value, (int, float)) and isfinite(value) and 0 <= value <= 1 for value in group.values())
            and isclose(sum(group.values()), 1.0, abs_tol=1e-8)
            for group in probability_groups
        )
        forecast_valid = (
            bool(forecast.get("model"))
            and bool(forecast.get("dataset"))
            and forecast.get("data_mode") == "synthetic_demo"
            and isinstance(forecast.get("sample_size"), int)
            and forecast["sample_size"] > 0
            and isinstance(forecast.get("horizon_days"), int)
            and forecast["horizon_days"] > 0
            and _timestamp_is_valid(forecast.get("issued_at"))
            and distributions_valid
        )
        checks.append(
            _result(
                "forecast_integrity",
                forecast_valid,
                "Forecast has a recorded model, dataset, sample, horizon, issue time, and normalized probabilities."
                if forecast_valid
                else "Forecast provenance or probability distribution failed validation.",
            )
        )

    portfolio = results.get("portfolio") or {}
    portfolio_text = f"{portfolio.get('finding', '')} {portfolio.get('rationale', '')}".lower()
    paper_only = bool(portfolio.get("finding")) and any(term in portfolio_text for term in ("paper", "simulated", "no allocation", "no position"))
    checks.append(
        _result(
            "paper_portfolio_boundary",
            paper_only,
            "Portfolio output is a paper/simulated decision and does not route a real order." if paper_only else "Portfolio output did not state a paper-only decision boundary.",
        )
    )

    limitations = report.get("limitations", []) if isinstance(report, dict) else []
    summary = report.get("summary") if isinstance(report, dict) else None
    explainable = isinstance(summary, str) and len(summary.strip()) >= 20 and isinstance(limitations, list) and bool(limitations)
    mode_disclosed = any(token in " ".join(map(str, limitations)).lower() for token in ("synthetic", "historical", "unavailable"))
    explainable = explainable and mode_disclosed and data_mode in {"synthetic_demo", "historical_snapshot"}
    checks.append(
        _result(
            "plain_language_limits",
            explainable,
            "Report includes a readable conclusion, limitations, and the dataset context."
            if explainable
            else "Report is missing its conclusion, limitations, or data-mode disclosure.",
        )
    )

    return {
        "policy_version": POLICY_VERSION,
        "data_mode": data_mode,
        "status": "pass" if all(check["passed"] for check in checks) else "review_required",
        "aggregate_score": None,
        "score_note": "Handbook weights are review priorities; NexVest does not convert these rule checks into an overall score.",
        "checks": checks,
    }
