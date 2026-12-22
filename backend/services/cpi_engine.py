"""Statistical CPI calculation engine (Weighted Jevons + Laspeyres + Anomaly Detection)."""

import math
from collections import defaultdict
from datetime import datetime, timezone
from statistics import median
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.models import Alert, CpiIndexDaily, PriceSnapshot, Route
from scraper.config import BOOKING_WINDOWS, CARRIERS

WINDOW_WEIGHTS: dict[str, float] = {k: float(v["weight"]) for k, v in BOOKING_WINDOWS.items()}
CARRIER_WEIGHTS: dict[str, float] = {k: float(v["weight"]) for k, v in CARRIERS.items()}
CARRIER_FACTORS: dict[str, float] = {k: float(v["fare_factor"]) for k, v in CARRIERS.items()}


def compute_jevons_elementary(
    carrier_fares: dict[str, float],
    base_fares: dict[str, float],
    carrier_weights: dict[str, float] | None = None,
) -> float:
    """Weighted geometric mean (Jevons index) of carrier price relatives, Base=100.0."""
    weights = carrier_weights or CARRIER_WEIGHTS
    valid = [
        (c, fare, base_fares[c], weights.get(c, 1.0))
        for c, fare in carrier_fares.items()
        if fare > 0 and base_fares.get(c, 0) > 0
    ]
    if not valid:
        return 100.0

    total_w = sum(w for _, _, _, w in valid)
    if total_w <= 0:
        total_w = float(len(valid))
        log_sum = sum(math.log(fare / base) for _, fare, base, _ in valid) / total_w
    else:
        log_sum = sum((w / total_w) * math.log(fare / base) for _, fare, base, w in valid)
    return round(100.0 * math.exp(log_sum), 4)


def compute_laspeyres_index(items_and_weights: list[tuple[float, float]]) -> float:
    """Weighted arithmetic Laspeyres aggregation with re-normalized weights."""
    valid = [(val, w) for val, w in items_and_weights if w > 0]
    if not valid:
        return 100.0
    total_w = sum(w for _, w in valid)
    return round(sum((w / total_w) * val for val, w in valid), 4)


def compute_volatility_cv(values: list[float]) -> float:
    """7-day rolling Coefficient of Variation (%) as a volatility score."""
    if len(values) < 2:
        return 0.0
    mean_val = sum(values) / len(values)
    if mean_val <= 0:
        return 0.0
    var = sum((v - mean_val) ** 2 for v in values) / len(values)
    return round((math.sqrt(var) / mean_val) * 100.0, 3)


def detect_z_score_anomaly(
    current_value: float,
    trailing_values: list[float],
    min_std: float = 0.75,
) -> tuple[float, str | None, float, float]:
    """Check if current index exceeds 2 sigma over trailing 7-day baseline."""
    if len(trailing_values) < 4:
        return 0.0, None, current_value, 0.0
    mean_val = sum(trailing_values) / len(trailing_values)
    var = sum((v - mean_val) ** 2 for v in trailing_values) / len(trailing_values)
    raw_std = math.sqrt(var)
    eff_std = max(raw_std, min_std)
    z_score = (current_value - mean_val) / eff_std

    severity: str | None = None
    if z_score > 3.0:
        severity = "high"
    elif z_score > 2.0:
        severity = "medium"

    return round(z_score, 2), severity, round(mean_val, 2), round(raw_std, 2)


def _carrier_base_fare(route: Route, window: str, carrier_code: str) -> float:
    if window == "T+1":
        base_win = float(route.base_fare_t1)
    elif window == "T+7":
        base_win = float(route.base_fare_t7)
    else:
        base_win = float(route.base_fare_t30)
    return base_win * CARRIER_FACTORS.get(carrier_code, 1.0)


def recompute_all_cpi(db: Session) -> int:
    """Recompute daily Jevons/Laspeyres CPI series and >2σ surge alerts from snapshots."""
    routes = db.scalars(select(Route).where(Route.is_active == 1)).all()
    if not routes:
        return 0
    route_by_id = {r.id: r for r in routes}

    snapshots = db.scalars(select(PriceSnapshot).order_by(PriceSnapshot.observed_date.asc())).all()
    if not snapshots:
        return 0

    # Group fares by (observed_date, route_id, booking_window, carrier_code)
    grouped: dict[str, dict[int, dict[str, dict[str, list[int]]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    )
    date_modes: dict[str, set[str]] = defaultdict(set)
    route_modes: dict[tuple[str, int], set[str]] = defaultdict(set)

    for snap in snapshots:
        grouped[snap.observed_date][snap.route_id][snap.booking_window][snap.carrier_code].append(snap.fare_inr)
        date_modes[snap.observed_date].add(snap.data_mode)
        route_modes[(snap.observed_date, snap.route_id)].add(snap.data_mode)

    dates = sorted(grouped.keys())
    computed_at = datetime.now(timezone.utc).isoformat()

    # Clear existing derived tables before deterministic rebuild
    db.execute(delete(CpiIndexDaily))
    db.execute(delete(Alert))

    # Track series for rolling volatility, MoM, and anomaly detection
    history_map: dict[tuple[str, str, str], list[tuple[str, float]]] = defaultdict(list)
    rows_to_insert: list[CpiIndexDaily] = []
    alerts_to_insert: list[Alert] = []

    def append_row(
        obs_date: str,
        scope_type: str,
        scope_key: str,
        booking_window: str,
        index_val: float,
        med_fare: int,
        sample_count: int,
        d_mode: str,
    ) -> None:
        key = (scope_type, scope_key, booking_window)
        hist = history_map[key]

        # Trailing 7-day values (excluding current point) for volatility & anomalies
        trailing_vals = [v for _, v in hist[-7:]]
        vol_score = compute_volatility_cv([v for _, v in hist[-6:]] + [index_val])

        # MoM % (30 observations ago, or earliest if <30)
        mom_pct: float | None = None
        if len(hist) >= 30:
            prev_30 = hist[-30][1]
            mom_pct = round(((index_val / prev_30) - 1.0) * 100.0, 2) if prev_30 > 0 else None
        elif len(hist) >= 7:
            prev_7 = hist[-7][1]
            mom_pct = round(((index_val / prev_7) - 1.0) * 100.0, 2) if prev_7 > 0 else None

        hist.append((obs_date, index_val))

        rows_to_insert.append(
            CpiIndexDaily(
                index_date=obs_date,
                scope_type=scope_type,
                scope_key=scope_key,
                booking_window=booking_window,
                index_value=round(index_val, 2),
                median_fare_inr=int(round(med_fare)),
                mom_pct=mom_pct,
                baseline_pct=round(index_val - 100.0, 2),
                volatility_score=vol_score,
                sample_count=sample_count,
                data_mode=d_mode,
                computed_at=computed_at,
            )
        )

        # Anomaly detection on route x specific booking window
        if scope_type == "route" and booking_window in ("T+1", "T+7", "T+30") and len(trailing_vals) >= 4:
            z_score, sev, mean_7d, std_7d = detect_z_score_anomaly(index_val, trailing_vals)
            if sev is not None:
                pct_above = round(((index_val / mean_7d) - 1.0) * 100.0, 1) if mean_7d > 0 else 0.0
                reason = (
                    f"{scope_key} ({booking_window}) surged +{pct_above}% above 7-day rolling mean "
                    f"(z={z_score:.2f}σ; Index {index_val:.1f} vs μ={mean_7d:.1f})."
                )
                alerts_to_insert.append(
                    Alert(
                        alert_date=obs_date,
                        route_code=scope_key,
                        booking_window=booking_window,
                        carrier_code=None,
                        observed_value=round(index_val, 2),
                        rolling_mean_7d=mean_7d,
                        rolling_std_7d=std_7d,
                        z_score=z_score,
                        severity=sev,
                        reason=reason,
                    )
                )

    for obs_date in dates:
        modes_on_date = date_modes[obs_date]
        day_mode = "live" if "live" in modes_on_date else "replay"
        day_routes = grouped[obs_date]

        route_all_items: list[tuple[float, float]] = []
        window_route_items: dict[str, list[tuple[float, float]]] = defaultdict(list)
        window_fares: dict[str, list[int]] = defaultdict(list)
        all_day_fares: list[int] = []
        carrier_items: dict[str, list[tuple[float, float]]] = defaultdict(list)
        carrier_fares_all: dict[str, list[int]] = defaultdict(list)

        for route_id, win_map in day_routes.items():
            route = route_by_id.get(route_id)
            if not route:
                continue

            route_mode = "live" if "live" in route_modes[(obs_date, route_id)] else "replay"
            route_win_items: list[tuple[float, float]] = []
            route_fares_all: list[int] = []
            route_samples = 0

            for win, carrier_map in win_map.items():
                carrier_med_fares: dict[str, float] = {}
                carrier_base_fares: dict[str, float] = {}
                win_sample_fares: list[int] = []

                for c_code, fare_list in carrier_map.items():
                    c_med = float(median(fare_list))
                    c_base = _carrier_base_fare(route, win, c_code)
                    carrier_med_fares[c_code] = c_med
                    carrier_base_fares[c_code] = c_base
                    win_sample_fares.extend(fare_list)

                    # Track carrier-level price relative weighted by route * window
                    c_rel = 100.0 * (c_med / c_base)
                    cw = route.basket_weight * WINDOW_WEIGHTS.get(win, 0.33)
                    carrier_items[c_code].append((c_rel, cw))
                    carrier_fares_all[c_code].append(int(round(c_med)))

                if not carrier_med_fares:
                    continue

                elem_idx = compute_jevons_elementary(carrier_med_fares, carrier_base_fares)
                med_win_fare = int(round(median(win_sample_fares)))
                append_row(
                    obs_date,
                    "route",
                    route.route_code,
                    win,
                    elem_idx,
                    med_win_fare,
                    len(win_sample_fares),
                    route_mode,
                )

                route_win_items.append((elem_idx, WINDOW_WEIGHTS.get(win, 0.33)))
                route_fares_all.extend(win_sample_fares)
                route_samples += len(win_sample_fares)

                window_route_items[win].append((elem_idx, route.basket_weight))
                window_fares[win].extend(win_sample_fares)
                all_day_fares.extend(win_sample_fares)

            if route_win_items:
                route_idx = compute_laspeyres_index(route_win_items)
                route_med_fare = int(round(median(route_fares_all)))
                append_row(
                    obs_date,
                    "route",
                    route.route_code,
                    "ALL",
                    route_idx,
                    route_med_fare,
                    route_samples,
                    route_mode,
                )
                route_all_items.append((route_idx, route.basket_weight))

        # National ALL index
        if route_all_items:
            nat_idx = compute_laspeyres_index(route_all_items)
            nat_med = int(round(median(all_day_fares))) if all_day_fares else 0
            append_row(
                obs_date,
                "national",
                "NATIONAL",
                "ALL",
                nat_idx,
                nat_med,
                len(all_day_fares),
                day_mode,
            )

        # National per-booking-window indices
        for win, items in window_route_items.items():
            win_idx = compute_laspeyres_index(items)
            win_med = int(round(median(window_fares[win]))) if window_fares[win] else 0
            append_row(
                obs_date,
                "national",
                "NATIONAL",
                win,
                win_idx,
                win_med,
                len(window_fares[win]),
                day_mode,
            )

        # Carrier-level indices
        for c_code, items in carrier_items.items():
            c_idx = compute_laspeyres_index(items)
            c_med = int(round(median(carrier_fares_all[c_code]))) if carrier_fares_all[c_code] else 0
            append_row(
                obs_date,
                "carrier",
                c_code,
                "ALL",
                c_idx,
                c_med,
                len(carrier_fares_all[c_code]),
                day_mode,
            )

    db.add_all(rows_to_insert)
    db.add_all(alerts_to_insert)
    db.commit()
    return len(rows_to_insert)
