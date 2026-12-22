"""Typed data contracts for airfare scraper observations and batch results."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal

DataMode = Literal["live", "replay"]
BookingWindow = Literal["T+1", "T+7", "T+30"]


@dataclass(frozen=True)
class RouteSpec:
    route_code: str
    origin_code: str
    origin_city: str
    dest_code: str
    dest_city: str
    tier: Literal["tier1", "tier2"]
    basket_weight: float
    distance_km: int
    base_fare_t1: int
    base_fare_t7: int
    base_fare_t30: int

    def base_fare_for_window(self, window: str) -> int:
        if window == "T+1":
            return self.base_fare_t1
        if window == "T+7":
            return self.base_fare_t7
        return self.base_fare_t30


@dataclass(frozen=True)
class FareObservation:
    route_code: str
    carrier_code: str
    carrier_name: str
    booking_window: BookingWindow
    departure_date: str
    observed_date: str
    fare_inr: int
    flight_number: str
    stops: int
    source_portal: str
    data_mode: DataMode
    scraped_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @property
    def source(self) -> str:
        return self.source_portal

    @property
    def is_live(self) -> bool:
        return self.data_mode == "live"


@dataclass
class ScrapeBatchResult:
    mode_requested: DataMode
    mode_executed: DataMode
    source_used: str
    routes_targeted: int
    observations: list[FareObservation]
    fallback_reason: str | None = None
    errors: list[str] = field(default_factory=list)
