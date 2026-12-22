"""Strict Pydantic v2 request and response schemas for FastAPI."""

from typing import Literal
from pydantic import BaseModel, Field


class VolatileRouteOut(BaseModel):
    route_code: str
    origin_city: str
    dest_city: str
    volatility_score: float
    index_value: float


class SurgingRouteOut(BaseModel):
    route_code: str
    corridor: str
    tier: str
    index_value: float
    median_fare_inr: int
    delta_7d_pct: float
    baseline_pct: float
    is_surging: bool


class IndexSummaryResponse(BaseModel):
    index_date: str
    national_cpi: float
    previous_cpi: float
    delta_24h_pct: float
    delta_7d_pct: float
    delta_mom_pct: float | None
    baseline_pct: float
    most_volatile_route: VolatileRouteOut | None
    top_surging_routes: list[SurgingRouteOut]
    data_mode: Literal["LIVE", "CACHED SNAPSHOT"]
    freshness_status: Literal["LIVE", "CACHED SNAPSHOT"]
    source_portal: str
    last_scrape_at: str
    active_anomalies_count: int
    total_snapshots: int
    base_period: str = "Base = 100.0"


class TimeseriesPointOut(BaseModel):
    date: str
    overall_cpi: float
    t1_cpi: float | None = None
    t7_cpi: float | None = None
    t30_cpi: float | None = None
    selected_cpi: float
    median_fare_inr: int
    volatility_score: float


class TimeseriesResponse(BaseModel):
    route: str
    window: str
    carrier: str
    days: int
    series: list[TimeseriesPointOut]


class RouteComparisonRow(BaseModel):
    route_code: str
    origin_city: str
    dest_city: str
    tier: str
    basket_weight: float
    distance_km: int
    index_value: float
    median_fare_inr: int
    t1_fare_inr: int
    t7_fare_inr: int
    t30_fare_inr: int
    delta_7d_pct: float
    baseline_pct: float
    volatility_score: float
    surge_status: Literal["normal", "elevated", "surge"]
    data_mode: Literal["LIVE", "CACHED SNAPSHOT"]


class CarrierBreakdownRow(BaseModel):
    carrier_code: str
    carrier_name: str
    proxy_weight: float
    index_value: float
    median_fare_inr: int
    delta_7d_pct: float
    baseline_pct: float
    sample_count: int


class RoutesComparisonResponse(BaseModel):
    index_date: str
    window: str
    routes: list[RouteComparisonRow]
    carriers: list[CarrierBreakdownRow]


class AnomalyOut(BaseModel):
    id: int
    alert_date: str
    route_code: str
    booking_window: str
    carrier_code: str | None
    observed_value: float
    rolling_mean_7d: float
    rolling_std_7d: float
    z_score: float
    severity: Literal["medium", "high"]
    reason: str


class AnomaliesResponse(BaseModel):
    total: int
    anomalies: list[AnomalyOut]


class ScrapeTriggerRequest(BaseModel):
    mode: Literal["live", "replay"] = Field(default="replay")


class ScrapeJobOut(BaseModel):
    id: int
    job_uuid: str
    mode: Literal["live", "replay"]
    trigger_type: str
    status: str
    source_used: str
    routes_targeted: int
    snapshots_collected: int
    error_message: str | None = None
    started_at: str
    finished_at: str | None = None
    data_badge: Literal["LIVE", "CACHED SNAPSHOT"]


class ScrapeJobsResponse(BaseModel):
    jobs: list[ScrapeJobOut]


class BacktestPointOut(BaseModel):
    date: str
    vayu_index: float
    dgca_benchmark: float
    spread: float


class BacktestResponse(BaseModel):
    days: int
    source: str
    base_reference: str
    pearson_r: float
    rmse: float
    mae: float
    directional_accuracy: float
    series: list[BacktestPointOut]


class MapCorridorOut(BaseModel):
    route_code: str
    origin_code: str
    origin_city: str
    origin_lat: float
    origin_lng: float
    dest_code: str
    dest_city: str
    dest_lat: float
    dest_lng: float
    tier: str
    basket_weight: float
    median_fare_inr: int
    index_value: float
    delta_7d_pct: float
    volatility_cv: float
    active_surge_count: int
    risk_level: Literal["normal", "elevated", "surge"]


class MapCorridorsResponse(BaseModel):
    index_date: str
    corridors: list[MapCorridorOut]


class CpiImpactRequest(BaseModel):
    airfare_shock_pct: float = Field(ge=-50.0, le=100.0)
    airfare_weight_pct: float = Field(default=0.45, ge=0.05, le=5.0)


class CpiImpactResponse(BaseModel):
    current_airfare_cpi: float
    projected_airfare_cpi: float
    airfare_shock_pct: float
    airfare_weight_pct: float
    transport_cpi_delta_bps: float
    headline_cpi_delta_bps: float


class CopilotAskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)


class CopilotAskResponse(BaseModel):
    answer: str
    engine: Literal["ollama", "deterministic-engine"]
    citations: list[str]

