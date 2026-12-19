"""Pydantic request/response schemas and JSON sanitization helpers."""

from __future__ import annotations

import math
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator


class ComponentInput(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    fraction: float = Field(..., ge=0, le=100, allow_inf_nan=False)


class CalculateRequest(BaseModel):
    components: list[ComponentInput] = Field(..., min_length=1, max_length=20)
    fraction_type: Literal["molar", "mass"] = "molar"
    normalize: bool = False
    temperature: float = Field(..., ge=-459.67, le=10000.0, allow_inf_nan=False)
    temperature_unit: str = Field(default="°C", min_length=1, max_length=16)
    pressure: float = Field(..., ge=-15.0, le=1e9, allow_inf_nan=False)
    pressure_unit: str = Field(default="bar(a)", min_length=1, max_length=16)
    volume: Optional[float] = Field(default=None, gt=0, le=1e12, allow_inf_nan=False)
    volume_unit: str = Field(default="m³", min_length=1, max_length=16)
    backend: str = Field(default="GERG-2008", min_length=1, max_length=64)
    standard_condition: Literal["ISO_13443", "Normal", "AGA"] = "ISO_13443"
    unit_system: Literal["SI", "Imperial", "Mixed"] = "SI"


class SweepRequest(BaseModel):
    components: list[ComponentInput] = Field(..., min_length=1, max_length=20)
    fraction_type: Literal["molar", "mass"] = "molar"
    normalize: bool = False
    backend: str = Field(default="GERG-2008", min_length=1, max_length=64)
    sweep_axis: Literal["pressure", "temperature"] = "pressure"
    start: float = Field(..., ge=-459.67, le=1e9, allow_inf_nan=False)
    end: float = Field(..., ge=-459.67, le=1e9, allow_inf_nan=False)
    steps: int = Field(default=10, ge=2, le=50)
    fixed_value: float = Field(..., ge=-459.67, le=1e9, allow_inf_nan=False)
    temperature_unit: str = Field(default="°C", min_length=1, max_length=16)
    pressure_unit: str = Field(default="bar(a)", min_length=1, max_length=16)

    @model_validator(mode="after")
    def _validate_sweep_bounds(self) -> "SweepRequest":
        if abs(self.end - self.start) < 1e-12:
            raise ValueError("Başlangıç ve bitiş değerleri farklı olmalıdır.")
        return self


STANDARD_CONDITIONS: dict[str, tuple[float, float, str]] = {
    "ISO_13443": (288.15, 101325.0, "ISO 13443 (15 °C, 101.325 kPa)"),
    "Normal": (273.15, 101325.0, "Normal (0 °C, 101.325 kPa)"),
    "AGA": (288.7056, 101559.77, "AGA (60 °F, 14.73 psia)"),
}


def sanitize_non_finite(value: Any) -> Any:
    """Recursively replace NaN/Inf floats with None for strict JSON compliance."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: sanitize_non_finite(v) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize_non_finite(v) for v in value]
    if isinstance(value, tuple):
        return [sanitize_non_finite(v) for v in value]
    return value
