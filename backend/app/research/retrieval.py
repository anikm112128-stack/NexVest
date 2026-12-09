import re


def lexical_evidence_search(query: str, evidence_rows: list[dict], limit: int = 8) -> list[dict]:
    """Small deterministic demo retriever that always returns its source metadata."""
    terms = {term for term in re.findall(r"[a-z0-9]+", query.lower()) if len(term) > 2}
    if not terms:
        return []
    matches = []
    for row in evidence_rows:
        haystack = f"{row.get('label','')} {row.get('detail','')} {row.get('source','')}".lower()
        tokens = set(re.findall(r"[a-z0-9]+", haystack))
        overlap = terms & tokens
        if overlap:
            matches.append(({"score": round(len(overlap) / len(terms), 3), **row}))
    return sorted(matches, key=lambda item: item["score"], reverse=True)[:limit]
