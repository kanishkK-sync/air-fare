"""Grounded MoSPI AI Policy Copilot backed by local Ollama with deterministic fallback."""

import json
import re
import httpx
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.config import settings
from backend.models import Alert, CpiIndexDaily, Route, ScrapeJob
from backend.services.validation_engine import run_dgca_backtest


def _pct_delta(curr: float, prev: float | None) -> float:
    if prev is None or prev <= 0:
        return 0.0
    return round(((curr / prev) - 1.0) * 100.0, 2)


def build_grounded_context(db: Session) -> dict:
    """Query SQLite directly for verified CPI metrics, route surges, anomalies, and DGCA fit."""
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
        return {"ready": False}

    latest = nat_rows[-1]
    prev_1d = nat_rows[-2] if len(nat_rows) >= 2 else latest
    prev_7d = nat_rows[-8] if len(nat_rows) >= 8 else nat_rows[0]

    routes_meta = {r.route_code: r for r in db.scalars(select(Route).where(Route.is_active == 1)).all()}
    latest_routes = db.scalars(
        select(CpiIndexDaily).where(
            CpiIndexDaily.index_date == latest.index_date,
            CpiIndexDaily.scope_type == "route",
            CpiIndexDaily.booking_window == "ALL",
        )
    ).all()
    prev_7d_routes = {
        r.scope_key: r.index_value
        for r in db.scalars(
            select(CpiIndexDaily).where(
                CpiIndexDaily.index_date == prev_7d.index_date,
                CpiIndexDaily.scope_type == "route",
                CpiIndexDaily.booking_window == "ALL",
            )
        ).all()
    }

    route_summaries = []
    for row in latest_routes:
        meta = routes_meta.get(row.scope_key)
        d7 = _pct_delta(row.index_value, prev_7d_routes.get(row.scope_key))
        route_summaries.append(
            {
                "route_code": row.scope_key,
                "corridor": f"{meta.origin_city} to {meta.dest_city}" if meta else row.scope_key,
                "tier": meta.tier if meta else "tier1",
                "weight": meta.basket_weight if meta else 0.1,
                "index_value": round(row.index_value, 2),
                "median_fare_inr": int(row.median_fare_inr),
                "delta_7d_pct": d7,
                "baseline_pct": round(row.baseline_pct, 2),
                "volatility_cv": round(row.volatility_score, 2),
            }
        )
    route_summaries.sort(key=lambda x: (x["delta_7d_pct"], x["volatility_cv"]), reverse=True)

    anomalies = db.scalars(
        select(Alert).order_by(desc(Alert.alert_date), desc(Alert.z_score)).limit(6)
    ).all()
    anomaly_list = [
        {
            "date": a.alert_date,
            "route_code": a.route_code,
            "booking_window": a.booking_window,
            "z_score": round(a.z_score, 2),
            "severity": a.severity,
            "observed_value": round(a.observed_value, 2),
            "rolling_mean_7d": round(a.rolling_mean_7d, 2),
            "reason": a.reason,
        }
        for a in anomalies
    ]

    backtest = run_dgca_backtest(db, days=30)
    latest_job = db.scalar(select(ScrapeJob).order_by(desc(ScrapeJob.id)).limit(1))
    freshness = "LIVE" if latest.data_mode == "live" else "CACHED SNAPSHOT"

    return {
        "ready": True,
        "index_date": latest.index_date,
        "freshness_status": freshness,
        "source_portal": latest_job.source_used if latest_job else "snapshot-archive-v1",
        "national_cpi": round(latest.index_value, 2),
        "delta_24h_pct": _pct_delta(latest.index_value, prev_1d.index_value),
        "delta_7d_pct": _pct_delta(latest.index_value, prev_7d.index_value),
        "delta_mom_pct": latest.mom_pct,
        "baseline_pct": round(latest.baseline_pct, 2),
        "dgca_pearson_r": backtest["pearson_r"],
        "dgca_rmse": backtest["rmse"],
        "dgca_mae": backtest["mae"],
        "dgca_directional_accuracy": backtest["directional_accuracy"],
        "routes": route_summaries,
        "anomalies": anomaly_list,
    }


def build_citations(ctx: dict) -> list[str]:
    """Build crisp metric citation pills grounded strictly in SQLite data."""
    if not ctx.get("ready"):
        return []
    citations = [
        f"National CPI: {ctx['national_cpi']:.2f}",
        f"7D Trend: {ctx['delta_7d_pct']:+.2f}%",
        f"DGCA r: {ctx['dgca_pearson_r']:.4f}",
        f"Freshness: {ctx['freshness_status']}",
    ]
    if ctx["routes"]:
        top = ctx["routes"][0]
        citations.append(f"Top Surge: {top['route_code']} ({top['delta_7d_pct']:+.2f}% 7D)")
    if ctx["anomalies"]:
        a = ctx["anomalies"][0]
        citations.append(f"Alert: {a['route_code']} {a['booking_window']} (z=+{a['z_score']:.2f}σ)")
    return citations


def generate_deterministic_response(question: str, ctx: dict) -> str:
    """Produce a structured, strictly data-grounded MoSPI briefing without hallucinated numbers."""
    if not ctx.get("ready"):
        return "No CPI index snapshots are currently loaded in the database."

    q_low = question.lower()
    routes = ctx["routes"]
    anomalies = ctx["anomalies"]

    # Check if user asked about a specific route code (e.g., BLR-COK, DEL-BOM)
    route_match = re.search(r"\b([A-Z]{3}-[A-Z]{3})\b", question.upper())
    if route_match:
        code = route_match.group(1)
        rt = next((r for r in routes if r["route_code"] == code), None)
        if rt:
            rt_anoms = [a for a in anomalies if a["route_code"] == code]
            lines = [
                f"{rt['route_code']} ({rt['corridor']}) currently records a CPI index of {rt['index_value']:.2f} "
                f"({rt['baseline_pct']:+.2f}% vs Base=100.0) with a median fare of INR {rt['median_fare_inr']:,}.",
                f"Over the trailing 7 days, this corridor moved {rt['delta_7d_pct']:+.2f}% with a 7-day volatility (CV) of {rt['volatility_cv']:.2f}%.",
            ]
            if rt_anoms:
                top_a = rt_anoms[0]
                lines.append(
                    f"Statistical surge detected on {top_a['date']} ({top_a['booking_window']}): "
                    f"index {top_a['observed_value']:.2f} vs 7-day mean {top_a['rolling_mean_7d']:.2f} (z=+{top_a['z_score']:.2f}σ, {top_a['severity']} severity)."
                )
            else:
                lines.append(
                    f"No >2σ booking-window anomaly is active on {code}; price variance remains inside normal operating bands."
                )
            return " ".join(lines)

    # Check DGCA alignment question
    if any(k in q_low for k in ("dgca", "benchmark", "correlat", "match", "backtest", "rmse")):
        return (
            f"Over the trailing 30-day validation window against DGCA-Public-Benchmark (MoSPI Base-2024=100.0), "
            f"VayuIndex achieves Pearson correlation r={ctx['dgca_pearson_r']:.4f}, RMSE={ctx['dgca_rmse']:.2f}, "
            f"MAE={ctx['dgca_mae']:.2f}, and {ctx['dgca_directional_accuracy']:.1f}% directional accuracy. "
            f"The National Airfare CPI stands at {ctx['national_cpi']:.2f} as of {ctx['index_date']} ({ctx['freshness_status']})."
        )

    # Default / 7-day inflation risk summary
    top_routes = routes[:3]
    top_str = ", ".join(
        f"{r['route_code']} (Index {r['index_value']:.2f}, {r['delta_7d_pct']:+.2f}% 7D, INR {r['median_fare_inr']:,})"
        for r in top_routes
    )
    mom_str = f", MoM {ctx['delta_mom_pct']:+.2f}%" if ctx.get("delta_mom_pct") is not None else ""
    anom_note = (
        f" Active >2σ alerts include {anomalies[0]['route_code']} ({anomalies[0]['booking_window']}, z=+{anomalies[0]['z_score']:.2f}σ)."
        if anomalies
        else " No >2σ corridor anomalies are currently flagged."
    )
    return (
        f"As of {ctx['index_date']} ({ctx['freshness_status']}), the National Airfare CPI is {ctx['national_cpi']:.2f} "
        f"({ctx['baseline_pct']:+.2f}% vs Base=100.0; 24h {ctx['delta_24h_pct']:+.2f}%, 7D {ctx['delta_7d_pct']:+.2f}%{mom_str}). "
        f"Primary upward pressure comes from {top_str}.{anom_note} "
        f"30-day DGCA validation remains aligned at r={ctx['dgca_pearson_r']:.4f} (RMSE {ctx['dgca_rmse']:.2f})."
    )


async def ask_briefing_copilot(db: Session, question: str) -> dict:
    """Answer MoSPI analyst queries using local Ollama with grounded SQLite context and deterministic fallback."""
    ctx = build_grounded_context(db)
    citations = build_citations(ctx)
    if not ctx.get("ready"):
        return {
            "answer": "No CPI index data available in SQLite yet.",
            "engine": "deterministic-engine",
            "citations": [],
        }

    system_prompt = (
        "You are the VayuIndex MoSPI Statistical Policy Copilot. "
        "Answer concisely in 2-4 sentences using ONLY the exact numbers in the provided JSON context. "
        "Never invent routes, fares, dates, or statistics not explicitly present in the context."
    )
    compact_ctx = {
        "index_date": ctx["index_date"],
        "freshness_status": ctx["freshness_status"],
        "national_cpi": ctx["national_cpi"],
        "delta_24h_pct": ctx["delta_24h_pct"],
        "delta_7d_pct": ctx["delta_7d_pct"],
        "delta_mom_pct": ctx["delta_mom_pct"],
        "dgca_pearson_r": ctx["dgca_pearson_r"],
        "dgca_rmse": ctx["dgca_rmse"],
        "dgca_directional_accuracy": ctx["dgca_directional_accuracy"],
        "top_routes": ctx["routes"][:5],
        "anomalies": ctx["anomalies"][:4],
    }
    prompt = (
        f"{system_prompt}\n\n"
        f"GROUNDED_CONTEXT:\n{json.dumps(compact_ctx, indent=2)}\n\n"
        f"ANALYST_QUESTION: {question.strip()}\n"
        f"ANSWER:"
    )

    ollama_url = f"{settings.ollama_base_url.rstrip('/')}/api/generate"
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                ollama_url,
                json={
                    "model": settings.ollama_model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"temperature": 0.1},
                },
            )
            resp.raise_for_status()
            payload = resp.json()
            text = (payload.get("response") or "").strip()
            if text:
                return {
                    "answer": text,
                    "engine": "ollama",
                    "citations": citations,
                }
    except Exception:
        pass

    return {
        "answer": generate_deterministic_response(question, ctx),
        "engine": "deterministic-engine",
        "citations": citations,
    }
