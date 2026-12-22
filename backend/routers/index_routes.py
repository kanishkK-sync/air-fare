"""REST API endpoints for VayuIndex CPI analytics, scraping, and MOSPI export."""

import csv
import io
import secrets
from collections import defaultdict
from statistics import median
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db
from backend.models import Alert, CpiIndexDaily, PriceSnapshot, Route, ScrapeJob
from backend.schemas import (
    AnomaliesResponse,
    AnomalyOut,
    BacktestResponse,
    CarrierBreakdownRow,
    CopilotAskRequest,
    CopilotAskResponse,
    CpiImpactRequest,
    CpiImpactResponse,
    IndexSummaryResponse,
    MapCorridorsResponse,
    RouteComparisonRow,
    RoutesComparisonResponse,
    ScrapeJobOut,
    ScrapeJobsResponse,
    ScrapeTriggerRequest,
    SurgingRouteOut,
    TimeseriesPointOut,
    TimeseriesResponse,
    VolatileRouteOut,
)
from backend.services.briefing_copilot import ask_briefing_copilot
from backend.services.cpi_engine import _carrier_base_fare
from backend.services.pdf_briefing import generate_mospi_briefing_pdf
from backend.services.seed_and_scrape import execute_scrape_job
from backend.services.validation_engine import (
    get_corridor_map_data,
    run_dgca_backtest,
    simulate_mospi_cpi_impact,
)
from scraper.config import CARRIERS

router = APIRouter(prefix="/api", tags=["vayuindex"])


def _normalize_window(window: str) -> str:
    normalized = window.strip().upper().replace(" ", "+")
    if normalized not in {"ALL", "T+1", "T+7", "T+30"}:
        raise HTTPException(status_code=422, detail="window must be one of ALL, T+1, T+7, T+30")
    return normalized


def _badge_for_mode(mode: str) -> str:
    return "LIVE" if mode == "live" else "CACHED SNAPSHOT"


def _pct_delta(curr: float, prev: float | None) -> float:
    if prev is None or prev <= 0:
        return 0.0
    return round(((curr / prev) - 1.0) * 100.0, 2)


@router.get("/index/summary", response_model=IndexSummaryResponse)
def get_index_summary(db: Session = Depends(get_db)) -> IndexSummaryResponse:
    nat_rows = db.scalars(
        select(CpiIndexDaily)
        .where(
            CpiIndexDaily.scope_type == "national",
            CpiIndexDaily.scope_key == "NATIONAL",
            CpiIndexDaily.booking_window == "ALL",
        )
        .order_by(CpiIndexDaily.index_date.asc())
    ).all()

    if not nat_rows:
        raise HTTPException(status_code=404, detail="No CPI index data available yet")

    latest = nat_rows[-1]
    prev_1d = nat_rows[-2] if len(nat_rows) >= 2 else latest
    prev_7d = nat_rows[-8] if len(nat_rows) >= 8 else nat_rows[0]

    routes = db.scalars(select(Route).where(Route.is_active == 1)).all()
    route_meta = {r.route_code: r for r in routes}

    latest_route_rows = db.scalars(
        select(CpiIndexDaily).where(
            CpiIndexDaily.index_date == latest.index_date,
            CpiIndexDaily.scope_type == "route",
            CpiIndexDaily.booking_window == "ALL",
        )
    ).all()

    prev_7d_route_rows = db.scalars(
        select(CpiIndexDaily).where(
            CpiIndexDaily.index_date == prev_7d.index_date,
            CpiIndexDaily.scope_type == "route",
            CpiIndexDaily.booking_window == "ALL",
        )
    ).all()
    prev_7d_by_route = {r.scope_key: r.index_value for r in prev_7d_route_rows}

    most_volatile: VolatileRouteOut | None = None
    if latest_route_rows:
        top_vol = max(latest_route_rows, key=lambda r: r.volatility_score)
        meta = route_meta.get(top_vol.scope_key)
        most_volatile = VolatileRouteOut(
            route_code=top_vol.scope_key,
            origin_city=meta.origin_city if meta else top_vol.scope_key[:3],
            dest_city=meta.dest_city if meta else top_vol.scope_key[4:],
            volatility_score=round(top_vol.volatility_score, 2),
            index_value=round(top_vol.index_value, 2),
        )

    latest_alerts = db.scalars(
        select(Alert).where(Alert.alert_date == latest.index_date)
    ).all()
    surging_codes = {a.route_code for a in latest_alerts}

    surging_candidates: list[SurgingRouteOut] = []
    for row in latest_route_rows:
        meta = route_meta.get(row.scope_key)
        d7 = _pct_delta(row.index_value, prev_7d_by_route.get(row.scope_key))
        surging_candidates.append(
            SurgingRouteOut(
                route_code=row.scope_key,
                corridor=f"{meta.origin_city} → {meta.dest_city}" if meta else row.scope_key,
                tier=meta.tier if meta else "tier1",
                index_value=round(row.index_value, 2),
                median_fare_inr=row.median_fare_inr,
                delta_7d_pct=d7,
                baseline_pct=round(row.baseline_pct, 2),
                is_surging=row.scope_key in surging_codes or d7 >= 8.0,
            )
        )
    surging_candidates.sort(key=lambda x: (x.is_surging, x.delta_7d_pct, x.index_value), reverse=True)

    latest_job = db.scalar(select(ScrapeJob).order_by(desc(ScrapeJob.id)).limit(1))
    total_snapshots = db.scalar(select(func.count(PriceSnapshot.id))) or 0
    active_anomalies = db.scalar(select(func.count(Alert.id)).where(Alert.is_acknowledged == 0)) or 0

    return IndexSummaryResponse(
        index_date=latest.index_date,
        national_cpi=round(latest.index_value, 2),
        previous_cpi=round(prev_1d.index_value, 2),
        delta_24h_pct=_pct_delta(latest.index_value, prev_1d.index_value),
        delta_7d_pct=_pct_delta(latest.index_value, prev_7d.index_value),
        delta_mom_pct=latest.mom_pct,
        baseline_pct=round(latest.baseline_pct, 2),
        most_volatile_route=most_volatile,
        top_surging_routes=surging_candidates[:3],
        data_mode=_badge_for_mode(latest.data_mode),
        freshness_status=_badge_for_mode(latest.data_mode),
        source_portal=latest_job.source_used if latest_job else "snapshot-archive-v1",
        last_scrape_at=(latest_job.finished_at or latest_job.started_at) if latest_job else latest.computed_at,
        active_anomalies_count=int(active_anomalies),
        total_snapshots=int(total_snapshots),
    )


@router.get("/index/timeseries", response_model=TimeseriesResponse)
def get_index_timeseries(
    route: str = Query(default="NATIONAL", description="Route code (e.g. DEL-BOM) or NATIONAL"),
    window: str = Query(default="ALL"),
    carrier: str = Query(default="ALL", pattern="^(ALL|6E|AI|QP|SG)$"),
    days: int = Query(default=30, ge=7, le=90),
    db: Session = Depends(get_db),
) -> TimeseriesResponse:
    window = _normalize_window(window)
    route_key = route.upper().strip()

    # If a specific carrier is selected, compute carrier-filtered series directly from snapshots
    if carrier != "ALL":
        q = select(PriceSnapshot).where(PriceSnapshot.carrier_code == carrier)
        route_obj: Route | None = None
        if route_key != "NATIONAL":
            route_obj = db.scalar(select(Route).where(Route.route_code == route_key))
            if not route_obj:
                raise HTTPException(status_code=404, detail=f"Unknown route {route_key}")
            q = q.where(PriceSnapshot.route_id == route_obj.id)
        snaps = db.scalars(q.order_by(PriceSnapshot.observed_date.asc())).all()
        routes_map = {r.id: r for r in db.scalars(select(Route)).all()}

        by_date_win: dict[str, dict[str, list[tuple[float, int, float]]]] = defaultdict(lambda: defaultdict(list))
        for s in snaps:
            r_obj = routes_map.get(s.route_id)
            if not r_obj:
                continue
            base = _carrier_base_fare(r_obj, s.booking_window, carrier)
            rel_idx = 100.0 * (s.fare_inr / base)
            by_date_win[s.observed_date][s.booking_window].append((rel_idx, s.fare_inr, r_obj.basket_weight))

        sorted_dates = sorted(by_date_win.keys())[-days:]
        series: list[TimeseriesPointOut] = []
        rolling_overall: list[float] = []
        for d in sorted_dates:
            win_map = by_date_win[d]
            win_idx: dict[str, float] = {}
            all_fares: list[int] = []
            for w_key, items in win_map.items():
                w_sum = sum(w for _, _, w in items) or 1.0
                win_idx[w_key] = round(sum((w / w_sum) * idx for idx, _, w in items), 2)
                all_fares.extend(f for _, f, _ in items)

            ov_weights = {"T+1": 0.20, "T+7": 0.45, "T+30": 0.35}
            avail = [(win_idx[wk], ov_weights[wk]) for wk in win_idx]
            ov_w_sum = sum(w for _, w in avail) or 1.0
            overall = round(sum((w / ov_w_sum) * v for v, w in avail), 2)
            rolling_overall.append(overall)
            recent = rolling_overall[-7:]
            mean_r = sum(recent) / len(recent)
            vol = round(((sum((x - mean_r) ** 2 for x in recent) / len(recent)) ** 0.5 / mean_r) * 100.0, 2) if len(recent) > 1 and mean_r > 0 else 0.0
            selected_val = overall if window == "ALL" else win_idx.get(window, overall)
            med_f = int(round(median(all_fares))) if all_fares else 0
            series.append(
                TimeseriesPointOut(
                    date=d,
                    overall_cpi=overall,
                    t1_cpi=win_idx.get("T+1"),
                    t7_cpi=win_idx.get("T+7"),
                    t30_cpi=win_idx.get("T+30"),
                    selected_cpi=selected_val,
                    median_fare_inr=med_f,
                    volatility_score=vol,
                )
            )
        return TimeseriesResponse(route=route_key, window=window, carrier=carrier, days=days, series=series)

    scope_type = "national" if route_key == "NATIONAL" else "route"
    rows = db.scalars(
        select(CpiIndexDaily)
        .where(
            CpiIndexDaily.scope_type == scope_type,
            CpiIndexDaily.scope_key == route_key,
        )
        .order_by(CpiIndexDaily.index_date.asc())
    ).all()

    if not rows:
        raise HTTPException(status_code=404, detail=f"No timeseries found for route={route_key}")

    by_date: dict[str, dict[str, CpiIndexDaily]] = defaultdict(dict)
    for row in rows:
        by_date[row.index_date][row.booking_window] = row

    sorted_dates = sorted(by_date.keys())[-days:]
    series = []
    for d in sorted_dates:
        w_map = by_date[d]
        all_row = w_map.get("ALL")
        sel_row = w_map.get(window) or all_row
        if not all_row or not sel_row:
            continue
        series.append(
            TimeseriesPointOut(
                date=d,
                overall_cpi=round(all_row.index_value, 2),
                t1_cpi=round(w_map["T+1"].index_value, 2) if "T+1" in w_map else None,
                t7_cpi=round(w_map["T+7"].index_value, 2) if "T+7" in w_map else None,
                t30_cpi=round(w_map["T+30"].index_value, 2) if "T+30" in w_map else None,
                selected_cpi=round(sel_row.index_value, 2),
                median_fare_inr=sel_row.median_fare_inr,
                volatility_score=round(sel_row.volatility_score, 2),
            )
        )

    return TimeseriesResponse(route=route_key, window=window, carrier=carrier, days=days, series=series)


@router.get("/routes/comparison", response_model=RoutesComparisonResponse)
def get_routes_comparison(
    window: str = Query(default="ALL"),
    carrier: str = Query(default="ALL", pattern="^(ALL|6E|AI|QP|SG)$"),
    search: str = Query(default="", max_length=64),
    db: Session = Depends(get_db),
) -> RoutesComparisonResponse:
    window = _normalize_window(window)
    latest_date = db.scalar(select(func.max(CpiIndexDaily.index_date)))
    if not latest_date:
        raise HTTPException(status_code=404, detail="No computed CPI data")

    all_dates = db.scalars(
        select(CpiIndexDaily.index_date)
        .where(CpiIndexDaily.scope_type == "national", CpiIndexDaily.booking_window == "ALL")
        .order_by(CpiIndexDaily.index_date.asc())
    ).all()
    prev_7d_date = all_dates[-8] if len(all_dates) >= 8 else all_dates[0]

    routes = db.scalars(select(Route).where(Route.is_active == 1).order_by(Route.basket_weight.desc())).all()
    latest_route_cpi = db.scalars(
        select(CpiIndexDaily).where(
            CpiIndexDaily.index_date == latest_date,
            CpiIndexDaily.scope_type == "route",
        )
    ).all()
    prev_route_cpi = db.scalars(
        select(CpiIndexDaily).where(
            CpiIndexDaily.index_date == prev_7d_date,
            CpiIndexDaily.scope_type == "route",
            CpiIndexDaily.booking_window == window,
        )
    ).all()
    prev_map = {r.scope_key: r.index_value for r in prev_route_cpi}

    cpi_lookup: dict[tuple[str, str], CpiIndexDaily] = {
        (r.scope_key, r.booking_window): r for r in latest_route_cpi
    }

    # Latest snapshots for per-window median fares (and optional carrier filter)
    snap_q = select(PriceSnapshot).where(PriceSnapshot.observed_date == latest_date)
    if carrier != "ALL":
        snap_q = snap_q.where(PriceSnapshot.carrier_code == carrier)
    latest_snaps = db.scalars(snap_q).all()

    fares_by_rw: dict[tuple[int, str], list[int]] = defaultdict(list)
    for s in latest_snaps:
        fares_by_rw[(s.route_id, s.booking_window)].append(s.fare_inr)

    active_alerts = db.scalars(select(Alert).where(Alert.alert_date == latest_date)).all()
    alert_routes = {a.route_code for a in active_alerts}

    q_str = search.strip().lower()
    route_rows: list[RouteComparisonRow] = []
    for r in routes:
        if q_str and not (
            q_str in r.route_code.lower()
            or q_str in r.origin_city.lower()
            or q_str in r.dest_city.lower()
        ):
            continue

        row_cpi = cpi_lookup.get((r.route_code, window)) or cpi_lookup.get((r.route_code, "ALL"))
        if not row_cpi:
            continue

        t1_list = fares_by_rw.get((r.id, "T+1"), [])
        t7_list = fares_by_rw.get((r.id, "T+7"), [])
        t30_list = fares_by_rw.get((r.id, "T+30"), [])
        all_list = t1_list + t7_list + t30_list

        t1_fare = int(round(median(t1_list))) if t1_list else r.base_fare_t1
        t7_fare = int(round(median(t7_list))) if t7_list else r.base_fare_t7
        t30_fare = int(round(median(t30_list))) if t30_list else r.base_fare_t30
        med_fare = int(round(median(all_list))) if all_list else row_cpi.median_fare_inr

        idx_val = row_cpi.index_value
        if carrier != "ALL" and all_list:
            # Compute carrier-specific route index for selected window
            target_wins = ["T+1", "T+7", "T+30"] if window == "ALL" else [window]
            win_pairs = []
            for wk in target_wins:
                f_list = fares_by_rw.get((r.id, wk), [])
                if f_list:
                    c_base = _carrier_base_fare(r, wk, carrier)
                    win_pairs.append(100.0 * (median(f_list) / c_base))
            if win_pairs:
                idx_val = round(sum(win_pairs) / len(win_pairs), 2)

        d7 = _pct_delta(idx_val, prev_map.get(r.route_code))
        surge_status = "surge" if (r.route_code in alert_routes or idx_val >= 125.0) else (
            "elevated" if idx_val >= 112.0 else "normal"
        )

        route_rows.append(
            RouteComparisonRow(
                route_code=r.route_code,
                origin_city=r.origin_city,
                dest_city=r.dest_city,
                tier=r.tier,
                basket_weight=r.basket_weight,
                distance_km=r.distance_km,
                index_value=round(idx_val, 2),
                median_fare_inr=med_fare,
                t1_fare_inr=t1_fare,
                t7_fare_inr=t7_fare,
                t30_fare_inr=t30_fare,
                delta_7d_pct=d7,
                baseline_pct=round(idx_val - 100.0, 2),
                volatility_score=round(row_cpi.volatility_score, 2),
                surge_status=surge_status,
                data_mode=_badge_for_mode(row_cpi.data_mode),
            )
        )

    # Carrier-level breakdown
    latest_carrier_cpi = db.scalars(
        select(CpiIndexDaily).where(
            CpiIndexDaily.index_date == latest_date,
            CpiIndexDaily.scope_type == "carrier",
            CpiIndexDaily.booking_window == "ALL",
        )
    ).all()
    prev_carrier_cpi = db.scalars(
        select(CpiIndexDaily).where(
            CpiIndexDaily.index_date == prev_7d_date,
            CpiIndexDaily.scope_type == "carrier",
            CpiIndexDaily.booking_window == "ALL",
        )
    ).all()
    prev_carrier_map = {c.scope_key: c.index_value for c in prev_carrier_cpi}

    carrier_rows: list[CarrierBreakdownRow] = []
    for c_row in latest_carrier_cpi:
        meta = CARRIERS.get(c_row.scope_key, {"name": c_row.scope_key, "weight": 0.25})
        carrier_rows.append(
            CarrierBreakdownRow(
                carrier_code=c_row.scope_key,
                carrier_name=str(meta["name"]),
                proxy_weight=float(meta["weight"]),
                index_value=round(c_row.index_value, 2),
                median_fare_inr=c_row.median_fare_inr,
                delta_7d_pct=_pct_delta(c_row.index_value, prev_carrier_map.get(c_row.scope_key)),
                baseline_pct=round(c_row.baseline_pct, 2),
                sample_count=c_row.sample_count,
            )
        )
    carrier_rows.sort(key=lambda x: x.proxy_weight, reverse=True)

    return RoutesComparisonResponse(
        index_date=latest_date,
        window=window,
        routes=route_rows,
        carriers=carrier_rows,
    )


@router.get("/anomalies", response_model=AnomaliesResponse)
def get_anomalies(
    limit: int = Query(default=25, ge=1, le=100),
    severity: str = Query(default="all", pattern="^(all|medium|high)$"),
    db: Session = Depends(get_db),
) -> AnomaliesResponse:
    q = select(Alert)
    if severity != "all":
        q = q.where(Alert.severity == severity)
    rows = db.scalars(q.order_by(desc(Alert.alert_date), desc(Alert.z_score)).limit(limit)).all()
    items = [
        AnomalyOut(
            id=a.id,
            alert_date=a.alert_date,
            route_code=a.route_code,
            booking_window=a.booking_window,
            carrier_code=a.carrier_code,
            observed_value=a.observed_value,
            rolling_mean_7d=a.rolling_mean_7d,
            rolling_std_7d=a.rolling_std_7d,
            z_score=a.z_score,
            severity=a.severity,
            reason=a.reason,
        )
        for a in rows
    ]
    return AnomaliesResponse(total=len(items), anomalies=items)


@router.get("/scrape/jobs", response_model=ScrapeJobsResponse)
def get_scrape_jobs(
    limit: int = Query(default=15, ge=1, le=50),
    db: Session = Depends(get_db),
) -> ScrapeJobsResponse:
    rows = db.scalars(select(ScrapeJob).order_by(desc(ScrapeJob.id)).limit(limit)).all()
    return ScrapeJobsResponse(
        jobs=[
            ScrapeJobOut(
                id=j.id,
                job_uuid=j.job_uuid,
                mode=j.mode,
                trigger_type=j.trigger_type,
                status=j.status,
                source_used=j.source_used,
                routes_targeted=j.routes_targeted,
                snapshots_collected=j.snapshots_collected,
                error_message=j.error_message,
                started_at=j.started_at,
                finished_at=j.finished_at,
                data_badge=_badge_for_mode(j.mode),
            )
            for j in rows
        ]
    )


@router.post("/scrape/trigger", response_model=ScrapeJobOut)
async def trigger_scrape(
    payload: ScrapeTriggerRequest,
    x_cron_secret: str | None = Header(default=None, alias="X-Cron-Secret"),
    db: Session = Depends(get_db),
) -> ScrapeJobOut:
    expected_secret = settings.cron_secret.strip()
    if expected_secret and not secrets.compare_digest(x_cron_secret or "", expected_secret):
        raise HTTPException(status_code=401, detail="Invalid or missing X-Cron-Secret")

    job = await execute_scrape_job(db, mode=payload.mode, trigger_type="manual")
    return ScrapeJobOut(
        id=job.id,
        job_uuid=job.job_uuid,
        mode=job.mode,
        trigger_type=job.trigger_type,
        status=job.status,
        source_used=job.source_used,
        routes_targeted=job.routes_targeted,
        snapshots_collected=job.snapshots_collected,
        error_message=job.error_message,
        started_at=job.started_at,
        finished_at=job.finished_at,
        data_badge=_badge_for_mode(job.mode),
    )


@router.get("/export/cpi-csv")
def export_mospi_cpi_csv(
    days: int = Query(default=30, ge=1, le=90),
    scope_type: str = Query(default="all", pattern="^(all|national|route|carrier)$"),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    q = select(CpiIndexDaily).order_by(desc(CpiIndexDaily.index_date), CpiIndexDaily.scope_type, CpiIndexDaily.scope_key)
    if scope_type != "all":
        q = q.where(CpiIndexDaily.scope_type == scope_type)
    rows = db.scalars(q).all()

    allowed_dates = sorted({r.index_date for r in rows})[-days:]
    allowed_set = set(allowed_dates)
    filtered = [r for r in rows if r.index_date in allowed_set]

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "index_date",
            "scope_type",
            "scope_key",
            "booking_window",
            "cpi_index_base_100",
            "median_fare_inr",
            "baseline_change_pct",
            "mom_change_pct",
            "volatility_cv_7d",
            "sample_count",
            "data_source_mode",
            "methodology",
        ]
    )
    for r in filtered:
        writer.writerow(
            [
                r.index_date,
                r.scope_type,
                r.scope_key,
                r.booking_window,
                f"{r.index_value:.2f}",
                r.median_fare_inr,
                f"{r.baseline_pct:.2f}",
                f"{r.mom_pct:.2f}" if r.mom_pct is not None else "",
                f"{r.volatility_score:.2f}",
                r.sample_count,
                _badge_for_mode(r.data_mode),
                "Jevons Elementary / Laspeyres Basket (Base=100)",
            ]
        )

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="vayuindex-mospi-cpi-report.csv"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/validation/backtest", response_model=BacktestResponse)
def get_validation_backtest(
    days: int = Query(default=30, ge=7, le=45),
    db: Session = Depends(get_db),
) -> BacktestResponse:
    result = run_dgca_backtest(db, days=days)
    if not result["series"]:
        raise HTTPException(status_code=404, detail="No aligned CPI/benchmark series available")
    return BacktestResponse(**result)


@router.get("/map/corridors", response_model=MapCorridorsResponse)
def get_map_corridors(db: Session = Depends(get_db)) -> MapCorridorsResponse:
    data = get_corridor_map_data(db)
    if not data["corridors"]:
        raise HTTPException(status_code=404, detail="No route corridor data available")
    return MapCorridorsResponse(**data)


@router.post("/simulator/cpi-impact", response_model=CpiImpactResponse)
def post_simulator_cpi_impact(
    payload: CpiImpactRequest,
    db: Session = Depends(get_db),
) -> CpiImpactResponse:
    latest_nat = db.scalar(
        select(CpiIndexDaily)
        .where(
            CpiIndexDaily.scope_type == "national",
            CpiIndexDaily.scope_key == "NATIONAL",
            CpiIndexDaily.booking_window == "ALL",
        )
        .order_by(desc(CpiIndexDaily.index_date))
        .limit(1)
    )
    current_cpi = float(latest_nat.index_value) if latest_nat else 100.0
    sim = simulate_mospi_cpi_impact(
        current_airfare_cpi=current_cpi,
        airfare_shock_pct=payload.airfare_shock_pct,
        airfare_weight_pct=payload.airfare_weight_pct,
    )
    return CpiImpactResponse(**sim)


@router.post("/copilot/ask", response_model=CopilotAskResponse)
async def post_copilot_ask(
    payload: CopilotAskRequest,
    db: Session = Depends(get_db),
) -> CopilotAskResponse:
    result = await ask_briefing_copilot(db, payload.question)
    return CopilotAskResponse(**result)


@router.get("/export/briefing-pdf")
def export_briefing_pdf(db: Session = Depends(get_db)) -> Response:
    try:
        pdf_bytes = generate_mospi_briefing_pdf(db)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="vayuindex-mospi-briefing.pdf"',
            "Cache-Control": "no-store",
        },
    )
