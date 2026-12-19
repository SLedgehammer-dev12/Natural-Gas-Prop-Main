"""Standard binary interaction parameters (k_ij) for CoolProp SRK and PR cubic EOS."""

from __future__ import annotations

from typing import Any, Dict, FrozenSet, Sequence


def _pair(a: str, b: str) -> FrozenSet[str]:
    return frozenset((a, b))


# Symmetric binary interaction parameters (k_ij) from natural gas / GPA literature
# (Chueh-Prausnitz, Knapp, Jaubert-Mutelet, Reid-Prausnitz-Poling).
PR_KIJ: Dict[FrozenSet[str], float] = {
    # CO2 pairs
    _pair("CarbonDioxide", "Methane"): 0.095,
    _pair("CarbonDioxide", "Ethane"): 0.132,
    _pair("CarbonDioxide", "n-Propane"): 0.125,
    _pair("CarbonDioxide", "Propane"): 0.125,
    _pair("CarbonDioxide", "n-Butane"): 0.120,
    _pair("CarbonDioxide", "IsoButane"): 0.120,
    _pair("CarbonDioxide", "n-Pentane"): 0.120,
    _pair("CarbonDioxide", "Isopentane"): 0.120,
    _pair("CarbonDioxide", "n-Hexane"): 0.115,
    _pair("CarbonDioxide", "n-Heptane"): 0.115,
    _pair("CarbonDioxide", "n-Octane"): 0.115,
    _pair("CarbonDioxide", "n-Nonane"): 0.115,
    _pair("CarbonDioxide", "n-Decane"): 0.115,
    _pair("CarbonDioxide", "Nitrogen"): -0.017,
    _pair("CarbonDioxide", "HydrogenSulfide"): 0.097,
    _pair("CarbonDioxide", "Hydrogen"): -0.160,
    _pair("CarbonDioxide", "Water"): 0.190,
    # H2S pairs
    _pair("HydrogenSulfide", "Methane"): 0.080,
    _pair("HydrogenSulfide", "Ethane"): 0.083,
    _pair("HydrogenSulfide", "n-Propane"): 0.088,
    _pair("HydrogenSulfide", "Propane"): 0.088,
    _pair("HydrogenSulfide", "n-Butane"): 0.060,
    _pair("HydrogenSulfide", "IsoButane"): 0.060,
    _pair("HydrogenSulfide", "Nitrogen"): 0.176,
    _pair("HydrogenSulfide", "Water"): 0.120,
    # N2 pairs
    _pair("Nitrogen", "Methane"): 0.031,
    _pair("Nitrogen", "Ethane"): 0.051,
    _pair("Nitrogen", "n-Propane"): 0.085,
    _pair("Nitrogen", "Propane"): 0.085,
    _pair("Nitrogen", "n-Butane"): 0.080,
    _pair("Nitrogen", "IsoButane"): 0.080,
    _pair("Nitrogen", "n-Pentane"): 0.080,
    _pair("Nitrogen", "Isopentane"): 0.080,
    _pair("Nitrogen", "n-Hexane"): 0.080,
    _pair("Nitrogen", "n-Heptane"): 0.080,
    _pair("Nitrogen", "n-Octane"): 0.080,
    _pair("Nitrogen", "n-Nonane"): 0.080,
    _pair("Nitrogen", "n-Decane"): 0.080,
    _pair("Nitrogen", "Hydrogen"): 0.103,
    # H2 pairs
    _pair("Hydrogen", "Methane"): 0.015,
    _pair("Hydrogen", "Ethane"): -0.067,
    _pair("Hydrogen", "n-Propane"): 0.0,
    # H2O pairs
    _pair("Water", "Methane"): 0.485,
    _pair("Water", "Ethane"): 0.490,
    _pair("Water", "n-Propane"): 0.500,
    _pair("Water", "Propane"): 0.500,
}

SRK_KIJ: Dict[FrozenSet[str], float] = {
    **PR_KIJ,
    _pair("CarbonDioxide", "Methane"): 0.093,
    _pair("CarbonDioxide", "Hydrogen"): -0.170,
    _pair("Nitrogen", "Methane"): 0.028,
}


def apply_cubic_bips(state: Any, cp_names: Sequence[str], backend: str) -> None:
    """Apply standard natural gas binary interaction parameters on CoolProp SRK/PR states."""
    if backend not in ("SRK", "PR") or len(cp_names) < 2:
        return
    table = SRK_KIJ if backend == "SRK" else PR_KIJ
    for i in range(len(cp_names)):
        for j in range(i + 1, len(cp_names)):
            kij = table.get(_pair(cp_names[i], cp_names[j]))
            if kij is not None and kij != 0.0:
                state.set_binary_interaction_double(i, j, "kij", kij)
