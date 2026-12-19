"""Web application settings loaded from NGPROP_* environment variables."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

WEBAPP_DIR = Path(__file__).resolve().parents[3]
REPO_ROOT = WEBAPP_DIR.parent

_TRUE_VALUES = {"1", "true", "yes", "on"}


def ensure_repo_on_path() -> None:
    """Ensure repository root is on sys.path so natural_gas_main can be imported."""
    root = str(REPO_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)


def _parse_csv(raw: str | None) -> tuple[str, ...]:
    if not raw:
        return ()
    return tuple(item.strip() for item in raw.split(",") if item.strip())


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in _TRUE_VALUES


@dataclass(frozen=True)
class Settings:
    host: str = "127.0.0.1"
    port: int = 8080
    log_level: str = "info"
    allow_remote: bool = False
    cors_origins: tuple[str, ...] = ()
    trusted_hosts: tuple[str, ...] = ()
    frontend_dist: Path = WEBAPP_DIR / "frontend" / "dist"

    @property
    def is_loopback_host(self) -> bool:
        return self.host in {"127.0.0.1", "localhost", "::1"}

    @classmethod
    def from_env(cls) -> Settings:
        port_raw = os.environ.get("NGPROP_PORT", "8080").strip()
        try:
            port = max(1, min(65535, int(port_raw)))
        except ValueError:
            port = 8080
        dist_raw = os.environ.get("NGPROP_FRONTEND_DIST")
        frontend_dist = Path(dist_raw) if dist_raw else (WEBAPP_DIR / "frontend" / "dist")
        return cls(
            host=os.environ.get("NGPROP_HOST", "127.0.0.1").strip() or "127.0.0.1",
            port=port,
            log_level=os.environ.get("NGPROP_LOG_LEVEL", "info").strip().lower() or "info",
            allow_remote=_env_bool("NGPROP_ALLOW_REMOTE", False),
            cors_origins=_parse_csv(os.environ.get("NGPROP_CORS_ORIGINS")),
            trusted_hosts=_parse_csv(os.environ.get("NGPROP_TRUSTED_HOSTS")),
            frontend_dist=frontend_dist,
        )
