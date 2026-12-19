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


@pytest.mark.skipif(not PYAGA8_AVAILABLE, reason="pyaga8 not installed")
class TestAGA8Table4AndGERG2008Benchmarks:
    """Reference benchmarks across Gulf Coast, Amarillo, Ekofisk, High-CO2, High-N2 mixtures."""

    MIXTURES = {
        "GulfCoast": [
            ("Methane", 96.5222),
            ("Nitrogen", 0.2595),
            ("CarbonDioxide", 0.5956),
            ("Ethane", 1.8186),
            ("n-Propane", 0.4596),
            ("IsoButane", 0.0977),
            ("n-Butane", 0.1007),
            ("Isopentane", 0.0473),
            ("n-Pentane", 0.0324),
            ("n-Hexane", 0.0664),
        ],
        "Amarillo": [
            ("Methane", 90.6724),
            ("Nitrogen", 3.1284),
            ("CarbonDioxide", 0.4676),
            ("Ethane", 4.5279),
            ("n-Propane", 0.8280),
            ("IsoButane", 0.1037),
            ("n-Butane", 0.1563),
            ("Isopentane", 0.0321),
            ("n-Pentane", 0.0443),
            ("n-Hexane", 0.0393),
        ],
        "Ekofisk": [
            ("Methane", 85.9063),
            ("Nitrogen", 1.0068),
            ("CarbonDioxide", 1.4954),
            ("Ethane", 8.4919),
            ("n-Propane", 2.3015),
            ("IsoButane", 0.3486),
            ("n-Butane", 0.3506),
            ("Isopentane", 0.0509),
            ("n-Pentane", 0.0480),
        ],
        "HighCO2": [
            ("Methane", 81.2),
            ("Nitrogen", 3.0),
            ("CarbonDioxide", 11.5),
            ("Ethane", 3.1),
            ("n-Propane", 1.2),
        ],
        "HighN2": [
            ("Methane", 81.441),
            ("Nitrogen", 13.465),
            ("CarbonDioxide", 0.985),
            ("Ethane", 3.30),
            ("n-Propane", 0.605),
            ("IsoButane", 0.100),
            ("n-Butane", 0.104),
        ],
    }

    @pytest.mark.parametrize("mix_name", ["GulfCoast", "Amarillo", "Ekofisk", "HighCO2", "HighN2"])
    @pytest.mark.parametrize("temp_k,pres_pa", [(250.0, 5e6), (300.0, 12e6), (350.0, 30e6)])
    def test_gerg2008_vs_aga8_detail_pipeline_matrix(self, mix_name, temp_k, pres_pa):
        comps = [GasComponent(name=n, fraction=f) for n, f in self.MIXTURES[mix_name]]
        mix = GasMixture(components=comps, fraction_type="molar")
        gerg = calculate_aga8(mix, temp_k, pres_pa, "GERG-2008")
        detail = calculate_aga8(mix, temp_k, pres_pa, "AGA8-Detail")
        assert gerg.compressibility_factor == pytest.approx(detail.compressibility_factor, rel=0.005)
        assert gerg.density == pytest.approx(detail.density, rel=0.005)

    def test_pure_methane_gerg_matches_heos_tight(self):
        import CoolProp.CoolProp as CP

        mix = GasMixture(components=[GasComponent(name="Methane", fraction=100.0)], fraction_type="molar")
        for temp_k, pres_pa in [(250.0, 5e6), (300.0, 12e6), (350.0, 30e6)]:
            gerg = calculate_aga8(mix, temp_k, pres_pa, "GERG-2008")
            ref_z = CP.PropsSI("Z", "T", temp_k, "P", pres_pa, "Methane")
            ref_d = CP.PropsSI("D", "T", temp_k, "P", pres_pa, "Methane")
            assert gerg.compressibility_factor == pytest.approx(ref_z, rel=0.0005)
            assert gerg.density == pytest.approx(ref_d, rel=0.0005)

    def test_cross_eos_delta_enthalpy_entropy_datum_independent(self):
        mix = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=90.0),
                GasComponent(name="Ethane", fraction=6.0),
                GasComponent(name="Propane", fraction=2.0),
                GasComponent(name="Nitrogen", fraction=1.0),
                GasComponent(name="CarbonDioxide", fraction=1.0),
            ],
            fraction_type="molar",
        )
        res, _ = ThermoCalculator().calculate_with_fallback(
            mix, temperature_k=350.0, pressure_pa=10e6, preferred_backend="GERG-2008"
        )
        by_m = {c.method: c for c in res.z_factor_comparison}
        for m in ("GERG-2008", "AGA8-Detail", "HEOS", "SRK", "PR"):
            assert by_m[m].delta_enthalpy is not None
            assert by_m[m].delta_entropy is not None
            assert by_m[m].reference_datum is not None
        assert by_m["GERG-2008"].delta_enthalpy == pytest.approx(by_m["HEOS"].delta_enthalpy, rel=0.03)
        assert by_m["GERG-2008"].delta_entropy == pytest.approx(by_m["HEOS"].delta_entropy, rel=0.05)


class TestISO6976AndGPA2145Benchmarks:
    """ISO 6976:2016 multi-T1, wet-basis & GPA 2145/2172 Btu/SCF parity tests."""

    def test_iso6976_multicomponent_combustion_t1_and_wet_basis(self):
        mix = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=85.0),
                GasComponent(name="Ethane", fraction=6.0),
                GasComponent(name="n-Propane", fraction=2.5),
                GasComponent(name="IsoButane", fraction=0.5),
                GasComponent(name="n-Butane", fraction=0.5),
                GasComponent(name="Isopentane", fraction=0.2),
                GasComponent(name="n-Pentane", fraction=0.2),
                GasComponent(name="n-Hexane", fraction=0.1),
                GasComponent(name="Nitrogen", fraction=3.0),
                GasComponent(name="CarbonDioxide", fraction=1.5),
                GasComponent(name="Hydrogen", fraction=0.5),
            ],
            fraction_type="molar",
        )
        r_15_15 = calculate_iso6976_full(mix, T_combustion_k=288.15, T_metering_k=288.15, P_metering_pa=101325.0)
        r_25_0 = calculate_iso6976_full(mix, T_combustion_k=298.15, T_metering_k=273.15, P_metering_pa=101325.0)
        r_25_20 = calculate_iso6976_full(mix, T_combustion_k=298.15, T_metering_k=293.15, P_metering_pa=101325.0)
        assert r_15_15 and r_25_0 and r_25_20
        # 25 °C combustion mass HHV is ~0.12% lower than 15 °C combustion mass HHV per Kirchhoff shift
        assert r_25_20["hhv_mass"] < r_15_15["hhv_mass"]
        assert (r_15_15["hhv_mass"] - r_25_20["hhv_mass"]) / r_15_15["hhv_mass"] == pytest.approx(0.0011, abs=0.0005)
        # Metering temperature drives volumetric density ratio (20 °C vs 0 °C)
        assert r_25_0["hhv_vol"] > r_25_20["hhv_vol"] * 1.07

        # Water-saturated (Annex D) at 15 °C, 1 atm reduces dry volumetric HHV by P_sat/P0 (~1.68%)
        r_wet = calculate_iso6976_full(
            mix, T_combustion_k=288.15, T_metering_k=288.15, P_metering_pa=101325.0, water_saturated=True
        )
        assert r_wet is not None
        wet_drop = (r_15_15["hhv_vol"] - r_wet["hhv_vol"]) / r_15_15["hhv_vol"]
        assert 0.015 < wet_drop < 0.020

        # Guard > 2 bar returns None instead of clamping Z=0.5
        assert calculate_iso6976_full(mix, P_metering_pa=5_000_000.0) is None

    def test_gpa2172_pure_methane_btu_scf_and_display_unit_systems(self):
        from webapp.backend.app.schemas import STANDARD_CONDITIONS

        ch4 = GasMixture(components=[GasComponent(name="Methane", fraction=100.0)], fraction_type="molar")
        calc = ThermoCalculator()
        t_aga, p_aga, lbl_aga = STANDARD_CONDITIONS["AGA"]
        t_norm, p_norm, lbl_norm = STANDARD_CONDITIONS["Normal"]
        t_iso, p_iso, lbl_iso = STANDARD_CONDITIONS["ISO_13443"]

        res_norm, _ = calc.calculate_with_fallback(ch4, 300.0, 5e6, "HEOS", standard_T=t_norm, standard_P=p_norm, standard_name=lbl_norm)
        res_iso, _ = calc.calculate_with_fallback(ch4, 300.0, 5e6, "HEOS", standard_T=t_iso, standard_P=p_iso, standard_name=lbl_iso)
        res_aga, _ = calc.calculate_with_fallback(ch4, 300.0, 5e6, "HEOS", standard_T=t_aga, standard_P=p_aga, standard_name=lbl_aga)

        assert res_iso.heating and res_norm.heating and res_aga.heating
        # Pure CH4 at 60 °F, 14.696 psia ~ 1010 Btu/SCF; at 14.73 psia ~ 1012.3 Btu/SCF
        assert 1007.0 < res_iso.heating.hhv_btu_scf < 1013.0
        assert 1007.0 < res_norm.heating.hhv_btu_scf < 1013.0
        assert res_aga.heating.hhv_btu_scf > res_iso.heating.hhv_btu_scf

        # Imperial display row for HHV (Hacimsel) must match hhv_btu_scf (no 5.7% Normal bias)
        imp_rows = dict((lbl, float(val)) for lbl, val, unit in res_norm.to_display_list("Imperial") if label_is_hhv_vol(lbl, unit))
        assert imp_rows["HHV (Hacimsel)"] == pytest.approx(res_norm.heating.hhv_btu_scf, abs=0.05)


def label_is_hhv_vol(lbl: str, unit: str) -> bool:
    return lbl == "HHV (Hacimsel)" and unit == "Btu/SCF"


class TestEngineeringAccuracyRegressions:
    """Verification of Wave 1 & Wave 2 accuracy fixes."""

    def test_hammerschmidt_50bar_realistic(self):
        mix = GasMixture(components=[GasComponent(name="Methane", fraction=95.0), GasComponent(name="Propane", fraction=5.0)])
        calc = ThermoCalculator()
        hyd = calc._calculate_hydrate_formation(280.0, 50e5, 0.60, mixture=mix)
        assert hyd is not None
        # Hammerschmidt (1934) at 50 bar (725.2 psia) gives ~14.5 °C (287.6 K), not -6.7 °C
        assert hyd.t_hydrate_hammerschmidt == pytest.approx(287.65, abs=0.8)
        assert hyd.water_content_mg_sm3 is not None and hyd.water_content_mg_sm3 > 0

    def test_real_gas_isentropic_kappa_coolprop_matches_gerg(self):
        mix = GasMixture(components=[GasComponent(name="Methane", fraction=100.0)])
        calc = ThermoCalculator()
        res_heos, _ = calc.calculate_with_fallback(mix, 300.0, 100e5, "HEOS")
        assert res_heos.actual.isentropic_exponent is not None
        if PYAGA8_AVAILABLE:
            res_gerg = calculate_aga8(mix, 300.0, 100e5, "GERG-2008")
            assert res_heos.actual.isentropic_exponent == pytest.approx(res_gerg.isentropic_exponent, rel=0.015)

    def test_twophase_c1_c6_warning_and_no_negative_kappa(self):
        mix = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=80.0),
                GasComponent(name="Ethane", fraction=10.0),
                GasComponent(name="n-Propane", fraction=5.0),
                GasComponent(name="n-Butane", fraction=3.0),
                GasComponent(name="n-Pentane", fraction=2.0),
            ],
            fraction_type="molar",
        )
        res, _ = ThermoCalculator().calculate_with_fallback(mix, 220.0, 50e5, "HEOS")
        assert res.actual.phase_warning is not None
        assert res.actual.isentropic_exponent is None
        assert res.actual.speed_of_sound is None

    def test_phase_envelope_cricondentherm_not_truncated(self):
        mix = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=85.0),
                GasComponent(name="Ethane", fraction=8.0),
                GasComponent(name="n-Propane", fraction=4.0),
                GasComponent(name="n-Butane", fraction=2.0),
                GasComponent(name="n-Heptane", fraction=1.0),
            ],
            fraction_type="molar",
        )
        res, _ = ThermoCalculator().calculate_with_fallback(mix, 300.0, 50e5, "HEOS")
        assert res.phase_envelope is not None
        assert res.phase_envelope.cricondentherm_t is not None and res.phase_envelope.cricondentherm_t > 315.0
        assert res.phase_envelope.cricondenbar_p is not None and res.phase_envelope.cricondenbar_p > 120e5

    def test_cubic_bips_improve_srk_pr_co2_accuracy(self):
        import CoolProp.CoolProp as CP

        mix = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=80.0),
                GasComponent(name="CarbonDioxide", fraction=20.0),
            ],
            fraction_type="molar",
        )
        z_heos = CP.PropsSI("Z", "T", 270.0, "P", 100e5, "Methane[0.8]&CarbonDioxide[0.2]")
        res_pr, _ = ThermoCalculator().calculate_with_fallback(mix, 270.0, 100e5, "PR")
        rel_err = abs(res_pr.actual.compressibility_factor - z_heos) / z_heos
        assert rel_err < 0.03

    def test_fuzzy_matching_and_formula_safety(self):
        assert GasMixture._format_gas_name_for_coolprop("CH4") == "Methane"
        assert GasMixture._format_gas_name_for_coolprop("SO2") == "SulfurDioxide"
        assert GasMixture._format_gas_name_for_coolprop("Toluene").lower() != "ethylene"
        assert GasMixture._format_gas_name_for_coolprop("Ethanol").lower() != "methanol"

    def test_scm_equals_ncm_under_normal_conditions(self):
        mix = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=92.0),
                GasComponent(name="Ethane", fraction=5.0),
                GasComponent(name="Nitrogen", fraction=3.0),
            ],
            fraction_type="molar",
        )
        calc = ThermoCalculator()
        for backend in ("HEOS", "SRK", "GERG-2008"):
            res, _ = calc.calculate_with_fallback(
                mix, 300.0, 50e5, preferred_backend=backend, volume_m3=100.0,
                standard_T=273.15, standard_P=101325.0,
            )
            assert res.volume_conversion is not None
            assert res.volume_conversion.normal_volume == pytest.approx(res.volume_conversion.standard_volume, rel=1e-9)

    def test_gauge_pressure_zero_parity_and_sbv_z_factor(self):
        import CoolProp.CoolProp as CP
        from natural_gas_main.core.converters import convert_pressure_to_Pa
        from natural_gas_main.models.z_factor import StandingKatzZFactor

        assert convert_pressure_to_Pa(0.0, "bar(g)") == pytest.approx(101325.0, abs=1e-6)
        assert convert_pressure_to_Pa(0.0, "psi(g)") == pytest.approx(101325.0, rel=1e-5)

        rich_mix = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=70.0),
                GasComponent(name="Ethane", fraction=10.0),
                GasComponent(name="n-Propane", fraction=8.0),
                GasComponent(name="n-Pentane", fraction=6.0),
                GasComponent(name="n-Heptane", fraction=6.0),
            ],
            fraction_type="molar",
        )
        sk = StandingKatzZFactor(CP)
        pseudo = sk.pseudo_critical(rich_mix)
        z_dak = sk.dak(150e5 / pseudo.pressure_pa, 350.0 / pseudo.temperature_k)
        s_heos = ThermoCalculator()._create_state(rich_mix, 350.0, 150e5, "HEOS")
        z_heos = s_heos.compressibility_factor()
        assert abs(z_dak - z_heos) / z_heos < 0.02

        with pytest.raises(ValueError):
            sk.ann10(35.0, 0.7)
        with pytest.raises(ValueError):
            sk.ann5(-1.0, 1.5)

        h2_pc = StandingKatzZFactor.sutton_pseudo_critical(0.3118, y_h2=0.5)
        assert 95.0 < h2_pc.temperature_k < 130.0

    def test_transport_water_dew_point_and_inhibitor_depression(self):
        calc = ThermoCalculator()
        wet_mix = GasMixture(
            components=[
                GasComponent(name="Methane", fraction=96.0),
                GasComponent(name="Water", fraction=2.0),
                GasComponent(name="Methanol", fraction=2.0),
            ],
            fraction_type="molar",
        )
        res, _ = calc.calculate_with_fallback(wet_mix, 280.0, 50e5, "SRK")
        assert res.actual.viscosity is not None and res.actual.viscosity > 0
        assert res.actual.thermal_conductivity is not None and res.actual.thermal_conductivity > 0
        assert res.hydrate is not None
        assert res.hydrate.water_dew_point_k is not None and res.hydrate.water_dew_point_k > 250.0
        assert res.hydrate.inhibitor_depression_k is not None and res.hydrate.inhibitor_depression_k > 10.0

    def test_web_sweep_gauge_normalize_non_aga8_and_bounds(self):
        from fastapi.testclient import TestClient
        from webapp.backend.app.main import create_app

        client = TestClient(create_app())
        resp = client.post(
            "/api/sweep",
            json={
                "components": [
                    {"name": "Methane", "fraction": 45.0},
                    {"name": "n-Undecane", "fraction": 5.0},
                ],
                "fraction_type": "molar",
                "normalize": True,
                "backend": "GERG-2008",
                "sweep_axis": "pressure",
                "start": 0.0,
                "end": 10.0,
                "steps": 3,
                "fixed_value": 25.0,
                "temperature_unit": "°C",
                "pressure_unit": "bar(g)",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["backend_used"] in ("SRK", "PR", "HEOS")
        assert data["points"][-1]["axis_value"] == pytest.approx(10.0)
        assert data["points"][0]["p_pa"] == pytest.approx(101325.0, rel=1e-4)

        bad = client.post(
            "/api/sweep",
            json={
                "components": [{"name": "Methane", "fraction": 100.0}],
                "sweep_axis": "pressure",
                "start": 10.0,
                "end": 10.0,
                "steps": 3,
                "fixed_value": 25.0,
            },
        )
        assert bad.status_code == 422
