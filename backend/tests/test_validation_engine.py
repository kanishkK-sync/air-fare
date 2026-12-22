"""Unit and API tests for DGCA back-testing, corridor map, and MoSPI CPI simulator."""

import math
from fastapi.testclient import TestClient

from backend.main import app
from backend.services.validation_engine import (
    compute_directional_accuracy,
    compute_mae,
    compute_pearson_r,
    compute_rmse,
    simulate_mospi_cpi_impact,
)


def test_pearson_rmse_mae_and_directional_accuracy():
    xs = [100.0, 102.0, 101.0, 104.0, 106.0]
    ys = [100.0, 102.0, 101.0, 104.0, 106.0]
    assert math.isclose(compute_pearson_r(xs, ys), 1.0, rel_tol=1e-6)
    assert compute_rmse(xs, ys) == 0.0
    assert compute_mae(xs, ys) == 0.0
    assert compute_directional_accuracy(xs, ys) == 100.0

    # Shifted / inverse check
    zs = [100.0, 101.0, 103.0, 102.0, 105.0]
    r = compute_pearson_r(xs, zs)
    assert 0.5 < r < 1.0
    assert compute_rmse(xs, zs) > 0.0
    assert compute_mae(xs, zs) > 0.0


def test_mospi_cpi_impact_simulator_math():
    sim = simulate_mospi_cpi_impact(
        current_airfare_cpi=110.0,
        airfare_shock_pct=25.0,
        airfare_weight_pct=0.45,
    )
    assert sim["projected_airfare_cpi"] == 137.5
    # 25% * 0.45% = +0.1125% = +11.25 bps
    assert math.isclose(sim["headline_cpi_delta_bps"], 11.25, rel_tol=1e-4)
    assert sim["transport_cpi_delta_bps"] > sim["headline_cpi_delta_bps"]

    neg = simulate_mospi_cpi_impact(
        current_airfare_cpi=100.0,
        airfare_shock_pct=-10.0,
        airfare_weight_pct=0.45,
    )
    assert neg["projected_airfare_cpi"] == 90.0
    assert math.isclose(neg["headline_cpi_delta_bps"], -4.5, rel_tol=1e-4)


def test_phase6_api_endpoints():
    with TestClient(app) as client:
        bt = client.get("/api/validation/backtest?days=30")
        assert bt.status_code == 200
        bt_data = bt.json()
        assert bt_data["source"] == "DGCA-Public-Benchmark"
        assert bt_data["days"] == 30
        assert 0.5 <= bt_data["pearson_r"] <= 1.0
        assert bt_data["rmse"] >= 0.0
        assert len(bt_data["series"]) == 30

        mp = client.get("/api/map/corridors")
        assert mp.status_code == 200
        mp_data = mp.json()
        assert len(mp_data["corridors"]) == 10
        assert all(c["risk_level"] in ("normal", "elevated", "surge") for c in mp_data["corridors"])

        sim = client.post("/api/simulator/cpi-impact", json={"airfare_shock_pct": 25.0, "airfare_weight_pct": 0.45})
        assert sim.status_code == 200
        sim_data = sim.json()
        assert math.isclose(sim_data["headline_cpi_delta_bps"], 11.25, rel_tol=1e-4)
