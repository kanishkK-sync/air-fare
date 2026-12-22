"""SQLAlchemy ORM models for VayuIndex."""

from datetime import datetime, timezone
from sqlalchemy import (
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Route(Base):
    __tablename__ = "routes"
    __table_args__ = (
        CheckConstraint("tier IN ('tier1', 'tier2')", name="ck_routes_tier"),
        CheckConstraint("basket_weight > 0 AND basket_weight <= 1", name="ck_routes_weight"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    origin_code: Mapped[str] = mapped_column(String(8), nullable=False)
    origin_city: Mapped[str] = mapped_column(String(64), nullable=False)
    dest_code: Mapped[str] = mapped_column(String(8), nullable=False)
    dest_city: Mapped[str] = mapped_column(String(64), nullable=False)
    tier: Mapped[str] = mapped_column(String(16), nullable=False)
    basket_weight: Mapped[float] = mapped_column(Float, nullable=False)
    distance_km: Mapped[int] = mapped_column(Integer, nullable=False)
    base_fare_t1: Mapped[int] = mapped_column(Integer, nullable=False)
    base_fare_t7: Mapped[int] = mapped_column(Integer, nullable=False)
    base_fare_t30: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[str] = mapped_column(String(64), default=utc_now_iso, nullable=False)

    snapshots: Mapped[list["PriceSnapshot"]] = relationship(back_populates="route", cascade="all, delete-orphan")


class ScrapeJob(Base):
    __tablename__ = "scrape_jobs"
    __table_args__ = (
        CheckConstraint("mode IN ('live', 'replay')", name="ck_jobs_mode"),
        CheckConstraint("trigger_type IN ('manual', 'scheduled', 'seed')", name="ck_jobs_trigger"),
        CheckConstraint("status IN ('queued', 'running', 'completed', 'partial', 'failed')", name="ck_jobs_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_uuid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    source_used: Mapped[str] = mapped_column(String(128), nullable=False)
    routes_targeted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    snapshots_collected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[str] = mapped_column(String(64), default=utc_now_iso, nullable=False)
    finished_at: Mapped[str | None] = mapped_column(String(64), nullable=True)


class PriceSnapshot(Base):
    __tablename__ = "price_snapshots"
    __table_args__ = (
        CheckConstraint("carrier_code IN ('6E', 'AI', 'QP', 'SG')", name="ck_snapshots_carrier"),
        CheckConstraint("booking_window IN ('T+1', 'T+7', 'T+30')", name="ck_snapshots_window"),
        CheckConstraint("data_mode IN ('live', 'replay')", name="ck_snapshots_mode"),
        CheckConstraint("fare_inr > 0", name="ck_snapshots_fare"),
        Index("idx_snapshots_route_date_win", "route_id", "observed_date", "booking_window"),
        Index("idx_snapshots_carrier_date", "carrier_code", "observed_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_id: Mapped[int] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"), nullable=False)
    scrape_job_id: Mapped[int | None] = mapped_column(ForeignKey("scrape_jobs.id", ondelete="SET NULL"), nullable=True)
    carrier_code: Mapped[str] = mapped_column(String(8), nullable=False)
    carrier_name: Mapped[str] = mapped_column(String(64), nullable=False)
    booking_window: Mapped[str] = mapped_column(String(8), nullable=False)
    departure_date: Mapped[str] = mapped_column(String(16), nullable=False)
    observed_date: Mapped[str] = mapped_column(String(16), nullable=False)
    fare_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    flight_number: Mapped[str] = mapped_column(String(16), nullable=False)
    stops: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    source_portal: Mapped[str] = mapped_column(String(64), nullable=False)
    data_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    scraped_at: Mapped[str] = mapped_column(String(64), default=utc_now_iso, nullable=False)

    route: Mapped[Route] = relationship(back_populates="snapshots")


class CpiIndexDaily(Base):
    __tablename__ = "cpi_index_daily"
    __table_args__ = (
        CheckConstraint("scope_type IN ('national', 'route', 'carrier', 'window')", name="ck_cpi_scope"),
        CheckConstraint("booking_window IN ('ALL', 'T+1', 'T+7', 'T+30')", name="ck_cpi_window"),
        CheckConstraint("data_mode IN ('live', 'replay')", name="ck_cpi_mode"),
        UniqueConstraint("index_date", "scope_type", "scope_key", "booking_window", name="uq_cpi_daily_key"),
        Index("idx_cpi_daily_lookup", "scope_type", "scope_key", "booking_window", "index_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    index_date: Mapped[str] = mapped_column(String(16), nullable=False)
    scope_type: Mapped[str] = mapped_column(String(16), nullable=False)
    scope_key: Mapped[str] = mapped_column(String(32), nullable=False)
    booking_window: Mapped[str] = mapped_column(String(8), nullable=False)
    index_value: Mapped[float] = mapped_column(Float, nullable=False)
    median_fare_inr: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    mom_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    baseline_pct: Mapped[float] = mapped_column(Float, nullable=False)
    volatility_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    sample_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    data_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    computed_at: Mapped[str] = mapped_column(String(64), default=utc_now_iso, nullable=False)


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint("booking_window IN ('ALL', 'T+1', 'T+7', 'T+30')", name="ck_alerts_window"),
        CheckConstraint("severity IN ('medium', 'high')", name="ck_alerts_severity"),
        Index("idx_alerts_date_sev", "alert_date", "severity"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_date: Mapped[str] = mapped_column(String(16), nullable=False)
    route_code: Mapped[str] = mapped_column(String(16), nullable=False)
    booking_window: Mapped[str] = mapped_column(String(8), nullable=False)
    carrier_code: Mapped[str | None] = mapped_column(String(8), nullable=True)
    observed_value: Mapped[float] = mapped_column(Float, nullable=False)
    rolling_mean_7d: Mapped[float] = mapped_column(Float, nullable=False)
    rolling_std_7d: Mapped[float] = mapped_column(Float, nullable=False)
    z_score: Mapped[float] = mapped_column(Float, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    is_acknowledged: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[str] = mapped_column(String(64), default=utc_now_iso, nullable=False)
