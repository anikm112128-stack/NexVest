def classify_demo_claim(claim: dict, source_available: bool = False) -> dict:
    """Never upgrade a synthetic or unsourced claim into a real-world verified fact."""
    if not source_available or claim.get("provenance") == "synthetic_demo":
        return {"status": "unverified", "basis": "No independent primary-source record is connected."}
    return {"status": "requires_manual_review", "basis": "Primary-source retrieval exists; independent review remains required."}
