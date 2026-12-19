"""Tests for Natural Gas Prop web POST /api/calculate endpoint."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1] / "webapp" / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.schemas import sanitize_non_finite  # noqa: E402


def _client() -> TestClient:
    return TestClient(create_app(Settings()))


def _sample_payload(**overrides) -> dict:
    payload = {
        "components": [
            {"name": "Methane", "fraction": 90.0},
            {"name": "Ethane", "fraction": 7.0},
            {"name": "Nitrogen", "fraction": 3.0},
        ],
        "fraction_type": "molar",
        "temperature": 15.0,
        "temperature_unit": "°C",
        "pressure": 50.0,
        "pressure_unit": "bar(a)",
        "volume": 100.0,
        "volume_unit": "m³",
        "backend": "HEOS",
        "standard_condition": "ISO_13443",
        "unit_system": "SI",
    }
    payload.update(overrides)
    return payload


def test_calculate_heos_returns_valid_json_result():
    resp = _client().post("/api/calculate", json=_sample_payload(backend="HEOS"))
    assert resp.status_code == 200
    # Strict JSON check: json.loads with parse_constant raising on NaN/Infinity
    parsed = json.loads(
        resp.text,
        parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f"Non-JSON constant: {c}")),
    )
    assert parsed["backend_used"] == "HEOS"
    assert parsed["result"]["actual"]["compressibility_factor"] > 0
    assert parsed["result"]["heating"]["hhv_volume"] > 0
    assert len(parsed["display_rows"]) > 0


def test_calculate_gerg2008_returns_valid_result():
    resp = _client().post("/api/calculate", json=_sample_payload(backend="GERG-2008"))
    assert resp.status_code == 200
    data = resp.json()
    assert data["backend_used"] == "GERG-2008"
    assert 0.5 < data["result"]["actual"]["compressibility_factor"] < 1.2


def test_calculate_rejects_neqsim_backend():
    resp = _client().post("/api/calculate", json=_sample_payload(backend="neqsim-gerg2008"))
    assert resp.status_code == 400


def test_calculate_rejects_unnormalized_sum_unless_normalize_true():
    bad = _sample_payload(
        components=[{"name": "Methane", "fraction": 50.0}, {"name": "Ethane", "fraction": 25.0}]
    )
    resp_err = _client().post("/api/calculate", json=bad)
    assert resp_err.status_code == 422

    bad["normalize"] = True
    resp_ok = _client().post("/api/calculate", json=bad)
    assert resp_ok.status_code == 200
    assert abs(sum(c["fraction"] for c in resp_ok.json()["mixture"]["components"]) - 100.0) < 1e-4


def test_sanitize_non_finite_replaces_nan_and_inf():
    cleaned = sanitize_non_finite({"a": 1.5, "b": float("nan"), "c": [float("inf"), -float("inf")]})
    assert cleaned == {"a": 1.5, "b": None, "c": [None, None]}


def test_calculate_mixed_unit_system_and_rejects_oversized_name():
    resp = _client().post("/api/calculate", json=_sample_payload(unit_system="Mixed"))
    assert resp.status_code == 200
    assert len(resp.json()["display_rows"]) > 0

    bad = _sample_payload(components=[{"name": "M" * 65, "fraction": 100.0}])
    assert _client().post("/api/calculate", json=bad).status_code == 422


def test_remote_settings_disable_docs_and_allow_localhost_healthcheck():
    client = TestClient(
        create_app(Settings(allow_remote=True, trusted_hosts=("ngprop.erbaseng.com",)))
    )
    assert client.get("/api/docs", headers={"Host": "ngprop.erbaseng.com"}).status_code == 404
    assert client.get("/api/health", headers={"Host": "127.0.0.1:8080"}).status_code == 200
    assert client.get("/api/health", headers={"Host": "evil.example"}).status_code == 400
