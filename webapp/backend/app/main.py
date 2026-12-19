"""FastAPI application factory for Natural Gas Prop Web."""

from __future__ import annotations

import os
from typing import Any

# Ensure web mode is active before importing natural_gas_main models
os.environ.setdefault("NGPROP_WEB_MODE", "1")

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles

from .core.config import Settings, ensure_repo_on_path

ensure_repo_on_path()

from natural_gas_main import __version__ as APP_VERSION
from natural_gas_main.config.settings import config as domain_config
from natural_gas_main.core.converters import PressureUnit, TemperatureUnit, VolumeUnit
from natural_gas_main.models.aga8_calculator import PYAGA8_AVAILABLE

from .api import calculations as calculations_router
from .api import reports as reports_router

try:
    import CoolProp.CoolProp as CP

    COOLPROP_AVAILABLE = True
except ImportError:  # pragma: no cover
    CP = None
    COOLPROP_AVAILABLE = False

API_PREFIX = "/api"
_AGA8_BACKENDS = frozenset({"GERG-2008", "AGA8-Detail"})
NON_NEQSIM_BACKENDS = [
    b
    for b in domain_config.AVAILABLE_BACKENDS
    if not b.startswith("neqsim-") and (PYAGA8_AVAILABLE or b not in _AGA8_BACKENDS)
]
_CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' blob: data:; "
    "font-src 'self' data:; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'"
)


def _get_available_gases() -> list[str]:
    if not COOLPROP_AVAILABLE or CP is None:
        return list(domain_config.FALLBACK_GAS_LIST)
    try:
        all_fluids = set(CP.get_global_param_string("FluidsList").split(","))
        gases = [g for g in domain_config.NATURAL_GAS_FOCUS_LIST if g in all_fluids]
        return gases or list(domain_config.FALLBACK_GAS_LIST)
    except Exception:  # pragma: no cover
        return list(domain_config.FALLBACK_GAS_LIST)


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or Settings.from_env()
    docs_enabled = not resolved.allow_remote
    app = FastAPI(
        title="Natural Gas Prop Web",
        version=APP_VERSION,
        docs_url=f"{API_PREFIX}/docs" if docs_enabled else None,
        redoc_url=None,
        openapi_url=f"{API_PREFIX}/openapi.json" if docs_enabled else None,
    )
    app.state.settings = resolved

    if resolved.trusted_hosts:
        allowed_hosts = list(dict.fromkeys([*resolved.trusted_hosts, "127.0.0.1"]))
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)

    if resolved.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(resolved.cors_origins),
            allow_credentials=False,
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=["Content-Type"],
        )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next: Any) -> Response:
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if not request.url.path.startswith(f"{API_PREFIX}/docs"):
            response.headers["Content-Security-Policy"] = _CSP_POLICY
        return response

    @app.get(f"{API_PREFIX}/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "version": APP_VERSION,
            "engines": {
                "coolprop": COOLPROP_AVAILABLE,
                "aga8": PYAGA8_AVAILABLE,
                "neqsim": False,
            },
        }

    @app.get(f"{API_PREFIX}/catalog")
    def catalog() -> dict[str, Any]:
        return {
            "version": APP_VERSION,
            "default_backend": "GERG-2008" if PYAGA8_AVAILABLE else "HEOS",
            "backends": NON_NEQSIM_BACKENDS,
            "gases": _get_available_gases(),
            "temperature_units": [u.value for u in TemperatureUnit],
            "pressure_units": [u.value for u in PressureUnit],
            "volume_units": [u.value for u in VolumeUnit],
            "standard_conditions": {
                "ISO_13443": {"T_K": 288.15, "P_Pa": 101325.0, "label": "15 °C, 101.325 kPa"},
                "Normal": {"T_K": 273.15, "P_Pa": 101325.0, "label": "0 °C, 101.325 kPa"},
                "AGA": {"T_K": 288.7056, "P_Pa": 101559.77, "label": "60 °F, 14.73 psia"},
            },
        }

    app.include_router(calculations_router.router, prefix=API_PREFIX)
    app.include_router(reports_router.router, prefix=API_PREFIX)

    if (resolved.frontend_dist / "index.html").is_file():
        app.mount("/", StaticFiles(directory=str(resolved.frontend_dist), html=True), name="frontend")

    return app
