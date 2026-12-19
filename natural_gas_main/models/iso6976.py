"""
ISO 6976:2016 — Natural gas — Calculation of calorific values.

Provides stoichiometric HHV/LHV calculation per the international standard.
Values are at combustion reference temperature 25 °C (298.15 K) by default,
with optional temperature correction factors.

Components not in this database fall back to the CoolProp component-based
method; the caller is responsible for the fallback chain.
"""

ISO6976_DATA = {
    "Methane": {
        "hhv_mass": 55.575,
        "lhv_mass": 50.046,
        "hhv_vol": 37.706,
        "lhv_vol": 33.948,
        "density_ideal": 0.6784,
    },
    "Ethane": {
        "hhv_mass": 51.951,
        "lhv_mass": 47.521,
        "hhv_vol": 66.065,
        "lhv_vol": 60.423,
        "density_ideal": 1.2719,
    },
    "Propane": {
        "hhv_mass": 50.368,
        "lhv_mass": 46.333,
        "hhv_vol": 95.164,
        "lhv_vol": 87.536,
        "density_ideal": 1.8902,
    },
    "n-Propane": {
        "hhv_mass": 50.368,
        "lhv_mass": 46.333,
        "hhv_vol": 95.164,
        "lhv_vol": 87.536,
        "density_ideal": 1.8902,
    },
    "n-Butane": {
        "hhv_mass": 49.546,
        "lhv_mass": 45.724,
        "hhv_vol": 123.838,
        "lhv_vol": 114.334,
        "density_ideal": 2.5100,
    },
    "IsoButane": {
        "hhv_mass": 49.416,
        "lhv_mass": 45.594,
        "hhv_vol": 123.413,
        "lhv_vol": 113.872,
        "density_ideal": 2.5072,
    },
    "n-Pentane": {
        "hhv_mass": 49.011,
        "lhv_mass": 45.367,
        "hhv_vol": 153.065,
        "lhv_vol": 141.865,
        "density_ideal": 3.1259,
    },
    "Isopentane": {
        "hhv_mass": 48.939,
        "lhv_mass": 45.295,
        "hhv_vol": 152.520,
        "lhv_vol": 141.167,
        "density_ideal": 3.1184,
    },
    "n-Hexane": {
        "hhv_mass": 48.704,
        "lhv_mass": 45.105,
        "hhv_vol": 182.976,
        "lhv_vol": 169.500,
        "density_ideal": 3.7610,
    },
    "n-Heptane": {
        "hhv_mass": 48.445,
        "lhv_mass": 44.887,
        "hhv_vol": 212.631,
        "lhv_vol": 197.011,
        "density_ideal": 4.3915,
    },
    "n-Octane": {
        "hhv_mass": 48.227,
        "lhv_mass": 44.715,
        "hhv_vol": 237.220,
        "lhv_vol": 219.887,
        "density_ideal": 4.9202,
    },
    "Nitrogen": {
        "hhv_mass": 0.0,
        "lhv_mass": 0.0,
        "hhv_vol": 0.0,
        "lhv_vol": 0.0,
        "density_ideal": 1.1651,
    },
    "CarbonDioxide": {
        "hhv_mass": 0.0,
        "lhv_mass": 0.0,
        "hhv_vol": 0.0,
        "lhv_vol": 0.0,
        "density_ideal": 1.8299,
    },
    "Hydrogen": {
        "hhv_mass": 141.771,
        "lhv_mass": 119.956,
        "hhv_vol": 12.737,
        "lhv_vol": 10.780,
        "density_ideal": 0.08994,
    },
    "CarbonMonoxide": {
        "hhv_mass": 10.100,
        "lhv_mass": 10.100,
        "hhv_vol": 12.636,
        "lhv_vol": 12.636,
        "density_ideal": 1.2504,
    },
    "HydrogenSulfide": {
        "hhv_mass": 16.495,
        "lhv_mass": 15.192,
        "hhv_vol": 23.788,
        "lhv_vol": 21.910,
        "density_ideal": 1.5248,
    },
    # Non-combustibles (zero HHV/LHV, density needed for mixture calc)
    "Oxygen": {
        "hhv_mass": 0.0,
        "lhv_mass": 0.0,
        "hhv_vol": 0.0,
        "lhv_vol": 0.0,
        "density_ideal": 1.3310,
    },
    "Argon": {
        "hhv_mass": 0.0,
        "lhv_mass": 0.0,
        "hhv_vol": 0.0,
        "lhv_vol": 0.0,
        "density_ideal": 1.6617,
    },
    "Helium": {
        "hhv_mass": 0.0,
        "lhv_mass": 0.0,
        "hhv_vol": 0.0,
        "lhv_vol": 0.0,
        "density_ideal": 0.1664,
    },
    "Water": {
        "hhv_mass": 0.0,
        "lhv_mass": 0.0,
        "hhv_vol": 0.0,
        "lhv_vol": 0.0,
        "density_ideal": 0.8040,
    },
    "Air": {
        "hhv_mass": 0.0,
        "lhv_mass": 0.0,
        "hhv_vol": 0.0,
        "lhv_vol": 0.0,
        "density_ideal": 1.2922,
    },
    # Missing combustibles
    "Neopentane": {
        "hhv_mass": 48.940,
        "lhv_mass": 45.300,
        "hhv_vol": 152.520,
        "lhv_vol": 141.167,
        "density_ideal": 3.1184,
    },
    "n-Nonane": {
        "hhv_mass": 48.190,
        "lhv_mass": 44.680,
        "hhv_vol": 267.150,
        "lhv_vol": 247.700,
        "density_ideal": 5.4769,
    },
    "n-Decane": {
        "hhv_mass": 48.100,
        "lhv_mass": 44.600,
        "hhv_vol": 297.050,
        "lhv_vol": 275.150,
        "density_ideal": 5.9323,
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
) -> dict[str, float] | None:
    """Calculate full ISO 6976:2016 real-gas calorific properties.

    Computes molar-to-mass/mass-to-molar conversion via ISO 6976 molar masses,
    summation-factor compressibility Z(T2, P2), real volumetric HHV/LHV (MJ/m³),
    relative density G, and Wobbe index (MJ/m³).
    """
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

    hhv_mass = 0.0
    lhv_mass = 0.0
    sqrt_b_mix = 0.0
    for iso_name, x, mw in mole_items:
        w = (x * mw) / m_mix
        data = ISO6976_DATA[iso_name]
        hhv_mass += w * data["hhv_mass"]
        lhv_mass += w * data["lhv_mass"]
        sqrt_b_tuple = ISO6976_EXTENDED[iso_name]["sqrt_b"]  # type: ignore[assignment]
        sqrt_b_mix += x * _interp_sqrt_b(sqrt_b_tuple, T_metering_k)  # type: ignore[arg-type]

    z_metering = max(0.5, 1.0 - (P_metering_pa / _P0_PA) * (sqrt_b_mix ** 2))
    z_air = max(0.5, 1.0 - (P_metering_pa / _P0_PA) * (_interp_sqrt_b(_SQRT_B_AIR, T_metering_k) ** 2))

    # Ideal molar volume (m³/mol) and real gas density (kg/m³) at (T_metering, P_metering)
    v_ideal_m3_mol = (_R_GAS * T_metering_k) / P_metering_pa
    density_real = (m_mix / 1000.0) / (z_metering * v_ideal_m3_mol)
    relative_density = (m_mix / _M_AIR) * (z_air / z_metering)

    # ISO 6976:2016: real volumetric calorific value = mass CV * real density
    hhv_vol = hhv_mass * density_real
    lhv_vol = lhv_mass * density_real
    wobbe_index = hhv_vol / (relative_density ** 0.5) if relative_density > 0 else 0.0

    _ = T_combustion_k  # mass-basis values follow ISO 6976 §8.3; metering volume drives volumetric CV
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
