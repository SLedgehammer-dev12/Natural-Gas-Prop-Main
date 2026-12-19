import { useId, useMemo, useRef, useState } from "react";
import {
  Calculator,
  ClipboardPaste,
  FolderOpen,
  Plus,
  RotateCcw,
  Save,
  Scale,
  Search,
  Sparkles,
  Trash2,
} from "lucide-react";
import type { WorkspaceMode } from "../App";
import type {
  CalculateRequest,
  CatalogResponse,
  ComponentInput,
  FractionType,
  StandardConditionKey,
  UnitSystem,
} from "../lib/api";
import {
  convertPressure,
  convertTemperature,
  EOS_GUIDE,
  formatGasOption,
  formatGasShort,
  parseGcText,
  searchGases,
} from "../lib/gasMeta";

export interface ComponentRow {
  name: string;
  fractionText: string;
}

export interface MixtureFormState {
  components: ComponentRow[];
  fractionType: FractionType;
  temperature: string;
  temperatureUnit: string;
  pressure: string;
  pressureUnit: string;
  volume: string;
  volumeUnit: string;
  backend: string;
  standardCondition: StandardConditionKey;
  unitSystem: UnitSystem;
}

interface PresetMixture {
  id: string;
  label: string;
  components: ComponentInput[];
}

const PRESETS: PresetMixture[] = [
  {
    id: "typical",
    label: "Tipik Doğal Gaz",
    components: [
      { name: "Methane", fraction: 91.5 },
      { name: "Ethane", fraction: 4.5 },
      { name: "Propane", fraction: 1.5 },
      { name: "Nitrogen", fraction: 1.5 },
      { name: "CarbonDioxide", fraction: 1.0 },
    ],
  },
  {
    id: "methane",
    label: "Saf Metan",
    components: [{ name: "Methane", fraction: 100 }],
  },
  {
    id: "rich",
    label: "Zengin Gaz",
    components: [
      { name: "Methane", fraction: 78.0 },
      { name: "Ethane", fraction: 11.0 },
      { name: "Propane", fraction: 6.0 },
      { name: "n-Butane", fraction: 2.5 },
      { name: "IsoButane", fraction: 1.0 },
      { name: "Nitrogen", fraction: 1.5 },
    ],
  },
  {
    id: "sour",
    label: "Asit Gaz",
    components: [
      { name: "Methane", fraction: 82.0 },
      { name: "Ethane", fraction: 5.0 },
      { name: "CarbonDioxide", fraction: 8.0 },
      { name: "HydrogenSulfide", fraction: 3.0 },
      { name: "Nitrogen", fraction: 2.0 },
    ],
  },
];

const SEGMENT_COLORS = [
  "#0e7490",
  "#2563eb",
  "#059669",
  "#d97706",
  "#7c3aed",
  "#db2777",
  "#475569",
];

export function resolveGasName(preferred: string, available: string[]): string {
  if (available.includes(preferred)) return preferred;
  if (preferred === "Propane" && available.includes("n-Propane")) return "n-Propane";
  if (preferred === "n-Propane" && available.includes("Propane")) return "Propane";
  return preferred;
}

export function normalizeComponentList(items: ComponentInput[]): ComponentInput[] {
  const total = items.reduce((s, c) => s + c.fraction, 0);
  if (total <= 0) return items;
  const scale = 100 / total;
  const rounded = items.map((c) => ({
    ...c,
    fraction: Number((c.fraction * scale).toFixed(4)),
  }));
  const roundedSum = rounded.reduce((s, c) => s + c.fraction, 0);
  const diff = Number((100 - roundedSum).toFixed(4));
  if (diff !== 0) {
    let maxIdx = 0;
    for (let i = 1; i < rounded.length; i += 1) {
      if (rounded[i].fraction > rounded[maxIdx].fraction) maxIdx = i;
    }
    rounded[maxIdx] = {
      ...rounded[maxIdx],
      fraction: Number((rounded[maxIdx].fraction + diff).toFixed(4)),
    };
  }
  return rounded;
}

export function toComponentRows(items: ComponentInput[]): ComponentRow[] {
  return items.map((c) => ({ name: c.name, fractionText: String(c.fraction) }));
}

export function parseFraction(text: string): number {
  const trimmed = text.trim().replace(",", ".");
  if (!trimmed) return Number.NaN;
  return Number(trimmed);
}

function resolvePreset(preset: PresetMixture, gases: string[]): ComponentInput[] {
  const available = new Set(gases);
  const resolved = preset.components
    .map((c) => ({ ...c, name: resolveGasName(c.name, gases) }))
    .filter((c) => available.has(c.name));
  return resolved.length > 0 ? normalizeComponentList(resolved) : [];
}

function isPresetActive(
  preset: PresetMixture,
  rows: ComponentRow[],
  gases: string[]
): boolean {
  const resolved = resolvePreset(preset, gases);
  if (resolved.length === 0 || resolved.length !== rows.length) return false;
  return resolved.every((target, idx) => {
    const val = parseFraction(rows[idx].fractionText);
    return (
      rows[idx].name === target.name &&
      Number.isFinite(val) &&
      Math.abs(val - target.fraction) < 1e-4
    );
  });
}

interface MixtureInputProps {
  catalog: CatalogResponse;
  form: MixtureFormState;
  loading: boolean;
  isStale: boolean;
  workspaceMode: WorkspaceMode;
  onChange: (next: MixtureFormState) => void;
  onReset: () => void;
  onSubmit: (req: CalculateRequest) => void;
}

export function MixtureInput({
  catalog,
  form,
  loading,
  isStale,
  workspaceMode,
  onChange,
  onReset,
  onSubmit,
}: MixtureInputProps) {
  const uid = useId();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [ioError, setIoError] = useState<string | null>(null);
  const [autoConvertUnits, setAutoConvertUnits] = useState(true);
  const [gasQuery, setGasQuery] = useState("");
  const [showGcPaste, setShowGcPaste] = useState(false);
  const [gcText, setGcText] = useState("");
  const [gcWarning, setGcWarning] = useState<string | null>(null);

  const parsedFractions = form.components.map((c) => parseFraction(c.fractionText));
  const totalFraction = parsedFractions.reduce(
    (sum, val) => sum + (Number.isFinite(val) ? val : 0),
    0
  );
  const delta = totalFraction - 100;
  const isSumValid = Math.abs(delta) <= 1e-4;

  const tempVal = Number(form.temperature);
  const pressVal = Number(form.pressure);
  const volVal = form.volume.trim() === "" ? null : Number(form.volume);

  const areFractionsValid = parsedFractions.every(
    (val) => Number.isFinite(val) && val >= 0 && val <= 100
  );

  const hasValidInputs =
    form.components.length > 0 &&
    areFractionsValid &&
    totalFraction > 0 &&
    Number.isFinite(tempVal) &&
    Number.isFinite(pressVal) &&
    (volVal === null || (Number.isFinite(volVal) && volVal > 0));

  const selectedNames = new Set(form.components.map((c) => c.name));

  const quickGasMatches = useMemo(() => {
    if (!gasQuery.trim()) return [];
    return searchGases(gasQuery, catalog.gases)
      .filter((g) => !selectedNames.has(g))
      .slice(0, 6);
  }, [gasQuery, catalog.gases, selectedNames]);

  const balanceIdx = (() => {
    const ch4Idx = form.components.findIndex((c) => c.name === "Methane");
    if (ch4Idx !== -1) return ch4Idx;
    let maxIdx = 0;
    for (let i = 1; i < parsedFractions.length; i += 1) {
      const curr = Number.isFinite(parsedFractions[i]) ? parsedFractions[i] : -1;
      const best = Number.isFinite(parsedFractions[maxIdx]) ? parsedFractions[maxIdx] : -1;
      if (curr > best) maxIdx = i;
    }
    return maxIdx;
  })();
  const currentBalanceVal = Number.isFinite(parsedFractions[balanceIdx])
    ? parsedFractions[balanceIdx]
    : 0;
  const balancedTargetVal = Number((currentBalanceVal - delta).toFixed(4));
  const canBalance =
    !isSumValid &&
    areFractionsValid &&
    balancedTargetVal >= 0 &&
    balancedTargetVal <= 100;

  const updateRow = (index: number, patch: Partial<ComponentRow>) => {
    const next = form.components.map((item, idx) =>
      idx === index ? { ...item, ...patch } : item
    );
    onChange({ ...form, components: next });
  };

  const addSpecificGas = (gasName: string) => {
    if (form.components.length >= 20 || selectedNames.has(gasName)) return;
    onChange({
      ...form,
      components: [...form.components, { name: gasName, fractionText: "0" }],
    });
    setGasQuery("");
  };

  const addComponent = () => {
    if (form.components.length >= 20) return;
    const candidate = catalog.gases.find((g) => !selectedNames.has(g));
    if (!candidate) return;
    addSpecificGas(candidate);
  };

  const removeComponent = (index: number) => {
    if (form.components.length <= 1) return;
    onChange({
      ...form,
      components: form.components.filter((_, idx) => idx !== index),
    });
  };

  const balanceRemainder = () => {
    if (!canBalance) return;
    updateRow(balanceIdx, { fractionText: String(balancedTargetVal) });
  };

  const normalizeFractions = () => {
    if (totalFraction <= 0) return;
    const items = form.components.map((c, idx) => ({
      name: c.name,
      fraction:
        Number.isFinite(parsedFractions[idx]) && parsedFractions[idx] >= 0
          ? parsedFractions[idx]
          : 0,
    }));
    onChange({ ...form, components: toComponentRows(normalizeComponentList(items)) });
  };

  const applyPreset = (preset: PresetMixture) => {
    const resolved = resolvePreset(preset, catalog.gases);
    if (resolved.length > 0) {
      onChange({ ...form, components: toComponentRows(resolved) });
    }
  };

  const handleTemperatureUnitChange = (nextUnit: string) => {
    let nextTemp = form.temperature;
    if (autoConvertUnits && form.temperature.trim() !== "") {
      const parsed = Number(form.temperature);
      if (Number.isFinite(parsed)) {
        nextTemp = Number(
          convertTemperature(parsed, form.temperatureUnit, nextUnit).toFixed(2)
        ).toString();
      }
    }
    onChange({ ...form, temperature: nextTemp, temperatureUnit: nextUnit });
  };

  const handlePressureUnitChange = (nextUnit: string) => {
    let nextPress = form.pressure;
    if (autoConvertUnits && form.pressure.trim() !== "") {
      const parsed = Number(form.pressure);
      if (Number.isFinite(parsed)) {
        nextPress = Number(
          convertPressure(parsed, form.pressureUnit, nextUnit).toFixed(3)
        ).toString();
      }
    }
    onChange({ ...form, pressure: nextPress, pressureUnit: nextUnit });
  };

  const stepTemperature = (dt: number) => {
    const curr = Number(form.temperature);
    const next = (Number.isFinite(curr) ? curr : 15) + dt;
    onChange({ ...form, temperature: Number(next.toFixed(2)).toString() });
  };

  const stepPressure = (dp: number) => {
    const curr = Number(form.pressure);
    const next = (Number.isFinite(curr) ? curr : 50) + dp;
    onChange({ ...form, pressure: Number(next.toFixed(3)).toString() });
  };

  const handleApplyGcPaste = () => {
    setGcWarning(null);
    const { components, unrecognized } = parseGcText(gcText, catalog.gases);
    if (components.length === 0) {
      setGcWarning("Tanınabilir bileşen bulunamadı (örn. CH4 91.5).");
      return;
    }
    onChange({ ...form, components: toComponentRows(components) });
    if (unrecognized.length > 0) {
      setGcWarning(
        `Tanınmayan satırlar atlandı: ${unrecognized.slice(0, 3).join(", ")}${
          unrecognized.length > 3 ? "..." : ""
        }`
      );
    } else {
      setShowGcPaste(false);
    }
  };

  const handleExportNgp = () => {
    setIoError(null);
    const payload = {
      version: "1.0",
      composition: form.components.map((c, idx) => ({
        name: c.name,
        fraction: Number.isFinite(parsedFractions[idx]) ? parsedFractions[idx] : 0,
      })),
      fraction_type: form.fractionType,
      temperature: form.temperature,
      temperature_unit: form.temperatureUnit,
      pressure: form.pressure,
      pressure_unit: form.pressureUnit,
      volume: form.volume,
      volume_unit: form.volumeUnit,
      backend: form.backend,
      standard_condition: form.standardCondition,
      unit_system: form.unitSystem,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "natural_gas_mixture.ngp";
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const handleImportNgp = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setIoError(null);
    if (file.size > 1_048_576) {
      setIoError("Dosya boyutu çok büyük (> 1 MB).");
      return;
    }
    try {
      const raw = JSON.parse(await file.text()) as Record<string, unknown>;
      if (!raw || typeof raw !== "object" || !Array.isArray(raw.composition)) {
        throw new Error("Geçersiz .ngp/.json dosyası: 'composition' listesi eksik.");
      }
      const available = new Set(catalog.gases);
      const loadedRows: ComponentRow[] = [];
      const seen = new Set<string>();
      for (const item of raw.composition) {
        if (!item || typeof item !== "object") continue;
        const rec = item as Record<string, unknown>;
        if (typeof rec.name !== "string" || typeof rec.fraction !== "number") continue;
        const resolvedName = resolveGasName(rec.name.trim(), catalog.gases);
        if (!available.has(resolvedName) || seen.has(resolvedName)) continue;
        if (!Number.isFinite(rec.fraction) || rec.fraction < 0 || rec.fraction > 100) continue;
        seen.add(resolvedName);
        loadedRows.push({ name: resolvedName, fractionText: String(rec.fraction) });
      }
      if (loadedRows.length === 0) {
        throw new Error("Dosyada desteklenen geçerli bir gaz bileşeni bulunamadı.");
      }
      const stdKeys = Object.keys(catalog.standard_conditions) as StandardConditionKey[];
      onChange({
        components: loadedRows.slice(0, 20),
        fractionType: raw.fraction_type === "mass" ? "mass" : "molar",
        temperature:
          raw.temperature !== undefined && raw.temperature !== null
            ? String(raw.temperature)
            : form.temperature,
        temperatureUnit:
          typeof raw.temperature_unit === "string" &&
          catalog.temperature_units.includes(raw.temperature_unit)
            ? raw.temperature_unit
            : form.temperatureUnit,
        pressure:
          raw.pressure !== undefined && raw.pressure !== null
            ? String(raw.pressure)
            : form.pressure,
        pressureUnit:
          typeof raw.pressure_unit === "string" &&
          catalog.pressure_units.includes(raw.pressure_unit)
            ? raw.pressure_unit
            : form.pressureUnit,
        volume:
          raw.volume !== undefined && raw.volume !== null ? String(raw.volume) : "",
        volumeUnit:
          typeof raw.volume_unit === "string" &&
          catalog.volume_units.includes(raw.volume_unit)
            ? raw.volume_unit
            : form.volumeUnit,
        backend:
          typeof raw.backend === "string" && catalog.backends.includes(raw.backend)
            ? raw.backend
            : form.backend,
        standardCondition:
          typeof raw.standard_condition === "string" &&
          stdKeys.includes(raw.standard_condition as StandardConditionKey)
            ? (raw.standard_condition as StandardConditionKey)
            : form.standardCondition,
        unitSystem:
          raw.unit_system === "Imperial" ||
          raw.unit_system === "Mixed" ||
          raw.unit_system === "SI"
            ? raw.unit_system
            : form.unitSystem,
      });
    } catch (err: unknown) {
      setIoError(err instanceof Error ? err.message : "Dosya okunamadı.");
    }
  };

  const submitForm = () => {
    if (loading || !hasValidInputs || !isSumValid) return;
    onSubmit({
      components: form.components.map((c, idx) => ({
        name: c.name,
        fraction: parsedFractions[idx],
      })),
      fraction_type: form.fractionType,
      normalize: false,
      temperature: tempVal,
      temperature_unit: form.temperatureUnit,
      pressure: pressVal,
      pressure_unit: form.pressureUnit,
      volume: volVal,
      volume_unit: form.volumeUnit,
      backend: form.backend,
      standard_condition: form.standardCondition,
      unit_system: form.unitSystem,
    });
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    submitForm();
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
      e.preventDefault();
      submitForm();
    }
  };

  const fieldCls =
    "w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-sm text-[var(--text)]";

  const deltaLabel =
    delta > 0 ? `+${delta.toFixed(4)}% fazla` : `${delta.toFixed(4)}% eksik`;

  return (
    <form
      onSubmit={handleSubmit}
      onKeyDown={handleKeyDown}
      className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4 sm:p-5 shadow-xs space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-semibold text-[var(--text)]">
          Karışım &amp; İşletme Koşulları
        </h2>
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            aria-expanded={showGcPaste}
            onClick={() => setShowGcPaste((v) => !v)}
            className="inline-flex items-center gap-1 rounded-md border border-[var(--border)] bg-[var(--surface-soft)] px-2 py-1 text-xs font-medium text-[var(--text-muted)] hover:border-[var(--accent)] hover:text-[var(--text)] transition-colors"
            title="GC veya Excel metninden karışım yapıştır"
          >
            <ClipboardPaste className="h-3 w-3" />
            GC Yapıştır
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".ngp,.json,application/json"
            onChange={handleImportNgp}
            className="hidden"
            aria-label="Karışım dosyası yükle"
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex items-center gap-1 rounded-md border border-[var(--border)] bg-[var(--surface-soft)] px-2 py-1 text-xs font-medium text-[var(--text-muted)] hover:border-[var(--accent)] hover:text-[var(--text)] transition-colors"
            title=".ngp veya .json karışım dosyası yükle"
          >
            <FolderOpen className="h-3 w-3" />
            Yükle
          </button>
          <button
            type="button"
            onClick={handleExportNgp}
            className="inline-flex items-center gap-1 rounded-md border border-[var(--border)] bg-[var(--surface-soft)] px-2 py-1 text-xs font-medium text-[var(--text-muted)] hover:border-[var(--accent)] hover:text-[var(--text)] transition-colors"
            title="Karışım ve koşulları .ngp dosyası olarak kaydet"
          >
            <Save className="h-3 w-3" />
            Kaydet
          </button>
          <button
            type="button"
            onClick={() => {
              setIoError(null);
              onReset();
            }}
            className="inline-flex items-center gap-1 rounded-md border border-[var(--border)] bg-[var(--surface-soft)] px-2 py-1 text-xs font-medium text-[var(--text-muted)] hover:border-[var(--accent)] hover:text-[var(--text)] transition-colors"
            title="Varsayılan karışım ve koşullara dön"
          >
            <RotateCcw className="h-3 w-3" />
            Sıfırla
          </button>
        </div>
      </div>

      {ioError && (
        <div
          role="alert"
          className="rounded-lg border px-3 py-2 text-xs"
          style={{
            backgroundColor: "var(--danger-bg)",
            borderColor: "var(--danger-border)",
            color: "var(--danger-text)",
          }}
        >
          {ioError}
        </div>
      )}

      {/* #1 Expandable GC / Excel Paste Drawer */}
      {showGcPaste && (
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-soft)] p-3 space-y-2">
          <div className="flex items-center justify-between text-xs">
            <label htmlFor={`${uid}-gc-paste`} className="font-semibold text-[var(--text)]">
              GC / Excel Metni Yapıştır
            </label>
            <span className="text-[var(--text-muted)]">Örn: CH4 91.5 / iC4 1,2</span>
          </div>
          <textarea
            id={`${uid}-gc-paste`}
            rows={4}
            value={gcText}
            onChange={(e) => setGcText(e.target.value)}
            placeholder={"CH4\t91.5\nC2H6\t4.5\nC3H8\t1.5\nN2\t1.5\nCO2\t1.0"}
            className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] p-2 font-mono text-xs text-[var(--text)]"
          />
          {gcWarning && (
            <p className="text-xs" style={{ color: "var(--warn-text)" }}>
              {gcWarning}
            </p>
          )}
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowGcPaste(false)}
              className="rounded-md border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1 text-xs text-[var(--text-muted)]"
            >
              Kapat
            </button>
            <button
              type="button"
              onClick={handleApplyGcPaste}
              className="rounded-md bg-[var(--accent)] px-3 py-1 text-xs font-semibold text-white"
            >
              Karışıma Aktar
            </button>
          </div>
        </div>
      )}

      {/* Presets */}
      <div className="flex flex-wrap gap-1.5" role="group" aria-label="Hazır gaz karışımları">
        {PRESETS.map((preset) => {
          const active = isPresetActive(preset, form.components, catalog.gases);
          return (
            <button
              key={preset.id}
              type="button"
              aria-pressed={active}
              onClick={() => applyPreset(preset)}
              className="rounded-md border px-2.5 py-1 text-xs font-medium transition-colors"
              style={
                active
                  ? {
                      backgroundColor: "var(--accent-soft)",
                      borderColor: "var(--accent)",
                      color: "var(--accent)",
                    }
                  : {
                      backgroundColor: "var(--surface-soft)",
                      borderColor: "var(--border)",
                      color: "var(--text-muted)",
                    }
              }
            >
              {preset.label}
            </button>
          );
        })}
      </div>

      {/* Model & Units */}
      <div className="grid grid-cols-2 gap-2.5">
        <div className="col-span-2 sm:col-span-1">
          <label
            htmlFor={`${uid}-backend`}
            className="block text-xs font-medium text-[var(--text-muted)] mb-1"
          >
            Termodinamik Model (EOS)
          </label>
          <select
            id={`${uid}-backend`}
            value={form.backend}
            onChange={(e) => onChange({ ...form, backend: e.target.value })}
            className={fieldCls}
          >
            {catalog.backends.map((b) => (
              <option key={b} value={b}>
                {b}
              </option>
            ))}
          </select>
          {EOS_GUIDE[form.backend] && (
            <p className="mt-1 text-xs text-[var(--text-muted)]">{EOS_GUIDE[form.backend]}</p>
          )}
        </div>

        <div className="col-span-2 sm:col-span-1">
          <label
            htmlFor={`${uid}-standard`}
            className="block text-xs font-medium text-[var(--text-muted)] mb-1"
          >
            Standart Koşul
          </label>
          <select
            id={`${uid}-standard`}
            value={form.standardCondition}
            onChange={(e) =>
              onChange({
                ...form,
                standardCondition: e.target.value as StandardConditionKey,
              })
            }
            className={fieldCls}
          >
            {Object.entries(catalog.standard_conditions).map(([key, meta]) => (
              <option key={key} value={key}>
                {meta.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor={`${uid}-unit-system`}
            className="block text-xs font-medium text-[var(--text-muted)] mb-1"
          >
            Sonuç Birim Sistemi
          </label>
          <select
            id={`${uid}-unit-system`}
            value={form.unitSystem}
            onChange={(e) =>
              onChange({ ...form, unitSystem: e.target.value as UnitSystem })
            }
            className={fieldCls}
          >
            <option value="SI">SI (kg/m³, MJ/Sm³)</option>
            <option value="Imperial">Imperial (lb/ft³, BTU)</option>
            <option value="Mixed">Mixed (Karma)</option>
          </select>
        </div>

        <div>
          <span
            id={`${uid}-fraction-type-label`}
            className="block text-xs font-medium text-[var(--text-muted)] mb-1"
          >
            Kompozisyon Temeli
          </span>
          <div
            role="radiogroup"
            aria-labelledby={`${uid}-fraction-type-label`}
            className="grid grid-cols-2 rounded-lg border border-[var(--border)] p-0.5 bg-[var(--surface-soft)]"
          >
            {(
              [
                ["molar", "Mol %"],
                ["mass", "Kütle %"],
              ] as const
            ).map(([val, lbl]) => {
              const checked = form.fractionType === val;
              return (
                <button
                  key={val}
                  type="button"
                  role="radio"
                  aria-checked={checked}
                  onClick={() => onChange({ ...form, fractionType: val })}
                  className={`rounded-md py-1 text-xs font-medium transition-colors ${
                    checked
                      ? "bg-[var(--surface)] text-[var(--accent)] shadow-xs"
                      : "text-[var(--text-muted)] hover:text-[var(--text)]"
                  }`}
                >
                  {lbl}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Operating Conditions + #6 Smart Unit Conversion + #5 Steppers */}
      <div className="space-y-2">
        <div className="flex items-center justify-between text-xs">
          <span className="font-medium text-[var(--text-muted)]">İşletme Koşulları</span>
          <label className="inline-flex items-center gap-1.5 cursor-pointer text-[var(--text-muted)]">
            <input
              type="checkbox"
              checked={autoConvertUnits}
              onChange={(e) => setAutoConvertUnits(e.target.checked)}
              className="accent-[var(--accent)]"
            />
            Birim değişince değeri çevir
          </label>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
          <div>
            <label
              htmlFor={`${uid}-temp`}
              className="block text-xs font-medium text-[var(--text-muted)] mb-1"
            >
              Sıcaklık
            </label>
            <div className="flex">
              <input
                id={`${uid}-temp`}
                type="number"
                step="any"
                value={form.temperature}
                onChange={(e) => onChange({ ...form, temperature: e.target.value })}
                className="numeric w-full rounded-l-lg border border-r-0 border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-sm text-[var(--text)]"
              />
              <select
                aria-label="Sıcaklık birimi"
                value={form.temperatureUnit}
                onChange={(e) => handleTemperatureUnitChange(e.target.value)}
                className="rounded-r-lg border border-[var(--border)] bg-[var(--surface-soft)] px-1.5 py-1.5 text-xs font-medium text-[var(--text)]"
              >
                {catalog.temperature_units.map((u) => (
                  <option key={u} value={u}>
                    {u}
                  </option>
                ))}
              </select>
            </div>
            {workspaceMode === "engineer" && (
              <div className="mt-1 flex gap-1">
                {[-10, -5, 5, 10].map((dt) => (
                  <button
                    key={dt}
                    type="button"
                    onClick={() => stepTemperature(dt)}
                    className="flex-1 rounded border border-[var(--border)] bg-[var(--surface-soft)] py-0.5 font-mono text-xs text-[var(--text-muted)] hover:border-[var(--accent)] hover:text-[var(--text)]"
                  >
                    {dt > 0 ? `+${dt}` : dt}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div>
            <label
              htmlFor={`${uid}-press`}
              className="block text-xs font-medium text-[var(--text-muted)] mb-1"
            >
              Basınç
            </label>
            <div className="flex">
              <input
                id={`${uid}-press`}
                type="number"
                step="any"
                value={form.pressure}
                onChange={(e) => onChange({ ...form, pressure: e.target.value })}
                className="numeric w-full rounded-l-lg border border-r-0 border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-sm text-[var(--text)]"
              />
              <select
                aria-label="Basınç birimi"
                value={form.pressureUnit}
                onChange={(e) => handlePressureUnitChange(e.target.value)}
                className="rounded-r-lg border border-[var(--border)] bg-[var(--surface-soft)] px-1.5 py-1.5 text-xs font-medium text-[var(--text)]"
              >
                {catalog.pressure_units.map((u) => (
                  <option key={u} value={u}>
                    {u}
                  </option>
                ))}
              </select>
            </div>
            {workspaceMode === "engineer" && (
              <div className="mt-1 flex gap-1">
                {[-10, -5, 5, 10].map((dp) => (
                  <button
                    key={dp}
                    type="button"
                    onClick={() => stepPressure(dp)}
                    className="flex-1 rounded border border-[var(--border)] bg-[var(--surface-soft)] py-0.5 font-mono text-xs text-[var(--text-muted)] hover:border-[var(--accent)] hover:text-[var(--text)]"
                  >
                    {dp > 0 ? `+${dp}` : dp}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="col-span-2 sm:col-span-1">
            <label
              htmlFor={`${uid}-vol`}
              className="block text-xs font-medium text-[var(--text-muted)] mb-1"
            >
              Hacim (Opsiyonel)
            </label>
            <div className="flex">
              <input
                id={`${uid}-vol`}
                type="number"
                step="any"
                min="0"
                placeholder="—"
                value={form.volume}
                onChange={(e) => onChange({ ...form, volume: e.target.value })}
                className="numeric w-full rounded-l-lg border border-r-0 border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-sm text-[var(--text)]"
              />
              <select
                aria-label="Hacim birimi"
                value={form.volumeUnit}
                onChange={(e) =>
                  onChange({ ...form, volumeUnit: e.target.value })
                }
                className="rounded-r-lg border border-[var(--border)] bg-[var(--surface-soft)] px-1.5 py-1.5 text-xs font-medium text-[var(--text)]"
              >
                {catalog.volume_units.map((u) => (
                  <option key={u} value={u}>
                    {u}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>
      </div>

      {/* Gas Composition */}
      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2 min-h-7">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium text-[var(--text)]">
              Gazlar ({form.components.length}/20)
            </span>
            <span
              aria-live="polite"
              className="numeric rounded-full px-2.5 py-0.5 text-xs font-semibold"
              style={{
                backgroundColor: isSumValid ? "var(--ok-bg)" : "var(--warn-bg)",
                color: isSumValid ? "var(--ok-text)" : "var(--warn-text)",
              }}
            >
              {totalFraction.toFixed(4)}%
              {!isSumValid ? ` (${deltaLabel})` : ""}
            </span>
          </div>

          <button
            type="button"
            onClick={addComponent}
            disabled={form.components.length >= 20}
            className="inline-flex items-center gap-1 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1 text-xs font-medium text-[var(--text)] hover:border-[var(--accent)] disabled:opacity-50"
          >
            <Plus className="h-3.5 w-3.5" />
            Bileşen Ekle
          </button>
        </div>

        {/* #4 Quick Search Gas Picker */}
        <div className="space-y-1.5">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--text-muted)]" />
            <input
              type="search"
              aria-label="Hızlı gaz ara ve ekle"
              placeholder="Hızlı gaz ekle (H2S, iC4, Azot, Propan...)"
              value={gasQuery}
              onChange={(e) => setGasQuery(e.target.value)}
              disabled={form.components.length >= 20}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-soft)] pl-8 pr-3 py-1.5 text-xs text-[var(--text)] placeholder:text-[var(--text-muted)]"
            />
          </div>
          {quickGasMatches.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {quickGasMatches.map((gas) => (
                <button
                  key={gas}
                  type="button"
                  onClick={() => addSpecificGas(gas)}
                  className="inline-flex items-center gap-1 rounded-md border border-[var(--border)] bg-[var(--surface-soft)] px-2 py-1 text-xs font-medium text-[var(--text)] hover:border-[var(--accent)]"
                >
                  <Plus className="h-3 w-3 text-[var(--accent)]" />
                  {formatGasShort(gas)}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Visual Composition Bar */}
        {totalFraction > 0 && (
          <div
            className="flex h-2 w-full overflow-hidden rounded-full bg-[var(--surface-soft)]"
            aria-hidden="true"
          >
            {form.components.map((comp, idx) => {
              const val = parsedFractions[idx];
              if (!Number.isFinite(val) || val <= 0) return null;
              const widthPct = (val / Math.max(totalFraction, 100)) * 100;
              return (
                <div
                  key={`${comp.name}-bar-${idx}`}
                  title={`${comp.name}: ${val.toFixed(2)}%`}
                  style={{
                    width: `${widthPct}%`,
                    backgroundColor: SEGMENT_COLORS[idx % SEGMENT_COLORS.length],
                  }}
                />
              );
            })}
          </div>
        )}

        <div className="space-y-1.5 max-h-72 overflow-y-auto pr-1">
          {form.components.map((comp, idx) => (
            <div key={`${comp.name}-${idx}`} className="flex items-center gap-2">
              <span
                aria-hidden="true"
                className="h-2.5 w-2.5 shrink-0 rounded-full"
                style={{
                  backgroundColor: SEGMENT_COLORS[idx % SEGMENT_COLORS.length],
                }}
              />
              <select
                aria-label={`${idx + 1}. gaz bileşeni`}
                value={comp.name}
                onChange={(e) => updateRow(idx, { name: e.target.value })}
                className="flex-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-sm text-[var(--text)]"
              >
                {catalog.gases.map((gas) => (
                  <option
                    key={gas}
                    value={gas}
                    disabled={gas !== comp.name && selectedNames.has(gas)}
                  >
                    {formatGasOption(gas)}
                  </option>
                ))}
              </select>

              <div className="relative w-24">
                <input
                  aria-label={`${comp.name} yüzdesi`}
                  type="number"
                  step="any"
                  min="0"
                  max="100"
                  value={comp.fractionText}
                  onChange={(e) =>
                    updateRow(idx, { fractionText: e.target.value })
                  }
                  className="numeric w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2 py-1.5 pr-5 text-sm text-right text-[var(--text)]"
                />
                <span className="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 text-xs text-[var(--text-muted)]">
                  %
                </span>
              </div>

              <button
                type="button"
                onClick={() => removeComponent(idx)}
                disabled={form.components.length <= 1}
                aria-label={`${comp.name} bileşenini kaldır`}
                className="rounded-lg p-1.5 text-[var(--text-muted)] hover:text-red-500 disabled:opacity-30"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>

        {/* Reserved height for balance/normalize quick actions */}
        <div className="min-h-7 flex flex-wrap items-center gap-2">
          {!isSumValid && totalFraction > 0 && (
            <>
              {canBalance && (
                <button
                  type="button"
                  onClick={balanceRemainder}
                  className="inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs font-medium"
                  style={{
                    backgroundColor: "var(--accent-soft)",
                    borderColor: "var(--accent)",
                    color: "var(--accent)",
                  }}
                  title={`${form.components[balanceIdx]?.name} bileşenini ${balancedTargetVal}% yap`}
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  Kalanı Dengele ({form.components[balanceIdx]?.name})
                </button>
              )}
              <button
                type="button"
                onClick={normalizeFractions}
                className="inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs font-medium"
                style={{
                  backgroundColor: "var(--warn-bg)",
                  borderColor: "var(--warn-border)",
                  color: "var(--warn-text)",
                }}
              >
                <Scale className="h-3.5 w-3.5" />
                Orantılı Normalize Et
              </button>
            </>
          )}
        </div>
      </div>

      <button
        type="submit"
        disabled={loading || !hasValidInputs || !isSumValid}
        className="w-full min-h-11 inline-flex items-center justify-center gap-2 rounded-lg bg-[var(--accent)] hover:bg-[var(--accent-hover)] px-4 py-2.5 text-sm font-semibold text-white shadow-xs disabled:cursor-not-allowed disabled:opacity-50 transition-colors"
      >
        <Calculator className="h-4 w-4" />
        <span>
          {loading
            ? "Hesaplanıyor..."
            : isStale
              ? "Yeniden Hesapla"
              : "Hesapla"}
        </span>
        <kbd className="hidden sm:inline-block rounded bg-white/20 px-1.5 py-0.5 text-xs font-medium">
          Ctrl+↵
        </kbd>
      </button>
    </form>
  );
}
