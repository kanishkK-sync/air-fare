"""Abstract BaseScraper interface for modular OTA & airline adapters."""

from abc import ABC, abstractmethod
from scraper.models import BookingWindow, FareObservation, RouteSpec


class BaseScraper(ABC):
    """Common contract that all OTA, airline, Firecrawl, and replay scrapers implement."""

    name: str = "base"

    @abstractmethod
    async def scrape_route(
        self,
        route: RouteSpec,
        booking_window: BookingWindow,
        observed_date: str,
        departure_date: str,
    ) -> list[FareObservation]:
        """Fetch economy fare observations for one route and booking window."""
        raise NotImplementedError
