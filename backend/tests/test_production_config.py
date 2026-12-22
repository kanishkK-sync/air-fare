"""Tests for Phase 7B production database normalization, CORS parsing, /health, and CRON_SECRET."""

from fastapi.testclient import TestClient

from backend.config import normalize_database_url, parse_cors_origins, settings
from backend.main import app


def test_database_url_normalization_for_neon_and_sqlite():
    assert normalize_database_url("postgres://user:pass@ep-neon.tech/neondb?sslmode=require") == (
        "postgresql+psycopg://user:pass@ep-neon.tech/neondb?sslmode=require"
    )
    assert normalize_database_url("postgresql://user:pass@ep-neon.tech/neondb?sslmode=require") == (
        "postgresql+psycopg://user:pass@ep-neon.tech/neondb?sslmode=require"
    )
    assert normalize_database_url("postgresql+psycopg://user:pass@host/db") == (
        "postgresql+psycopg://user:pass@host/db"
    )
    assert normalize_database_url("").startswith("sqlite:///")


def test_cors_origins_parsing():
    assert parse_cors_origins("https://vayuindex.vercel.app, http://localhost:5173") == [
        "https://vayuindex.vercel.app",
        "http://localhost:5173",
    ]
    assert parse_cors_origins('["https://a.vercel.app", "https://b.vercel.app"]') == [
        "https://a.vercel.app",
        "https://b.vercel.app",
    ]


def test_render_health_and_cron_secret_guard(monkeypatch):
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json() == {
            "status": "ok",
            "database": "sqlite",
            "version": "1.0.0",
        }

        # Open locally when CRON_SECRET is unset
        monkeypatch.setattr(settings, "cron_secret", "")
        open_res = client.post("/api/scrape/trigger", json={"mode": "replay"})
        assert open_res.status_code == 200

        # Enforced when CRON_SECRET is configured in production
        monkeypatch.setattr(settings, "cron_secret", "super-secret-token")
        denied = client.post("/api/scrape/trigger", json={"mode": "replay"})
        assert denied.status_code == 401

        wrong = client.post(
            "/api/scrape/trigger",
            json={"mode": "replay"},
            headers={"X-Cron-Secret": "wrong"},
        )
        assert wrong.status_code == 401

        allowed = client.post(
            "/api/scrape/trigger",
            json={"mode": "replay"},
            headers={"X-Cron-Secret": "super-secret-token"},
        )
        assert allowed.status_code == 200
