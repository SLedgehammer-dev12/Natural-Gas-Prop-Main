import { useMemo } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { UnitSystem, ZFactorComparison } from "../lib/api";

interface ZFactorChartProps {
  items: ZFactorComparison[];
  primaryZ: number | null;
  primaryBackend: string;
  unitSystem: UnitSystem;
}

function fmtOpt(val: number | null | undefined, digits: number, scale = 1): string {
  if (val === null || val === undefined || !Number.isFinite(val)) return "—";
  return (val * scale).toFixed(digits);
}

export function ZFactorChart({
  items,
  primaryZ,
  primaryBackend,
  unitSystem,
}: ZFactorChartProps) {
  const imperial = unitSystem === "Imperial";
  const rhoScale = imperial ? 0.062427961 : 1.0;
  const rhoUnit = imperial ? "lb/ft³" : "kg/m³";
  const hScale = imperial ? 0.429922614 : 1.0;
  const hUnit = imperial ? "Btu/lb" : "kJ/kg";
  const sScale = imperial ? 0.238845897 : 1.0;
  const sUnit = imperial ? "Btu/lb·°F" : "kJ/kg·K";
  const hasDelta = items.some(
    (item) => item.delta_enthalpy !== null && item.delta_enthalpy !== undefined
  );
  const chartData = useMemo(
    () =>
      items
        .filter((item) => item.z_factor !== null && Number.isFinite(item.z_factor))
        .map((item) => ({
          method: item.method,
          zFactor: Number((item.z_factor as number).toFixed(5)),
        })),
    [items]
  );

  const hasPrimaryZ = primaryZ !== null && Number.isFinite(primaryZ);

  const xDomain = useMemo<[number, number]>(() => {
    const vals = chartData.map((d) => d.zFactor);
    if (hasPrimaryZ && primaryZ !== null) vals.push(primaryZ);
    if (vals.length === 0) return [0, 1];
    const min = Math.min(...vals);
    const max = Math.max(...vals);
    const pad = Math.max((max - min) * 0.25, 0.005);
    return [Number((min - pad).toFixed(4)), Number((max + pad).toFixed(4))];
  }, [chartData, hasPrimaryZ, primaryZ]);

  if (chartData.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-[var(--border)] bg-[var(--surface-soft)] p-8 text-center text-sm text-[var(--text-muted)]">
        Karşılaştırma için geçerli Z-faktörü korelasyon verisi bulunamadı.
      </div>
    );
  }

  const chartHeight = Math.max(260, chartData.length * 36 + 50);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--text-muted)]">
        <span>
          Seçili model ({primaryBackend}):{" "}
          <strong className="numeric text-[var(--text)]">
            Z = {hasPrimaryZ ? primaryZ.toFixed(5) : "—"}
          </strong>
        </span>
        {hasPrimaryZ && (
          <span>Kesikli kırmızı çizgi seçili model referansını gösterir</span>
        )}
      </div>

      <div className="w-full" style={{ height: `${chartHeight}px` }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            layout="vertical"
            data={chartData}
            margin={{ top: 8, right: 24, bottom: 8, left: 8 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#64748b" strokeOpacity={0.25} />
            <XAxis
              type="number"
              domain={xDomain}
              tick={{ fontSize: 11, fill: "#64748b" }}
              tickFormatter={(v: number) => v.toFixed(3)}
            />
            <YAxis
              type="category"
              dataKey="method"
              width={130}
              interval={0}
              tick={{ fontSize: 11, fill: "#64748b" }}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: "var(--surface)",
                borderColor: "var(--border)",
                color: "var(--text)",
                fontSize: "12px",
              }}
              formatter={(value) => {
                const raw = Array.isArray(value) ? value[0] : value;
                const num = typeof raw === "number" ? raw : Number(raw);
                return [Number.isFinite(num) ? num.toFixed(5) : String(raw ?? ""), "Z-Faktörü"];
              }}
            />
            {hasPrimaryZ && (
              <ReferenceLine
                x={primaryZ}
                stroke="#ef4444"
                strokeDasharray="4 4"
              />
            )}
            <Bar
              dataKey="zFactor"
              name="Z-Faktörü"
              fill="#0ea5e9"
              radius={[0, 4, 4, 0]}
              barSize={20}
              isAnimationActive={false}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b border-[var(--border)] text-left font-semibold text-[var(--text-muted)] whitespace-nowrap">
              <th className="py-2 pr-3">Yöntem</th>
              <th className="py-2 pr-3 text-right">Z</th>
              <th className="py-2 pr-3 text-right">ρ ({rhoUnit})</th>
              <th className="py-2 pr-3 text-right">M (g/mol)</th>
              <th className="py-2 pr-3 text-right">
                {hasDelta ? `Δh (${hUnit})` : `h (${hUnit})`}
              </th>
              <th className="py-2 pr-3 text-right">
                {hasDelta ? `Δs (${sUnit})` : `s (${sUnit})`}
              </th>
              <th className="py-2 pr-3 text-right">Cp ({sUnit})</th>
              <th className="py-2 pr-3 text-right">Cv ({sUnit})</th>
              <th className="py-2 pr-3">Durum</th>
              <th className="py-2">Not</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border)]">
            {items.map((item) => {
              const hVal = hasDelta ? item.delta_enthalpy : item.enthalpy;
              const sVal = hasDelta ? item.delta_entropy : item.entropy;
              return (
                <tr key={item.method}>
                  <td className="py-2 pr-3 font-medium text-[var(--text)] whitespace-nowrap">
                    {item.method}
                  </td>
                  <td className="numeric py-2 pr-3 text-right font-mono text-[var(--text)] whitespace-nowrap">
                    {fmtOpt(item.z_factor, 5)}
                  </td>
                  <td className="numeric py-2 pr-3 text-right font-mono text-[var(--text-muted)] whitespace-nowrap">
                    {fmtOpt(item.density, 3, rhoScale)}
                  </td>
                  <td className="numeric py-2 pr-3 text-right font-mono text-[var(--text-muted)] whitespace-nowrap">
                    {fmtOpt(item.molar_mass, 3, 1000)}
                  </td>
                  <td className="numeric py-2 pr-3 text-right font-mono text-[var(--text-muted)] whitespace-nowrap">
                    {fmtOpt(hVal, 2, hScale)}
                  </td>
                  <td className="numeric py-2 pr-3 text-right font-mono text-[var(--text-muted)] whitespace-nowrap">
                    {fmtOpt(sVal, 4, sScale)}
                  </td>
                  <td className="numeric py-2 pr-3 text-right font-mono text-[var(--text-muted)] whitespace-nowrap">
                    {fmtOpt(item.cp, 4, sScale)}
                  </td>
                  <td className="numeric py-2 pr-3 text-right font-mono text-[var(--text-muted)] whitespace-nowrap">
                    {fmtOpt(item.cv, 4, sScale)}
                  </td>
                  <td className="py-2 pr-3 whitespace-nowrap">
                    <span
                      className="rounded-full px-2 py-0.5 text-[11px] font-medium"
                      style={{
                        backgroundColor: item.valid ? "var(--ok-bg)" : "var(--warn-bg)",
                        color: item.valid ? "var(--ok-text)" : "var(--warn-text)",
                      }}
                    >
                      {item.valid ? "Geçerli" : "Uyarı"}
                    </span>
                  </td>
                  <td className="py-2 text-[var(--text-muted)]">{item.warning ?? "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {hasDelta && (
        <p className="text-[11px] text-[var(--text-muted)]">
          Not: Δh ve Δs, her modelin kendi sıfır-referans (datum) farkını ortadan kaldırmak için
          seçili standart koşula (T_std, P_std) göre fark olarak hesaplanmıştır.
        </p>
      )}
    </div>
  );
}
