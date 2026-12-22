"""APScheduler background runner for periodic automated airfare collection."""

import asyncio
import logging
from apscheduler.schedulers.background import BackgroundScheduler

from backend.config import settings
from backend.database import SessionLocal
from backend.services.seed_and_scrape import execute_scrape_job

logger = logging.getLogger("vayuindex.scheduler")
_scheduler: BackgroundScheduler | None = None


def _run_scheduled_scrape() -> None:
    db = SessionLocal()
    try:
        mode = "live" if settings.scraper_mode == "live" else "replay"
        asyncio.run(execute_scrape_job(db, mode=mode, trigger_type="scheduled"))
    except Exception as exc:
        logger.warning("Scheduled scrape job failed: %s", exc)
    finally:
        db.close()


def start_scheduler() -> BackgroundScheduler:
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        return _scheduler
    _scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
    _scheduler.add_job(
        _run_scheduled_scrape,
        "interval",
        minutes=max(5, settings.scrape_interval_minutes),
        id="vayuindex_periodic_scrape",
        replace_existing=True,
    )
    _scheduler.start()
    return _scheduler


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
        _scheduler = None
