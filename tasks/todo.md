# Task List: Natural Gas Prop Web Portal

## Task 1: Headless & thread-safety hardening in `natural_gas_main`

**Description:** Make `natural_gas_main` safe for headless, concurrent, read-only container execution without altering desktop/mobile behavior. Guard `os.dup2` stderr redirection in `aga8_calculator.py` behind an opt-out flag for web mode, and ensure `ReportGenerator` or a thin helper can export to `/tmp` safely.

**Acceptance criteria:**
- [x] `aga8_calculator.py` skips both `os.dup2` and `_AGA8_CALC_LOCK` when `NGPROP_WEB_MODE=1`.
- [x] `ThermoCalculator` works cleanly with `neqsim` absent (`NEQSIM_AVAILABLE=False`) using `"GERG-2008"` or `"HEOS"`.
- [x] Existing desktop tests continue to pass without regression.

**Verification:**
- [x] Tests pass: `.venv/bin/pytest tests/test_aga8.py tests/test_calculator_smoke.py tests/test_backend_fallback.py`
- [x] Manual check: Verify `NGPROP_WEB_MODE=1` does not suppress `sys.stderr` during `GERG-2008` calculation.

**Dependencies:** None

**Files likely touched:**
- `natural_gas_main/models/aga8_calculator.py`
- `tests/test_aga8.py`

**Estimated scope:** Small (1-2 files)

---

## Task 2: FastAPI app skeleton, `requirements-web.txt`, and `/api/health` + `/api/catalog`

**Description:** Create `webapp/backend/` following `HYDRO`'s structure (`run_web.py`, `app/main.py`, `app/core/config.py`) and `webapp/requirements-web.txt` (excluding `neqsim` and `customtkinter`). Implement `GET /api/health` and `GET /api/catalog` returning supported non-NeqSim EOS backends, the 45 natural gas components + aliases, unit systems, and standard conditions.

**Acceptance criteria:**
- [x] `webapp/requirements-web.txt` installs cleanly without `neqsim` or `customtkinter`.
- [x] `GET /api/health` returns `200 OK` with engine availability status (`neqsim: false`, `coolprop: true`, `aga8: true`).
- [x] `GET /api/catalog` returns non-NeqSim backends (`GERG-2008`, `AGA8-Detail`, `HEOS`, `SRK`, `PR`), gas list, and unit options.
- [x] `CORSMiddleware` and `TRUSTED_HOSTS` are configurable via `NGPROP_*` env vars (matching `HYDRO_*` conventions).

**Verification:**
- [x] Tests pass: `.venv/bin/pytest tests/test_web_catalog.py`
- [x] Manual check: `python webapp/run_web.py --port 8080` starts and responds on `/api/health`.

**Dependencies:** Task 1

**Files likely touched:**
- `webapp/requirements-web.txt`
- `webapp/run_web.py`
- `webapp/backend/app/main.py`
- `webapp/backend/app/core/config.py`
- `tests/test_web_catalog.py`

**Estimated scope:** Medium (3-5 files)

---

## Task 3: `POST /api/calculate` endpoint and Pydantic schemas

**Description:** Implement `POST /api/calculate` using `core/converters.py`, `core/validators.py`, and per-request `ThermoCalculator.calculate_with_fallback(...)`. Reject `neqsim-*` backends with `400 Bad Request` and return `CalculationResult` JSON (including phase envelope points and Z-factor comparison) plus unit-converted display values.

**Acceptance criteria:**
- [x] Accepts gas composition (molar/mass), temperature, pressure, volume (optional), units, and backend (`GERG-2008`, `AGA8-Detail`, `HEOS`, `SRK`, `PR`).
- [x] Normalizes/validates composition and returns clear `422`/`400` validation errors for invalid inputs or `neqsim-*` backends.
- [x] Returns full `CalculationResult` JSON matching desktop calculation accuracy, with `NaN`/`Inf` sanitized to `None`.

**Verification:**
- [x] Tests pass: `.venv/bin/pytest tests/test_web_calculate.py`
- [x] Manual check: Compare `/api/calculate` JSON output against `ThermoCalculator.calculate_with_fallback` for natural gas mixture.

**Dependencies:** Task 2

**Files likely touched:**
- `webapp/backend/app/schemas.py`
- `webapp/backend/app/api/calculations.py`
- `webapp/backend/app/main.py`
- `tests/test_web_calculate.py`

**Estimated scope:** Medium (3-5 files)

---

## Checkpoint: Core API Verified
- [ ] All existing `tests/` + new `test_web_*.py` pass
- [ ] Calculation results match desktop `ThermoCalculator` without `neqsim`

---

## Task 4: `POST /api/reports/export` endpoint (PDF, Excel, CSV)

**Description:** Add `POST /api/reports/export` supporting `pdf`, `xlsx`, and `csv` formats using `ReportGenerator` (`natural_gas_main/utils/report_generator.py`), writing to `/tmp` with automatic cleanup (`BackgroundTask`). Omit `plot_image_path` in v1 so `matplotlib` is not required on the server.

**Acceptance criteria:**
- [x] Returns valid binary `application/pdf`, `.xlsx`, or `.csv` attachment with `Content-Disposition` (Turkish characters in PDF verified).
- [x] Works in a read-only filesystem where only `/tmp` is writable.
- [x] Cleans up temporary files after response is sent.

**Verification:**
- [x] Tests pass: `.venv/bin/pytest tests/test_web_reports.py`
- [x] Manual check: Download and open generated PDF, Excel, and CSV files.

**Dependencies:** Task 3

**Files likely touched:**
- `webapp/backend/app/api/reports.py`
- `webapp/backend/app/main.py`
- `tests/test_web_reports.py`

**Estimated scope:** Small (3 files)

---

## Task 5: React + Vite + Tailwind scaffold & gas mixture input panel

**Description:** Initialize `webapp/frontend/` with React 19, TypeScript, Vite, and Tailwind CSS (matching `HYDRO/HYDRO/webapp/frontend`). Build the Turkish-first input workspace: EOS selector (non-NeqSim), T/P/V inputs with unit selectors, gas component table with add/remove, normalize to 100%, and preset mixtures.

**Acceptance criteria:**
- [x] `npm run build` produces `webapp/frontend/dist/` cleanly.
- [x] Users can select EOS, enter T/P, manage gas components, and normalize fractions.
- [x] Input validation matches backend rules and disables invalid submit.

**Verification:**
- [x] Build succeeds: `cd webapp/frontend && npm run build`
- [ ] Manual check: Open dev server, load a preset mixture, and trigger `/api/calculate`.

**Dependencies:** Task 3

**Files likely touched:**
- `webapp/frontend/package.json`
- `webapp/frontend/vite.config.ts`
- `webapp/frontend/src/App.tsx`
- `webapp/frontend/src/components/MixtureInput.tsx`
- `webapp/frontend/src/lib/api.ts`

**Estimated scope:** Medium (5 files)

---

## Task 6: Results dashboard, Phase Envelope & Z-Factor charts, and report export UI

**Description:** Display `CalculationResult` sections (Actual Conditions, Standard Conditions, Heating Values / ISO 6976, Volume Conversion; gracefully hiding or marking NeqSim-only `TransportProperties` / `t_hydrate_neqsim` when `null`), interactive Recharts Phase Envelope (`P-T`) and Z-Factor comparison charts, and PDF/Excel/CSV download buttons wired to `/api/reports/export`.

**Acceptance criteria:**
- [x] All calculated properties render with proper units and formatting.
- [x] Phase Envelope P-T curve and Z-Factor comparison chart render interactively without `matplotlib`/`TkAgg`.
- [x] PDF, Excel, and CSV download buttons trigger file downloads cleanly.

**Verification:**
- [x] Build succeeds: `cd webapp/frontend && npm run build`
- [ ] Manual check: Run end-to-end calculation in browser, inspect charts, and download all 3 report formats.

**Dependencies:** Task 4, Task 5

**Files likely touched:**
- `webapp/frontend/src/components/ResultsPanel.tsx`
- `webapp/frontend/src/components/PhaseEnvelopeChart.tsx`
- `webapp/frontend/src/components/ZFactorChart.tsx`
- `webapp/frontend/src/App.tsx`

**Estimated scope:** Medium (4 files)

---

## Checkpoint: End-to-End Local Flow
- [ ] `npm run build` succeeds and FastAPI serves `webapp/frontend/dist/` at `/`
- [ ] Full calculation + chart + PDF/Excel/CSV export works end-to-end

---

## Task 7: Multi-stage `webapp/Dockerfile` and container verification

**Description:** Create `webapp/Dockerfile` (multi-stage `node:22-bookworm-slim` → `python:3.12-slim` with `fonts-dejavu-core` for Turkish PDF text), `NGPROP_WEB_MODE=1`, `HOME=/tmp`, non-root user, and port `8080`, matching `HYDRO/HYDRO/webapp/Dockerfile`.

**Acceptance criteria:**
- [ ] `docker build -f webapp/Dockerfile .` succeeds (yerel Mac'te `docker` CLI yok; Oracle VM üzerinde Task 8 ile derlenecek).
- [ ] Container runs with `--read-only --tmpfs /tmp` and serves `/` + `/api/health` (yerel `run_web.py` fail-closed + `/` + `/api/health` smoke testi doğrulandı).

**Verification:**
- [ ] Build succeeds: `docker build -f webapp/Dockerfile -t ngprop-web .`
- [ ] Manual check: `docker run --rm --read-only --tmpfs /tmp -p 8080:8080 ngprop-web` serves UI and `/api/calculate`.

**Dependencies:** Task 6

**Files likely touched:**
- `webapp/Dockerfile`
- `.dockerignore`

**Estimated scope:** Small (2 files)

---

## Task 8: `erbaseng.com` portal (`oracle-stack`) integration

**Description:** Register the new service in `/Users/macbook/Documents/Kodlama/web yayını/oracle-stack/`: add service to `docker-compose.yml` (on `erbas-net`, `read_only: true`, `tmpfs: /tmp`, `HOME=/tmp`, `NGPROP_ALLOW_REMOTE=1`, `cap_drop: [ALL]`, `no-new-privileges:true`, `pids_limit: 256`, plus `sso-gateway.depends_on`), add staging to `sync-sources.sh`, add hostname route in `sso-gateway/routes.json`, and register app in `register-apps.sql`.

**Acceptance criteria:**
- [x] Subdomain routes through `cloudflared` → `sso-gateway` → `http://ngprop:8080` with `erbas_session` auth and `/__erbas/sso-bar.js`.
- [x] `NGPROP_TRUSTED_HOSTS` matches the chosen `*.erbaseng.com` subdomain (`NGPROP_CORS_ORIGINS` empty in prod behind same-origin `sso-gateway`).

**Verification:**
- [x] Staging check: `bash -n sync-sources.sh`, `json.tool routes.json`, and `sync-sources.sh` verified (`sources/ngprop` = `836K`).
- [ ] Manual check: `docker compose config` and deploy via `./deploy-to-oracle.sh <ORACLE_IP> ~/.ssh/oci_web_apps.key` (plus D1 `register-apps.sql` + Cloudflare DNS/Tunnel CNAME for `ngprop.erbaseng.com`).

**Dependencies:** Task 7

**Files likely touched:**
- `../web yayını/oracle-stack/docker-compose.yml`
- `../web yayını/oracle-stack/sync-sources.sh`
- `../web yayını/oracle-stack/sso-gateway/routes.json`
- `../web yayını/oracle-stack/register-apps.sql`

**Estimated scope:** Medium (4 files)

---

## Checkpoint: Production Ready
- [ ] Docker image runs `--read-only` with `tmpfs /tmp`
- [ ] Portal SSO, CORS, trusted hosts, and report downloads verified on `erbaseng.com`
