"""Standard reference benchmarks for ISO 6976:2016, Btu/SCF, and GERG-2008 / AGA8."""

from __future__ import annotations

import pytest

from natural_gas_main.models.aga8_calculator import PYAGA8_AVAILABLE, calculate_aga8
from natural_gas_main.models.calculator import ThermoCalculator
from natural_gas_main.models.gas_data import GasComponent, GasMixture
from natural_gas_main.models.iso6976 import calculate_iso6976_full


class TestISO6976RealGasBenchmarks:
    def test_pure_methane_at_15c_iso6976(self):
        mixture = GasMixture(
            components=[GasComponent(name="Methane", fraction=100.0)],
            fraction_type="molar",
        )
        res = calculate_iso6976_full(mixture, T_combustion_k=288.15, T_metering_k=288.15, P_metering_pa=101325.0)
        assert res is not None
        assert res["z_metering"] == pytest.approx(0.99802, rel=0.001)
        assert res["hhv_vol"] == pytest.approx(37.781, rel=0.002)
        assert res["relative_density"] == pytest.approx(0.5547, rel=0.002)
        assert res["wobbe_index"] == pytest.approx(50.727, rel=0.002)

    def test_multicomponent_normal_vs_iso15_and_btu_scf_invariance(self):
        mixture = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=89.0),
                GasComponent(name="Ethane", fraction=5.5),
                GasComponent(name="Propane", fraction=2.0),
                GasComponent(name="n-Butane", fraction=0.5),
                GasComponent(name="Nitrogen", fraction=2.0),
                GasComponent(name="CarbonDioxide", fraction=1.0),
            ],
            fraction_type="molar",
        )
        iso_0 = calculate_iso6976_full(mixture, T_combustion_k=273.15, T_metering_k=273.15, P_metering_pa=101325.0)
        iso_15 = calculate_iso6976_full(mixture, T_combustion_k=288.15, T_metering_k=288.15, P_metering_pa=101325.0)
        assert iso_0 is not None and iso_15 is not None
        assert 0.995 < iso_0["z_metering"] < 0.999
        assert 0.996 < iso_15["z_metering"] < 0.999
        # 0 °C volumetric HHV must be ~5.5% higher than 15 °C due to ideal gas density ratio
        assert iso_0["hhv_vol"] / iso_15["hhv_vol"] == pytest.approx(288.15 / 273.15, rel=0.003)

        # Calculator hhv_btu_scf must remain invariant between Normal (0 °C) and ISO 13443 (15 °C)
        calc = ThermoCalculator()
        res_0, _ = calc.calculate_with_fallback(
            mixture, temperature_k=288.15, pressure_pa=5e6,
            preferred_backend="GERG-2008", standard_T=273.15, standard_P=101325.0,
        )
        res_15, _ = calc.calculate_with_fallback(
            mixture, temperature_k=288.15, pressure_pa=5e6,
            preferred_backend="GERG-2008", standard_T=288.15, standard_P=101325.0,
        )
        assert res_0.heating is not None and res_15.heating is not None
        assert res_0.heating.hhv_btu_scf == pytest.approx(res_15.heating.hhv_btu_scf, rel=0.005)


@pytest.mark.skipif(not PYAGA8_AVAILABLE, reason="pyaga8 not installed")
class TestGERG2008AndAGA8TightBenchmarks:
    def test_pure_methane_300k_5mpa_tight_tolerance(self):
        import CoolProp.CoolProp as CP

        mixture = GasMixture(
            components=[GasComponent(name="Methane", fraction=100.0)],
            fraction_type="molar",
        )
        gerg = calculate_aga8(mixture, 300.0, 5_000_000.0, "GERG-2008")
        ref_z = CP.PropsSI("Z", "T", 300.0, "P", 5_000_000.0, "Methane")
        ref_d = CP.PropsSI("D", "T", 300.0, "P", 5_000_000.0, "Methane")
        ref_w = CP.PropsSI("speed_of_sound", "T", 300.0, "P", 5_000_000.0, "Methane")

        # GERG-2008 must match CoolProp Setzmann-Wagner HEOS reference within 0.1%
        assert gerg.compressibility_factor == pytest.approx(ref_z, rel=0.001)
        assert gerg.density == pytest.approx(ref_d, rel=0.001)
        assert gerg.speed_of_sound == pytest.approx(ref_w, rel=0.001)

    def test_natural_gas_gerg_vs_aga8_tight_agreement(self):
        mixture = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=90.0),
                GasComponent(name="Ethane", fraction=5.0),
                GasComponent(name="Propane", fraction=2.0),
                GasComponent(name="Nitrogen", fraction=2.0),
                GasComponent(name="CarbonDioxide", fraction=1.0),
            ],
            fraction_type="molar",
        )
        gerg = calculate_aga8(mixture, 288.15, 5_000_000.0, "GERG-2008")
        detail = calculate_aga8(mixture, 288.15, 5_000_000.0, "AGA8-Detail")
        assert gerg.compressibility_factor == pytest.approx(detail.compressibility_factor, rel=0.002)
        assert gerg.density == pytest.approx(detail.density, rel=0.002)


class TestTransportAndZFactorRefinements:
    @pytest.mark.skipif(not PYAGA8_AVAILABLE, reason="pyaga8 not installed")
    def test_gerg2008_provides_jt_and_lge_viscosity_for_web_display(self):
        mixture = GasMixture(
            components=[GasComponent(name="Methane", fraction=100.0)],
            fraction_type="molar",
        )
        res, backend = ThermoCalculator().calculate_with_fallback(
            mixture, temperature_k=300.0, pressure_pa=5_000_000.0, preferred_backend="GERG-2008"
        )
        assert backend == "GERG-2008"
        # Pure CH4 at 300 K, 5 MPa: mu ~ 0.0124 cP, JT ~ 3.94e-6 K/Pa
        assert res.actual.viscosity == pytest.approx(0.0124, rel=0.05)
        assert res.actual.joule_thomson_coefficient == pytest.approx(3.94e-6, rel=0.05)
        rows = res.to_display_list("SI")
        labels = {label for label, _, _ in rows}
        assert "Viskozite (μ)" in labels
        assert "Joule-Thomson Katsayısı" in labels

    def test_coolprop_mixture_provides_jt_and_viscosity(self):
        mixture = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=90.0),
                GasComponent(name="Ethane", fraction=7.0),
                GasComponent(name="Nitrogen", fraction=3.0),
            ],
            fraction_type="molar",
        )
        res, _ = ThermoCalculator().calculate_with_fallback(
            mixture, temperature_k=288.15, pressure_pa=5_000_000.0, preferred_backend="SRK"
        )
        assert res.actual.viscosity is not None and res.actual.viscosity > 0.008
        assert res.actual.joule_thomson_coefficient is not None and res.actual.joule_thomson_coefficient > 0

    def test_wichert_aziz_continuous_around_one_percent_co2(self):
        import CoolProp.CoolProp as CP
        from natural_gas_main.models.z_factor import StandingKatzZFactor

        sk = StandingKatzZFactor(CP)
        m_low = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=99.1),
                GasComponent(name="CarbonDioxide", fraction=0.9),
            ],
            fraction_type="molar",
        )
        m_high = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=98.9),
                GasComponent(name="CarbonDioxide", fraction=1.1),
            ],
            fraction_type="molar",
        )
        p_low = sk.pseudo_critical(m_low)
        p_high = sk.pseudo_critical(m_high)
        # Should vary smoothly (< 0.5 K jump, not the old ~2 K step discontinuity)
        assert abs(p_high.temperature_k - p_low.temperature_k) < 0.6
