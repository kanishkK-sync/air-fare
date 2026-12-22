"""Scraper orchestrator & CLI (`python -m scraper.runner --mode replay|live`)."""

import argparse
import asyncio
import os
from datetime import timedelta
from dotenv import load_dotenv

from scraper.config import BOOKING_WINDOWS, ROUTE_BASKET
from scraper.firecrawl_adapter import FirecrawlScraper
from scraper.models import BookingWindow, DataMode, FareObservation, RouteSpec, ScrapeBatchResult
from scraper.playwright_ota import LiveScrapeBlockedError, PlaywrightOTAScraper
from scraper.replay_provider import ReplaySnapshotScraper, ensure_snapshots_on_disk, today_ist
from scraper.serpapi_flights import SerpApiFlightsScraper

load_dotenv()


async def _collect_with_adapter(
    adapter,
    routes: list[RouteSpec],
    windows: list[BookingWindow],
    obs_date,
) -> tuple[list[FareObservation], list[str]]:
    obs_str = obs_date.isoformat()
    collected: list[FareObservation] = []
    errors: list[str] = []
    for route in routes:
        for win in windows:
            dep_str = (obs_date + timedelta(days=int(BOOKING_WINDOWS[win]["offset_days"]))).isoformat()
            try:
                collected.extend(await adapter.scrape_route(route, win, obs_str, dep_str))
            except LiveScrapeBlockedError as exc:
                errors.append(f"{route.route_code}/{win}: {exc}")
                # Stop probing Playwright/Firecrawl early if the first probe fails
                if not collected:
                    return [], errors
    return collected, errors


async def run_scrape_pipeline(
    mode: DataMode = "replay",
    routes: list[RouteSpec] | None = None,
    windows: list[BookingWindow] | None = None,
) -> ScrapeBatchResult:
    """Execute airfare scraping in `live` or `replay` mode with automatic replay fallback."""
    ensure_snapshots_on_disk()
    target_routes = routes or ROUTE_BASKET
    target_windows: list[BookingWindow] = windows or ["T+1", "T+7", "T+30"]
    obs_date = today_ist()
    obs_str = obs_date.isoformat()

    replay_scraper = ReplaySnapshotScraper()
    if mode == "replay":
        observations: list[FareObservation] = []
        for route in target_routes:
            for win in target_windows:
                dep_str = (obs_date + timedelta(days=int(BOOKING_WINDOWS[win]["offset_days"]))).isoformat()
                observations.extend(await replay_scraper.scrape_route(route, win, obs_str, dep_str))
        return ScrapeBatchResult(
            mode_requested="replay",
            mode_executed="replay",
            source_used="snapshot-archive-v1",
            routes_targeted=len(target_routes),
            observations=observations,
        )

    # Live mode priority: 1) SerpAPI Google Flights, 2) Firecrawl, 3) Playwright OTA
    errors: list[str] = []
    serpapi = SerpApiFlightsScraper()
    firecrawl = FirecrawlScraper()
    playwright_ota = PlaywrightOTAScraper()

    max_live_routes = max(1, min(len(target_routes), int(os.getenv("SERPAPI_MAX_ROUTES", "4") or "4")))
    serp_routes = target_routes if routes is not None else target_routes[:max_live_routes]

    candidates = []
    if serpapi.is_configured:
        candidates.append((serpapi, serp_routes))
    else:
        errors.append("SERPAPI_API_KEY not set")

    if firecrawl.is_configured:
        candidates.append((firecrawl, target_routes))
    else:
        errors.append("FIRECRAWL_API_KEY not set")

    candidates.append((playwright_ota, target_routes))

    for adapter, adapter_routes in candidates:
        collected, adapter_errors = await _collect_with_adapter(
            adapter, adapter_routes, target_windows, obs_date
        )
        errors.extend(adapter_errors)
        if collected:
            return ScrapeBatchResult(
                mode_requested="live",
                mode_executed="live",
                source_used=adapter.name,
                routes_targeted=len(adapter_routes),
                observations=collected,
                fallback_reason="; ".join(adapter_errors) if adapter_errors else None,
                errors=errors,
            )

    # Graceful, honest fallback to cached replay snapshots — never fabricate LIVE
    fallback_obs: list[FareObservation] = []
    for route in target_routes:
        for win in target_windows:
            dep_str = (obs_date + timedelta(days=int(BOOKING_WINDOWS[win]["offset_days"]))).isoformat()
            fallback_obs.extend(await replay_scraper.scrape_route(route, win, obs_str, dep_str))

    return ScrapeBatchResult(
        mode_requested="live",
        mode_executed="replay",
        source_used="snapshot-archive-v1 (live fallback)",
        routes_targeted=len(target_routes),
        observations=fallback_obs,
        fallback_reason="; ".join(errors),
        errors=errors,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="VayuIndex automated Indian domestic airfare scraper")
    parser.add_argument("--mode", choices=["live", "replay"], default="replay", help="Scraping execution mode")
    args = parser.parse_args()

    result = asyncio.run(run_scrape_pipeline(mode=args.mode))
    print(
        f"[VayuIndex Scraper] requested={result.mode_requested} executed={result.mode_executed} "
        f"source={result.source_used} routes={result.routes_targeted} observations={len(result.observations)}"
    )
    if result.fallback_reason:
        print(f"[VayuIndex Scraper] fallback_reason={result.fallback_reason}")


if __name__ == "__main__":
    main()
