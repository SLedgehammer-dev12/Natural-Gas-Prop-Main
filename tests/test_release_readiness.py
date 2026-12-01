import json
from pathlib import Path

from natural_gas_main import __version__
from natural_gas_main.config.settings import config

ROOT = Path(__file__).parent.parent


def test_config_version_consistent():
    """Config constants reference the same version string."""
    assert __version__ == config.APP_VERSION
    assert config.APP_VERSION in config.WINDOW_TITLE


def test_physical_constants_not_rewritten():
    assert config.P_STANDARD == 101325.0
    assert config.P_NORMAL == 101325.0
    assert config.STANDARD_CONDITIONS["ISO 13443 (15°C, 1 atm)"]["P"] == 101325.0
    assert config.M3_TO_SCF == 35.3147
    assert config.P_ATM_PSI == 14.6959


def test_version_json_matches_code():
    """version.json version matches the codebase."""

    # -- coverage: this test needs to know the expected ver
    import tomllib
    with open(ROOT / "pyproject.toml", "rb") as f:
        pyproject = tomllib.load(f)
    expected = f"v{pyproject['project']['version']}"

    with open(ROOT / "version.json", encoding="utf-8") as f:
        version_data = json.load(f)

    assert version_data["product"] == "Natural Gas Prop Main"
    assert version_data["version"] == expected
    assert version_data["download_url"].endswith(f"/releases/tag/{expected}")


def test_pyproject_version_matches_code():
    """pyproject.toml version matches config."""
    import tomllib
    with open(ROOT / "pyproject.toml", "rb") as f:
        pyproject = tomllib.load(f)

    py_version = pyproject["project"]["version"]
    assert config.APP_VERSION.lstrip("v") == py_version


def test_packaging_and_mobile_versions_match_pyproject():
    """version_info.txt, PyInstaller spec, and Android Gradle stay in sync."""
    import re
    import tomllib

    with open(ROOT / "pyproject.toml", "rb") as f:
        py_version = tomllib.load(f)["project"]["version"]

    v_info = (ROOT / "version_info.txt").read_text(encoding="utf-8")
    assert f"v{py_version}" in v_info

    spec = (ROOT / "Natural Gas Prop Main.spec").read_text(encoding="utf-8")
    assert "'openpyxl'" in spec
    assert "'_bundle_version'" in spec or "_bundle_version" in spec

    gradle = (ROOT / "Mobile App" / "app" / "build.gradle.kts").read_text(encoding="utf-8")
    m = re.search(r'versionName\s*=\s*"([^"]+)"', gradle)
    assert m and m.group(1) == py_version
