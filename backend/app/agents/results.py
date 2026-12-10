from typing import Literal

from pydantic import BaseModel, Field

from .handbook_policy import POLICY_VERSION


class AgentResult(BaseModel):
    agent_id: str
    finding: str
    rationale: str
    evidence_ids: list[str] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0, le=1)
    limitations: list[str] = Field(default_factory=list)
    policy_version: str = POLICY_VERSION
    policy_mode: Literal["deterministic_rules", "prompt_conditioned"] = "deterministic_rules"
