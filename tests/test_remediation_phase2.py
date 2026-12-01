"""Regression tests for Phase 2 security, validation, and data integrity fixes."""

import json
import math
from unittest.mock import patch

import pytest

from natural_gas_main.config import preferences
from natural_gas_main.core.exceptions import ValidationError
from natural_gas_main.core.validators import validate_gas_fraction, validate_total_fraction
from natural_gas_main.models.gas_data import GasComponent, GasMixture
from natural_gas_main.utils.data_serializer import DataSerializationError, load_inputs_from_file
from natural_gas_main.utils.report_generator import ReportGenerator
from natural_gas_main.utils.updater import UpdateChecker


class TestPhase2ValidationAndSecurity:
    def test_nan_gas_fraction_rejected(self):
        with pytest.raises(ValidationError):
            validate_gas_fraction(float("nan"))
        with pytest.raises(ValidationError):
            validate_total_fraction([50.0, float("nan")])
        with pytest.raises(ValueError):
            GasComponent(name="Methane", fraction=float("nan"))

    def test_canonical_alias_duplicate_rejected(self):
        with pytest.raises(ValueError, match="Duplicate"):
            GasMixture(
                components=[
                    GasComponent(name="Propane", fraction=50.0),
                    GasComponent(name="n-Propane", fraction=50.0),
                ],
                fraction_type="molar",
            )

    def test_updater_url_requires_https_and_project_repo(self):
        assert UpdateChecker._validate_url(
            "https://github.com/SLedgehammer-dev12/Natural-Gas-Prop-Main/releases/tag/v1.9.0"
        )
        assert not UpdateChecker._validate_url(
            "http://github.com/SLedgehammer-dev12/Natural-Gas-Prop-Main/releases/tag/v1.9.0"
        )
        assert not UpdateChecker._validate_url("https://github.com/attacker/malware/releases")
        assert not UpdateChecker._validate_url("file://github.com/SLedgehammer-dev12/Natural-Gas-Prop-Main/")

    def test_spreadsheet_formula_injection_sanitized(self, tmp_path):
        csv_path = tmp_path / "safe.csv"
        xlsx_path = tmp_path / "safe.xlsx"
        results = [
            ("=HYPERLINK(\"http://evil.example\")", "-123.45", "-"),
            ("@SUM(1+1)", "+cmd|' /C calc'!A0", "kJ/kg"),
        ]
        comps = [("=1+1", 100.0)]

        ReportGenerator.export_csv(results, comps, str(csv_path))
        csv_text = csv_path.read_text(encoding="utf-8-sig")
        assert "'=HYPERLINK" in csv_text
        assert "'@SUM" in csv_text
        assert "'+cmd" in csv_text
        assert "'=1+1" in csv_text
        # Negative numeric string stays unquoted
        assert ";-123.45;" in csv_text

        ReportGenerator.export_excel(
            {"temperature": "15 °C", "pressure": "1 bar", "backend": "HEOS", "fraction_type": "molar"},
            results,
            comps,
            str(xlsx_path),
        )
        from openpyxl import load_workbook

        wb = load_workbook(xlsx_path)
        ws = wb["Sonuçlar"]
        values = [cell.value for row in ws.iter_rows() for cell in row if cell.value is not None]
        assert any(isinstance(v, str) and v.startswith("'=HYPERLINK") for v in values)
        assert "-123.45" in values

    def test_report_volume_no_duplicate_m3(self):
        txt = ReportGenerator.generate_text_report(
            {"temperature": "15 °C", "pressure": "1 bar", "volume": "100 m³"},
            [("Z", "1.0", "-")],
            [("Methane", 100.0)],
        )
        assert "100 m³ m³" not in txt
        assert "100 m³" in txt

    def test_serializer_rejects_oversized_and_non_dict(self, tmp_path):
        big = tmp_path / "big.ngp"
        big.write_bytes(b" " * (1_048_576 + 10))
        with pytest.raises(DataSerializationError, match="boyutu"):
            load_inputs_from_file(str(big))

        arr = tmp_path / "arr.ngp"
        arr.write_text("[1, 2, 3]", encoding="utf-8")
        with pytest.raises(DataSerializationError, match="JSON nesnesi"):
            load_inputs_from_file(str(arr))

        bad_ver = tmp_path / "bad_ver.ngp"
        bad_ver.write_text(json.dumps({"version": 1.0, "composition": []}), encoding="utf-8")
        with pytest.raises(DataSerializationError, match="sürüm"):
            load_inputs_from_file(str(bad_ver))

    def test_preferences_recovers_from_non_dict_and_saves_atomically(self, tmp_path, monkeypatch):
        prefs_file = tmp_path / "user_preferences.json"
        prefs_file.write_text("[]", encoding="utf-8")
        monkeypatch.setattr(preferences, "_prefs_file", lambda: prefs_file)
        monkeypatch.setattr(preferences, "_cache", None)

        loaded = preferences.load_preferences()
        assert loaded == {}

        preferences.save_preferences({"theme": "Dark"})
        assert json.loads(prefs_file.read_text(encoding="utf-8"))["theme"] == "Dark"
