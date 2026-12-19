# Implementation Plan: Natural Gas Prop Web Portal (`erbaseng.com`)

## Overview
Publish `Natural Gas Prop` (`natural_gas_main`) as a web application inside the `erbaseng.com` portal by following the exact architecture of `HYDRO` and `web yayını/oracle-stack`: a FastAPI + React/Vite/Tailwind single-container web app (`webapp/`) deployed behind Cloudflare Tunnel and `sso-gateway`, reusing `natural_gas_main` directly without `neqsim` or `customtkinter`.

## Architecture Decisions
1. **Portal Integration (`erbaseng.com` SSO & Subdomain)**:
   - Serve on a dedicated subdomain (e.g. `https://gas.erbaseng.com` or `https://ngprop.erbaseng.com`) behind `oracle-stack` (`cloudflared` → `sso-gateway:8000` → `http://ngprop:8080`).
   - `sso-gateway` handles `erbas_session` auth, `x-erbas-user-*` headers, and `/__erbas/sso-bar.js` portal bar injection — **no custom auth/login code** in this repo.
2. **Backend (`webapp/backend/` — FastAPI + Uvicorn)**:
   - Directly imports `natural_gas_main` (`ThermoCalculator`, `GasMixture`, `GasComponent`, `ReportGenerator`, `converters`, `validators`).
   - **No NeqSim**: `webapp/requirements-web.txt` omits `neqsim`, `customtkinter`, and `matplotlib` (unless needed for PDF plot); `NEQSIM_AVAILABLE` evaluates to `False` automatically, and default backend is `"GERG-2008"` / `"HEOS"`. Note: `TransportProperties` and `t_hydrate_neqsim` will be `None` (hidden/N/A in UI).
   - Stateless `/api` endpoints: `GET /api/health`, `GET /api/catalog`, `POST /api/calculate`, `POST /api/reports/export` (PDF/Excel/CSV).
3. **Frontend (`webapp/frontend/` — React 19 + TypeScript + Vite + Tailwind CSS)**:
   - Built into `webapp/frontend/dist/` and served at `/` by FastAPI `StaticFiles` (single container, zero extra frontend server).
   - Interactive charts (Phase Envelope P-T curve, Z-Factor comparison) rendered client-side with Recharts from `CalculationResult` JSON (eliminates `TkAgg` dependency).
4. **Headless & Container Safety**:
   - `read_only: true` Docker container with `tmpfs: /tmp`, `HOME=/tmp`, `cap_drop: [ALL]`, `no-new-privileges:true`, `pids_limit: 256` (matching `HYDRO` in `oracle-stack/docker-compose.yml`).
   - Install `fonts-dejavu-core` in `Dockerfile` so `fpdf2` renders Turkish characters (`DOĞAL`, `Özellik`, `m³`) without crashing.
   - Log to `stdout` (skip `setup_logging()` `~/.local/state` file write), and write report exports to `/tmp`.
   - Instantiate `ThermoCalculator` per request (avoids unsynchronized instance cache races) and sanitize `NaN`/`Inf` floats to `None` before JSON serialization.
   - Bypass both `os.dup2(devnull_fd, 2)` and `_AGA8_CALC_LOCK` in `natural_gas_main/models/aga8_calculator.py` when `NGPROP_WEB_MODE=1`.

## Task List

### Phase 1: Engine Web-Readiness & Core API
- [x] Task 1: Headless & thread-safety hardening in `natural_gas_main`
- [x] Task 2: FastAPI app skeleton, `requirements-web.txt`, and `/api/health` + `/api/catalog`
- [x] Task 3: `POST /api/calculate` endpoint and Pydantic request/response schemas

### Checkpoint: Core API Verified
- [x] `pytest` passes on existing `tests/` + new API tests
- [x] Calculation results match desktop `ThermoCalculator` for sample mixtures (without `neqsim`)

### Phase 2: Reports & Frontend UI
- [x] Task 4: `POST /api/reports/export` endpoint (PDF, Excel, CSV via `ReportGenerator`)
- [x] Task 5: React + Vite + Tailwind scaffold & gas mixture input panel (with presets & unit selector)
- [x] Task 6: Results dashboard, Phase Envelope & Z-Factor charts, and report download buttons

### Checkpoint: End-to-End Local Flow
- [x] Frontend builds cleanly and FastAPI serves both `/` and `/api/*`
- [ ] Full flow (input → calculate → charts → PDF/Excel/CSV export) verified locally

### Phase 3: Containerization & `erbaseng.com` Portal Deployment
- [x] Task 7: Multi-stage `webapp/Dockerfile` and `webapp/run_web.py` (Dockerfile & `.dockerignore` hazır; Docker build Oracle VM üzerinde yapılacak)
- [x] Task 8: `oracle-stack` integration (`docker-compose.yml`, `sync-sources.sh`, `sso-gateway/routes.json`, `register-apps.sql`)

### Checkpoint: Production Ready
- [ ] Docker image builds and runs with `--read-only` + `tmpfs /tmp`
- [ ] Portal SSO, CORS, trusted hosts, and `/__erbas/sso-bar.js` verified

## Risks and Mitigations
| Risk | Impact | Mitigation |
|------|--------|------------|
| `pyaga8` redirects process-wide fd 2 (`stderr`) under `_AGA8_CALC_LOCK` (`aga8_calculator.py:145-175`), serializing requests and risking log corruption | High | Skip both `os.dup2` and `_AGA8_CALC_LOCK` when `NGPROP_WEB_MODE=1`, and test under concurrent FastAPI requests |
| `ReportGenerator` (`report_generator.py:30-55, 89-93`) falls back to Latin-1 Helvetica and crashes on Turkish text if `DejaVuSans.ttf` is missing in `python:3.12-slim` | High | Install `fonts-dejavu-core` in `webapp/Dockerfile` and add a PDF Turkish-character smoke test |
| `calculator.py:446, 605` can emit `NaN` floats (`ppr`/`tpr`), breaking JSON / `response.json()` | High | Sanitize non-finite floats (`NaN`/`Inf`) to `None` in `/api/calculate` response serialization |
| Phase envelope / Z-comparison timeouts use `shutdown(wait=False)` (`calculator.py:555-584, 1116-1135`), leaving hung C++ threads in `pids_limit: 256` container | Med | Enforce strict input bounds and monitor worker thread count; keep single Uvicorn worker |
| `ReportGenerator` (`report_generator.py:359-662`) only accepts `file_path` and `read_only: true` blocks writes outside `/tmp` | Med | Write to `tempfile.NamedTemporaryFile(dir="/tmp")` and clean up via `BackgroundTask` |
| `ThermoCalculator` instance caches (`_molar_mass_cache`, `_air_density_cache`, `_phase_envelope_cache`) are unsynchronized | Med | Instantiate `ThermoCalculator` per request or protect caches with `threading.Lock` |
| `setup_logging()` / `preferences.py` write to `~/.local/state` and `~/.config`, failing in `read_only` container | Low | Bypass `setup_logging()` in `run_web.py` (use Uvicorn stdout logging) and never call `preferences.py` from web backend |

## Open Questions
1. **Subdomain name:** Should the app live at `https://gas.erbaseng.com`, `https://ngprop.erbaseng.com`, or another subdomain?
2. **Default EOS & Language:** Should the web UI default to Turkish (like `HYDRO`) with English toggle, and default EOS `GERG-2008` or `HEOS`?
3. **Deployment target:** Will it deploy to the same Oracle VM (`/opt/erbaseng` via `oracle-stack/deploy-to-oracle.sh`) alongside `hydro`?
