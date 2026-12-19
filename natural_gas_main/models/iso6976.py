"""
ISO 6976:2016 — Natural gas — Calculation of calorific values.

Provides stoichiometric HHV/LHV calculation per ISO 6976:2016.
Base table ``ISO6976_DATA`` stores 15 °C (288.15 K), 101.325 kPa ideal-gas properties;
``calculate_iso6976_full`` adjusts combustion enthalpy across combustion reference
temperatures T1 (0 °C, 15 °C, 20 °C, 25 °C, 60 °F) and computes real-gas properties at
metering conditions (T2, P2).

Components not in this database fall back to CoolProp/reference methods.
"""

ISO6976_DATA = {
    "Methane": {
        "hhv_mass": 55.575,
        "lhv_mass": 50.046,
        "hhv_vol": 37.706,
        "lhv_vol": 33.955,
        "density_ideal": 0.6785,
    },
    "Ethane": {
        "hhv_mass": 51.951,
        "lhv_mass": 47.521,
        "hhv_vol": 66.066,
        "lhv_vol": 60.432,
        "density_ideal": 1.2717,
    },
    "Propane": {
        "hhv_mass": 50.368,
        "lhv_mass": 46.333,
        "hhv_vol": 93.931,
        "lhv_vol": 86.406,
        "density_ideal": 1.8649,
    },
    "n-Propane": {
        "hhv_mass": 50.368,
        "lhv_mass": 46.333,
        "hhv_vol": 93.931,
        "lhv_vol": 86.406,
        "density_ideal": 1.8649,
    },
    "n-Butane": {
        "hhv_mass": 49.546,
        "lhv_mass": 45.724,
        "hhv_vol": 121.789,
        "lhv_vol": 112.394,
        "density_ideal": 2.4581,
    },
    "IsoButane": {
        "hhv_mass": 49.416,
        "lhv_mass": 45.594,
        "hhv_vol": 121.470,
        "lhv_vol": 112.075,
        "density_ideal": 2.4581,
    },
    "n-Pentane": {
        "hhv_mass": 49.011,
        "lhv_mass": 45.367,
        "hhv_vol": 149.552,
        "lhv_vol": 138.433,
        "density_ideal": 3.0514,
    },
    "Isopentane": {
        "hhv_mass": 48.939,
        "lhv_mass": 45.295,
        "hhv_vol": 149.332,
        "lhv_vol": 138.213,
        "density_ideal": 3.0514,
    },
    "Neopentane": {
        "hhv_mass": 48.774,
        "lhv_mass": 45.146,
        "hhv_vol": 148.829,
        "lhv_vol": 137.759,
        "density_ideal": 3.0514,
    },
    "n-Hexane": {
        "hhv_mass": 48.704,
        "lhv_mass": 45.105,
        "hhv_vol": 177.507,
        "lhv_vol": 164.390,
        "density_ideal": 3.6446,
    },
    "n-Heptane": {
        "hhv_mass": 48.445,
        "lhv_mass": 44.887,
        "hhv_vol": 205.300,
        "lhv_vol": 190.222,
        "density_ideal": 4.2378,
    },
    "n-Octane": {
        "hhv_mass": 48.227,
        "lhv_mass": 44.715,
        "hhv_vol": 232.985,
        "lhv_vol": 216.018,
        "density_ideal": 4.8310,
    },
    "n-Nonane": {
        "hhv_mass": 48.190,
        "lhv_mass": 44.680,
        "hhv_vol": 261.397,
        "lhv_vol": 242.358,
        "density_ideal": 5.4243,
    },
    "n-Decane": {
        "hhv_mass": 48.100,
        "lhv_mass": 44.600,
        "hhv_vol": 289.447,
        "lhv_vol": 268.385,
        "density_ideal": 6.0176,
    },
    "Nitrogen": {
        "hhv_mass": 0.0,
        "lhv_mass": 0.0,
        "hhv_vol": 0.0,
        "lhv_vol": 0.0,
        "density_ideal": 1.1848,
    },
    "CarbonDioxide": {
        "hhv_mass": 0.0,
        "lhv_mass": 0.0,
        "hhv_vol": 0.0,
        "lhv_vol": 0.0,
        "density_ideal": 1.8613,
    },
    "Hydrogen": {
        "hhv_mass": 141.948,
        "lhv_mass": 119.956,
        "hhv_vol": 12.101,
        "lhv_vol": 10.226,
        "density_ideal": 0.08525,
    },
    "CarbonMonoxide": {
        "hhv_mass": 10.100,
        "lhv_mass": 10.100,
        "hhv_vol": 11.964,
        "lhv_vol": 11.964,
        "density_ideal": 1.1846,
    },
    "HydrogenSulfide": {
        "hhv_mass": 16.495,
        "lhv_mass": 15.192,
        "hhv_vol": 23.776,
        "lhv_vol": 21.898,
        "density_ideal": 1.4414,
    },
    # Non-combustibles (zero HHV/LHV, 15 °C ideal density needed for mixture calc)
    "Oxygen": {
        "hhv_mass": 0.0,
        "lhv_mass": 0.0,
        "hhv_vol": 0.0,
        "lhv_vol": 0.0,
        "density_ideal": 1.3533,
    },
    "Argon": {
        "hhv_mass": 0.0,
        "lhv_mass": 0.0,
        "hhv_vol": 0.0,
        "lhv_vol": 0.0,
        "density_ideal": 1.6895,
    },
    "Helium": {
        "hhv_mass": 0.0,
        "lhv_mass": 0.0,
        "hhv_vol": 0.0,
        "lhv_vol": 0.0,
        "density_ideal": 0.1693,
    },
    "Water": {
        "hhv_mass": 0.0,
        "lhv_mass": 0.0,
        "hhv_vol": 0.0,
        "lhv_vol": 0.0,
        "density_ideal": 0.7619,
    },
    "Air": {
        "hhv_mass": 0.0,
        "lhv_mass": 0.0,
        "hhv_vol": 0.0,
        "lhv_vol": 0.0,
        "density_ideal": 1.2250,
    },
}

# ISO 6976:2016 auxiliary data: molar mass (g/mol) and summation factors sqrt(b_i)
# at 0 °C (273.15 K), 15 °C (288.15 K), and 20 °C (293.15 K) per ISO 6976:2016 Table 1 & 2.
_R_GAS = 8.314462618  # J/(mol·K)
_P0_PA = 101325.0
_M_AIR = 28.96546  # g/mol (ISO 6976:2016 dry air)
_SQRT_B_AIR = (0.0245, 0.020, 0.017)

ISO6976_EXTENDED: dict[str, dict[str, object]] = {
    "Methane": {"molar_mass": 16.04246, "sqrt_b": (0.049, 0.0445, 0.043)},
    "Ethane": {"molar_mass": 30.06904, "sqrt_b": (0.100, 0.092, 0.089)},
    "Propane": {"molar_mass": 44.09562, "sqrt_b": (0.145, 0.133, 0.129)},
    "n-Propane": {"molar_mass": 44.09562, "sqrt_b": (0.145, 0.133, 0.129)},
    "n-Butane": {"molar_mass": 58.12220, "sqrt_b": (0.207, 0.187, 0.181)},
    "IsoButane": {"molar_mass": 58.12220, "sqrt_b": (0.195, 0.179, 0.174)},
    "n-Pentane": {"molar_mass": 72.14878, "sqrt_b": (0.286, 0.251, 0.241)},
    "Isopentane": {"molar_mass": 72.14878, "sqrt_b": (0.258, 0.228, 0.220)},
    "Neopentane": {"molar_mass": 72.14878, "sqrt_b": (0.219, 0.198, 0.192)},
    "n-Hexane": {"molar_mass": 86.17536, "sqrt_b": (0.376, 0.330, 0.317)},
    "n-Heptane": {"molar_mass": 100.20194, "sqrt_b": (0.491, 0.431, 0.415)},
    "n-Octane": {"molar_mass": 114.22852, "sqrt_b": (0.629, 0.556, 0.535)},
    "n-Nonane": {"molar_mass": 128.25510, "sqrt_b": (0.785, 0.695, 0.669)},
    "n-Decane": {"molar_mass": 142.28168, "sqrt_b": (0.960, 0.850, 0.818)},
    "Nitrogen": {"molar_mass": 28.01340, "sqrt_b": (0.022, 0.017, 0.014)},
    "CarbonDioxide": {"molar_mass": 44.00950, "sqrt_b": (0.082, 0.075, 0.072)},
    "Hydrogen": {"molar_mass": 2.01588, "sqrt_b": (0.0, 0.0, 0.0)},
    "CarbonMonoxide": {"molar_mass": 28.01010, "sqrt_b": (0.026, 0.022, 0.020)},
    "HydrogenSulfide": {"molar_mass": 34.08088, "sqrt_b": (0.105, 0.099, 0.097)},
    "Oxygen": {"molar_mass": 31.99880, "sqrt_b": (0.032, 0.027, 0.025)},
    "Argon": {"molar_mass": 39.94800, "sqrt_b": (0.032, 0.028, 0.026)},
    "Helium": {"molar_mass": 4.002602, "sqrt_b": (0.0, 0.0, 0.0)},
    "Water": {"molar_mass": 18.01528, "sqrt_b": (0.254, 0.233, 0.226)},
    "Air": {"molar_mass": _M_AIR, "sqrt_b": _SQRT_B_AIR},
}

_COOLPROP_TO_ISO = {
    "methane": "Methane",
    "ethane": "Ethane",
    "propane": "Propane",
    "n-propane": "n-Propane",
    "n-butane": "n-Butane",
    "isobutane": "IsoButane",
    "n-pentane": "n-Pentane",
    "isopentane": "Isopentane",
    "n-hexane": "n-Hexane",
    "n-heptane": "n-Heptane",
    "n-octane": "n-Octane",
    "nitrogen": "Nitrogen",
    "carbondioxide": "CarbonDioxide",
    "hydrogen": "Hydrogen",
    "carbonmonoxide": "CarbonMonoxide",
    "hydrogensulfide": "HydrogenSulfide",
    "oxygen": "Oxygen",
    "argon": "Argon",
    "helium": "Helium",
    "water": "Water",
    "air": "Air",
    "neopentane": "Neopentane",
    "n-nonane": "n-Nonane",
    "n-decane": "n-Decane",
}


def calculate_iso6976_heating_values(
    mixture,
    format_name_func=None,
    T_ref: float = 298.15,
) -> tuple[float, float] | tuple[None, None]:
    """Calculate HHV and LHV per ISO 6976:2016 stoichiometric method.

    Args:
        mixture: GasMixture with components and fraction_type
        format_name_func: Function to format gas name to CoolProp name
        T_ref: Combustion reference temperature (K).
                ISO 6976 specifies 25 °C = 298.15 K.

    Returns:
        (HHV_mass_MJ_kg, LHV_mass_MJ_kg) or (None, None) if not all
        components are in the database.
    """
    if format_name_func is None:
        try:
            from natural_gas_main.models.gas_data import GasMixture
            format_name_func = GasMixture._format_gas_name_for_coolprop
        except Exception:
            format_name_func = lambda x: x

    weights = _get_mass_weights(mixture, format_name_func)
    if weights is None:
        return None, None

    hhv_total = 0.0
    lhv_total = 0.0
    found_count = 0

    for component in mixture.components:
        cp_name = format_name_func(component.name).lower()
        iso_name = _COOLPROP_TO_ISO.get(cp_name)
        if iso_name is None or iso_name not in ISO6976_DATA:
            return None, None

        data = ISO6976_DATA[iso_name]
        weight = weights.get(component.name, 0.0)
        if weight <= 0:
            continue

        hhv_total += weight * data["hhv_mass"]
        lhv_total += weight * data["lhv_mass"]
        found_count += 1

    if found_count == 0:
        return None, None

    if hhv_total < 1e-6:
        return 0.0, 0.0

    # Note: Mass-based calorific values are independent of reference temperature
    # per ISO 6976:2016 §8.3. The temperature correction applies only to
    # volume-based calorific values. Mass-based HHV/LHV = standard enthalpy
    # of combustion, a thermodynamic state function independent of T_ref.
    return hhv_total, lhv_total


def _get_mass_weights(mixture, format_name_func) -> dict | None:
    """Return mass-fraction weights for each component."""
    if mixture.fraction_type == "mass":
        return {
            c.name: c.to_decimal()
            for c in mixture.components
        }

    weighted = {}
    total = 0.0
    try:
        import CoolProp.CoolProp as CP
    except Exception:
        return None

    for component in mixture.components:
        cp_name = format_name_func(component.name)
        try:
            mw = CP.PropsSI("M", cp_name)
        except Exception:
            return None
        wm = component.to_decimal() * mw
        weighted[component.name] = wm
        total += wm

    if total <= 0:
        return None
    return {k: v / total for k, v in weighted.items()}


# Reaction heat capacity difference dCp = sum(nu_prod * Cp_prod) - sum(nu_react * Cp_react)
# in J/(mol·K) around 288.15 K (Kirchhoff's law: H(T1) = H(288.15) - dCp * (T1 - 288.15) / 1000).
_DCP_COMB_J_MOL_K: dict[str, tuple[float, float]] = {
    "Methane": (93.37, 9.76),
    "Ethane": (145.47, 20.05),
    "Propane": (193.39, 26.17),
    "n-Propane": (193.39, 26.17),
    "n-Butane": (236.85, 27.82),
    "IsoButane": (238.88, 29.86),
    "n-Pentane": (283.81, 32.98),
    "Isopentane": (285.39, 34.56),
    "Neopentane": (283.69, 32.86),
    "n-Hexane": (329.98, 37.35),
    "n-Heptane": (376.02, 41.58),
    "n-Octane": (420.66, 44.42),
    "n-Nonane": (468.19, 50.14),
    "n-Decane": (514.24, 54.39),
    "Hydrogen": (31.93, -9.88),
    "CarbonMonoxide": (-7.12, -7.12),
    "HydrogenSulfide": (36.88, -4.92),
    "Water": (41.80, 0.0),
}


def _water_vapor_pressure_pa(temp_k: float) -> float:
    """Buck saturation vapor pressure of water (Pa) over 273.15–373.15 K."""
    import math

    t_c = temp_k - 273.15
    if t_c >= 0.0:
        return 611.21 * math.exp((18.678 - t_c / 234.5) * (t_c / (257.14 + t_c)))
    return 611.15 * math.exp((23.036 - t_c / 333.7) * (t_c / (279.82 + t_c)))


def _interp_sqrt_b(triple: tuple[float, float, float], temp_k: float) -> float:
    """Interpolate summation factor sqrt(b_i) across 0 °C, 15 °C, and 20 °C."""
    b0, b15, b20 = triple
    if temp_k <= 273.15:
        return b0
    if temp_k <= 288.15:
        return b0 + (b15 - b0) * ((temp_k - 273.15) / 15.0)
    if temp_k <= 293.15:
        return b15 + (b20 - b15) * ((temp_k - 288.15) / 5.0)
    slope = (b20 - b15) / 5.0
    return max(0.0, b20 + slope * min(temp_k - 293.15, 10.0))


def calculate_iso6976_full(
    mixture,
    format_name_func=None,
    T_combustion_k: float = 288.15,
    T_metering_k: float = 288.15,
    P_metering_pa: float = 101325.0,
    water_saturated: bool = False,
) -> dict[str, float] | None:
    """Calculate full ISO 6976:2016 real-gas calorific properties.

    Computes molar-to-mass/mass-to-molar conversion via ISO 6976 molar masses,
    Kirchhoff combustion-temperature correction across T1, fuel-water condensation
    heat L0(T1), summation-factor compressibility Z(T2, P2), real volumetric
    HHV/LHV (MJ/m³), relative density G, Wobbe index (MJ/m³), and optional
    Annex D water-saturated (wet) metering adjustment.
    """
    # Virial summation-factor method is specified for low metering pressures near 1 atm.
    if P_metering_pa <= 0 or P_metering_pa > 200_000.0 or T_metering_k <= 0 or T_combustion_k <= 0:
        return None

    if format_name_func is None:
        try:
            from natural_gas_main.models.gas_data import GasMixture

            format_name_func = GasMixture._format_gas_name_for_coolprop
        except Exception:
            format_name_func = lambda x: x

    resolved_items: list[tuple[str, float, float]] = []
    for component in mixture.components:
        cp_name = format_name_func(component.name).lower()
        iso_name = _COOLPROP_TO_ISO.get(cp_name)
        if iso_name is None or iso_name not in ISO6976_DATA or iso_name not in ISO6976_EXTENDED:
            return None
        frac = component.to_decimal()
        if frac > 0:
            mw = float(ISO6976_EXTENDED[iso_name]["molar_mass"])  # type: ignore[arg-type]
            resolved_items.append((iso_name, frac, mw))

    if not resolved_items:
        return None

    if mixture.fraction_type == "mass":
        moles_raw = [(iso_name, frac / mw, mw) for iso_name, frac, mw in resolved_items]
        total_moles = sum(m for _, m, _ in moles_raw)
        if total_moles <= 0:
            return None
        mole_items = [(iso_name, m / total_moles, mw) for iso_name, m, mw in moles_raw]
    else:
        total_x = sum(frac for _, frac, _ in resolved_items)
        if total_x <= 0:
            return None
        mole_items = [(iso_name, frac / total_x, mw) for iso_name, frac, mw in resolved_items]

    m_mix = sum(x * mw for _, x, mw in mole_items)
    if m_mix <= 0:
        return None

    dt_comb = T_combustion_k - 288.15
    hhv_molar_kj = 0.0
    lhv_molar_kj = 0.0
    sqrt_b_mix = 0.0
    for iso_name, x, mw in mole_items:
        data = ISO6976_DATA[iso_name]
        # Fuel-borne Water vapor condenses in HHV reaction products (L0 = 44.426 kJ/mol @ 15 °C)
        base_hhv_molar = 44.426 if iso_name == "Water" else data["hhv_mass"] * mw
        base_lhv_molar = 0.0 if iso_name == "Water" else data["lhv_mass"] * mw
        dcp_sup, dcp_inf = _DCP_COMB_J_MOL_K.get(iso_name, (0.0, 0.0))
        hhv_i = max(0.0, base_hhv_molar - dcp_sup * dt_comb / 1000.0) if (iso_name == "Water" or base_hhv_molar > 0) else 0.0
        lhv_i = max(0.0, base_lhv_molar - dcp_inf * dt_comb / 1000.0) if base_lhv_molar > 0 else 0.0
        hhv_molar_kj += x * hhv_i
        lhv_molar_kj += x * lhv_i
        sqrt_b_tuple = ISO6976_EXTENDED[iso_name]["sqrt_b"]  # type: ignore[assignment]
        sqrt_b_mix += x * _interp_sqrt_b(sqrt_b_tuple, T_metering_k)  # type: ignore[arg-type]

    hhv_mass = hhv_molar_kj / m_mix
    lhv_mass = lhv_molar_kj / m_mix

    z_metering = max(0.5, 1.0 - (P_metering_pa / _P0_PA) * (sqrt_b_mix ** 2))
    z_air = max(0.5, 1.0 - (P_metering_pa / _P0_PA) * (_interp_sqrt_b(_SQRT_B_AIR, T_metering_k) ** 2))

    # Ideal molar volume (m³/mol) and real gas density (kg/m³) at (T_metering, P_metering)
    v_ideal_m3_mol = (_R_GAS * T_metering_k) / P_metering_pa
    density_real = (m_mix / 1000.0) / (z_metering * v_ideal_m3_mol)
    relative_density = (m_mix / _M_AIR) * (z_air / z_metering)

    # ISO 6976:2016: real volumetric calorific value (dry basis)
    hhv_vol = hhv_mass * density_real
    lhv_vol = lhv_mass * density_real

    if water_saturated:
        p_sat = _water_vapor_pressure_pa(T_metering_k)
        y_w = min(0.99, max(0.0, p_sat / P_metering_pa))
        dry_scale = 1.0 - y_w
        hhv_vol *= dry_scale
        lhv_vol *= dry_scale
        m_w = 18.01528
        m_wet = dry_scale * m_mix + y_w * m_w
        relative_density = (m_wet / _M_AIR) * (z_air / z_metering)
        density_real = (m_wet / 1000.0) / (z_metering * v_ideal_m3_mol)
        if m_wet > 0:
            hhv_mass = (dry_scale * hhv_molar_kj) / m_wet
            lhv_mass = (dry_scale * lhv_molar_kj) / m_wet

    wobbe_index = hhv_vol / (relative_density ** 0.5) if relative_density > 0 else 0.0

    return {
        "hhv_mass": hhv_mass,
        "lhv_mass": lhv_mass,
        "hhv_vol": hhv_vol,
        "lhv_vol": lhv_vol,
        "wobbe_index": wobbe_index,
        "relative_density": relative_density,
        "density_real": density_real,
        "z_metering": z_metering,
    }


def is_iso6976_compatible(mixture, format_name_func=None) -> bool:
    """Check if all mixture components have ISO 6976 data."""
    if format_name_func is None:
        try:
            from natural_gas_main.models.gas_data import GasMixture
            format_name_func = GasMixture._format_gas_name_for_coolprop
        except Exception:
            format_name_func = lambda x: x

    for component in mixture.components:
        cp_name = format_name_func(component.name).lower()
        iso_name = _COOLPROP_TO_ISO.get(cp_name)
        if iso_name is None or iso_name not in ISO6976_DATA:
            return False
    return True
