"""Regression tests for Phase 1 remediation fixes."""

import math
import time
from unittest.mock import MagicMock, patch

import pytest

from natural_gas_main.config.settings import config
from natural_gas_main.models.aga8_calculator import PYAGA8_AVAILABLE, calculate_aga8
from natural_gas_main.models.calculator import ThermoCalculator
from natural_gas_main.models.gas_data import GasComponent, GasMixture


class TestPhase1CalculationFixes:
    """Prove-It tests for Phase 1 accuracy, timeout, and performance fixes."""

    def test_calculate_with_fallback_runs_z_comparison_once(self):
        calc = ThermoCalculator()
        mixture = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=90.0),
                GasComponent(name="Ethane", fraction=10.0),
            ],
            fraction_type="molar",
        )
        with patch.object(
            calc,
            "_calculate_z_factor_comparison",
            wraps=calc._calculate_z_factor_comparison,
        ) as spy_comp:
            res, _ = calc.calculate_with_fallback(
                mixture, 298.15, 101325.0, preferred_backend="HEOS"
            )
            assert spy_comp.call_count == 1
            assert res.z_factor_comparison

    def test_neqsim_broken_fast_skips_remaining_neqsim_backends(self):
        from natural_gas_main.core.exceptions import BackendNotAvailableError

        calc = ThermoCalculator()
        mixture = GasMixture(
            components=[GasComponent(name="Methane", fraction=100.0)],
            fraction_type="molar",
        )
        tried = []
        orig = calc._calculate_with_backend

        def wrapper(mix, t, p, v, backend, st, sp, sn):
            tried.append(backend)
            if backend.startswith("neqsim-"):
                raise BackendNotAvailableError("NeqSim sınıfı 'SystemSrkEos' bulunamadı.")
            return orig(mix, t, p, v, backend, st, sp, sn)

        with patch("natural_gas_main.models.calculator.NEQSIM_AVAILABLE", True):
            with patch.object(calc, "_calculate_with_backend", side_effect=wrapper):
                res, _ = calc.calculate_with_fallback(
                    mixture,
                    298.15,
                    101325.0,
                    preferred_backend="neqsim-srk",
                )
        neqsim_attempts = [b for b in tried if b.startswith("neqsim-")]
        assert len(neqsim_attempts) == 1
        assert not res.backend_used.startswith("neqsim-")

    def test_z_comparison_has_finite_ppr_and_tpr(self):
        calc = ThermoCalculator()
        mixture = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=90.0),
                GasComponent(name="Ethane", fraction=10.0),
            ],
            fraction_type="molar",
        )
        res = calc.calculate_properties(mixture, 300.0, 50e5, backend="HEOS")
        heos_items = [c for c in res.z_factor_comparison if c.method == "HEOS"]
        assert heos_items
        assert math.isfinite(heos_items[0].ppr)
        assert math.isfinite(heos_items[0].tpr)

    def test_z_only_fallback_populates_heating_values(self):
        calc = ThermoCalculator()
        mixture = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=90.0),
                GasComponent(name="Ethane", fraction=10.0),
            ],
            fraction_type="molar",
        )
        res = calc._calculate_z_only_fallback(
            mixture,
            300.0,
            50e5,
            volume_m3=None,
            standard_T=288.15,
            standard_P=101325.0,
            standard_name="ISO 13443",
        )
        assert res.heating is not None
        assert res.heating.hhv_mass > 0

    def test_mass_fraction_parity_coolprop_and_aga8(self):
        if not PYAGA8_AVAILABLE:
            pytest.skip("pyaga8 not available")
        mixture = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=80.0),
                GasComponent(name="CarbonDioxide", fraction=20.0),
            ],
            fraction_type="mass",
        )
        calc = ThermoCalculator()
        cp_res = calc.calculate_properties(mixture, 300.0, 50e5, backend="HEOS")
        aga_res = calculate_aga8(mixture, 300.0, 50e5, method="GERG-2008")
        assert aga_res.molar_mass == pytest.approx(cp_res.actual.molar_mass, rel=1e-3)
        assert aga_res.compressibility_factor == pytest.approx(
            cp_res.actual.compressibility_factor, rel=1e-2
        )

    def test_mass_fraction_converted_for_neqsim_and_jt_unit(self):
        mixture = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=80.0),
                GasComponent(name="CarbonDioxide", fraction=20.0),
            ],
            fraction_type="mass",
        )
        with patch("natural_gas_main.models.neqsim_calculator.NEQSIM_AVAILABLE", True):
            with patch("natural_gas_main.models.neqsim_calculator._jneqsim") as mock_jneqsim:
                mock_phase = MagicMock()
                mock_phase.getDensity.return_value = 40.0
                mock_phase.getMolarMass.return_value = 0.0184
                mock_phase.getZ.return_value = 0.90
                mock_phase.getEnthalpy.return_value = -500.0
                mock_phase.getEntropy.return_value = 3.0
                mock_phase.getCp.return_value = 2.2
                mock_phase.getCv.return_value = 1.6
                # Simulate Java method rejecting string arg -> fallback / 1e5
                mock_phase.getJouleThomsonCoefficient.side_effect = [TypeError("no arg"), 0.4]

                mock_fluid = MagicMock()
                mock_fluid.getPhase.return_value = mock_phase
                mock_fluid.getZ.return_value = 0.90
                mock_jneqsim.thermo.system.SystemSrkEos = MagicMock(return_value=mock_fluid)
                mock_jneqsim.thermodynamicoperations.ThermodynamicOperations = MagicMock()

                from natural_gas_main.models.neqsim_calculator import calculate_neqsim

                _, transport = calculate_neqsim(mixture, 300.0, 50e5, "neqsim-srk")
                added = {call.args[0]: call.args[1] for call in mock_fluid.addComponent.call_args_list}
                assert added["methane"] > 0.90  # ~0.916 molar, not 0.80 mass
                assert added["CO2"] < 0.10      # ~0.084 molar, not 0.20 mass
                assert transport.joule_thomson_coefficient == pytest.approx(4e-6)

    def test_z_comparison_timeout_does_not_block_on_shutdown(self, monkeypatch):
        calc = ThermoCalculator()
        mixture = GasMixture(
            components=[GasComponent(name="Methane", fraction=100.0)],
            fraction_type="molar",
        )
        monkeypatch.setattr(config, "Z_COMPARISON_TIMEOUT_S", 0.15)

        def slow_state(*args, **kwargs):
            time.sleep(1.5)
            raise RuntimeError("too slow")

        t0 = time.monotonic()
        with patch.object(calc, "_create_state", side_effect=slow_state):
            comps = calc._calculate_z_factor_comparison(mixture, 300.0, 50e5)
        elapsed = time.monotonic() - t0
        assert elapsed < 0.8
        assert isinstance(comps, list)

    def test_phase_envelope_timeout_does_not_block_on_shutdown(self, monkeypatch):
        calc = ThermoCalculator()
        mixture = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=90.0),
                GasComponent(name="Ethane", fraction=10.0),
            ],
            fraction_type="molar",
        )
        monkeypatch.setattr(config, "PHASE_ENVELOPE_TIMEOUT_S", 0.15)

        fake_state = MagicMock()
        def hang_envelope(*args, **kwargs):
            time.sleep(1.5)
        fake_state.build_phase_envelope.side_effect = hang_envelope

        t0 = time.monotonic()
        with patch.object(calc, "_create_state", return_value=fake_state):
            env = calc._calculate_phase_envelope(mixture, "SRK")
        elapsed = time.monotonic() - t0
        assert elapsed < 0.8
        assert env is None
