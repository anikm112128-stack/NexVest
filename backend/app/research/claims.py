"""Claim-to-source ledger.

Every specialist finding is treated as one claim. A claim counts as cited only
when at least one evidence ID it references exists in the case record; dangling
references are reported, never silently dropped. This makes citation coverage
auditable instead of a badge.
"""

from __future__ import annotations

AGENT_KEYS = ("research", "bull", "bear", "forensic", "red_team", "portfolio", "cio")


def build_claims_ledger(report: dict, evidence: list[dict]) -> dict:
    by_id = {row["id"]: row for row in evidence}
    claims = []
    for key in AGENT_KEYS:
        output = report.get(key)
        if not isinstance(output, dict):
            continue
        refs = output.get("evidence_ids") or []
        resolved = [by_id[ref] for ref in refs if ref in by_id]
        dangling = [ref for ref in refs if ref not in by_id]
        claims.append({
            "id": f"{key}:finding",
            "agent": key,
            "statement": output.get("finding") or "",
            "cited": bool(resolved),
            "sources": [{"id": row["id"], "label": row["label"], "status": row.get("status"), "source": row.get("source")} for row in resolved],
            "dangling_refs": dangling,
        })
    total = len(claims)
    cited = sum(1 for claim in claims if claim["cited"])
    return {
        "claims": claims,
        "total": total,
        "cited": cited,
        "coverage_pct": round(cited / total * 100, 1) if total else 0.0,
        "dangling_refs": sum(len(claim["dangling_refs"]) for claim in claims),
        "policy": "A claim is cited only when a referenced evidence record exists in the case. Dangling references are counted, never silently dropped.",
        "data_mode": report.get("data_mode", "synthetic_demo"),
    }
