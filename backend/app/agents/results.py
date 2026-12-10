from pydantic import BaseModel, Field


class AgentResult(BaseModel):
    agent_id: str
    finding: str
    rationale: str
    evidence_ids: list[str] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0, le=1)
    limitations: list[str] = Field(default_factory=list)
    policy_version: str | None = None
    policy_mode: str | None = None
