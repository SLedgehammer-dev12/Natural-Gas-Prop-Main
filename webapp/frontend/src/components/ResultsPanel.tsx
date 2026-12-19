import { lazy, memo, Suspense, useId, useMemo, useState } from "react";
import {
  AlertTriangle,
  Check,
  Copy,
  Download,
  FileSpreadsheet,
  FileText,
  Pin,
  PinOff,
  Search,
} from "lucide-react";
import type { WorkspaceMode } from "../App";
import {
  exportReport,
  type CalculateRequest,
  type CalculateResponse,
  type DisplayRow,
  type ExportFormat,
} from "../lib/api";

const PhaseEnvelopeChart = lazy(() =>
  import("./PhaseEnvelopeChart").then((m) => ({ default: m.PhaseEnvelopeChart }))
);
const ZFactorChart = lazy(() =>
  import("./ZFactorChart").then((m) => ({ default: m.ZFactorChart }))
);
const SweepTab = lazy(() =>
  import("./SweepTab").then((m) => ({ default: m.SweepTab }))
);

interface PinnedScenario {
  request: CalculateRequest;
  response: CalculateResponse;
}

interface ResultsPanelProps {
  response: CalculateResponse;
  lastRequest: CalculateRequest;
  isStale: boolean;
  workspaceMode: WorkspaceMode;
  pinnedScenario: PinnedScenario | null;
  onPinScenario: () => void;
  onClearPin: () => void;
}

type ResultTab = "properties" | "envelope" | "zfactor" | "sweep";
const TABS: ReadonlyArray<{ key: ResultTab; label: string }> = [
  { key: "properties", label: "Özellikler & Hidrat" },
  { key: "envelope", label: "Faz Zarfı (P-T)" },
  { key: "zfactor", label: "Z-Faktörü Karşılaştırma" },
  { key: "sweep", label: "P–T Tarama" },
];

function formatMetric(value: number | null | undefined, digits = 3): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return value.toFixed(digits);
}

function formatHydrateTemp(
  kelvin: number | null | undefined,
  unitSystem: CalculateRequest["unit_system"]
): string {
  if (kelvin === null || kelvin === undefined || !Number.isFinite(kelvin)) return "—";
  const c = kelvin - 273.15;
  if (unitSystem === "Imperial") {
    return `${(c * (9 / 5) + 32).toFixed(2)} °F`;
  }
  return `${c.toFixed(2)} °C`;
}

function findDisplayMetric(
  rows: DisplayRow[],
  label: string,
  fallbackVal: string,
  fallbackUnit: string
): { value: string; unit: string } {
  const match = rows.find((r) => r.label === label);
  if (match && match.value && match.value !== "Hesaplanamadı") {
    return { value: match.value, unit: match.unit || "—" };
  }
  return { value: fallbackVal, unit: fallbackUnit };
}

function computeDeltaText(
  current: number | null | undefined,
  baseline: number | null | undefined
): { text: string; tone: "ok" | "warn" | "neutral" } | null {
  if (
    current === null ||
    current === undefined ||
    baseline === null ||
    baseline === undefined ||
    !Number.isFinite(current) ||
    !Number.isFinite(baseline) ||
    Math.abs(baseline) < 1e-12
  ) {
    return null;
  }
  const pct = ((current - baseline) / Math.abs(baseline)) * 100;
  if (Math.abs(pct) < 0.005) return { text: "0.00%", tone: "neutral" };
  const sign = pct > 0 ? "+" : "";
  return {
    text: `${sign}${pct.toFixed(2)}%`,
    tone: Math.abs(pct) >= 5 ? "warn" : "ok",
  };
}

function ResultsPanelInner({
  response,
  lastRequest,
  isStale,
  workspaceMode,
  pinnedScenario,
  onPinScenario,
  onClearPin,
}: ResultsPanelProps) {
  const uid = useId();
  const [activeTab, setActiveTab] = useState<ResultTab>("properties");
  const [filterText, setFilterText] = useState("");
  const [exporting, setExporting] = useState<ExportFormat | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const { result, backend_used, display_rows } = response;

  const handleExport = async (format: ExportFormat) => {
    setExporting(format);
    setExportError(null);
    try {
      const blob = await exportReport(lastRequest, format);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `natural_gas_report.${format}`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err: unknown) {
      setExportError(err instanceof Error ? err.message : "Rapor indirilemedi.");
    } finally {
      setExporting(null);
    }
  };

  const handleCopySummary = async () => {
    const header = [
      `Natural Gas Prop (${backend_used})`,
      `Koşullar:\t${lastRequest.temperature} ${lastRequest.temperature_unit}\t${lastRequest.pressure} ${lastRequest.pressure_unit}`,
      "",
      "Özellik\tDeğer\tBirim",
      ...display_rows
        .filter((r) => !(r.label.startsWith("- ") && r.label.endsWith(" -")))
        .map((r) => `${r.label}\t${r.value}\t${r.unit}`),
    ].join("\n");
    try {
      await navigator.clipboard.writeText(header);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setExportError("Panoya kopyalama tarayıcı tarafından engellendi.");
    }
  };

  // #2 Phase & Hydrate Decision Strip
  const decisionStrip = useMemo(() => {
    const tOp = result.actual.temperature;
    const pOp = result.actual.pressure;
    const env = result.phase_envelope;

    let phaseLabel = "Tek Faz Gaz";
    let phaseTone: "ok" | "warn" = "ok";
    const isPointInEnvelope = (): boolean => {
      if (tOp === null || pOp === null || !env || env.temperature_k.length < 4 || env.pressure_pa.length < 4) {
        return false;
      }
      const n = Math.min(env.temperature_k.length, env.pressure_pa.length);
      let inside = false;
      for (let i = 0, j = n - 1; i < n; j = i++) {
        const ti = env.temperature_k[i];
        const pi = env.pressure_pa[i];
        const tj = env.temperature_k[j];
        const pj = env.pressure_pa[j];
        if ((pi > pOp) !== (pj > pOp)) {
          const denom = pj - pi;
          if (Math.abs(denom) > 1e-12 && tOp < ((tj - ti) * (pOp - pi)) / denom + ti) {
            inside = !inside;
          }
        }
      }
      return inside;
    };

    if (result.actual.phase_name === "twophase" || Boolean(result.actual.phase_warning)) {
      const q = result.actual.vapor_quality;
      phaseLabel =
        q !== null && q !== undefined && Number.isFinite(q)
          ? `İki Fazlı Bölge (Q=${q.toFixed(2)})`
          : "İki Faz Riski";
      phaseTone = "warn";
    } else if (
      tOp !== null &&
      pOp !== null &&
      env?.critical_t !== null &&
      env?.critical_t !== undefined &&
      env?.critical_p !== null &&
      env?.critical_p !== undefined &&
      pOp > env.critical_p &&
      tOp > env.critical_t
    ) {
      phaseLabel = "Yoğun Faz / Süperkritik";
    } else if (isPointInEnvelope()) {
      phaseLabel = "Çiy Noktası / İki Faz Riski";
      phaseTone = "warn";
    }

    let hydLabel = "Veri Yok";
    let hydTone: "ok" | "warn" | "danger" = "ok";
    if (
      result.hydrate &&
      result.hydrate.operating_temperature !== null &&
      result.hydrate.t_hydrate_average !== null
    ) {
      const marginK =
        result.hydrate.operating_temperature - result.hydrate.t_hydrate_average;
      const marginDisp =
        lastRequest.unit_system === "Imperial" ? marginK * (9 / 5) : marginK;
      const unitSym = lastRequest.unit_system === "Imperial" ? "°F" : "°C";
      if (marginK < 0) {
        hydLabel = `RİSK (${marginDisp.toFixed(1)} ${unitSym})`;
        hydTone = "danger";
      } else if (marginK < 3) {
        hydLabel = `Sınırda (+${marginDisp.toFixed(1)} ${unitSym})`;
        hydTone = "warn";
      } else {
        hydLabel = `Güvenli (+${marginDisp.toFixed(1)} ${unitSym})`;
        hydTone = "ok";
      }
    }

    const modelLabel = result.backend_fallback_info
      ? `${backend_used} (Fallback)`
      : `${backend_used} (Doğrudan)`;
    const modelTone: "ok" | "warn" = result.backend_fallback_info ? "warn" : "ok";

    return [
      { title: "Faz Durumu", value: phaseLabel, tone: phaseTone },
      { title: "Hidrat Marjı", value: hydLabel, tone: hydTone },
      { title: "EOS Durumu", value: modelLabel, tone: modelTone },
    ];
  }, [result, backend_used, lastRequest.unit_system]);

  const kpis = useMemo(() => {
    const base = pinnedScenario?.response.result;
    const z = findDisplayMetric(
      display_rows,
      "Sıkıştırılabilirlik Faktörü (Z)",
      formatMetric(result.actual.compressibility_factor, 5),
      "—"
    );
    const rho = findDisplayMetric(
      display_rows,
      "Yoğunluk (Gerçek - ρ)",
      formatMetric(result.actual.density, 3),
      "kg/m³"
    );
    const mw = {
      value: formatMetric(
        result.actual.molar_mass !== null && Number.isFinite(result.actual.molar_mass)
          ? result.actual.molar_mass * 1000
          : null,
        3
      ),
      unit: "g/mol",
    };
    const hhv = findDisplayMetric(
      display_rows,
      "HHV (Hacimsel)",
      formatMetric(result.heating?.hhv_volume, 3),
      "MJ/Sm³"
    );
    const wobbe = findDisplayMetric(
      display_rows,
      "Wobbe İndeksi",
      formatMetric(result.heating?.wobbe_index, 2),
      "MJ/Sm³"
    );
    const sg = findDisplayMetric(
      display_rows,
      "Bağıl Yoğunluk (SG - Hava=1)",
      formatMetric(result.standard.specific_gravity, 4),
      "hava=1"
    );
    return [
      {
        label: "Z-Faktörü",
        ...z,
        delta: base
          ? computeDeltaText(
              result.actual.compressibility_factor,
              base.actual.compressibility_factor
            )
          : null,
      },
      {
        label: "Yoğunluk",
        ...rho,
        delta: base ? computeDeltaText(result.actual.density, base.actual.density) : null,
      },
      {
        label: "Molar Kütle",
        ...mw,
        delta: base
          ? computeDeltaText(result.actual.molar_mass, base.actual.molar_mass)
          : null,
      },
      {
        label: "Üst Isıl Değer (HHV)",
        ...hhv,
        delta: base
          ? computeDeltaText(result.heating?.hhv_volume, base.heating?.hhv_volume)
          : null,
      },
      {
        label: "Wobbe İndeksi",
        ...wobbe,
        delta: base
          ? computeDeltaText(result.heating?.wobbe_index, base.heating?.wobbe_index)
          : null,
      },
      {
        label: "Özgül Ağırlık (SG)",
        ...sg,
        delta: base
          ? computeDeltaText(
              result.standard.specific_gravity,
              base.standard.specific_gravity
            )
          : null,
      },
    ];
  }, [display_rows, result, pinnedScenario]);

  const filteredRows = useMemo(() => {
    const query = filterText.trim().toLocaleLowerCase("tr-TR");
    if (!query) return display_rows;
    return display_rows.filter(
      (r) =>
        r.label.toLocaleLowerCase("tr-TR").includes(query) ||
        r.value.toLocaleLowerCase("tr-TR").includes(query) ||
        r.unit.toLocaleLowerCase("tr-TR").includes(query)
    );
  }, [display_rows, filterText]);

  const handleTabKeyDown = (e: React.KeyboardEvent, idx: number) => {
    let nextIdx = idx;
    if (e.key === "ArrowRight") nextIdx = (idx + 1) % TABS.length;
    else if (e.key === "ArrowLeft") nextIdx = (idx - 1 + TABS.length) % TABS.length;
    else if (e.key === "Home") nextIdx = 0;
    else if (e.key === "End") nextIdx = TABS.length - 1;
    else return;
    e.preventDefault();
    const targetTab = TABS[nextIdx];
    setActiveTab(targetTab.key);
    document.getElementById(`${uid}-tab-${targetTab.key}`)?.focus();
  };

  const toneStyle = (tone: "ok" | "warn" | "danger") => {
    if (tone === "danger") {
      return { backgroundColor: "var(--danger-bg)", color: "var(--danger-text)" };
    }
    if (tone === "warn") {
      return { backgroundColor: "var(--warn-bg)", color: "var(--warn-text)" };
    }
    return { backgroundColor: "var(--ok-bg)", color: "var(--ok-text)" };
  };

  return (
    <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-xs space-y-4">
      {/* Header + Scenario Pin + Export buttons */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <h2 className="text-base font-semibold text-[var(--text)]">
            Hesaplama Sonuçları
          </h2>
          <span
            className="rounded-full px-3 py-1 text-xs font-semibold"
            style={{ backgroundColor: "var(--accent-soft)", color: "var(--accent)" }}
          >
            EOS: {backend_used}
          </span>
        </div>

        <div className="no-print flex flex-wrap items-center gap-1.5">
          {workspaceMode === "engineer" && (
            <>
              <button
                type="button"
                onClick={onPinScenario}
                className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-xs font-medium text-[var(--text)] hover:border-[var(--accent)] transition-colors"
                title="Bu sonucu Senaryo A olarak sabitle ve sonraki hesapla kıyasla"
              >
                <Pin className="h-3.5 w-3.5 text-[var(--accent)]" />
                {pinnedScenario ? "A Güncelle" : "Sabitle (A)"}
              </button>
              {pinnedScenario && (
                <button
                  type="button"
                  onClick={onClearPin}
                  className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface-soft)] px-2 py-1.5 text-xs font-medium text-[var(--text-muted)] hover:text-[var(--text)]"
                  title="Referans A kıyaslamasını kaldır"
                >
                  <PinOff className="h-3.5 w-3.5" />
                </button>
              )}
            </>
          )}
          <button
            type="button"
            onClick={handleCopySummary}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-xs font-medium text-[var(--text)] hover:border-[var(--accent)] transition-colors"
            title="Sonuç tablosunu Excel/e-posta için panoya kopyala"
          >
            {copied ? (
              <Check className="h-3.5 w-3.5 text-emerald-500" />
            ) : (
              <Copy className="h-3.5 w-3.5" />
            )}
            {copied ? "Kopyalandı" : "Kopyala"}
          </button>
          {(
            [
              ["pdf", "PDF", FileText],
              ["xlsx", "Excel", FileSpreadsheet],
              ["csv", "CSV", Download],
            ] as const
          ).map(([fmt, label, Icon]) => (
            <button
              key={fmt}
              type="button"
              disabled={exporting !== null}
              onClick={() => handleExport(fmt)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-xs font-medium text-[var(--text)] hover:border-[var(--accent)] disabled:opacity-50 transition-colors"
            >
              <Icon className="h-3.5 w-3.5" />
              {exporting === fmt ? "Hazırlanıyor..." : label}
            </button>
          ))}
        </div>
      </div>

      {/* #2 Decision Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
        {decisionStrip.map((tile) => (
          <div
            key={tile.title}
            className="rounded-lg border border-[var(--border)] px-3 py-2 flex items-center justify-between gap-2"
            style={toneStyle(tile.tone)}
          >
            <span className="text-xs font-medium opacity-85">{tile.title}</span>
            <span className="numeric text-xs font-bold">{tile.value}</span>
          </div>
        ))}
      </div>

      {/* #3 Scenario A Reference Banner */}
      {workspaceMode === "engineer" && pinnedScenario && (
        <div
          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3.5 py-2 text-xs"
          style={{
            backgroundColor: "var(--accent-soft)",
            borderColor: "var(--accent)",
            color: "var(--text)",
          }}
        >
          <span>
            <strong>Referans A:</strong> {pinnedScenario.request.temperature}{" "}
            {pinnedScenario.request.temperature_unit},{" "}
            {pinnedScenario.request.pressure} {pinnedScenario.request.pressure_unit} ·{" "}
            {pinnedScenario.response.backend_used}
          </span>
          <span className="text-[var(--text-muted)]">
            KPI kartlarındaki % farklar Senaryo A&apos;ya göredir
          </span>
        </div>
      )}

      {isStale && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-lg border px-3.5 py-2 text-xs"
          style={{
            backgroundColor: "var(--warn-bg)",
            borderColor: "var(--warn-border)",
            color: "var(--warn-text)",
          }}
        >
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>
            Girdiler değişti — güncel sonuçlar için <strong>Yeniden Hesapla</strong>&apos;ya basın.
          </span>
        </div>
      )}

      {exportError && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-lg border px-3.5 py-2 text-xs"
          style={{
            backgroundColor: "var(--danger-bg)",
            borderColor: "var(--danger-border)",
            color: "var(--danger-text)",
          }}
        >
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{exportError}</span>
        </div>
      )}

      {result.backend_fallback_info && (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border px-3.5 py-2.5 text-xs"
          style={{
            backgroundColor: "var(--warn-bg)",
            borderColor: "var(--warn-border)",
            color: "var(--warn-text)",
          }}
        >
          <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{result.backend_fallback_info}</span>
        </div>
      )}

      {result.z_fallback_warning && (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border px-3.5 py-2.5 text-xs"
          style={{
            backgroundColor: "var(--warn-bg)",
            borderColor: "var(--warn-border)",
            color: "var(--warn-text)",
          }}
        >
          <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{result.z_fallback_warning}</span>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
        {kpis.map((kpi) => (
          <div
            key={kpi.label}
            className="rounded-lg border border-[var(--border)] bg-[var(--surface-soft)] p-3"
          >
            <div className="flex items-center justify-between gap-1">
              <span className="text-xs font-medium text-[var(--text-muted)]">
                {kpi.label}
              </span>
              {workspaceMode === "engineer" && kpi.delta && (
                <span
                  className="numeric rounded px-1.5 py-0.5 font-mono text-xs font-bold"
                  style={
                    kpi.delta.tone === "warn"
                      ? { backgroundColor: "var(--warn-bg)", color: "var(--warn-text)" }
                      : { backgroundColor: "var(--accent-soft)", color: "var(--accent)" }
                  }
                >
                  {kpi.delta.text}
                </span>
              )}
            </div>
            <div className="mt-1 flex items-baseline gap-1.5">
              <span className="numeric font-mono text-lg font-bold text-[var(--text)]">
                {kpi.value}
              </span>
              <span className="text-xs text-[var(--text-muted)]">{kpi.unit}</span>
            </div>
          </div>
        ))}
      </div>

      {/* ARIA Tabs */}
      <div
        role="tablist"
        aria-label="Sonuç görünümleri"
        className="no-print flex flex-wrap gap-1 border-b border-[var(--border)] pt-1"
      >
        {TABS.map((tab, idx) => {
          const selected = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              id={`${uid}-tab-${tab.key}`}
              type="button"
              role="tab"
              aria-selected={selected}
              aria-controls={`${uid}-panel-${tab.key}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => setActiveTab(tab.key)}
              onKeyDown={(e) => handleTabKeyDown(e, idx)}
              className={`border-b-2 px-3 py-2 text-xs font-semibold transition-colors ${
                selected
                  ? "border-[var(--accent)] text-[var(--accent)]"
                  : "border-transparent text-[var(--text-muted)] hover:text-[var(--text)]"
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Tab Panels */}
      {activeTab === "properties" && (
        <div
          id={`${uid}-panel-properties`}
          role="tabpanel"
          aria-labelledby={`${uid}-tab-properties`}
          className="space-y-4"
        >
          <div className="no-print relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--text-muted)]" />
            <input
              type="search"
              aria-label="Özellik tablosunda ara"
              placeholder="Özellik veya birim ara (örn. Entalpi, Wobbe, BTU)..."
              value={filterText}
              onChange={(e) => setFilterText(e.target.value)}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-soft)] pl-8 pr-3 py-1.5 text-xs text-[var(--text)] placeholder:text-[var(--text-muted)]"
            />
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[var(--border)] text-left text-xs font-semibold text-[var(--text-muted)]">
                  <th className="py-2 pr-4">Özellik</th>
                  <th className="py-2 pr-4 text-right">Değer</th>
                  <th className="py-2">Birim</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {filteredRows.map((row, idx) => {
                  const isSection = row.label.startsWith("- ") && row.label.endsWith(" -");
                  if (isSection) {
                    return (
                      <tr key={`${row.label}-${idx}`} className="bg-[var(--surface-soft)]">
                        <td
                          colSpan={3}
                          className="py-1.5 px-2 text-xs font-bold tracking-wider uppercase text-[var(--accent)]"
                        >
                          {row.label.slice(2, -2)}
                        </td>
                      </tr>
                    );
                  }
                  return (
                    <tr key={`${row.label}-${idx}`}>
                      <td className="py-2 pr-4 text-[var(--text)]">{row.label}</td>
                      <td className="numeric py-2 pr-4 text-right font-mono font-medium text-[var(--text)]">
                        {row.value}
                      </td>
                      <td className="py-2 text-[var(--text-muted)]">{row.unit}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {result.hydrate && (
            <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-soft)] p-4 space-y-2">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold text-[var(--text)]">
                  Empirik Hidrat Oluşum Tahmini
                </h3>
                <span
                  className="rounded-full px-2.5 py-0.5 text-xs font-semibold"
                  style={{
                    backgroundColor: result.hydrate.risk_average
                      ? "var(--danger-bg)"
                      : "var(--ok-bg)",
                    color: result.hydrate.risk_average
                      ? "var(--danger-text)"
                      : "var(--ok-text)",
                  }}
                >
                  {result.hydrate.risk_average ? "Hidrat Riski Var" : "Risk Yok"}
                </span>
              </div>
              <div className="numeric grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs text-[var(--text-muted)]">
                <div>
                  Hammerschmidt:{" "}
                  <strong className="text-[var(--text)]">
                    {formatHydrateTemp(
                      result.hydrate.t_hydrate_hammerschmidt,
                      lastRequest.unit_system
                    )}
                  </strong>
                </div>
                <div>
                  Motiee:{" "}
                  <strong className="text-[var(--text)]">
                    {formatHydrateTemp(
                      result.hydrate.t_hydrate_motiee,
                      lastRequest.unit_system
                    )}
                  </strong>
                </div>
                <div>
                  Towler-Mokhatab:{" "}
                  <strong className="text-[var(--text)]">
                    {formatHydrateTemp(
                      result.hydrate.t_hydrate_towler_mokhatab,
                      lastRequest.unit_system
                    )}
                  </strong>
                </div>
                <div>
                  Ortalama:{" "}
                  <strong className="text-[var(--text)]">
                    {formatHydrateTemp(
                      result.hydrate.t_hydrate_average,
                      lastRequest.unit_system
                    )}
                  </strong>
                </div>
              </div>
              {result.hydrate.model_validity_warnings.length > 0 && (
                <p className="text-xs" style={{ color: "var(--warn-text)" }}>
                  {result.hydrate.model_validity_warnings.join(" | ")}
                </p>
              )}
            </div>
          )}
        </div>
      )}

      {activeTab === "envelope" && (
        <div
          id={`${uid}-panel-envelope`}
          role="tabpanel"
          aria-labelledby={`${uid}-tab-envelope`}
        >
          <Suspense
            fallback={
              <div className="h-80 animate-pulse rounded-lg bg-[var(--surface-soft)]" />
            }
          >
            <PhaseEnvelopeChart
              envelope={result.phase_envelope}
              operatingTempK={result.actual.temperature}
              operatingPressurePa={result.actual.pressure}
              unitSystem={lastRequest.unit_system}
            />
          </Suspense>
        </div>
      )}

      {activeTab === "zfactor" && (
        <div
          id={`${uid}-panel-zfactor`}
          role="tabpanel"
          aria-labelledby={`${uid}-tab-zfactor`}
        >
          <Suspense
            fallback={
              <div className="h-72 animate-pulse rounded-lg bg-[var(--surface-soft)]" />
            }
          >
            <ZFactorChart
              items={result.z_factor_comparison}
              primaryZ={result.actual.compressibility_factor}
              primaryBackend={backend_used}
              unitSystem={lastRequest.unit_system}
            />
          </Suspense>
        </div>
      )}

      {activeTab === "sweep" && (
        <div
          id={`${uid}-panel-sweep`}
          role="tabpanel"
          aria-labelledby={`${uid}-tab-sweep`}
        >
          <Suspense
            fallback={
              <div className="h-72 animate-pulse rounded-lg bg-[var(--surface-soft)]" />
            }
          >
            <SweepTab lastRequest={lastRequest} />
          </Suspense>
        </div>
      )}
    </div>
  );
}

export const ResultsPanel = memo(ResultsPanelInner);
