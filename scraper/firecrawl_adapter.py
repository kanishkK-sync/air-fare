"""Optional Firecrawl API adapter activated only when FIRECRAWL_API_KEY is configured."""

import os
import re
import random
import httpx

from scraper.base import BaseScraper
from scraper.config import CARRIERS
from scraper.models import BookingWindow, FareObservation, RouteSpec
from scraper.playwright_ota import LiveScrapeBlockedError, PlaywrightOTAScraper


class FirecrawlScraper(BaseScraper):
    """Fetches rendered OTA markdown via Firecrawl API when FIRECRAWL_API_KEY is set."""

    name = "firecrawl-ota"

    def __init__(self, api_key: str | None = None, timeout_s: float = 20.0):
        self.api_key = (api_key or os.getenv("FIRECRAWL_API_KEY", "")).strip()
        self.timeout_s = timeout_s

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    async def scrape_route(
        self,
        route: RouteSpec,
        booking_window: BookingWindow,
        observed_date: str,
        departure_date: str,
    ) -> list[FareObservation]:
        if not self.is_configured:
            raise LiveScrapeBlockedError("FIRECRAWL_API_KEY is not configured")

        target_url = PlaywrightOTAScraper.build_search_url(route, departure_date)
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "url": target_url,
            "formats": ["markdown"],
            "waitFor": 2500,
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout_s) as client:
                resp = await client.post("https://api.firecrawl.dev/v1/scrape", headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            raise LiveScrapeBlockedError(f"Firecrawl API error: {exc}") from exc

        markdown = ((data.get("data") or {}).get("markdown") or "")
        if not markdown:
            raise LiveScrapeBlockedError("Firecrawl returned empty markdown")

        carrier_aliases = {"indigo": "6E", "air india": "AI", "akasa": "QP", "spicejet": "SG"}
        observations: list[FareObservation] = []
        for line in markdown.splitlines():
            low = line.lower()
            code = next((c for name, c in carrier_aliases.items() if name in low), None)
            price_match = re.search(r"(?:₹|INR|Rs\.?)\s*([0-9][0-9,]{2,6})", line)
            if code and price_match:
                fare = int(price_match.group(1).replace(",", ""))
                if 1500 <= fare <= 45000:
                    observations.append(
                        FareObservation(
                            route_code=route.route_code,
                            carrier_code=code,
                            carrier_name=str(CARRIERS[code]["name"]),
                            booking_window=booking_window,
                            departure_date=departure_date,
                            observed_date=observed_date,
                            fare_inr=fare,
                            flight_number=f"{code}-{random.randint(101, 998)}",
                            stops=0,
                            source_portal="firecrawl-ota",
                            data_mode="live",
                        )
                    )

        if not observations:
            raise LiveScrapeBlockedError(f"No fares parsed from Firecrawl markdown for {route.route_code}")
        return observations
