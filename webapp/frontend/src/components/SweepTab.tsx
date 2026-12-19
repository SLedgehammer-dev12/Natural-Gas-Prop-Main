import { useMemo, useState } from "react";
import { AlertTriangle, Download, Play } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  runSweep,
  type CalculateRequest,
  type SweepPoint,
  type SweepResponse,
} from "../lib/api";

interface SweepTabProps {
  lastRequest: CalculateRequest;
}

type SweepMetric =
  | "z_factor"
  | "density"
  | "cp"
  | "speed_of_sound"
  | "viscosity"
  | "jt_k_per_bar";

const METRICS: ReadonlyArray<{
  key: SweepMetric;
  label: string;
  siUnit: string;
  impUnit: string;
  impScale: number;
  digits: number;
}> = [
  { key: "z_factor", label: "Z-Faktörü", siUnit: "—", impUnit: "—", impScale: 1, digits: 5 },
  { key: "density", label: "Yoğunluk", siUnit: "kg/m³", impUnit: "lb/ft³", impScale: 0.062427961, digits: 3 },
  { key: "cp", label: "Isıl Kapasite (Cp)", siUnit: "kJ/kg·K", impUnit: "Btu/lb·°F", impScale: 0.238845897, digits: 4 },
  { key: "speed_of_sound", label: "Ses Hızı", siUnit: "m/s", impUnit: "ft/s", impScale: 3.28084, digits: 2 },
  { key: "viscosity", label: "Viskozite", siUnit: "cP", impUnit: "cP", impScale: 1, digits: 5 },
  { key: "jt_k_per_bar", label: "Joule-Thomson", siUnit: "K/bar", impUnit: "°F/psi", impScale: 0.124105631, digits: 4 },
];

function fmtVal(val: number | null | undefined, digits: number): string {
  if (val === null || val === undefined || !Number.isFinite(val)) return "—";
  return val.toFixed(digits);
}

export function SweepTab({ lastRequest }: SweepTabProps) {
  const [axis, setAxis] = useState<"pressure" | "temperature">("pressure");
  const [start, setStart] = useState("10");
  const [end, setEnd] = useState("100");
  const [steps, setSteps] = useState("10");
  const [metric, setMetric] = useState<SweepMetric>("z_factor");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sweepRes, setSweepRes] = useState<SweepResponse | null>(null);

  const imperial = lastRequest.unit_system === "Imperial";
  const axisUnit =
    axis === "pressure" ? lastRequest.pressure_unit : lastRequest.temperature_unit;
  const fixedValue =
    axis === "pressure" ? lastRequest.temperature : lastRequest.pressure;
  const fixedLabel =
    axis === "pressure"
      ? `Sabit Sıcaklık: ${lastRequest.temperature} ${lastRequest.temperature_unit}`
      : `Sabit Basınç: ${lastRequest.pressure} ${lastRequest.pressure_unit}`;

  const handleAxisChange = (nextAxis: "pressure" | "temperature") => {
    setAxis(nextAxis);
    if (nextAxis === "pressure") {
      const pu = lastRequest.pressure_unit;
      if (pu === "Pa") {
        setStart("1000000");
        setEnd("10000000");
      } else if (pu === "kPa") {
        setStart("1000");
        setEnd("10000");
      } else if (pu === "MPa") {
        setStart("1");
        setEnd("10");
      } else if (pu === "psi(a)" || pu === "psi(g)") {
        setStart("150");
        setEnd("1500");
      } else {
        setStart("10");
        setEnd("100");
      }
    } else {
      const tu = lastRequest.temperature_unit;
      if (tu === "K") {
        setStart("250");
        setEnd("350");
      } else if (tu === "°F") {
        setStart("0");
        setEnd("140");
      } else {
        setStart("-20");
        setEnd("60");
      }
    }
  };

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    const s = Number(start);
    const en = Number(end);
    const st = Math.round(Number(steps));
    if (!Number.isFinite(s) || !Number.isFinite(en) || !Number.isFinite(st) || st < 2 || st > 50 || Math.abs(en - s) < 1e-12) {
      setError("Başlangıç/bitiş değerleri farklı olmalı ve nokta sayısı 2–50 aralığında olmalıdır.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await runSweep({
        components: lastRequest.components,
        fraction_type: lastRequest.fraction_type,
        normalize: lastRequest.normalize,
        backend: lastRequest.backend,
        sweep_axis: axis,
        start: s,
        end: en,
        steps: st,
        fixed_value: fixedValue,
        temperature_unit: lastRequest.temperature_unit,
        pressure_unit: lastRequest.pressure_unit,
      });
      setSweepRes(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Tarama başarısız oldu.");
    } finally {
      setLoading(false);
    }
  };

  const activeMetricMeta = METRICS.find((m) => m.key === metric) ?? METRICS[0];
  const metricUnit = imperial ? activeMetricMeta.impUnit : activeMetricMeta.siUnit;
  const rhoScale = imperial ? 0.062427961 : 1;
  const cpScale = imperial ? 0.238845897 : 1;
  const speedScale = imperial ? 3.28084 : 1;
  const jtScale = imperial ? 0.124105631 : 1;

  const chartData = useMemo(() => {
    if (!sweepRes) return [];
    const scale = imperial ? activeMetricMeta.impScale : 1;
    return sweepRes.points
      .filter((pt) => pt[metric] !== null && Number.isFinite(pt[metric] as number))
      .map((pt) => {
        const xFallback =
          sweepRes.sweep_axis === "pressure"
            ? imperial ? pt.p_pa / 6894.757293168 : pt.pressure_bar
            : imperial ? (pt.t_k - 273.15) * (9 / 5) + 32 : pt.temperature_c;
        const xVal = Number((pt.axis_value ?? xFallback).toFixed(3));
        return {
          x: xVal,
          y: Number(((pt[metric] as number) * scale).toFixed(activeMetricMeta.digits)),
        };
      });
  }, [sweepRes, metric, imperial, activeMetricMeta]);

  const handleDownloadCsv = () => {
    if (!sweepRes) return;
    const hScale = imperial ? 0.429922614 : 1;
    const header = [
      `T (${imperial ? "°F" : "°C"})`,
      `P (${imperial ? "psia" : "bar(a)"})`,
      "Z",
      `Yoğunluk (${imperial ? "lb/ft³" : "kg/m³"})`,
      `Entalpi (${imperial ? "Btu/lb" : "kJ/kg"})`,
      `Cp (${imperial ? "Btu/lb·°F" : "kJ/kg·K"})`,
      `Ses Hızı (${imperial ? "ft/s" : "m/s"})`,
      "Viskozite (cP)",
      `JT (${imperial ? "°F/psi" : "K/bar"})`,
    ].join(";");
    const lines = sweepRes.points.map((pt: SweepPoint) => {
      const tDisp = imperial ? (pt.t_k - 273.15) * (9 / 5) + 32 : pt.temperature_c;
      const pDisp = imperial ? pt.p_pa / 6894.757293168 : pt.pressure_bar;
      return [
        tDisp.toFixed(2),
        pDisp.toFixed(4),
        fmtVal(pt.z_factor, 5),
        fmtVal(pt.density !== null ? pt.density * rhoScale : null, 4),
        fmtVal(pt.enthalpy !== null ? pt.enthalpy * hScale : null, 3),
        fmtVal(pt.cp !== null ? pt.cp * cpScale : null, 4),
        fmtVal(pt.speed_of_sound !== null ? pt.speed_of_sound * speedScale : null, 2),
        fmtVal(pt.viscosity, 5),
        fmtVal(pt.jt_k_per_bar !== null ? pt.jt_k_per_bar * jtScale : null, 4),
      ].join(";");
    });
    const blob = new Blob(["\uFEFF" + [header, ...lines].join("\n")], {
      type: "text/csv;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `pt_sweep_${sweepRes.sweep_axis}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const xAxisLabel =
    sweepRes?.sweep_axis === "temperature"
      ? `Sıcaklık (${lastRequest.temperature_unit})`
      : `Basınç (${lastRequest.pressure_unit})`;

  return (
    <div className="space-y-4">
      <form
        onSubmit={handleRun}
        className="rounded-lg border border-[var(--border)] bg-[var(--surface-soft)] p-3.5 space-y-3"
      >
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-2">
            <span className="font-semibold text-[var(--text)]">Tarama Ekseni:</span>
            <select
              aria-label="Tarama ekseni"
              value={axis}
              onChange={(e) => handleAxisChange(e.target.value as "pressure" | "temperature")}
              className="rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-1 text-xs text-[var(--text)]"
            >
              <option value="pressure">Basınç Taraması</option>
              <option value="temperature">Sıcaklık Taraması</option>
            </select>
          </div>
          <span className="text-[var(--text-muted)]">{fixedLabel}</span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 items-end">
          <div>
            <label className="block text-[11px] font-medium text-[var(--text-muted)] mb-1">
              Başlangıç ({axisUnit})
            </label>
            <input
              type="number"
              step="any"
              value={start}
              onChange={(e) => setStart(e.target.value)}
              className="numeric w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-xs text-[var(--text)]"
            />
          </div>
          <div>
            <label className="block text-[11px] font-medium text-[var(--text-muted)] mb-1">
              Bitiş ({axisUnit})
            </label>
            <input
              type="number"
              step="any"
              value={end}
              onChange={(e) => setEnd(e.target.value)}
              className="numeric w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-xs text-[var(--text)]"
            />
          </div>
          <div>
            <label className="block text-[11px] font-medium text-[var(--text-muted)] mb-1">
              Nokta (2–50)
            </label>
            <input
              type="number"
              min={2}
              max={50}
              value={steps}
              onChange={(e) => setSteps(e.target.value)}
              className="numeric w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-xs text-[var(--text)]"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center justify-center gap-1.5 rounded-md bg-[var(--accent)] hover:bg-[var(--accent-hover)] px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            {loading ? "Taranıyor..." : "Taramayı Çalıştır"}
          </button>
        </div>
      </form>

      {error && (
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
          <span>{error}</span>
        </div>
      )}

      {!sweepRes ? (
        <div className="rounded-lg border border-dashed border-[var(--border)] bg-[var(--surface-soft)] p-8 text-center text-xs text-[var(--text-muted)]">
          Aralık seçip <strong>Taramayı Çalıştır</strong>&apos;a tıklayarak çok noktalı profil oluşturun.
        </div>
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-xs">
              <span className="font-medium text-[var(--text-muted)]">Grafik Özelliği:</span>
              <select
                aria-label="Grafik özelliği"
                value={metric}
                onChange={(e) => setMetric(e.target.value as SweepMetric)}
                className="rounded-md border border-[var(--border)] bg-[var(--surface)] px-2 py-1 text-xs text-[var(--text)]"
              >
                {METRICS.map((m) => (
                  <option key={m.key} value={m.key}>
                    {m.label} ({imperial ? m.impUnit : m.siUnit})
                  </option>
                ))}
              </select>
              <span className="text-[var(--text-muted)]">
                EOS: <strong className="text-[var(--text)]">{sweepRes.backend_used}</strong>
              </span>
            </div>

            <button
              type="button"
              onClick={handleDownloadCsv}
              className="inline-flex items-center gap-1.5 rounded-md border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1 text-xs font-medium text-[var(--text)] hover:border-[var(--accent)]"
            >
              <Download className="h-3.5 w-3.5" />
              CSV İndir
            </button>
          </div>

          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData} margin={{ top: 10, right: 20, bottom: 20, left: 10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#64748b" strokeOpacity={0.25} />
                <XAxis
                  dataKey="x"
                  tick={{ fontSize: 11, fill: "#64748b" }}
                  label={{
                    value: xAxisLabel,
                    position: "insideBottom",
                    offset: -10,
                    fontSize: 11,
                    fill: "#64748b",
                  }}
                />
                <YAxis
                  domain={["auto", "auto"]}
                  tick={{ fontSize: 11, fill: "#64748b" }}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "var(--surface)",
                    borderColor: "var(--border)",
                    color: "var(--text)",
                    fontSize: "12px",
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="y"
                  name={`${activeMetricMeta.label} (${metricUnit})`}
                  stroke="#0ea5e9"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>

          <div className="overflow-x-auto max-h-72">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-[var(--border)] text-left font-semibold text-[var(--text-muted)] whitespace-nowrap">
                  <th className="py-2 pr-3">T ({imperial ? "°F" : "°C"})</th>
                  <th className="py-2 pr-3">P ({imperial ? "psia" : "bar(a)"})</th>
                  <th className="py-2 pr-3 text-right">Z</th>
                  <th className="py-2 pr-3 text-right">ρ ({imperial ? "lb/ft³" : "kg/m³"})</th>
                  <th className="py-2 pr-3 text-right">Cp ({imperial ? "Btu/lb·°F" : "kJ/kg·K"})</th>
                  <th className="py-2 pr-3 text-right">a ({imperial ? "ft/s" : "m/s"})</th>
                  <th className="py-2 pr-3 text-right">μ (cP)</th>
                  <th className="py-2 text-right">JT ({imperial ? "°F/psi" : "K/bar"})</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {sweepRes.points.map((pt, idx) => {
                  const tDisp = imperial ? (pt.t_k - 273.15) * (9 / 5) + 32 : pt.temperature_c;
                  const pDisp = imperial ? pt.p_pa / 6894.757293168 : pt.pressure_bar;
                  return (
                    <tr key={`${pt.t_k}-${pt.p_pa}-${idx}`}>
                      <td className="numeric py-1.5 pr-3 font-mono text-[var(--text)]">
                        {tDisp.toFixed(2)}
                      </td>
                      <td className="numeric py-1.5 pr-3 font-mono text-[var(--text)]">
                        {pDisp.toFixed(3)}
                      </td>
                      <td className="numeric py-1.5 pr-3 text-right font-mono text-[var(--text)]">
                        {fmtVal(pt.z_factor, 5)}
                      </td>
                      <td className="numeric py-1.5 pr-3 text-right font-mono text-[var(--text-muted)]">
                        {fmtVal(pt.density !== null ? pt.density * rhoScale : null, 3)}
                      </td>
                      <td className="numeric py-1.5 pr-3 text-right font-mono text-[var(--text-muted)]">
                        {fmtVal(pt.cp !== null ? pt.cp * cpScale : null, 4)}
                      </td>
                      <td className="numeric py-1.5 pr-3 text-right font-mono text-[var(--text-muted)]">
                        {fmtVal(pt.speed_of_sound !== null ? pt.speed_of_sound * speedScale : null, 2)}
                      </td>
                      <td className="numeric py-1.5 pr-3 text-right font-mono text-[var(--text-muted)]">
                        {fmtVal(pt.viscosity, 5)}
                      </td>
                      <td className="numeric py-1.5 text-right font-mono text-[var(--text-muted)]">
                        {fmtVal(pt.jt_k_per_bar !== null ? pt.jt_k_per_bar * jtScale : null, 4)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
