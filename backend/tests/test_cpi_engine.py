"""Tests for Jevons/Laspeyres CPI math, >2σ anomaly detection, and FastAPI endpoints."""

import math
from fastapi.testclient import TestClient

from backend.main import app
from backend.services.cpi_engine import (
    compute_jevons_elementary,
    compute_laspeyres_index,
    compute_volatility_cv,
    detect_z_score_anomaly,
)


def test_jevons_base_period_equals_100():
    base = {"6E": 4900.0, "AI": 5600.0, "QP": 4700.0, "SG": 4800.0}
    idx = compute_jevons_elementary(base, base)
    assert idx == 100.0


def test_jevons_weighted_geometric_aggregation():
    base = {"6E": 5000.0, "AI": 5000.0}
    weights = {"6E": 0.5, "AI": 0.5}
    # 6E doubles (2.0), AI halves (0.5) -> geometric mean = sqrt(2.0 * 0.5) * 100 = 100.0
    idx = compute_jevons_elementary({"6E": 10000.0, "AI": 2500.0}, base, weights)
    assert math.isclose(idx, 100.0, rel_tol=1e-4)

    # Uniform 25% fare inflation -> 125.0
    idx_up = compute_jevons_elementary({"6E": 6250.0, "AI": 6250.0}, base, weights)
    assert math.isclose(idx_up, 125.0, rel_tol=1e-4)


def test_laspeyres_weighted_aggregation_renormalizes():
    # Missing 20% weight item still re-normalizes cleanly
    val = compute_laspeyres_index([(110.0, 0.6), (130.0, 0.2)])
    expected = (0.75 * 110.0) + (0.25 * 130.0)
    assert math.isclose(val, expected, rel_tol=1e-4)


def test_volatility_and_anomaly_detection():
    trailing = [104.0, 105.0, 104.5, 105.5, 104.8, 105.2, 105.0]
    cv = compute_volatility_cv(trailing)
    assert 0.0 < cv < 2.0

    # Normal day
    z_ok, sev_ok, _, _ = detect_z_score_anomaly(106.0, trailing)
    assert sev_ok is None
    assert z_ok < 2.0

    # Medium spike (>2σ, <=3σ)
    z_med, sev_med, _, _ = detect_z_score_anomaly(106.7, trailing)
    assert sev_med == "medium"
    assert 2.0 < z_med <= 3.0

    # High spike (>3σ)
    z_high, sev_high, _, _ = detect_z_score_anomaly(140.0, trailing)
    assert sev_high == "high"
    assert z_high > 3.0


def test_api_endpoints_end_to_end():
    with TestClient(app) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["db_ok"] is True

        summary = client.get("/api/index/summary")
        assert summary.status_code == 200
        s_data = summary.json()
        assert s_data["national_cpi"] > 90.0
        assert s_data["data_mode"] in ("LIVE", "CACHED SNAPSHOT")
        assert len(s_data["top_surging_routes"]) == 3

        ts = client.get("/api/index/timeseries?route=DEL-BOM&window=T+7&days=30")
        assert ts.status_code == 200
        ts_data = ts.json()
        assert ts_data["route"] == "DEL-BOM"
        assert ts_data["window"] == "T+7"
        assert len(ts_data["series"]) == 30

        ts_enc = client.get("/api/index/timeseries?route=NATIONAL&window=T%2B1&carrier=6E&days=14")
        assert ts_enc.status_code == 200
        assert len(ts_enc.json()["series"]) == 14

        comp = client.get("/api/routes/comparison")
        assert comp.status_code == 200
        c_data = comp.json()
        assert len(c_data["routes"]) == 10
        assert len(c_data["carriers"]) == 4

        anom = client.get("/api/anomalies")
        assert anom.status_code == 200
        assert anom.json()["total"] >= 1

        trig = client.post("/api/scrape/trigger", json={"mode": "replay"})
        assert trig.status_code == 200
        assert trig.json()["snapshots_collected"] == 120
        assert trig.json()["data_badge"] == "CACHED SNAPSHOT"

        csv_resp = client.get("/api/export/cpi-csv?days=14")
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.headers["content-type"]
        lines = csv_resp.text.strip().splitlines()
        assert len(lines) > 10
        assert lines[0].startswith("index_date,scope_type,scope_key")
