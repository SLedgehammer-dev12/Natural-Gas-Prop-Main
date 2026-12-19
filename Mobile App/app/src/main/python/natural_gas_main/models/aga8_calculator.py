"""
AGA8 (GERG-2008 / AGA8-Detail) calculation module.

Delegates natural gas property calculations to the pyaga8 library.
Kept separate from the main ThermoCalculator to maintain modularity
and reduce file size.
"""

from __future__ import annotations

import logging
import math
import os
import threading
from typing import Any, Dict, Optional

from natural_gas_main.models.calculation_result import ActualConditionResults
from natural_gas_main.core.exceptions import BackendNotAvailableError

PYAGA8_AVAILABLE = False

try:
    import pyaga8
    PYAGA8_AVAILABLE = True
    logging.info("pyaga8 başarıyla yüklendi")
except ImportError as e:
    logging.error(f"pyaga8 içe aktarılamadı: {e}")

AGA8_MAPPING: Dict[str, str] = {
    "methane": "methane",
    "ethane": "ethane",
    "n-propane": "propane",
    "propane": "propane",
    "n-butane": "n_butane",
    "isobutane": "isobutane",
    "n-pentane": "n_pentane",
    "isopentane": "isopentane",
    "n-hexane": "hexane",
    "n-heptane": "heptane",
    "n-octane": "octane",
    "n-nonane": "nonane",
    "n-decane": "decane",
    "hydrogen": "hydrogen",
    "oxygen": "oxygen",
    "carbonmonoxide": "carbon_monoxide",
    "water": "water",
    "hydrogensulfide": "hydrogen_sulfide",
    "helium": "helium",
    "argon": "argon",
    "carbondioxide": "carbon_dioxide",
    "nitrogen": "nitrogen",
}

# os.dup2 on stderr is process-global, so AGA8 engine calls that temporarily
# redirect fd 2 (to hide Rust panic messages) must be serialized. Without this
# lock, two concurrent AGA8 calculations (e.g. the parallel Z-factor
# comparison) would corrupt each other's file descriptors.
_AGA8_CALC_LOCK = threading.Lock()


def lee_gonzalez_eakin_viscosity_cp(
    temperature_k: float,
    density_kg_m3: float,
    molar_mass_kg_mol: float,
) -> Optional[float]:
    """Calculate natural gas viscosity in cP using Lee-Gonzalez-Eakin (1966)."""
    if (
        not math.isfinite(temperature_k)
        or not math.isfinite(density_kg_m3)
        or not math.isfinite(molar_mass_kg_mol)
        or temperature_k <= 0
        or density_kg_m3 <= 0
        or molar_mass_kg_mol <= 0
    ):
        return None
    t_r = temperature_k * 1.8
    mw = molar_mass_kg_mol * 1000.0
    rho_g_cm3 = density_kg_m3 / 1000.0
    k = ((9.379 + 0.01607 * mw) * (t_r ** 1.5)) / (209.2 + 19.26 * mw + t_r)
    x = 3.448 + (986.4 / t_r) + 0.01009 * mw
    y = 2.447 - 0.2224 * x
    mu = 1e-4 * k * math.exp(x * (rho_g_cm3 ** y))
    return mu if math.isfinite(mu) and mu > 0 else None


def _heos_transport_lookup(
    mixture: Any,
    temperature_k: float,
    pressure_pa: float,
    prop: str,
) -> Optional[float]:
    """Try CoolProp HEOS transport property for mixtures supported by HEOS."""
    if mixture is None or not math.isfinite(temperature_k) or not math.isfinite(pressure_pa):
        return None
    try:
        if mixture.check_heos_compatibility():
            return None
        import CoolProp.CoolProp as CP

        st = CP.AbstractState("HEOS", mixture.to_coolprop_string())
        fractions = mixture.get_decimal_fractions()
        if mixture.fraction_type == "molar":
            st.set_mole_fractions(fractions)
        else:
            st.set_mass_fractions(fractions)
        st.update(CP.PT_INPUTS, pressure_pa, temperature_k)
        val = st.viscosity() / 0.001 if prop == "viscosity" else st.conductivity()
        return float(val) if val is not None and math.isfinite(val) and val > 0 else None
    except Exception:
        return None


def estimate_gas_viscosity_cp(
    mixture: Any,
    temperature_k: float,
    pressure_pa: float,
    density_kg_m3: float,
    molar_mass_kg_mol: float,
) -> Optional[float]:
    """Estimate natural gas viscosity (cP) via CoolProp HEOS or CKB-corrected LGE."""
    mu_heos = _heos_transport_lookup(mixture, temperature_k, pressure_pa, "viscosity")
    if mu_heos is not None:
        return mu_heos

    mu = lee_gonzalez_eakin_viscosity_cp(temperature_k, density_kg_m3, molar_mass_kg_mol)
    if mu is None:
        return None

    # Carr-Kobayashi-Burrows (1954) additive corrections for N2, CO2, H2S
    if mixture is not None:
        try:
            mole_fracs = mixture.to_molar_fractions()
            sg = max(0.2, (molar_mass_kg_mol * 1000.0) / 28.96546)
            log_sg = math.log10(sg)
            y_n2 = 0.0
            y_co2 = 0.0
            y_h2s = 0.0
            for raw_name, y in mole_fracs.items():
                cp_name = mixture._format_gas_name_for_coolprop(raw_name).lower()
                if cp_name == "nitrogen":
                    y_n2 += y
                elif cp_name == "carbondioxide":
                    y_co2 += y
                elif cp_name == "hydrogensulfide":
                    y_h2s += y
            d_n2 = y_n2 * (8.48e-3 * log_sg + 9.59e-3)
            d_co2 = y_co2 * (9.08e-3 * log_sg + 6.24e-3)
            d_h2s = y_h2s * (8.49e-3 * log_sg + 3.73e-3)
            mu_corr = mu + d_n2 + d_co2 + d_h2s
            if math.isfinite(mu_corr) and mu_corr > 0:
                mu = mu_corr
        except Exception:
            pass
    return mu


def estimate_thermal_conductivity_w_mk(
    mixture: Any,
    temperature_k: float,
    pressure_pa: float,
    density_kg_m3: float,
    molar_mass_kg_mol: float,
    cp_kj_kg_k: Optional[float],
    cv_kj_kg_k: Optional[float],
    viscosity_cp: Optional[float],
) -> Optional[float]:
    """Estimate gas thermal conductivity (W/m·K) via HEOS or Modified Eucken + dense correction."""
    k_heos = _heos_transport_lookup(mixture, temperature_k, pressure_pa, "conductivity")
    if k_heos is not None:
        return k_heos

    if (
        viscosity_cp is None
        or cv_kj_kg_k is None
        or not math.isfinite(viscosity_cp)
        or not math.isfinite(cv_kj_kg_k)
        or viscosity_cp <= 0
        or cv_kj_kg_k <= 0
        or molar_mass_kg_mol <= 0
    ):
        return None

    _ = cp_kj_kg_k
    mu_pa_s = viscosity_cp * 0.001
    cv_j_kg_k = cv_kj_kg_k * 1000.0
    r_spec = 8.314462618 / molar_mass_kg_mol
    # Modified Eucken (low-pressure dilute gas)
    k_0 = mu_pa_s * (1.32 * cv_j_kg_k + 1.77 * r_spec)
    # Dense-gas pressure enhancement (Stiel-Thodos style exponential on reduced density)
    rho_pc_approx = 180.0
    rho_r = max(0.0, density_kg_m3 / rho_pc_approx) if math.isfinite(density_kg_m3) else 0.0
    k_est = k_0 + 0.0045 * (math.exp(0.6 * min(rho_r, 3.0)) - 1.0)
    return k_est if math.isfinite(k_est) and k_est > 0 else None


def _run_aga8_engine(engine: Any, method: str, temperature_k: float, pressure_pa: float) -> None:
    """Execute pyaga8 density and property calculations."""
    try:
        if method == "GERG-2008":
            engine.calc_density(0)
        else:
            engine.calc_density()
        engine.calc_properties()
    except (KeyboardInterrupt, SystemExit):
        raise
    except BaseException as e:
        # pyo3_runtime.PanicException inherits from BaseException, not Exception;
        # normalize into ValueError so caller fallback chains keep working.
        raise ValueError(
            f"AGA8 {method} density calculation failed at "
            f"T={temperature_k} K, P={pressure_pa} Pa: {e}"
        ) from e


def calculate_aga8(
    mixture,
    temperature_k: float,
    pressure_pa: float,
    method: str = "GERG-2008",
) -> ActualConditionResults:
    """
    Calculate thermodynamic properties using AGA8-based methods.

    Args:
        mixture: GasMixture instance with component fractions.
        temperature_k: Temperature in Kelvin.
        pressure_pa: Pressure in Pascals.
        method: "GERG-2008" or "AGA8-Detail".

    Returns:
        ActualConditionResults with density, Z, enthalpy etc.

    Raises:
        BackendNotAvailableError: If pyaga8 is not installed.
        ValueError: If total valid AGA8 fraction < 0.99.
    """
    if not PYAGA8_AVAILABLE:
        raise BackendNotAvailableError(method)

    logger = logging.getLogger(__name__)

    if method not in ("GERG-2008", "AGA8-Detail"):
        logger.warning(
            f"Bilinmeyen AGA8 metodu '{method}', AGA8-Detail kullanılıyor."
        )
        method = "AGA8-Detail"

    comp = pyaga8.Composition()
    mole_fractions = mixture.to_molar_fractions()

    sum_fractions = 0.0
    unmapped_gases = []
    aga8_totals: Dict[str, float] = {}
    for gas_name, val in mole_fractions.items():
        coolprop_name = mixture._format_gas_name_for_coolprop(gas_name).lower()
        aga8_name = AGA8_MAPPING.get(coolprop_name)
        if aga8_name:
            # Accumulate in Python dict because pyaga8.Composition attributes are write-only
            aga8_totals[aga8_name] = aga8_totals.get(aga8_name, 0.0) + val
            sum_fractions += val
        else:
            unmapped_gases.append(gas_name)
            logger.warning(
                f"Bileşen {gas_name} AGA8 standardında desteklenmiyor. Yoksayılıyor."
            )

    if sum_fractions < 0.95:
        raise ValueError(
            f"AGA8 için geçerli gazların toplamı {sum_fractions:.4f} (< 0.95). "
            f"Atlanan bileşenler: {', '.join(unmapped_gases)}. AGA8 kullanılamaz."
        )

    if unmapped_gases and sum_fractions >= 0.95:
        logger.warning(
            f"AGA8'de tanınmayan eser bileşenler: {', '.join(unmapped_gases)}. "
            f"Bunlar yoksayılacak, kalan oranlar yeniden ölçeklenecek."
        )

    if abs(sum_fractions - 1.0) > 1e-5:
        for aga8_name, current in aga8_totals.items():
            setattr(comp, aga8_name, current / sum_fractions)
    else:
        for aga8_name, current in aga8_totals.items():
            setattr(comp, aga8_name, current)

    engine: Any = pyaga8.Gerg2008() if method == "GERG-2008" else pyaga8.Detail()
    try:
        engine.set_composition(comp)
    except Exception as e:
        raise ValueError(f"AGA8 set_composition hatası: {e}")

    engine.temperature = temperature_k
    engine.pressure = pressure_pa / 1000.0

    if os.environ.get("NGPROP_WEB_MODE") == "1":
        _run_aga8_engine(engine, method, temperature_k, pressure_pa)
    else:
        # Redirect fd 2 to suppress Rust panic messages from pyaga8.
        # os.dup2 is process-wide, so the whole block is guarded by a lock to keep
        # other threads' error streams intact. Guard os.dup(2) for --noconsole GUI builds.
        with _AGA8_CALC_LOCK:
            old_fd = None
            try:
                old_fd = os.dup(2)
                devnull_fd = os.open(os.devnull, os.O_WRONLY)
                try:
                    os.dup2(devnull_fd, 2)
                finally:
                    os.close(devnull_fd)
            except OSError:
                if old_fd is not None:
                    os.close(old_fd)
                    old_fd = None
            try:
                _run_aga8_engine(engine, method, temperature_k, pressure_pa)
            finally:
                if old_fd is not None:
                    try:
                        os.dup2(old_fd, 2)
                    finally:
                        os.close(old_fd)

    density_kg_m3 = engine.d * engine.mm
    molar_mass_kg_mol = engine.mm / 1000.0
    raw_jt = getattr(engine, "jt", None)
    jt_k_per_pa = (
        raw_jt / 1000.0
        if isinstance(raw_jt, (int, float)) and math.isfinite(raw_jt)
        else None
    )
    viscosity_cp = estimate_gas_viscosity_cp(
        mixture, temperature_k, pressure_pa, density_kg_m3, molar_mass_kg_mol
    )
    cp_kj_kg_k = engine.cp / engine.mm
    cv_kj_kg_k = engine.cv / engine.mm
    k_therm = estimate_thermal_conductivity_w_mk(
        mixture,
        temperature_k,
        pressure_pa,
        density_kg_m3,
        molar_mass_kg_mol,
        cp_kj_kg_k,
        cv_kj_kg_k,
        viscosity_cp,
    )

    return ActualConditionResults(
        temperature=temperature_k,
        pressure=pressure_pa,
        density=density_kg_m3,
        molar_mass=molar_mass_kg_mol,
        compressibility_factor=engine.z,
        internal_energy=engine.u / engine.mm,
        enthalpy=engine.h / engine.mm,
        entropy=engine.s / engine.mm,
        cp=cp_kj_kg_k,
        cv=cv_kj_kg_k,
        isentropic_exponent=engine.kappa,
        speed_of_sound=engine.w,
        viscosity=viscosity_cp,
        thermal_conductivity=k_therm,
        joule_thomson_coefficient=jt_k_per_pa,
    )
