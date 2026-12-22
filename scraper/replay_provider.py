"""Deterministic cached snapshot generator & replay scraper for offline/demo resilience."""

import hashlib
import json
import math
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from scraper.base import BaseScraper
from scraper.config import BOOKING_WINDOWS, CARRIERS, ROUTE_BASKET, SNAPSHOTS_DIR
from scraper.models import BookingWindow, FareObservation, RouteSpec

IST = ZoneInfo("Asia/Kolkata")


def today_ist() -> date:
    return datetime.now(IST).date()


def _deterministic_jitter(seed_key: str, amplitude: float) -> float:
    digest = hashlib.sha256(seed_key.encode("utf-8")).digest()
    unit = int.from_bytes(digest[:4], "big") / 0xFFFFFFFF  # [0, 1]
    return (unit * 2.0 - 1.0) * amplitude


def _generate_fare(
    route: RouteSpec,
    carrier_code: str,
    booking_window: BookingWindow,
    obs_date: date,
    days_ago: int,
) -> int:
    """Compute realistic historical/current fare anchored to route base fares."""
    base_fare = route.base_fare_for_window(booking_window)
    carrier_factor = float(CARRIERS[carrier_code]["fare_factor"])

    # Gentle macro drift from ~100 baseline (45d ago) to ~109 in current peak season
    seasonal_trend = 1.0 + 0.085 * ((45 - days_ago) / 45.0)
    # Weekly wave (Friday-Sunday departure premiums)
    dep_offset = int(BOOKING_WINDOWS[booking_window]["offset_days"])
    dep_date = obs_date + timedelta(days=dep_offset)
    weekend_boost = 0.055 if dep_date.weekday() in (4, 5, 6) else -0.015
    # Smooth macro sine cycle
    cycle = 0.025 * math.sin((45 - days_ago) * 0.35)

    # Realistic festival / capacity surge anomalies in recent 2 days on specific corridors
    surge_multiplier = 1.0
    if days_ago in (0, 1) and route.route_code == "DEL-BOM" and booking_window == "T+1":
        surge_multiplier = 1.38  # >2 sigma urgent corridor crunch
    elif days_ago == 0 and route.route_code == "BLR-COK" and booking_window == "T+7":
        surge_multiplier = 1.34  # >2 sigma holiday coastal demand spike
    elif days_ago == 2 and route.route_code == "PNQ-DEL" and booking_window == "T+7":
        surge_multiplier = 1.29

    jitter = _deterministic_jitter(
        f"{route.route_code}:{carrier_code}:{booking_window}:{obs_date.isoformat()}",
        0.022,
    )
    raw = base_fare * carrier_factor * (seasonal_trend + weekend_boost + cycle + jitter) * surge_multiplier
    return max(1800, int(round(raw / 10.0) * 10))


def build_snapshot_dataset(days: int = 45, end_date: date | None = None) -> list[dict]:
    """Generate 45 days of multi-carrier, multi-window fare snapshots across all 10 routes."""
    anchor = end_date or today_ist()
    records: list[dict] = []
    flight_num_base = {"6E": 210, "AI": 805, "QP": 112, "SG": 415}

    for days_ago in range(days - 1, -1, -1):
        obs_date = anchor - timedelta(days=days_ago)
        obs_str = obs_date.isoformat()
        scraped_at = f"{obs_str}T08:30:00+05:30"

        for r_idx, route in enumerate(ROUTE_BASKET):
            for w_idx, (window_key, win_meta) in enumerate(BOOKING_WINDOWS.items()):
                dep_date = obs_date + timedelta(days=int(win_meta["offset_days"]))
                dep_str = dep_date.isoformat()
                for c_idx, (carrier_code, carrier_meta) in enumerate(CARRIERS.items()):
                    fare = _generate_fare(route, carrier_code, window_key, obs_date, days_ago)
                    f_num = f"{carrier_code}-{flight_num_base[carrier_code] + r_idx * 7 + w_idx * 2 + c_idx}"
                    records.append(
                        {
                            "route_code": route.route_code,
                            "carrier_code": carrier_code,
                            "carrier_name": str(carrier_meta["name"]),
                            "booking_window": window_key,
                            "departure_date": dep_str,
                            "observed_date": obs_str,
                            "fare_inr": fare,
                            "flight_number": f_num,
                            "stops": 0,
                            "source_portal": "snapshot-archive-v1",
                            "data_mode": "replay",
                            "scraped_at": scraped_at,
                        }
                    )
    return records


def ensure_snapshots_on_disk(snapshots_dir: Path = SNAPSHOTS_DIR) -> tuple[Path, Path]:
    """Ensure historical_45d.json and latest_snapshot.json exist and are up to date."""
    snapshots_dir.mkdir(parents=True, exist_ok=True)
    hist_path = snapshots_dir / "historical_45d.json"
    latest_path = snapshots_dir / "latest_snapshot.json"
    anchor_str = today_ist().isoformat()

    needs_refresh = True
    if hist_path.exists() and latest_path.exists():
        try:
            existing = json.loads(latest_path.read_text(encoding="utf-8"))
            if existing.get("observed_date") == anchor_str and existing.get("records"):
                needs_refresh = False
        except (json.JSONDecodeError, OSError):
            needs_refresh = True

    if needs_refresh:
        all_records = build_snapshot_dataset(days=45, end_date=today_ist())
        hist_path.write_text(
            json.dumps({"generated_at": datetime.now(IST).isoformat(), "days": 45, "records": all_records}, indent=2),
            encoding="utf-8",
        )
        latest_records = [r for r in all_records if r["observed_date"] == anchor_str]
        latest_path.write_text(
            json.dumps({"observed_date": anchor_str, "records": latest_records}, indent=2),
            encoding="utf-8",
        )

    return hist_path, latest_path


class ReplaySnapshotScraper(BaseScraper):
    """Loads timestamped cached OTA snapshots from scraper/snapshots/."""

    name = "snapshot-replay"

    def __init__(self, snapshots_dir: Path = SNAPSHOTS_DIR):
        self.snapshots_dir = snapshots_dir
        _, self.latest_path = ensure_snapshots_on_disk(snapshots_dir)
        self._cache: list[dict] | None = None

    def _load_latest(self) -> list[dict]:
        if self._cache is None:
            payload = json.loads(self.latest_path.read_text(encoding="utf-8"))
            self._cache = payload.get("records", [])
        return self._cache

    async def scrape_route(
        self,
        route: RouteSpec,
        booking_window: BookingWindow,
        observed_date: str,
        departure_date: str,
    ) -> list[FareObservation]:
        records = self._load_latest()
        matched = [
            FareObservation(
                route_code=rec["route_code"],
                carrier_code=rec["carrier_code"],
                carrier_name=rec["carrier_name"],
                booking_window=rec["booking_window"],
                departure_date=departure_date,
                observed_date=observed_date,
                fare_inr=int(rec["fare_inr"]),
                flight_number=rec["flight_number"],
                stops=int(rec.get("stops", 0)),
                source_portal=rec["source_portal"],
                data_mode="replay",
            )
            for rec in records
            if rec["route_code"] == route.route_code and rec["booking_window"] == booking_window
        ]
        return matched
