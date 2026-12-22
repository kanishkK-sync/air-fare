"""Live Google Flights ingestion adapter via SerpAPI (`engine=google_flights`)."""

import os
import re
import httpx

from scraper.base import BaseScraper
from scraper.config import CARRIERS
from scraper.models import BookingWindow, FareObservation, RouteSpec
from scraper.playwright_ota import LiveScrapeBlockedError

CARRIER_NAME_ALIASES: dict[str, str] = {
    "indigo": "6E",
    "air india": "AI",
    "air india express": "AI",
    "akasa": "QP",
    "akasa air": "QP",
    "spicejet": "SG",
}


class SerpApiFlightsScraper(BaseScraper):
    """Fetches real INR economy airfares from Google Flights via SerpAPI."""

    name = "serpapi-google-flights"
    endpoint = "https://serpapi.com/search.json"

    def __init__(self, api_key: str | None = None, timeout_s: float = 20.0):
        self.api_key = (api_key if api_key is not None else os.getenv("SERPAPI_API_KEY", "")).strip()
        self.timeout_s = timeout_s

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    @staticmethod
    def _extract_carrier_code(leg: dict) -> str | None:
        flight_num = str(leg.get("flight_number") or "").strip().upper()
        prefix_match = re.match(r"^([A-Z0-9]{2})\b", flight_num)
        if prefix_match and prefix_match.group(1) in CARRIERS:
            return prefix_match.group(1)

        airline_low = str(leg.get("airline") or "").strip().lower()
        for alias, code in CARRIER_NAME_ALIASES.items():
            if alias in airline_low:
                return code
        return None

    @classmethod
    def parse_response(
        cls,
        payload: dict,
        route: RouteSpec,
        booking_window: BookingWindow,
        observed_date: str,
        departure_date: str,
    ) -> list[FareObservation]:
        if payload.get("error"):
            raise LiveScrapeBlockedError(f"SerpAPI error for {route.route_code}: {payload['error']}")

        itineraries = [
            *(payload.get("best_flights") or []),
            *(payload.get("other_flights") or []),
        ]

        observations: list[FareObservation] = []
        seen_carriers: set[str] = set()

        for item in itineraries:
            if not isinstance(item, dict):
                continue
            price_raw = item.get("price")
            if price_raw is None:
                continue
            try:
                fare_inr = int(round(float(str(price_raw).replace(",", ""))))
            except ValueError:
                continue
            if not (1200 <= fare_inr <= 75000):
                continue

            legs = item.get("flights") or []
            if not legs or not isinstance(legs[0], dict):
                continue

            carrier_code = cls._extract_carrier_code(legs[0])
            if not carrier_code or carrier_code in seen_carriers:
                continue

            seen_carriers.add(carrier_code)
            raw_flight = str(legs[0].get("flight_number") or f"{carrier_code}-100").replace(" ", "-")
            stops = max(0, len(legs) - 1)

            observations.append(
                FareObservation(
                    route_code=route.route_code,
                    carrier_code=carrier_code,
                    carrier_name=str(CARRIERS[carrier_code]["name"]),
                    booking_window=booking_window,
                    departure_date=departure_date,
                    observed_date=observed_date,
                    fare_inr=fare_inr,
                    flight_number=raw_flight[:16],
                    stops=stops,
                    source_portal=cls.name,
                    data_mode="live",
                )
            )

        return observations

    async def scrape_route(
        self,
        route: RouteSpec,
        booking_window: BookingWindow,
        observed_date: str,
        departure_date: str,
    ) -> list[FareObservation]:
        if not self.is_configured:
            raise LiveScrapeBlockedError("SERPAPI_API_KEY is not configured")

        params = {
            "engine": "google_flights",
            "departure_id": route.origin_code,
            "arrival_id": route.dest_code,
            "outbound_date": departure_date,
            "type": "2",
            "currency": "INR",
            "hl": "en",
            "gl": "in",
            "api_key": self.api_key,
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout_s) as client:
                resp = await client.get(self.endpoint, params=params)
                resp.raise_for_status()
                payload = resp.json()
        except Exception as exc:
            raise LiveScrapeBlockedError(f"SerpAPI request failed for {route.route_code}: {exc}") from exc

        observations = self.parse_response(payload, route, booking_window, observed_date, departure_date)
        if not observations:
            raise LiveScrapeBlockedError(
                f"SerpAPI returned no matching Indian carrier fares for {route.route_code} ({booking_window})"
            )
        return observations
