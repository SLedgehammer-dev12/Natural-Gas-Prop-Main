import { useMemo } from "react";
import {
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { PhaseEnvelopeData, UnitSystem } from "../lib/api";

interface PhaseEnvelopeChartProps {
  envelope: PhaseEnvelopeData | null;
  operatingTempK: number | null;
  operatingPressurePa: number | null;
  unitSystem: UnitSystem;
}

const EmptyDot = () => <g />;

function convertTemp(tempK: number, imperial: boolean): number {
  const c = tempK - 273.15;
  return Number((imperial ? c * (9 / 5) + 32 : c).toFixed(2));
}

function convertPress(pressPa: number, imperial: boolean): number {
  return Number((imperial ? pressPa / 6894.757 : pressPa / 1e5).toFixed(3));
}

export function PhaseEnvelopeChart({
  envelope,
  operatingTempK,
  operatingPressurePa,
  unitSystem,
}: PhaseEnvelopeChartProps) {
  const imperial = unitSystem === "Imperial";
  const tUnit = imperial ? "°F" : "°C";
  const pUnit = imperial ? "psia" : "bar";

  const curvePoints = useMemo(() => {
    if (!envelope || envelope.temperature_k.length < 2 || envelope.pressure_pa.length < 2) {
      return [];
    }
    const count = Math.min(envelope.temperature_k.length, envelope.pressure_pa.length);
    return Array.from({ length: count }, (_, idx) => ({
      temp: convertTemp(envelope.temperature_k[idx], imperial),
      press: convertPress(envelope.pressure_pa[idx], imperial),
    }));
  }, [envelope, imperial]);

  const operatingPoint = useMemo(() => {
    if (
      operatingTempK === null ||
      operatingPressurePa === null ||
      !Number.isFinite(operatingTempK) ||
      !Number.isFinite(operatingPressurePa)
    ) {
      return [];
    }
    return [
      {
        temp: convertTemp(operatingTempK, imperial),
        press: convertPress(operatingPressurePa, imperial),
      },
    ];
  }, [operatingTempK, operatingPressurePa, imperial]);

  if (!envelope || curvePoints.length < 2) {
    return (
      <div className="rounded-lg border border-dashed border-[var(--border)] bg-[var(--surface-soft)] p-8 text-center text-sm text-[var(--text-muted)]">
        Bu karışım veya model için faz zarfı verisi üretilemedi.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {operatingPoint.length > 0 && (
          <span
            className="numeric rounded-md border px-2.5 py-1 text-xs font-medium"
            style={{
              backgroundColor: "var(--danger-bg)",
              borderColor: "var(--danger-border)",
              color: "var(--danger-text)",
            }}
          >
            İşletme:{" "}
            <strong>
              {operatingPoint[0].temp} {tUnit} / {operatingPoint[0].press} {pUnit}
            </strong>
          </span>
        )}
        {envelope.cricondentherm_t !== null && (
          <span className="numeric rounded-md bg-[var(--surface-soft)] border border-[var(--border)] px-2.5 py-1 text-xs font-medium text-[var(--text)]">
            Cricondentherm:{" "}
            <strong>
              {convertTemp(envelope.cricondentherm_t, imperial)} {tUnit}
            </strong>
          </span>
        )}
        {envelope.cricondenbar_p !== null && (
          <span className="numeric rounded-md bg-[var(--surface-soft)] border border-[var(--border)] px-2.5 py-1 text-xs font-medium text-[var(--text)]">
            Cricondenbar:{" "}
            <strong>
              {convertPress(envelope.cricondenbar_p, imperial)} {pUnit}
            </strong>
          </span>
        )}
        {envelope.critical_t !== null && envelope.critical_p !== null && (
          <span
            className="numeric rounded-md px-2.5 py-1 text-xs font-medium"
            style={{ backgroundColor: "var(--accent-soft)", color: "var(--accent)" }}
          >
            Kritik Nokta:{" "}
            <strong>
              {convertTemp(envelope.critical_t, imperial)} {tUnit} /{" "}
              {convertPress(envelope.critical_p, imperial)} {pUnit}
            </strong>
          </span>
        )}
      </div>

      <div className="h-80 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ScatterChart margin={{ top: 10, right: 20, bottom: 20, left: 10 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#64748b" strokeOpacity={0.25} />
            <XAxis
              type="number"
              dataKey="temp"
              name="Sıcaklık"
              unit={` ${tUnit}`}
              tick={{ fontSize: 12, fill: "#64748b" }}
              label={{
                value: `Sıcaklık (${tUnit})`,
                position: "insideBottom",
                offset: -10,
                fontSize: 12,
                fill: "#64748b",
              }}
            />
            <YAxis
              type="number"
              dataKey="press"
              name="Basınç"
              unit={` ${pUnit}`}
              tick={{ fontSize: 12, fill: "#64748b" }}
              label={{
                value: `Basınç (${pUnit})`,
                angle: -90,
                position: "insideLeft",
                fontSize: 12,
                fill: "#64748b",
              }}
            />
            <Tooltip
              cursor={{ strokeDasharray: "3 3" }}
              contentStyle={{
                backgroundColor: "var(--surface)",
                borderColor: "var(--border)",
                color: "var(--text)",
                fontSize: "12px",
              }}
              formatter={(value, name) => {
                const raw = Array.isArray(value) ? value[0] : value;
                const num = typeof raw === "number" ? raw : Number(raw);
                const formatted = Number.isFinite(num) ? num.toFixed(2) : String(raw ?? "");
                return [formatted, String(name ?? "")];
              }}
            />
            <Legend verticalAlign="top" height={32} />
            <Scatter
              name="Faz Zarfı (P-T)"
              data={curvePoints}
              fill="#0ea5e9"
              line={{ stroke: "#0ea5e9", strokeWidth: 2 }}
              shape={EmptyDot}
              isAnimationActive={false}
            />
            {operatingPoint.length > 0 && (
              <Scatter
                name="İşletme Noktası"
                data={operatingPoint}
                fill="#ef4444"
                isAnimationActive={false}
              />
            )}
          </ScatterChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
