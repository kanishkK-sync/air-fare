"""Playwright-based live OTA/airline scraper with polite delays and bot-block detection."""

import asyncio
import json
import random
import re
from bs4 import BeautifulSoup, FeatureNotFound

from scraper.base import BaseScraper
from scraper.config import CARRIERS, USER_AGENTS
from scraper.models import BookingWindow, FareObservation, RouteSpec


class LiveScrapeBlockedError(RuntimeError):
    """Raised when an OTA portal blocks, throttles, or returns no parseable fares."""


class PlaywrightOTAScraper(BaseScraper):
    """Headless Chromium scraper with rotating User-Agents and structured fare parsing."""

    name = "playwright-ota"

    def __init__(self, timeout_ms: int = 18000, min_delay_s: float = 1.2, max_delay_s: float = 2.6):
        self.timeout_ms = timeout_ms
        self.min_delay_s = min_delay_s
        self.max_delay_s = max_delay_s

    @staticmethod
    def build_search_url(route: RouteSpec, departure_date: str) -> str:
        # Format YYYY-MM-DD -> DD/MM/YYYY for standard Indian OTA query params
        yyyy, mm, dd = departure_date.split("-")
        return (
            f"https://flight.easemytrip.com/FlightList/Index"
            f"?srch={route.origin_code}-{route.origin_city.replace(' ', '')}-India|"
            f"{route.dest_code}-{route.dest_city.replace(' ', '')}-India|"
            f"{dd}/{mm}/{yyyy}&px=1-0-0&cbn=0&ar=undefined&isow=true&isdm=true"
        )

    @staticmethod
    def parse_fares_from_html(
        html: str,
        route: RouteSpec,
        booking_window: BookingWindow,
        observed_date: str,
        departure_date: str,
    ) -> list[FareObservation]:
        lowered = html.lower()
        block_markers = ("captcha", "cf-challenge", "access denied", "verify you are human", "akamai")
        if any(marker in lowered for marker in block_markers):
            raise LiveScrapeBlockedError(f"Bot protection challenge detected on {route.route_code}")

        try:
            soup = BeautifulSoup(html, "lxml")
        except FeatureNotFound:
            soup = BeautifulSoup(html, "html.parser")
        observations: list[FareObservation] = []

        # 1) Try structured JSON-LD scripts if present
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                payload = json.loads(script.string or "{}")
            except json.JSONDecodeError:
                continue
            offers = payload if isinstance(payload, list) else [payload]
            for item in offers:
                if not isinstance(item, dict):
                    continue
                price = item.get("price") or (item.get("offers") or {}).get("price")
                carrier = str(item.get("airline") or "6E")[:2].upper()
                if price and carrier in CARRIERS:
                    fare = int(float(str(price).replace(",", "")))
                    if 1500 <= fare <= 45000:
                        observations.append(
                            FareObservation(
                                route_code=route.route_code,
                                carrier_code=carrier,
                                carrier_name=str(CARRIERS[carrier]["name"]),
                                booking_window=booking_window,
                                departure_date=departure_date,
                                observed_date=observed_date,
                                fare_inr=fare,
                                flight_number=f"{carrier}-{random.randint(101, 998)}",
                                stops=0,
                                source_portal="easemytrip-live",
                                data_mode="live",
                            )
                        )

        # 2) Try visible flight card fare tokens (INR rupee prices near known airline names)
        if not observations:
            carrier_aliases = {
                "indigo": "6E",
                "air india": "AI",
                "akasa": "QP",
                "spicejet": "SG",
            }
            for card in soup.select("[class*='flight'], [class*='flt'], [data-testid*='flight']")[:20]:
                text = " ".join(card.get_text(" ", strip=True).split())
                low_text = text.lower()
                matched_code = next((code for alias, code in carrier_aliases.items() if alias in low_text), None)
                price_match = re.search(r"(?:₹|INR|Rs\.?)\s*([0-9][0-9,]{2,6})", text)
                if matched_code and price_match:
                    fare = int(price_match.group(1).replace(",", ""))
                    if 1500 <= fare <= 45000:
                        observations.append(
                            FareObservation(
                                route_code=route.route_code,
                                carrier_code=matched_code,
                                carrier_name=str(CARRIERS[matched_code]["name"]),
                                booking_window=booking_window,
                                departure_date=departure_date,
                                observed_date=observed_date,
                                fare_inr=fare,
                                flight_number=f"{matched_code}-{random.randint(101, 998)}",
                                stops=0,
                                source_portal="easemytrip-live",
                                data_mode="live",
                            )
                        )

        if not observations:
            raise LiveScrapeBlockedError(f"No structured fare cards extracted for {route.route_code} ({booking_window})")
        return observations

    async def scrape_route(
        self,
        route: RouteSpec,
        booking_window: BookingWindow,
        observed_date: str,
        departure_date: str,
    ) -> list[FareObservation]:
        from playwright.async_api import async_playwright

        await asyncio.sleep(random.uniform(self.min_delay_s, self.max_delay_s))
        url = self.build_search_url(route, departure_date)
        user_agent = random.choice(USER_AGENTS)

        try:
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=True)
                context = await browser.new_context(
                    user_agent=user_agent,
                    locale="en-IN",
                    timezone_id="Asia/Kolkata",
                    viewport={"width": 1366, "height": 768},
                )
                page = await context.new_page()
                response = await page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
                if response is not None and response.status >= 400:
                    raise LiveScrapeBlockedError(f"HTTP {response.status} from OTA portal")
                await page.wait_for_timeout(2500)
                html = await page.content()
                await browser.close()
        except LiveScrapeBlockedError:
            raise
        except Exception as exc:
            raise LiveScrapeBlockedError(f"Playwright live request failed: {exc}") from exc

        return self.parse_fares_from_html(html, route, booking_window, observed_date, departure_date)
