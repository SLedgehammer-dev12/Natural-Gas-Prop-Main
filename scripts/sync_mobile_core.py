#!/usr/bin/env python3
"""
sync_mobile_core.py - Synchronize desktop core modules into the Android project.

Copies the shared computation engine (natural_gas_main/models, core, config,
utils) into the Chaquopy Python source directory of the Android app so the
mobile build stays in sync with the desktop codebase.

The mobile app must NOT receive UI code (customtkinter/tkinter) or the
desktop entry points (main.py, __main__.py) because those do not run under
Chaquopy/Android.

Usage:
    python scripts/sync_mobile_core.py
    python scripts/sync_mobile_core.py --target "path/to/app/src/main/python"
    python scripts/sync_mobile_core.py --dry-run
"""

from __future__ import annotations

import argparse
import filecmp
import shutil
import sys
from pathlib import Path

DESKTOP_PKG = Path(__file__).resolve().parents[1] / "natural_gas_main"
DEFAULT_TARGET = (
    Path(__file__).resolve().parents[1]
    / "Mobile App"
    / "app"
    / "src"
    / "main"
    / "python"
    / "natural_gas_main"
)

# Desktop-only code that must never be shipped to Android.
EXCLUDED_SUBDIRS = {"ui"}
EXCLUDED_FILES = {"main.py", "__main__.py"}


def _iter_desktop_core(source: Path):
    for py_file in sorted(source.rglob("*.py")):
        rel = py_file.relative_to(source)
        if any(part in EXCLUDED_SUBDIRS for part in rel.parts):
            continue
        if rel.parts[-1] in EXCLUDED_FILES:
            continue
        yield rel, py_file


def sync(source: Path, target: Path, dry_run: bool = False, check: bool = False) -> int:
    """Copy core .py files from the desktop package into the mobile source dir."""
    if not source.is_dir():
        print(f"HATA: Kaynak paket bulunamadı: {source}")
        return 1

    expected_rels = set()
    copied = 0
    drift = []

    for rel, py_file in _iter_desktop_core(source):
        expected_rels.add(rel)
        dest = target / rel
        if check:
            if not dest.exists() or not filecmp.cmp(py_file, dest, shallow=False):
                drift.append(str(rel))
            continue
        if dry_run:
            print(f"[dry-run] {rel} -> {dest}")
            copied += 1
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(py_file, dest)
        copied += 1

    # Detect / prune orphaned .py files in target
    orphans = []
    if target.is_dir():
        for existing in sorted(target.rglob("*.py")):
            if "__pycache__" in existing.parts:
                continue
            rel = existing.relative_to(target)
            if rel not in expected_rels:
                orphans.append(existing)

    if check:
        if drift or orphans:
            if drift:
                print(f"Senkron kayması (farklı/eksik): {drift}")
            if orphans:
                print(f"Mobilde yetim dosyalar: {[str(o.relative_to(target)) for o in orphans]}")
            return 1
        print(f"Mobil çekirdek güncel ({len(expected_rels)} dosya).")
        return 0

    for orphan in orphans:
        if dry_run:
            print(f"[dry-run] remove orphan: {orphan.relative_to(target)}")
        else:
            orphan.unlink()

    print(
        f"Senkronize edildi: {copied} dosya {'(dry-run)' if dry_run else ''} -> {target}"
    )
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--target",
        type=Path,
        default=DEFAULT_TARGET,
        help="Hedef Android Chaquopy Python kaynak dizini",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Kopyalamadan yalnızca kopyalanacak dosyaları listele",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Senkronizasyon durumunu doğrula; fark varsa sıfır olmayan çıkış kodu dön",
    )
    args = parser.parse_args(argv)
    return sync(DESKTOP_PKG, args.target, dry_run=args.dry_run, check=args.check)


if __name__ == "__main__":
    sys.exit(main())