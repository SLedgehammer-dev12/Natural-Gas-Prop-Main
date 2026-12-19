"""Tests for Natural Gas Prop web POST /api/sweep endpoint."""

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


def _sweep_payload(**overrides) -> dict:
    payload = {
        "components": [
            {"name": "Methane", "fraction": 90.0},
            {"name": "Ethane", "fraction": 7.0},
            {"name": "Nitrogen", "fraction": 3.0},
        ],
        "fraction_type": "molar",
        "normalize": False,
        "backend": "GERG-2008",
        "sweep_axis": "pressure",
        "start": 10.0,
        "end": 50.0,
        "steps": 5,
        "fixed_value": 15.0,
        "temperature_unit": "°C",
        "pressure_unit": "bar(a)",
    }
    payload.update(overrides)
    return payload


def test_pressure_sweep_gerg2008_returns_ordered_points():
    resp = _client().post("/api/sweep", json=_sweep_payload())
    assert resp.status_code == 200
    data = resp.json()
    assert data["backend_used"] == "GERG-2008"
    assert len(data["points"]) == 5
    pressures = [p["pressure_bar"] for p in data["points"]]
    assert pressures == [10.0, 20.0, 30.0, 40.0, 50.0]
    densities = [p["density"] for p in data["points"]]
    assert all(d is not None and d > 0 for d in densities)
    assert densities[-1] > densities[0]
    assert all(p["jt_k_per_bar"] is not None for p in data["points"])


def test_temperature_sweep_srk_returns_valid_points():
    resp = _client().post(
        "/api/sweep",
        json=_sweep_payload(
            backend="SRK",
            sweep_axis="temperature",
            start=0.0,
            end=40.0,
            steps=3,
            fixed_value=50.0,
        ),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["backend_used"] == "SRK"
    assert len(data["points"]) == 3
    assert [round(p["temperature_c"], 2) for p in data["points"]] == [0.0, 20.0, 40.0]
    assert all(p["z_factor"] is not None and 0.5 < p["z_factor"] < 1.2 for p in data["points"])


def test_sweep_rejects_neqsim_and_excessive_steps():
    assert _client().post("/api/sweep", json=_sweep_payload(backend="neqsim-gerg2008")).status_code == 400
    assert _client().post("/api/sweep", json=_sweep_payload(steps=51)).status_code == 422
