from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Mapped, mapped_column
from pgvector.sqlalchemy import Vector

from .config import VECTOR_SEARCH_ENABLED
from .database import Base


@compiles(Vector, "sqlite")
def _compile_vector_for_demo_sqlite(_type, _compiler, **_kwargs):
    # SQLite demo runs never store embeddings; PostgreSQL uses the native pgvector type.
    return "TEXT"


def utcnow():
    return datetime.now(timezone.utc)


EMBEDDING_TYPE = Vector(1536) if VECTOR_SEARCH_ENABLED else JSON().with_variant(JSONB(), "postgresql")


class Company(Base):
    __tablename__ = "companies"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160))
    exchange: Mapped[str] = mapped_column(String(16), default="SIM")
    sector: Mapped[str] = mapped_column(String(80), default="Industrials")
    data_mode: Mapped[str] = mapped_column(String(32), default="synthetic_demo")


class Investigation(Base):
    __tablename__ = "investigations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    symbol: Mapped[str] = mapped_column(ForeignKey("companies.symbol"), index=True)
    company: Mapped[str] = mapped_column(String(160))
    status: Mapped[str] = mapped_column(String(24), default="queued")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    output_json: Mapped[str] = mapped_column(Text, default="{}")


class AgentExecution(Base):
    __tablename__ = "agent_executions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"), index=True)
    agent_id: Mapped[str] = mapped_column(String(40), index=True)
    status: Mapped[str] = mapped_column(String(24))
    task: Mapped[str] = mapped_column(Text)
    input_json: Mapped[str] = mapped_column(Text, default="{}")
    output_json: Mapped[str] = mapped_column(Text, default="{}")
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Source(Base):
    __tablename__ = "sources"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"), index=True)
    label: Mapped[str] = mapped_column(String(240))
    source_type: Mapped[str] = mapped_column(String(48))
    source_date: Mapped[str] = mapped_column(String(64))
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    provenance: Mapped[str] = mapped_column(String(64), default="synthetic_demo")
    content_hash: Mapped[str] = mapped_column(String(64))


class Claim(Base):
    __tablename__ = "claims"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"), index=True)
    statement: Mapped[str] = mapped_column(Text)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="unverified")
    observed_fact: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Evidence(Base):
    __tablename__ = "evidence"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"), index=True)
    label: Mapped[str] = mapped_column(String(240))
    evidence_type: Mapped[str] = mapped_column(String(48))
    verification_status: Mapped[str] = mapped_column(String(32))
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    detail: Mapped[str] = mapped_column(Text)
    metric_value: Mapped[str | None] = mapped_column(String(120), nullable=True)
    agent_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class EvidenceEmbedding(Base):
    __tablename__ = "evidence_embeddings"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence.id"), unique=True, index=True)
    embedding: Mapped[list[float]] = mapped_column(EMBEDDING_TYPE)
    model: Mapped[str] = mapped_column(String(96))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Debate(Base):
    __tablename__ = "debates"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"), index=True)
    agent_id: Mapped[str] = mapped_column(String(40))
    argument: Mapped[str] = mapped_column(Text)
    evidence_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Forecast(Base):
    __tablename__ = "forecasts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"), index=True)
    symbol: Mapped[str] = mapped_column(String(32))
    horizon_days: Mapped[int] = mapped_column(Integer)
    up_5: Mapped[float] = mapped_column(Float)
    range_5: Mapped[float] = mapped_column(Float)
    down_5: Mapped[float] = mapped_column(Float)
    beat_index: Mapped[float | None] = mapped_column(Float, nullable=True)
    track_index: Mapped[float | None] = mapped_column(Float, nullable=True)
    lag_index: Mapped[float | None] = mapped_column(Float, nullable=True)
    model: Mapped[str] = mapped_column(String(96))
    sample_size: Mapped[int] = mapped_column(Integer)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    outcome: Mapped[str | None] = mapped_column(String(24), nullable=True)
    brier_score: Mapped[float | None] = mapped_column(Float, nullable=True)


class Portfolio(Base):
    __tablename__ = "paper_portfolios"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    initial_capital: Mapped[float] = mapped_column(Float, default=1_000_000)
    cash: Mapped[float] = mapped_column(Float, default=1_000_000)
    realized_pnl: Mapped[float] = mapped_column(Float, default=0)
    risk_json: Mapped[str] = mapped_column(Text, default="{}")


class Holding(Base):
    __tablename__ = "holdings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("paper_portfolios.id"), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    average_price: Mapped[float] = mapped_column(Float)
    sector: Mapped[str] = mapped_column(String(80), default="Industrials")
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"))


class Transaction(Base):
    __tablename__ = "transactions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("paper_portfolios.id"), index=True)
    investigation_id: Mapped[str] = mapped_column(ForeignKey("investigations.id"), index=True)
    symbol: Mapped[str] = mapped_column(String(32))
    side: Mapped[str] = mapped_column(String(8))
    quantity: Mapped[int] = mapped_column(Integer)
    price: Mapped[float] = mapped_column(Float)
    reasoning: Mapped[str] = mapped_column(Text)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PortfolioMark(Base):
    __tablename__ = "portfolio_marks"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("paper_portfolios.id"), index=True)
    value: Mapped[float] = mapped_column(Float)
    cash: Mapped[float] = mapped_column(Float)
    invested: Mapped[float] = mapped_column(Float)
    reason: Mapped[str] = mapped_column(String(48))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MarketEvent(Base):
    __tablename__ = "market_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    investigation_id: Mapped[str | None] = mapped_column(ForeignKey("investigations.id"), nullable=True)
    event_type: Mapped[str] = mapped_column(String(48))
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
