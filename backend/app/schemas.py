from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class InvestigationCreate(BaseModel):
    symbol: str = Field(default="SIM:NVST", min_length=2, max_length=32)


class TradeCreate(BaseModel):
    symbol: str
    side: Literal["BUY", "SELL"]
    quantity: int = Field(ge=1, le=10000)
    investigation_id: str


class ShockCreate(BaseModel):
    kind: Literal["rbi_rate_hike", "crude_spike", "earnings_miss", "market_drawdown", "regulatory_change"]
    investigation_id: str | None = None


class PortfolioConfig(BaseModel):
    initial_capital: int = Field(ge=10_000, le=100_000_000)
    cash_reserve_pct: float = Field(ge=5, le=80)
    max_position_pct: float = Field(ge=1, le=50)
    max_drawdown_pct: float = Field(ge=1, le=40)


class AgentResult(BaseModel):
    agent_id: str
    finding: str
    rationale: str
    evidence_ids: list[str] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0, le=1)
    limitations: list[str] = Field(default_factory=list)


class ForecastProbabilities(BaseModel):
    up_5: float = Field(ge=0, le=1)
    range_5: float = Field(ge=0, le=1)
    down_5: float = Field(ge=0, le=1)


class StreamEvent(BaseModel):
    id: str
    investigation_id: str
    kind: str
    agent_id: str | None = None
    message: str
    timestamp: datetime
    data: dict = Field(default_factory=dict)
