def analyze_rumour_demo() -> dict:
    """Return transparent indicator scores for a fictional repeated-claim scenario."""
    indicators = [
        {"name": "Near-identical wording", "points": 25, "observed": True, "basis": "4 synthetic posts use similar phrasing"},
        {"name": "Short publication burst", "points": 20, "observed": True, "basis": "Posts cluster inside a 9-minute demo window"},
        {"name": "Traceable original source", "points": 0, "observed": False, "basis": "No origin is supplied in this fictional case"},
        {"name": "Independent corroboration", "points": 0, "observed": False, "basis": "No independent evidence is supplied"},
        {"name": "Official disclosure conflict", "points": 0, "observed": False, "basis": "No official disclosure was retrieved"},
    ]
    score = sum(item["points"] for item in indicators if item["observed"])
    return {"score": score, "label": "unverified pattern" if score >= 30 else "low signal", "status": "unverified", "indicators": indicators, "interpretation": "A repetition pattern is a prompt for verification, not proof of coordination or falsity.", "data_mode": "synthetic_demo"}
