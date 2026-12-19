import { useCallback, useEffect, useMemo, useState } from "react";
import { AlertTriangle, Flame, Moon, Sun, SunMedium } from "lucide-react";
import {
  MixtureInput,
  normalizeComponentList,
  parseFraction,
  resolveGasName,
  toComponentRows,
  type MixtureFormState,
} from "./components/MixtureInput";
import { ResultsPanel } from "./components/ResultsPanel";
import {
  fetchCatalog,
  runCalculate,
  type CalculateRequest,
  type CalculateResponse,
  type CatalogResponse,
  type StandardConditionKey,
  type UnitSystem,
} from "./lib/api";

export type Theme = "light" | "dark" | "field";
export type WorkspaceMode = "simple" | "engineer";

const FORM_STORAGE_KEY = "ngprop_form_v1";

function getInitialTheme(): Theme {
  try {
    const saved = localStorage.getItem("ngprop_theme");
    if (saved === "dark" || saved === "light" || saved === "field") return saved;
  } catch {
    // ignore storage errors
  }
  return "light";
}

function getInitialMode(): WorkspaceMode {
  try {
    const saved = localStorage.getItem("ngprop_mode");
    if (saved === "simple" || saved === "engineer") return saved;
  } catch {
    // ignore storage errors
  }
  return "engineer";
}

function createInitialForm(catalog: CatalogResponse): MixtureFormState {
  const available = new Set(catalog.gases);
  const initialComponents = [
    { name: "Methane", fraction: 91.5 },
    { name: "Ethane", fraction: 4.5 },
    { name: "Propane", fraction: 1.5 },
    { name: "Nitrogen", fraction: 1.5 },
    { name: "CarbonDioxide", fraction: 1.0 },
  ]
    .map((c) => ({ ...c, name: resolveGasName(c.name, catalog.gases) }))
    .filter((c) => available.has(c.name));

  return {
    components: toComponentRows(
      initialComponents.length > 0
        ? normalizeComponentList(initialComponents)
        : [{ name: catalog.gases[0] ?? "Methane", fraction: 100 }]
    ),
    fractionType: "molar",
    temperature: "15",
    temperatureUnit: catalog.temperature_units.includes("°C")
      ? "°C"
      : catalog.temperature_units[0],
    pressure: "50",
    pressureUnit: catalog.pressure_units.includes("bar(a)")
      ? "bar(a)"
      : catalog.pressure_units[0],
    volume: "100",
    volumeUnit: catalog.volume_units[0] ?? "m³",
    backend: catalog.default_backend,
    standardCondition: "ISO_13443",
    unitSystem: "SI",
  };
}

function restoreForm(catalog: CatalogResponse): MixtureFormState {
  const fallback = createInitialForm(catalog);
  try {
    const raw = localStorage.getItem(FORM_STORAGE_KEY);
    if (!raw) return fallback;
    const saved = JSON.parse(raw) as Partial<MixtureFormState>;
    const gases = new Set(catalog.gases);
    const validRows = Array.isArray(saved.components)
      ? saved.components.filter(
          (r) =>
            r &&
            typeof r.name === "string" &&
            typeof r.fractionText === "string" &&
            gases.has(r.name)
        )
      : [];
    if (validRows.length === 0) return fallback;

    const stdKeys = Object.keys(catalog.standard_conditions) as StandardConditionKey[];
    const unitSystems: UnitSystem[] = ["SI", "Imperial", "Mixed"];

    return {
      components: validRows.slice(0, 20),
      fractionType: saved.fractionType === "mass" ? "mass" : "molar",
      temperature: typeof saved.temperature === "string" ? saved.temperature : fallback.temperature,
      temperatureUnit: catalog.temperature_units.includes(saved.temperatureUnit ?? "")
        ? (saved.temperatureUnit as string)
        : fallback.temperatureUnit,
      pressure: typeof saved.pressure === "string" ? saved.pressure : fallback.pressure,
      pressureUnit: catalog.pressure_units.includes(saved.pressureUnit ?? "")
        ? (saved.pressureUnit as string)
        : fallback.pressureUnit,
      volume: typeof saved.volume === "string" ? saved.volume : fallback.volume,
      volumeUnit: catalog.volume_units.includes(saved.volumeUnit ?? "")
        ? (saved.volumeUnit as string)
        : fallback.volumeUnit,
      backend: catalog.backends.includes(saved.backend ?? "")
        ? (saved.backend as string)
        : fallback.backend,
      standardCondition: stdKeys.includes(saved.standardCondition as StandardConditionKey)
        ? (saved.standardCondition as StandardConditionKey)
        : fallback.standardCondition,
      unitSystem: unitSystems.includes(saved.unitSystem as UnitSystem)
        ? (saved.unitSystem as UnitSystem)
        : fallback.unitSystem,
    };
  } catch {
    return fallback;
  }
}

function formMatchesRequest(form: MixtureFormState, req: CalculateRequest): boolean {
  if (
    form.fractionType !== req.fraction_type ||
    form.backend !== req.backend ||
    form.standardCondition !== req.standard_condition ||
    form.unitSystem !== req.unit_system ||
    form.temperatureUnit !== req.temperature_unit ||
    form.pressureUnit !== req.pressure_unit ||
    form.volumeUnit !== req.volume_unit
  ) {
    return false;
  }
  const t = Number(form.temperature);
  const p = Number(form.pressure);
  const v = form.volume.trim() === "" ? null : Number(form.volume);
  if (t !== req.temperature || p !== req.pressure || v !== (req.volume ?? null)) {
    return false;
  }
  if (form.components.length !== req.components.length) return false;
  return form.components.every((row, idx) => {
    const f = parseFraction(row.fractionText);
    return row.name === req.components[idx].name && f === req.components[idx].fraction;
  });
}

function LoadingSkeleton() {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start" aria-busy="true">
      <div className="lg:col-span-5 h-[540px] animate-pulse rounded-2xl border border-[var(--border)] bg-[var(--surface)]" />
      <div className="lg:col-span-7 h-[420px] animate-pulse rounded-2xl border border-[var(--border)] bg-[var(--surface)]" />
    </div>
  );
}

const THEME_OPTIONS: ReadonlyArray<{ key: Theme; label: string; Icon: typeof Sun }> = [
  { key: "light", label: "Aydınlık", Icon: Sun },
  { key: "dark", label: "Karanlık", Icon: Moon },
  { key: "field", label: "Saha", Icon: SunMedium },
];

export default function App() {
  const [theme, setTheme] = useState<Theme>(getInitialTheme);
  const [workspaceMode, setWorkspaceMode] = useState<WorkspaceMode>(getInitialMode);
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null);
  const [form, setForm] = useState<MixtureFormState | null>(null);
  const [catalogError, setCatalogError] = useState<string | null>(null);
  const [calcError, setCalcError] = useState<string | null>(null);
  const [calculating, setCalculating] = useState(false);
  const [lastRequest, setLastRequest] = useState<CalculateRequest | null>(null);
  const [response, setResponse] = useState<CalculateResponse | null>(null);
  const [pinnedScenario, setPinnedScenario] = useState<{
    request: CalculateRequest;
    response: CalculateResponse;
  } | null>(null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("ngprop_theme", theme);
    } catch {
      // ignore storage errors
    }
  }, [theme]);

  useEffect(() => {
    try {
      localStorage.setItem("ngprop_mode", workspaceMode);
    } catch {
      // ignore storage errors
    }
  }, [workspaceMode]);

  useEffect(() => {
    fetchCatalog()
      .then((data) => {
        setCatalog(data);
        setForm(restoreForm(data));
      })
      .catch((err: unknown) => {
        setCatalogError(
          err instanceof Error ? err.message : "Katalog yüklenemedi."
        );
      });
  }, []);

  useEffect(() => {
    if (!form) return;
    try {
      localStorage.setItem(FORM_STORAGE_KEY, JSON.stringify(form));
    } catch {
      // ignore storage errors
    }
  }, [form]);

  const isResultStale = useMemo(() => {
    if (!form || !lastRequest || !response) return false;
    return !formMatchesRequest(form, lastRequest);
  }, [form, lastRequest, response]);

  const handleReset = useCallback(() => {
    if (!catalog) return;
    try {
      localStorage.removeItem(FORM_STORAGE_KEY);
    } catch {
      // ignore storage errors
    }
    setForm(createInitialForm(catalog));
    setCalcError(null);
  }, [catalog]);

  const handleCalculate = async (req: CalculateRequest) => {
    setCalculating(true);
    setCalcError(null);
    try {
      const res = await runCalculate(req);
      setLastRequest(req);
      setResponse(res);
    } catch (err: unknown) {
      setCalcError(
        err instanceof Error ? err.message : "Hesaplama sırasında hata oluştu."
      );
    } finally {
      setCalculating(false);
    }
  };

  const handlePinScenario = useCallback(() => {
    if (lastRequest && response) {
      setPinnedScenario({ request: lastRequest, response });
    }
  }, [lastRequest, response]);

  const handleClearPin = useCallback(() => {
    setPinnedScenario(null);
  }, []);

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--text)]">
      <a href="#main-content" className="skip-link">
        Ana içeriğe atla
      </a>

      <header className="no-print sticky top-0 z-30 border-b border-[var(--border)] bg-[var(--surface)]/95 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[var(--accent)] text-white">
              <Flame className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-[var(--text)]">
                Natural Gas Prop
              </h1>
              <p className="text-xs text-[var(--text-muted)]">
                Doğal Gaz Termodinamik Özellikler Hesaplayıcı
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Workspace Mode Switch */}
            <div
              role="group"
              aria-label="Çalışma modu"
              className="inline-flex rounded-lg border border-[var(--border)] bg-[var(--surface-soft)] p-0.5 text-xs"
            >
              {(
                [
                  ["simple", "Sade"],
                  ["engineer", "Mühendis"],
                ] as const
              ).map(([modeKey, label]) => {
                const active = workspaceMode === modeKey;
                return (
                  <button
                    key={modeKey}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setWorkspaceMode(modeKey)}
                    className={`rounded-md px-2.5 py-1 font-medium transition-colors ${
                      active
                        ? "bg-[var(--surface)] text-[var(--accent)] shadow-xs"
                        : "text-[var(--text-muted)] hover:text-[var(--text)]"
                    }`}
                  >
                    {label}
                  </button>
                );
              })}
            </div>

            {/* 3-Theme Switcher */}
            <div
              role="group"
              aria-label="Görünüm teması"
              className="inline-flex rounded-lg border border-[var(--border)] bg-[var(--surface-soft)] p-0.5 text-xs"
            >
              {THEME_OPTIONS.map(({ key, label, Icon }) => {
                const active = theme === key;
                return (
                  <button
                    key={key}
                    type="button"
                    aria-pressed={active}
                    aria-label={`${label} tema`}
                    onClick={() => setTheme(key)}
                    className={`inline-flex items-center gap-1 rounded-md px-2 py-1 font-medium transition-colors ${
                      active
                        ? "bg-[var(--surface)] text-[var(--accent)] shadow-xs"
                        : "text-[var(--text-muted)] hover:text-[var(--text)]"
                    }`}
                    title={`${label} tema`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">{label}</span>
                  </button>
                );
              })}
            </div>

            <span className="min-w-14 text-center rounded-full border border-[var(--border)] bg-[var(--surface-soft)] px-2.5 py-1 text-xs font-medium text-[var(--text-muted)]">
              {catalog ? catalog.version : "—"}
            </span>
          </div>
        </div>
      </header>

      <main id="main-content" className="mx-auto max-w-7xl px-4 py-5 sm:px-6">
        {catalogError && (
          <div
            role="alert"
            className="mb-4 flex items-center gap-2 rounded-lg border px-4 py-3 text-sm"
            style={{
              backgroundColor: "var(--danger-bg)",
              borderColor: "var(--danger-border)",
              color: "var(--danger-text)",
            }}
          >
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>{catalogError}</span>
          </div>
        )}

        {!catalog || !form ? (
          !catalogError && <LoadingSkeleton />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-5 lg:sticky lg:top-20">
              <MixtureInput
                catalog={catalog}
                form={form}
                loading={calculating}
                isStale={isResultStale}
                workspaceMode={workspaceMode}
                onChange={setForm}
                onReset={handleReset}
                onSubmit={handleCalculate}
              />
            </div>

            <div
              className={`lg:col-span-7 space-y-4 transition-opacity ${
                calculating ? "opacity-60" : "opacity-100"
              }`}
              aria-busy={calculating}
            >
              {calcError && (
                <div
                  role="alert"
                  className="flex items-center gap-2 rounded-lg border px-4 py-3 text-sm"
                  style={{
                    backgroundColor: "var(--danger-bg)",
                    borderColor: "var(--danger-border)",
                    color: "var(--danger-text)",
                  }}
                >
                  <AlertTriangle className="h-4 w-4 shrink-0" />
                  <span>{calcError}</span>
                </div>
              )}

              {!response || !lastRequest ? (
                <div className="rounded-2xl border border-dashed border-[var(--border)] bg-[var(--surface)] p-10 text-center text-sm text-[var(--text-muted)]">
                  Gaz karışımını ve işletme koşullarını girip{" "}
                  <strong className="text-[var(--text)]">Hesapla</strong> düğmesine tıklayın
                  (kısayol:{" "}
                  <kbd className="rounded border border-[var(--border)] px-1.5 py-0.5 text-xs">
                    Ctrl+Enter
                  </kbd>
                  ).
                </div>
              ) : (
                <ResultsPanel
                  response={response}
                  lastRequest={lastRequest}
                  isStale={isResultStale}
                  workspaceMode={workspaceMode}
                  pinnedScenario={pinnedScenario}
                  onPinScenario={handlePinScenario}
                  onClearPin={handleClearPin}
                />
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
