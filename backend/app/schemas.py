from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class InvestigationCreate(StrictModel):
    symbol: str = Field(default="NSE:RELIANCE", min_length=2, max_length=32)


class TradeCreate(StrictModel):
    symbol: str = Field(min_length=3, max_length=32)
    side: Literal["BUY", "SELL"]
    quantity: int = Field(ge=1, le=10000)
    investigation_id: str = Field(min_length=36, max_length=36)


class ShockCreate(StrictModel):
    kind: Literal["rbi_rate_hike", "crude_spike", "earnings_miss", "market_drawdown", "regulatory_change"]
    investigation_id: str | None = Field(default=None, min_length=36, max_length=36)


class PortfolioConfig(StrictModel):
    initial_capital: int = Field(ge=10_000, le=100_000_000)
    cash_reserve_pct: float = Field(ge=5, le=80)
    max_position_pct: float = Field(ge=1, le=50)
    max_drawdown_pct: float = Field(ge=1, le=40)


class AgentResult(StrictModel):
    agent_id: str
    finding: str
    rationale: str
    evidence_ids: list[str] = Field(default_factory=list, max_length=32)
    confidence: float | None = Field(default=None, ge=0, le=1)
    limitations: list[str] = Field(default_factory=list, max_length=12)


class ForecastProbabilities(StrictModel):
    up_5: float = Field(ge=0, le=1)
    range_5: float = Field(ge=0, le=1)
    down_5: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def probabilities_sum_to_one(self):
        if abs(self.up_5 + self.range_5 + self.down_5 - 1.0) > 1e-4:
            raise ValueError("Forecast probability buckets must sum to one.")
        return self


class BenchmarkProbabilities(StrictModel):
    beat_index: float = Field(ge=0, le=1)
    track_index: float = Field(ge=0, le=1)
    lag_index: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def probabilities_sum_to_one(self):
        if abs(self.beat_index + self.track_index + self.lag_index - 1.0) > 1e-4:
            raise ValueError("Benchmark probability buckets must sum to one.")
        return self


class JudgeFeedItemCreate(StrictModel):
    investigation_id: str = Field(min_length=1, max_length=36)
    kind: Literal["rbi_rate_hike", "crude_spike", "earnings_miss", "market_drawdown", "regulatory_change", "unverified_claim", "poisoned_document"]
    title: str = Field(min_length=3, max_length=160)
    content: str = Field(min_length=10, max_length=5000)


class StreamEvent(StrictModel):
    id: str
    investigation_id: str
    kind: str
    agent_id: str | None = None
    message: str
    timestamp: datetime
    data: dict = Field(default_factory=dict)
