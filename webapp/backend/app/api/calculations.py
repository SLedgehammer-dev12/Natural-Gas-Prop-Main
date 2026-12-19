"""Stateless thermodynamic calculation and P-T sweep endpoints."""

from __future__ import annotations

import math
from typing import Any, Literal

from fastapi import APIRouter, HTTPException

from natural_gas_main.core.converters import (
    convert_pressure_to_Pa,
    convert_temperature_to_K,
    convert_volume_to_m3,
)
from natural_gas_main.core.exceptions import ThermoCalculationError, ValidationError
from natural_gas_main.core.validators import validate_pressure, validate_temperature
from natural_gas_main.models.aga8_calculator import PYAGA8_AVAILABLE, calculate_aga8
from natural_gas_main.models.calculator import ThermoCalculator
from natural_gas_main.models.gas_data import GasComponent, GasMixture

from ..schemas import STANDARD_CONDITIONS, CalculateRequest, SweepRequest, sanitize_non_finite

router = APIRouter(tags=["calculations"])


def _build_mixture(
    components: list[Any],
    fraction_type: Literal["molar", "mass"],
    normalize: bool,
) -> GasMixture:
    mixture = GasMixture(
        components=[GasComponent(name=c.name, fraction=c.fraction) for c in components],
        fraction_type=fraction_type,
    )
    if normalize:
        return mixture.normalize_fractions()
    mixture.validate_total()
    return mixture


def execute_calculation(req: CalculateRequest) -> tuple[GasMixture, Any, str]:
    """Validate request and run ThermoCalculator, returning (mixture, result, backend_used)."""
    if req.backend.strip().lower().startswith("neqsim-"):
        raise HTTPException(
            status_code=400,
            detail="NeqSim arka uçları web sürümünde devre dışıdır.",
        )

    try:
        mixture = _build_mixture(req.components, req.fraction_type, req.normalize)
        temperature_k = convert_temperature_to_K(req.temperature, req.temperature_unit)
        pressure_pa = convert_pressure_to_Pa(req.pressure, req.pressure_unit)
        volume_m3 = (
            convert_volume_to_m3(req.volume, req.volume_unit)
            if req.volume is not None
            else None
        )
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    std_t, std_p, std_label = STANDARD_CONDITIONS[req.standard_condition]
    calculator = ThermoCalculator()
    try:
        result, backend_used = calculator.calculate_with_fallback(
            mixture=mixture,
            temperature_k=temperature_k,
            pressure_pa=pressure_pa,
            preferred_backend=req.backend,
            volume_m3=volume_m3,
            standard_T=std_t,
            standard_P=std_p,
            standard_name=std_label,
        )
    except (ValidationError, ValueError, ThermoCalculationError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return mixture, result, backend_used


def run_calculation(req: CalculateRequest) -> dict[str, Any]:
    """Run calculation and return JSON-safe response dict."""
    mixture, result, backend_used = execute_calculation(req)
    payload = {
        "backend_requested": req.backend,
        "backend_used": backend_used,
        "mixture": mixture.model_dump(),
        "result": result.model_dump(mode="json"),
        "display_rows": [
            {"label": label, "value": val, "unit": unit}
            for label, val, unit in result.to_display_list(req.unit_system)
        ],
    }
    return sanitize_non_finite(payload)


def _point_payload(t_k: float, p_pa: float, actual: Any, axis_value: float) -> dict[str, Any]:
    jt = actual.joule_thomson_coefficient
    jt_bar = jt * 1e5 if jt is not None and math.isfinite(jt) else None
    return {
        "axis_value": axis_value,
        "t_k": t_k,
        "p_pa": p_pa,
        "temperature_c": t_k - 273.15,
        "pressure_bar": p_pa / 1e5,
        "z_factor": actual.compressibility_factor,
        "density": actual.density,
        "enthalpy": actual.enthalpy,
        "entropy": actual.entropy,
        "cp": actual.cp,
        "cv": actual.cv,
        "speed_of_sound": actual.speed_of_sound,
        "viscosity": actual.viscosity,
        "jt_k_per_bar": jt_bar,
        "error": None,
    }


def _error_point(t_k: float, p_pa: float, msg: str, axis_value: float) -> dict[str, Any]:
    return {
        "axis_value": axis_value,
        "t_k": t_k,
        "p_pa": p_pa,
        "temperature_c": t_k - 273.15,
        "pressure_bar": p_pa / 1e5,
        "z_factor": None,
        "density": None,
        "enthalpy": None,
        "entropy": None,
        "cp": None,
        "cv": None,
        "speed_of_sound": None,
        "viscosity": None,
        "jt_k_per_bar": None,
        "error": msg,
    }


@router.post("/calculate")
def calculate(req: CalculateRequest) -> dict[str, Any]:
    return run_calculation(req)


@router.post("/sweep")
def sweep(req: SweepRequest) -> dict[str, Any]:
    backend = req.backend.strip()
    if backend.lower().startswith("neqsim-"):
        raise HTTPException(
            status_code=400,
            detail="NeqSim arka uçları web sürümünde devre dışıdır.",
        )

    try:
        mixture = _build_mixture(req.components, req.fraction_type, req.normalize)
        raw_axis_vals = [
            req.end if i == req.steps - 1 else req.start + (req.end - req.start) * i / (req.steps - 1)
            for i in range(req.steps)
        ]
        grid: list[tuple[float, float, float]] = []
        for val in raw_axis_vals:
            if req.sweep_axis == "pressure":
                t_k = convert_temperature_to_K(req.fixed_value, req.temperature_unit)
                p_pa = convert_pressure_to_Pa(val, req.pressure_unit)
            else:
                t_k = convert_temperature_to_K(val, req.temperature_unit)
                p_pa = convert_pressure_to_Pa(req.fixed_value, req.pressure_unit)
            validate_temperature(t_k)
            validate_pressure(p_pa)
            grid.append((t_k, p_pa, val))
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    calc = ThermoCalculator()
    use_aga8 = (
        backend in ("GERG-2008", "AGA8-Detail")
        and PYAGA8_AVAILABLE
        and not calc._has_non_aga8_components(mixture)
    )
    backend_used = backend
    if not use_aga8 and backend in ("GERG-2008", "AGA8-Detail"):
        backend_used = "SRK" if mixture.check_heos_compatibility() else "HEOS"
    elif backend == "HEOS" and mixture.check_heos_compatibility():
        backend_used = "SRK"

    if not use_aga8:
        # Validate that a CoolProp backend works for this mixture; fall back cleanly.
        t0, p0, _ = grid[0]
        try:
            calc._create_state(mixture, t0, p0, backend_used)
        except Exception as exc:
            fallback_order = [b for b in ("HEOS", "SRK", "PR") if b != backend_used]
            if backend_used == "HEOS" or mixture.check_heos_compatibility():
                fallback_order = [b for b in ("SRK", "PR") if b != backend_used]
            last_exc: Exception = exc
            for fb in fallback_order:
                try:
                    calc._create_state(mixture, t0, p0, fb)
                    backend_used = fb
                    break
                except Exception as exc2:
                    last_exc = exc2
            else:
                raise HTTPException(status_code=422, detail=str(last_exc)) from last_exc

    points: list[dict[str, Any]] = []
    for t_k, p_pa, axis_val in grid:
        try:
            if use_aga8:
                actual = calculate_aga8(mixture, t_k, p_pa, backend_used)
            else:
                # Create a clean state per point so 2-phase/failed points never poison subsequent points
                # and cubic BIPs from Wave 2 apply consistently.
                state = calc._create_state(mixture, t_k, p_pa, backend_used)
                actual = calc._calculate_actual_conditions(state)
            points.append(_point_payload(t_k, p_pa, actual, axis_val))
        except Exception as exc:
            points.append(_error_point(t_k, p_pa, str(exc), axis_val))

    return sanitize_non_finite(
        {
            "backend_used": backend_used,
            "sweep_axis": req.sweep_axis,
            "points": points,
        }
    )
