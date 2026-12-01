# Natural Gas Prop Main - Project Index

> **Version**: v1.9.2 | **Commit**: `ef03d9f` | **Updated**: 2026-12-02 | **Freshness Score**: 100/100

## 1. Quick Repository Overview (~350 Tokens)
- **Repository**: Natural Gas Prop Main (`SLedgehammer-dev12/Natural-Gas-Prop-Main`)
- **Domain**: High-precision natural gas thermodynamic properties calculation desktop & mobile application.
- **Languages**: Python 3.10+ (Desktop & Engine), Kotlin 2.x (Android Companion).
- **Core Engine Backends**:
  - **CoolProp**: Helmholtz energy state formulation for pure and pseudo-pure fluids.
  - **pyaga8**: AGA8-92DC / DETAIL gas compressibility and density standard.
  - **NeqSim**: Non-equilibrium thermodynamics with 11+ Equations of State (SRK, PR, CPA, GERG-2008).
  - **ISO 6976**: Calorific value, Wobbe index, and relative density calculation.
- **Desktop GUI**: CustomTkinter 5.2.2 with Matplotlib embedding and multi-threaded calculation queue (40 ms poll rate).
- **Mobile App**: Jetpack Compose Android app executing core Python calculation logic via Chaquopy 3.13.
- **Packaging**: PyInstaller 6.12+ (Windows single/folder executable and macOS `.app` bundle via `Natural Gas Prop Main.spec`).

---

## 2. Directory Layout & Focus Areas

```
Natural Gas Prop/
├── natural_gas_main/         # [SOURCE] Main Python package (30 modules, 10,072 lines)
│   ├── config/               # Settings singleton, preferences, default compositions
│   ├── core/                 # Unit converters, domain exceptions, input validators
│   ├── models/               # Calculation orchestrator, gas catalogs, AGA8/NeqSim/ISO backends
│   ├── ui/                   # CustomTkinter GUI: app frame, input/output panels, dialogs
│   ├── utils/                # PDF/Excel/CSV reporters, updater, logger, serializers
│   ├── main.py               # Main application runner
│   └── __main__.py           # CLI package entry point
├── tests/                    # [TESTS] 48 test files, 790+ tests
├── Mobile App/               # [MOBILE] Android Jetpack Compose + Chaquopy application
│   ├── app/src/main/         # Kotlin UI + Chaquopy synced Python core
│   └── build.gradle.kts      # Android build configuration
├── scripts/                  # [SCRIPTS] Maintenance utilities
│   ├── bump_version.py       # Automated multi-file version synchronizer
│   ├── build_portable_windows.py # PyInstaller Windows packager
│   └── sync_mobile_core.py   # Synchronizes natural_gas_main core into Android project (--check supported)
├── hooks/                    # [BUILD] PyInstaller hooks (CoolProp, NeqSim)
├── assets/                   # [ASSETS] Application icons (.ico, .icns, .png)
├── .github/workflows/        # [CI/CD] GitHub Actions (ci, build-windows, build-macos, build-release)
├── pyproject.toml            # [CONFIG] Project metadata, dependencies, pytest configuration
├── requirements.txt          # [CONFIG] Production dependencies
├── version.json              # [CONFIG] In-app auto-update metadata
├── version_info.txt          # [CONFIG] Windows executable PE resource info
├── legacy_specs/             # [ARCHIVE] 17 archived diagnostic & legacy PyInstaller .spec files
└── Natural Gas Prop Main.spec # [BUILD] Primary active PyInstaller specification file
```

---

## 3. Entry Points & Service Interfaces

| Entry Point | File Path | Type | Role | Upstream / Downstream |
|:------------|:----------|:-----|:-----|:----------------------|
| **App Launcher** | `run_app.py` | Python Script | Primary launcher script with immediate debug boot log & exception messagebox | Calls `natural_gas_main.main:main` |
| **GUI Runner** | `natural_gas_main/main.py` | Python Function | Configures logging, initializes `ThermoApp`, starts Tkinter mainloop | Calls `ThermoApp()`, `setup_logging()` |
| **CLI Package** | `natural_gas_main/__main__.py` | CLI Module | Enables `python -m natural_gas_main` | Calls `natural_gas_main.main:main` |
| **Console Script**| `pyproject.toml` | Console Script | Declares system CLI binary `natural-gas-prop` | Maps to `natural_gas_main.main:main` |
| **Android App** | `Mobile App/.../MainActivity.kt`| Android Activity | Mobile UI entry point hosting Compose UI and invoking Chaquopy engine | Calls Chaquopy Python runtime |

---

## 4. Internal Dependency Graph & Module Metrics

```
                     ┌──────────────────┐
                     │    run_app.py    │
                     └─────────┬────────┘
                               │
                     ┌─────────▼────────┐
                     │     main.py      │
                     └─────────┬────────┘
                               │
                     ┌─────────▼────────┐
                     │    ui.app.py     │◄────────────┐
                     └────┬────────┬────┘             │
           ┌──────────────┘        └──────────────┐   │
┌──────────▼──────────┐              ┌────────────▼───┴───────┐
│   ui.input_panel    │              │    ui.output_panel     │
└──────────┬──────────┘              └────────────┬───────────┘
           │                                      │
           └──────────────┐        ┌──────────────┘
                     ┌────▼────────▼────┐
                     │ models.calculator│ (Central Orchestrator)
                     └────┬────────┬────┘
      ┌───────────────────┼────────┴──────────┬───────────────────┐
┌─────▼───────┐    ┌──────▼──────┐     ┌──────▼──────┐     ┌──────▼──────┐
│models.neqsim│    │ models.aga8 │     │ models.iso  │     │models.z_fact│
└─────┬───────┘    └──────┬──────┘     └──────┬──────┘     └──────┬──────┘
      └───────────────────┼───────────────────┘                   │
                     ┌────▼────────┐                              │
                     │models.gas_da│                              │
                     └────┬────────┘                              │
                          │                                       │
     ┌────────────────────┼───────────────────┐                   │
┌────▼────────┐    ┌──────▼──────┐     ┌──────▼──────┐            │
│  core.conv  │    │  core.valid │     │  core.excep │◄───────────┘
└─────────────┘    └─────────────┘     └─────────────┘
```

### Module Stability & Dependency Metrics
- Total internal modules: 30
- Circular dependencies: **0** (Clean acyclic DAG)

| Module | Fan-In | Fan-Out | Instability ($I$) | Architectural Role |
|:-------|:------:|:-------:|:-----------------:|:-------------------|
| `natural_gas_main.core.converters` | 2 | 0 | **0.00** | Stable Foundation: Unit conversion routines |
| `natural_gas_main.core.exceptions` | 6 | 0 | **0.00** | Stable Foundation: Domain-specific exceptions |
| `natural_gas_main.core.validators` | 1 | 0 | **0.00** | Stable Foundation: Boundary and range validation |
| `natural_gas_main.config.settings` | 6 | 1 | **0.14** | Foundation: Configuration singleton & defaults |
| `natural_gas_main.models.z_factor` | 1 | 0 | **0.00** | Pure Calculation: Standing-Katz ANN fallback |
| `natural_gas_main.models.heating_value_db` | 1 | 0 | **0.00** | Reference Database: Pure gas heating values |
| `natural_gas_main.models.calculation_result` | 5 | 2 | **0.29** | Domain Model: Pydantic calculation schemas |
| `natural_gas_main.models.gas_data` | 4 | 2 | **0.33** | Domain Model: Gas definitions & physical constants |
| `natural_gas_main.models.neqsim_calculator` | 5 | 2 | **0.29** | Domain Model: NeqSim thermodynamic interface |
| `natural_gas_main.models.aga8_calculator` | 2 | 2 | **0.50** | Domain Model: AGA8 DETAIL interface |
| `natural_gas_main.models.iso6976` | 1 | 1 | **0.50** | Domain Model: ISO 6976 calorific calculations |
| `natural_gas_main.models.calculator` | 2 | 9 | **0.82** | Orchestrator: Central calculation engine & cache |
| `natural_gas_main.utils.report_generator` | 2 | 1 | **0.33** | Utility: PDF/Excel/CSV document generator |
| `natural_gas_main.utils.data_serializer` | 2 | 1 | **0.33** | Utility: Project state save/load serialization |
| `natural_gas_main.utils.result_unit_converter` | 2 | 0 | **0.00** | Utility: Display unit converter for results |
| `natural_gas_main.utils.updater` | 2 | 0 | **0.00** | Utility: GitHub releases auto-updater |
| `natural_gas_main.ui.input_panel` | 2 | 0 | **0.00** | UI View: Composition input table & presets |
| `natural_gas_main.ui.output_panel` | 2 | 1 | **0.33** | UI View: Results display, matrix, Matplotlib plot |
| `natural_gas_main.ui.dialogs` | 1 | 3 | **0.75** | UI View: About, New Features, Settings dialogs |
| `natural_gas_main.ui.app` | 1 | 11 | **0.92** | UI Root: Application frame & thread queue |

---

## 5. External Dependencies & Licensing

| Package | Version Spec | Installed | License | Purpose in Codebase |
|:--------|:-------------|:----------|:--------|:--------------------|
| `CoolProp` | `>=7.2.0,<8.0.0` | 7.2.0 | MIT | Primary thermodynamic calculations & Helmholtz EOS |
| `numpy` | `>=1.26.0,<3.0.0` | 2.4.5 | BSD-3-Clause | Vectorized math and array operations |
| `pydantic` | `>=2.0.0` | 2.13.4 | MIT | Calculation result data modeling and serialization |
| `customtkinter` | `>=5.2.2` | 5.2.2 | CC0-1.0 | Desktop graphical user interface framework |
| `matplotlib` | `>=3.10.0` | 3.10.9 | PSF / BSD | Phase envelope and thermodynamic curve plotting |
| `fpdf2` | `>=2.8.0` | 2.8.7 | LGPL-3.0 | PDF calculation report generation |
| `pyaga8` | `>=0.1.16` | 0.1.16 | MIT | AGA8-92DC natural gas compressibility |
| `packaging` | `>=21.0,<27.0` | 26.2 | Apache-2.0 | Version comparison for in-app updater |
| `neqsim` | `>=3.6.1` | 3.13.0 | Apache-2.0 | 11 Equations of State comparison matrix |
| `openpyxl` | `>=3.1.0` | 3.1.5 | MIT | Excel spreadsheet calculation export |
| `certifi` | `>=2024.0.0` | 2026.4.22 | MPL-2.0 | SSL certificate authority bundle for macOS updates |

---

## 6. Git Churn, Change Hotspots & Coupling Analysis

### Top Change Hotspots (78 Total Commits)
1. **`Natural Gas Prop Main.spec`** (31 commits, 17 bug-fixes): Packaging and PyInstaller bundling on Windows/macOS. High churn hotspot.
2. **`version.json`** & **`version_info.txt`** (20 and 19 commits): Release version synchronizations.
3. **`natural_gas_main/config/settings.py`** (19 commits, 6 bug-fixes): Global configuration, application version strings, and UI presets.
4. **`natural_gas_main/ui/dialogs.py`** (18 commits, 5 bug-fixes): New features dialog, release notes renderer, update dialog.
5. **`.github/workflows/build-windows.yml`** (18 commits, 12 bug-fixes): Windows CI/CD release build pipeline.
6. **`pyproject.toml`** (17 commits, 6 bug-fixes): Build configuration, dependencies, and version bump.
7. **`natural_gas_main/models/calculator.py`** (16 commits, 6 bug-fixes): Core calculation coordinator, phase envelope caching, ThreadPoolExecutor.
8. **`natural_gas_main/ui/input_panel.py`** (14 commits, 6 bug-fixes): Composition inputs, gas presets, chromatography code matching.

### High-Coupling Cluster (Version Synchronization)
When releasing a new version, the following 5 files are co-changed together:
- `version.json` <---> `version_info.txt` (19 co-commits)
- `natural_gas_main/config/settings.py` <---> `natural_gas_main/ui/dialogs.py` (18 co-commits)
- `natural_gas_main/config/settings.py` <---> `pyproject.toml` (16 co-commits)
- `pyproject.toml` <---> `version.json` (16 co-commits)
- `scripts/bump_version.py` automates this multi-file synchronization.

---

## 7. Risk Surfaces & Technical Debt

1. **Committed Debug Artifacts**: [RESOLVED] Directories `build_debug/` and `build_debug2/` (22 tracked binary files) have been purged from git tracking with `git rm -r --cached` and permanently added to `.gitignore`.
2. **Spec File Redundancy**: [RESOLVED] 17 obsolete/diagnostic `.spec` files have been archived into `legacy_specs/`. Only `Natural Gas Prop Main.spec` remains at root as the active production specification.
3. **Headless Test Coverage Target**: [RESOLVED] `pyproject.toml` pytest `addopts` updated to `--strict-markers -ra`, enabling fast single-test execution while preserving full-suite coverage commands.
4. **Mobile Synchronization**: The Android app relies on invocation of `scripts/sync_mobile_core.py` to propagate core calculation updates.
