"""
GUI smoke test — verifies the application can be created without errors.

Skips when no display is available (CI/headless environments). The shared
``tk_root`` fixture (tests/conftest.py) provides a reusable CustomTkinter root.
"""

import pytest
from tests.conftest import requires_tk


@pytest.mark.ui
class TestGuiSmoke:
    """Smoke tests that do not require user interaction."""

    @requires_tk
    def test_thermo_app_creates_successfully(self):
        from natural_gas_main.ui.app import ThermoApp

        app = ThermoApp()
        try:
            assert app is not None
            assert app.title() != ""
            assert app.winfo_exists()
        finally:
            app.withdraw()
            app.destroy()

    def test_input_panel_creates_with_gas_list(self, tk_root):
        from natural_gas_main.ui.input_panel import InputPanel

        panel = InputPanel(tk_root, gas_list=["Methane", "Ethane", "Propane"])
        assert panel is not None
        assert len(panel.gas_list) == 3

    def test_output_panel_creates_successfully(self, tk_root):
        from natural_gas_main.ui.output_panel import OutputPanel

        panel = OutputPanel(tk_root)
        assert panel is not None
        assert hasattr(panel, "results_tree")
        assert hasattr(panel, "kpis")

    @requires_tk
    def test_app_has_required_widgets(self):
        from natural_gas_main.ui.app import ThermoApp

        app = ThermoApp()
        try:
            assert hasattr(app, "input_panel")
            assert hasattr(app, "output_panel")
            assert hasattr(app, "calc_button")
            assert hasattr(app, "status_var")
            assert app.calc_button.cget("text") == "Hesapla"
        finally:
            app.withdraw()
            app.destroy()

    def test_standard_change_writes_gauge_consistent_pressure(self, tk_root):
        """Gauge birimde standart değişimi mutlak değeri yazmamalı (2x basınç bug'ı)."""
        from natural_gas_main.ui.input_panel import InputPanel

        panel = InputPanel(tk_root, gas_list=["Methane"])
        panel.standard_var.set("ISO 13443 (15°C, 1 atm)")
        cases = [
            ("bar(g)", "0.00000"),
            # psi(g): P_ATM_PSI is a rounded constant -> 5-decimal display
            # shows the ~5e-05 psi residual; key point is no double count.
            ("psi(g)", "0.00005"),
            ("bar(a)", "1.01325"),
            ("kPa", "101.32500"),
        ]
        for unit, expected_display in cases:
            panel.press_unit_var.set(unit)
            panel._on_standard_change()
            assert panel.press_var.get() == expected_display, unit
            assert panel.get_pressure_pa() == pytest.approx(101325.0, abs=2.0), unit
