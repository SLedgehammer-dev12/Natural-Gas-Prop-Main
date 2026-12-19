#!/usr/bin/env python3
"""Entry point for the Natural Gas Prop web server (FastAPI + Uvicorn)."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("NGPROP_WEB_MODE", "1")

WEBAPP_DIR = Path(__file__).resolve().parent
REPO_ROOT = WEBAPP_DIR.parent
BACKEND_DIR = WEBAPP_DIR / "backend"

for path in (str(BACKEND_DIR), str(REPO_ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)


def main(argv: list[str] | None = None) -> int:
    from dataclasses import replace

    import uvicorn
    from app.core.config import Settings
    from app.main import create_app

    env = Settings.from_env()
    parser = argparse.ArgumentParser(description="Natural Gas Prop web sunucusu.")
    parser.add_argument("--host", default=env.host)
    parser.add_argument("--port", type=int, default=env.port)
    parser.add_argument("--frontend-dist", default=str(env.frontend_dist))
    parser.add_argument("--log-level", default=env.log_level)
    args = parser.parse_args(argv)

    settings = replace(
        env,
        host=args.host,
        port=args.port,
        frontend_dist=Path(args.frontend_dist),
        log_level=args.log_level,
    )
    if not settings.is_loopback_host and not settings.allow_remote:
        print(
            "HATA: Loopback disi bind icin NGPROP_ALLOW_REMOTE=1 gerekir.",
            file=sys.stderr,
        )
        return 1

    app = create_app(settings)
    uvicorn.run(app, host=settings.host, port=settings.port, log_level=settings.log_level)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
