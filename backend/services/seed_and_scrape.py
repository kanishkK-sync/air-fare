"""Database seeding and scrape job orchestration."""

import json
import uuid
from datetime import datetime, timezone
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from backend.models import PriceSnapshot, Route, ScrapeJob
from backend.services.cpi_engine import recompute_all_cpi
from scraper.config import ROUTE_BASKET, SNAPSHOTS_DIR
from scraper.models import DataMode
from scraper.replay_provider import ensure_snapshots_on_disk
from scraper.runner import run_scrape_pipeline


def seed_routes_if_empty(db: Session) -> dict[str, Route]:
    """Ensure the 10-route Indian domestic aviation basket exists in the database."""
    existing = db.scalars(select(Route)).all()
    by_code = {r.route_code: r for r in existing}
    created = False

    for spec in ROUTE_BASKET:
        if spec.route_code not in by_code:
            row = Route(
                route_code=spec.route_code,
                origin_code=spec.origin_code,
                origin_city=spec.origin_city,
                dest_code=spec.dest_code,
                dest_city=spec.dest_city,
                tier=spec.tier,
                basket_weight=spec.basket_weight,
                distance_km=spec.distance_km,
                base_fare_t1=spec.base_fare_t1,
                base_fare_t7=spec.base_fare_t7,
                base_fare_t30=spec.base_fare_t30,
                is_active=1,
            )
            db.add(row)
            by_code[spec.route_code] = row
            created = True

    if created:
        db.commit()
        for r in by_code.values():
            db.refresh(r)
    return by_code


def seed_historical_snapshots_if_empty(db: Session) -> bool:
    """Load 45-day historical baseline snapshots on initial empty DB boot."""
    route_map = seed_routes_if_empty(db)
    count = db.scalar(select(func.count(PriceSnapshot.id))) or 0
    if count > 0:
        return False

    hist_path, _ = ensure_snapshots_on_disk(SNAPSHOTS_DIR)
    payload = json.loads(hist_path.read_text(encoding="utf-8"))
    records = payload.get("records", [])

    job = ScrapeJob(
        job_uuid=f"seed-{uuid.uuid4().hex[:10]}",
        mode="replay",
        trigger_type="seed",
        status="completed",
        source_used="snapshot-archive-v1 (45d baseline)",
        routes_targeted=len(route_map),
        snapshots_collected=len(records),
        finished_at=datetime.now(timezone.utc).isoformat(),
    )
    db.add(job)
    db.flush()

    snapshot_rows = [
        PriceSnapshot(
            route_id=route_map[rec["route_code"]].id,
            scrape_job_id=job.id,
            carrier_code=rec["carrier_code"],
            carrier_name=rec["carrier_name"],
            booking_window=rec["booking_window"],
            departure_date=rec["departure_date"],
            observed_date=rec["observed_date"],
            fare_inr=int(rec["fare_inr"]),
            flight_number=rec["flight_number"],
            stops=int(rec.get("stops", 0)),
            source_portal=rec["source_portal"],
            data_mode=rec["data_mode"],
            scraped_at=rec["scraped_at"],
        )
        for rec in records
        if rec["route_code"] in route_map
    ]
    db.add_all(snapshot_rows)
    db.commit()

    recompute_all_cpi(db)
    return True


async def execute_scrape_job(
    db: Session,
    mode: DataMode = "replay",
    trigger_type: str = "manual",
) -> ScrapeJob:
    """Run the modular scraper, persist fresh snapshots, and recompute CPI."""
    route_map = seed_routes_if_empty(db)
    job = ScrapeJob(
        job_uuid=f"job-{uuid.uuid4().hex[:10]}",
        mode=mode,
        trigger_type=trigger_type,
        status="running",
        source_used="initializing",
        routes_targeted=len(route_map),
        snapshots_collected=0,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    try:
        batch = await run_scrape_pipeline(mode=mode)
        if not batch.observations:
            job.status = "failed"
            job.source_used = batch.source_used
            job.error_message = batch.fallback_reason or "No observations collected"
            job.finished_at = datetime.now(timezone.utc).isoformat()
            db.commit()
            db.refresh(job)
            return job

        # Replace same-day observations for scraped routes to keep daily scrapes idempotent
        obs_pairs = {
            (o.observed_date, route_map[o.route_code].id)
            for o in batch.observations
            if o.route_code in route_map
        }
        for obs_d, r_id in obs_pairs:
            db.execute(
                delete(PriceSnapshot).where(
                    PriceSnapshot.observed_date == obs_d,
                    PriceSnapshot.route_id == r_id,
                )
            )

        new_rows = [
            PriceSnapshot(
                route_id=route_map[o.route_code].id,
                scrape_job_id=job.id,
                carrier_code=o.carrier_code,
                carrier_name=o.carrier_name,
                booking_window=o.booking_window,
                departure_date=o.departure_date,
                observed_date=o.observed_date,
                fare_inr=o.fare_inr,
                flight_number=o.flight_number,
                stops=o.stops,
                source_portal=o.source_portal,
                data_mode=o.data_mode,
                scraped_at=o.scraped_at,
            )
            for o in batch.observations
            if o.route_code in route_map
        ]
        db.add_all(new_rows)

        job.mode = batch.mode_executed
        job.status = "partial" if (batch.mode_requested == "live" and batch.mode_executed == "replay") else "completed"
        job.source_used = batch.source_used
        job.snapshots_collected = len(new_rows)
        job.error_message = batch.fallback_reason
        job.finished_at = datetime.now(timezone.utc).isoformat()
        db.commit()

        recompute_all_cpi(db)
        db.refresh(job)
        return job
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)
        job.finished_at = datetime.now(timezone.utc).isoformat()
        db.commit()
        db.refresh(job)
        return job
