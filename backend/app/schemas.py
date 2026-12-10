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
    kind: Literal["rbi_rate_hike", "crude_spike", "earnings_miss", "market_drawdown", "regulatory_change", "surprise"] = "surprise"
    investigation_id: str | None = None
    severity: int = Field(default=2, ge=1, le=3)


class PortfolioConfig(BaseModel):
    initial_capital: int = Field(ge=10_000, le=100_000_000)
    cash_reserve_pct: float = Field(ge=5, le=80)
    max_position_pct: float = Field(ge=1, le=50)
    max_drawdown_pct: float = Field(ge=1, le=40)


class ForecastOutcome(BaseModel):
    outcome: Literal["up", "range", "down"]


class ManipulationScan(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class JudgeFeedItemCreate(BaseModel):
    investigation_id: str = Field(min_length=1, max_length=36)
    kind: Literal["rbi_rate_hike", "crude_spike", "earnings_miss", "market_drawdown", "regulatory_change", "unverified_claim", "poisoned_document"]
    title: str = Field(min_length=3, max_length=160)
    content: str = Field(min_length=10, max_length=5000)
