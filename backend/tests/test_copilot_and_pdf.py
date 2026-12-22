"""Unit and API tests for SerpAPI Google Flights parser, Grounded AI Copilot, and PDF export."""

from fastapi.testclient import TestClient

from backend.config import settings
from backend.main import app
from scraper.config import ROUTE_BASKET
from scraper.serpapi_flights import SerpApiFlightsScraper


def test_serpapi_flights_parser_maps_google_flights_json():
    route = ROUTE_BASKET[0]  # DEL-BOM
    mock_payload = {
        "best_flights": [
            {
                "price": 5480,
                "flights": [
                    {"airline": "IndiGo", "flight_number": "6E 2143"},
                ],
            },
            {
                "price": 6890,
                "flights": [
                    {"airline": "Air India", "flight_number": "AI 805"},
                ],
            },
        ],
        "other_flights": [
            {
                "price": 5120,
                "flights": [
                    {"airline": "Akasa Air", "flight_number": "QP 1120"},
                ],
            }
        ],
    }

    obs = SerpApiFlightsScraper.parse_response(
        payload=mock_payload,
        route=route,
        booking_window="T+7",
        observed_date="2026-12-20",
        departure_date="2026-12-27",
    )

    assert len(obs) == 3
    assert {o.carrier_code for o in obs} == {"6E", "AI", "QP"}
    assert all(o.source == "serpapi-google-flights" for o in obs)
    assert all(o.is_live is True for o in obs)
    assert obs[0].fare_inr == 5480


def test_copilot_ask_grounded_fallback_and_pdf_export(monkeypatch):
    # Force deterministic fallback even if a local Ollama instance happens to be running
    monkeypatch.setattr(settings, "ollama_base_url", "http://127.0.0.1:59999")

    with TestClient(app) as client:
        summary = client.get("/api/index/summary")
        assert summary.status_code == 200
        assert summary.json()["freshness_status"] in ("LIVE", "CACHED SNAPSHOT")

        ask_res = client.post(
            "/api/copilot/ask",
            json={"question": "Why is BLR-COK surging?"},
        )
        assert ask_res.status_code == 200
        body = ask_res.json()
        assert body["engine"] == "deterministic-engine"
        assert "BLR-COK" in body["answer"]
        assert len(body["citations"]) >= 4

        pdf_res = client.get("/api/export/briefing-pdf")
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"].startswith("application/pdf")
        assert pdf_res.content.startswith(b"%PDF-")
        assert len(pdf_res.content) > 1500
