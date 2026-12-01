"""
test_mobile_sync.py - Verification tests for desktop to Android core synchronization.
"""

import filecmp
import json
import os
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
DESKTOP_DIR = REPO_ROOT / "natural_gas_main"
MOBILE_DIR = REPO_ROOT / "Mobile App" / "app" / "src" / "main" / "python" / "natural_gas_main"
MOBILE_PY_ROOT = REPO_ROOT / "Mobile App" / "app" / "src" / "main" / "python"


def test_mobile_core_files_match_desktop():
    """Verify that all non-UI desktop modules match mobile copy exactly."""
    assert DESKTOP_DIR.is_dir(), "Desktop natural_gas_main directory missing"
    assert MOBILE_DIR.is_dir(), "Mobile natural_gas_main directory missing"

    diffs = []
    missing = []
    excluded_subdirs = {"ui", "__pycache__"}
    excluded_files = {"main.py", "__main__.py"}

    expected = set()
    for root, dirs, files in os.walk(DESKTOP_DIR):
        dirs[:] = [d for d in dirs if d not in excluded_subdirs]
        rel_dir = os.path.relpath(root, DESKTOP_DIR)
        target_dir = MOBILE_DIR / rel_dir if rel_dir != "." else MOBILE_DIR

        for f in files:
            if not f.endswith(".py") or f in excluded_files:
                continue
            src = Path(root) / f
            dest = target_dir / f
            expected.add(dest.relative_to(MOBILE_DIR))

            if not dest.exists():
                missing.append(str(src.relative_to(DESKTOP_DIR)))
            elif not filecmp.cmp(src, dest, shallow=False):
                diffs.append(str(src.relative_to(DESKTOP_DIR)))

    orphans = [
        str(p.relative_to(MOBILE_DIR))
        for p in MOBILE_DIR.rglob("*.py")
        if "__pycache__" not in p.parts and p.relative_to(MOBILE_DIR) not in expected
    ]

    assert not missing, f"Files missing in mobile natural_gas_main: {missing}"
    assert not diffs, f"Files drifting between desktop and mobile: {diffs}"
    assert not orphans, f"Orphaned files in mobile natural_gas_main: {orphans}"


def test_android_bridge_calculation(monkeypatch):
    """Verify that android_bridge can load and execute calculations using the synced core."""
    monkeypatch.syspath_prepend(str(MOBILE_PY_ROOT))
    import android_bridge  # type: ignore

    test_input = {
        "temperature_k": 288.15,
        "pressure_pa": 101325.0,
        "components": [
            {"name": "Methane", "fraction": 90.0},
            {"name": "Ethane", "fraction": 10.0},
        ],
        "backend": "coolprop",
    }

    raw_response = android_bridge.calculate_properties_json(json.dumps(test_input))
    response = json.loads(raw_response)

    assert response.get("status") == "success"
    result = response.get("result", {})
    assert "backend_used" in result
    assert result.get("backend_used") in ("coolprop", "GERG-2008", "AGA8")
