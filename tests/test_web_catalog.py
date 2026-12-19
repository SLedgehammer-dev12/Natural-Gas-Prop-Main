"""Tests for Natural Gas Prop web /api/health and /api/catalog endpoints."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1] / "webapp" / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


def _client() -> TestClient:
    return TestClient(create_app(Settings()))


def test_health_endpoint_reports_engines_without_neqsim():
    resp = _client().get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["engines"]["neqsim"] is False
    assert data["engines"]["coolprop"] is True
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert resp.headers["X-Content-Type-Options"] == "nosniff"


def test_catalog_endpoint_excludes_neqsim_backends():
    resp = _client().get("/api/catalog")
    assert resp.status_code == 200
    data = resp.json()
    assert not any(b.startswith("neqsim-") for b in data["backends"])
    assert "GERG-2008" in data["backends"]
    assert "HEOS" in data["backends"]
    assert "Methane" in data["gases"]
    assert "°C" in data["temperature_units"]
    assert "bar(a)" in data["pressure_units"]
