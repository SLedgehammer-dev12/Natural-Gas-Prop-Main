"""Tests for Natural Gas Prop web POST /api/reports/export endpoint."""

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


def _export_payload(fmt: str) -> dict:
    return {
        "components": [
            {"name": "Methane", "fraction": 92.0},
            {"name": "Ethane", "fraction": 5.0},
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
        "format": fmt,
    }


def test_export_pdf_returns_valid_pdf_bytes():
    resp = _client().post("/api/reports/export", json=_export_payload("pdf"))
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert "natural_gas_report.pdf" in resp.headers["content-disposition"]
    assert resp.content.startswith(b"%PDF-")


def test_export_xlsx_returns_valid_zip_bytes():
    import io
    from openpyxl import load_workbook

    resp = _client().post("/api/reports/export", json=_export_payload("xlsx"))
    assert resp.status_code == 200
    assert "spreadsheetml.sheet" in resp.headers["content-type"]
    assert "natural_gas_report.xlsx" in resp.headers["content-disposition"]
    assert resp.content.startswith(b"PK")

    wb = load_workbook(io.BytesIO(resp.content))
    ws = wb.active
    rows = [r[:2] for r in ws.iter_rows(values_only=True)]
    assert ("Sıcaklık", "15.0 °C") in rows
    assert ("Basınç", "50.0 bar(a)") in rows
    assert ("Hacim (ACM)", "100.0 m³") in rows


def test_export_csv_returns_utf8_csv():
    resp = _client().post("/api/reports/export", json=_export_payload("csv"))
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    assert "natural_gas_report.csv" in resp.headers["content-disposition"]
    assert "Methane" in resp.text
