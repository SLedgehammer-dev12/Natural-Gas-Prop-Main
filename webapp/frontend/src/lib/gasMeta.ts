import type { ComponentInput } from "./api";

export interface GasMeta {
  formula: string;
  tr: string;
  aliases: string[];
}

export const GAS_META: Record<string, GasMeta> = {
  Methane: { formula: "CH₄", tr: "Metan", aliases: ["ch4", "c1", "metan"] },
  Ethane: { formula: "C₂H₆", tr: "Etan", aliases: ["c2h6", "c2", "etan"] },
  Propane: { formula: "C₃H₈", tr: "Propan", aliases: ["c3h8", "c3", "propan"] },
  "n-Propane": { formula: "C₃H₈", tr: "Propan", aliases: ["c3h8", "c3", "propan", "propane"] },
  "n-Butane": { formula: "n-C₄H₁₀", tr: "n-Bütan", aliases: ["nc4", "n-c4", "c4", "bütan", "butane"] },
  IsoButane: { formula: "i-C₄H₁₀", tr: "İzobütan", aliases: ["ic4", "i-c4", "izobütan", "isobutane"] },
  Isobutane: { formula: "i-C₄H₁₀", tr: "İzobütan", aliases: ["ic4", "i-c4", "izobütan"] },
  "n-Pentane": { formula: "n-C₅H₁₂", tr: "n-Pentan", aliases: ["nc5", "n-c5", "c5", "pentan"] },
  Isopentane: { formula: "i-C₅H₁₂", tr: "İzopentan", aliases: ["ic5", "i-c5", "izopentan"] },
  Neopentane: { formula: "neo-C₅H₁₂", tr: "Neopentan", aliases: ["neoc5", "neopentan"] },
  "n-Hexane": { formula: "n-C₆H₁₄", tr: "n-Hekzan", aliases: ["nc6", "c6", "hekzan", "hexane"] },
  Isohexane: { formula: "i-C₆H₁₄", tr: "İzohekzan", aliases: ["ic6", "izohekzan"] },
  "n-Heptane": { formula: "n-C₇H₁₆", tr: "n-Heptan", aliases: ["nc7", "c7", "heptan"] },
  "n-Octane": { formula: "n-C₈H₁₈", tr: "n-Oktan", aliases: ["nc8", "c8", "oktan"] },
  "n-Nonane": { formula: "n-C₉H₂₀", tr: "n-Nonan", aliases: ["nc9", "c9", "nonan"] },
  "n-Decane": { formula: "n-C₁₀H₂₂", tr: "n-Dekan", aliases: ["nc10", "c10", "dekan"] },
  "n-Undecane": { formula: "C₁₁H₂₄", tr: "Undekan", aliases: ["c11"] },
  "n-Dodecane": { formula: "C₁₂H₂₆", tr: "Dodekan", aliases: ["c12"] },
  Nitrogen: { formula: "N₂", tr: "Azot", aliases: ["n2", "azot"] },
  CarbonDioxide: { formula: "CO₂", tr: "Karbondioksit", aliases: ["co2", "karbondioksit"] },
  HydrogenSulfide: { formula: "H₂S", tr: "Hidrojen Sülfür", aliases: ["h2s", "asit", "ekşi"] },
  CarbonylSulfide: { formula: "COS", tr: "Karbonil Sülfür", aliases: ["cos"] },
  SulfurDioxide: { formula: "SO₂", tr: "Kükürt Dioksit", aliases: ["so2"] },
  Water: { formula: "H₂O", tr: "Su Buharı", aliases: ["h2o", "su", "nem"] },
  Oxygen: { formula: "O₂", tr: "Oksijen", aliases: ["o2", "oksijen"] },
  Argon: { formula: "Ar", tr: "Argon", aliases: ["ar"] },
  Hydrogen: { formula: "H₂", tr: "Hidrojen", aliases: ["h2", "hidrojen"] },
  CarbonMonoxide: { formula: "CO", tr: "Karbonmonoksit", aliases: ["co"] },
  Helium: { formula: "He", tr: "Helyum", aliases: ["he", "helyum"] },
  Ethylene: { formula: "C₂H₄", tr: "Etilen", aliases: ["c2h4", "etilen"] },
  Propylene: { formula: "C₃H₆", tr: "Propilen", aliases: ["c3h6", "propilen"] },
  Air: { formula: "Hava", tr: "Kuru Hava", aliases: ["air", "hava"] },
  Ammonia: { formula: "NH₃", tr: "Amonyak", aliases: ["nh3", "amonyak"] },
  Methanol: { formula: "CH₃OH", tr: "Metanol", aliases: ["meoh", "metanol"] },
};

export const EOS_GUIDE: Record<string, string> = {
  "GERG-2008": "Doğal gaz ve boru hattı mühendisliği için ISO 20765-2 referans standardı.",
  "AGA8-Detail": "Kuru/tatlı doğal gaz faturalama ve sayaç kalibrasyonu için AGA8-92DC standardı.",
  HEOS: "Saf gazlar ve desteklenen karışımlar için yüksek hassasiyetli Helmholtz denklemi.",
  SRK: "Geniş P–T aralığı, ağır bileşenler ve faz zarfı tahminleri için hızlı kübik EOS.",
  PR: "Yüksek basınç ve yoğun fazlı hidrokarbon karışımları için alternatif kübik EOS.",
};

export function formatGasOption(name: string): string {
  const meta = GAS_META[name];
  if (!meta) return name;
  return `${meta.formula} · ${meta.tr} (${name})`;
}

export function formatGasShort(name: string): string {
  const meta = GAS_META[name];
  if (!meta) return name;
  return `${meta.formula} · ${meta.tr}`;
}

export function searchGases(query: string, available: string[]): string[] {
  const q = query.trim().toLocaleLowerCase("tr-TR");
  if (!q) return [];
  return available.filter((gas) => {
    if (gas.toLocaleLowerCase("tr-TR").includes(q)) return true;
    const meta = GAS_META[gas];
    if (!meta) return false;
    return (
      meta.tr.toLocaleLowerCase("tr-TR").includes(q) ||
      meta.formula.toLowerCase().includes(q) ||
      meta.aliases.some((a) => a.includes(q))
    );
  });
}

function resolveAlias(rawToken: string, available: string[]): string | null {
  const availMap = new Map(available.map((g) => [g.toLowerCase(), g]));
  const cleaned = rawToken.trim().toLowerCase().replace(/\s+/g, "");
  if (availMap.has(cleaned)) return availMap.get(cleaned)!;

  for (const [gas, meta] of Object.entries(GAS_META)) {
    const target = availMap.get(gas.toLowerCase());
    if (!target) continue;
    if (
      meta.tr.toLowerCase().replace(/\s+/g, "") === cleaned ||
      meta.aliases.includes(cleaned)
    ) {
      return target;
    }
  }
  if ((cleaned === "propane" || cleaned === "c3h8" || cleaned === "c3") && availMap.has("n-propane")) {
    return availMap.get("n-propane")!;
  }
  return null;
}

export function parseGcText(
  text: string,
  available: string[]
): { components: ComponentInput[]; unrecognized: string[] } {
  const merged = new Map<string, number>();
  const unrecognized: string[] = [];

  for (const rawLine of text.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line) continue;
    const match = line.match(/^([^\t;:=]+?)\s*[\t;:= ]+\s*([0-9]+(?:[.,][0-9]+)?)\s*%?$/);
    if (!match) {
      unrecognized.push(line);
      continue;
    }
    const resolved = resolveAlias(match[1], available);
    const val = Number(match[2].replace(",", "."));
    if (!resolved || !Number.isFinite(val) || val < 0 || val > 100) {
      unrecognized.push(line);
      continue;
    }
    merged.set(resolved, Number(((merged.get(resolved) ?? 0) + val).toFixed(6)));
  }

  const components = Array.from(merged.entries())
    .slice(0, 20)
    .map(([name, fraction]) => ({ name, fraction }));
  return { components, unrecognized };
}

export function convertTemperature(value: number, fromUnit: string, toUnit: string): number {
  if (fromUnit === toUnit) return value;
  let k: number;
  if (fromUnit === "°C") k = value + 273.15;
  else if (fromUnit === "°F") k = ((value - 32) * 5) / 9 + 273.15;
  else k = value;

  if (toUnit === "°C") return k - 273.15;
  if (toUnit === "°F") return ((k - 273.15) * 9) / 5 + 32;
  return k;
}

const ATM_PA = 101325.0;
const PSI_PA = 6894.757;

function toPa(value: number, unit: string): number {
  switch (unit) {
    case "Pa":
      return value;
    case "kPa":
      return value * 1000.0;
    case "MPa":
      return value * 1e6;
    case "bar(a)":
      return value * 1e5;
    case "bar(g)":
      return value * 1e5 + ATM_PA;
    case "psi(a)":
      return value * PSI_PA;
    case "psi(g)":
      return value * PSI_PA + ATM_PA;
    case "atm":
      return value * ATM_PA;
    default:
      return value * 1e5;
  }
}

function fromPa(pa: number, unit: string): number {
  switch (unit) {
    case "Pa":
      return pa;
    case "kPa":
      return pa / 1000.0;
    case "MPa":
      return pa / 1e6;
    case "bar(a)":
      return pa / 1e5;
    case "bar(g)":
      return (pa - ATM_PA) / 1e5;
    case "psi(a)":
      return pa / PSI_PA;
    case "psi(g)":
      return (pa - ATM_PA) / PSI_PA;
    case "atm":
      return pa / ATM_PA;
    default:
      return pa / 1e5;
  }
}

export function convertPressure(value: number, fromUnit: string, toUnit: string): number {
  if (fromUnit === toUnit) return value;
  return fromPa(toPa(value, fromUnit), toUnit);
}
