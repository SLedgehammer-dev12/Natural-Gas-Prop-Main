export type FractionType = "molar" | "mass";
export type StandardConditionKey = "ISO_13443" | "Normal" | "AGA";
export type UnitSystem = "SI" | "Imperial" | "Mixed";
export type ExportFormat = "pdf" | "xlsx" | "csv";

export interface StandardConditionMeta {
  T_K: number;
  P_Pa: number;
  label: string;
}

export interface CatalogResponse {
  version: string;
  default_backend: string;
  backends: string[];
  gases: string[];
  temperature_units: string[];
  pressure_units: string[];
  volume_units: string[];
  standard_conditions: Record<StandardConditionKey, StandardConditionMeta>;
}

export interface ComponentInput {
  name: string;
  fraction: number;
}

export interface CalculateRequest {
  components: ComponentInput[];
  fraction_type: FractionType;
  normalize: boolean;
  temperature: number;
  temperature_unit: string;
  pressure: number;
  pressure_unit: string;
  volume?: number | null;
  volume_unit: string;
  backend: string;
  standard_condition: StandardConditionKey;
  unit_system: UnitSystem;
}

export interface ActualConditionResults {
  temperature: number | null;
  pressure: number | null;
  density: number | null;
  molar_mass: number | null;
  compressibility_factor: number | null;
  internal_energy: number | null;
  enthalpy: number | null;
  entropy: number | null;
  cp: number | null;
  cv: number | null;
  isentropic_exponent: number | null;
  speed_of_sound: number | null;
  viscosity: number | null;
  thermal_conductivity: number | null;
  joule_thomson_coefficient: number | null;
  surface_tension: number | null;
  phase_name?: string | null;
  vapor_quality?: number | null;
  phase_warning?: string | null;
}

export interface StandardConditionResults {
  density_std: number | null;
  specific_gravity: number | null;
  reference_temperature: number;
  reference_pressure: number;
  standard_name: string | null;
}

export interface HeatingValues {
  hhv_mass: number;
  lhv_mass: number;
  hhv_volume: number;
  lhv_volume: number;
  wobbe_index: number;
  hhv_btu_scf: number;
  calculation_method: string;
  missing_components: string[];
}

export interface VolumeConversion {
  actual_volume: number;
  mass: number;
  standard_volume: number;
  normal_volume: number | null;
  normal_volume_error: string | null;
}

export interface PhaseEnvelopeData {
  temperature_k: number[];
  pressure_pa: number[];
  cricondentherm_t: number | null;
  cricondenbar_p: number | null;
  cricondenbar_t: number | null;
  critical_t: number | null;
  critical_p: number | null;
  eos_used?: string | null;
}

export interface ZFactorComparison {
  method: string;
  z_factor: number | null;
  density: number | null;
  molar_mass: number | null;
  enthalpy: number | null;
  entropy: number | null;
  delta_enthalpy?: number | null;
  delta_entropy?: number | null;
  reference_datum?: string | null;
  cp: number | null;
  cv: number | null;
  ppr: number | null;
  tpr: number | null;
  valid: boolean;
  warning: string | null;
}

export interface HydrateResults {
  specific_gravity: number | null;
  operating_temperature: number | null;
  operating_pressure: number | null;
  t_hydrate_hammerschmidt: number | null;
  t_hydrate_motiee: number | null;
  t_hydrate_towler_mokhatab: number | null;
  t_hydrate_average: number | null;
  t_hydrate_neqsim: number | null;
  risk_neqsim: boolean | null;
  risk_hammerschmidt: boolean;
  risk_motiee: boolean;
  risk_towler_mokhatab: boolean;
  risk_average: boolean;
  model_validity_warnings: string[];
  water_content_mg_sm3?: number | null;
  water_dew_point_k?: number | null;
  inhibitor_depression_k?: number | null;
}

export interface CalculationResult {
  backend_used: string;
  backend_fallback_info: string | null;
  actual: ActualConditionResults;
  standard: StandardConditionResults;
  heating: HeatingValues | null;
  volume_conversion: VolumeConversion | null;
  phase_envelope: PhaseEnvelopeData | null;
  z_factor_comparison: ZFactorComparison[];
  z_fallback_warning: string | null;
  hydrate: HydrateResults | null;
  transport: Record<string, unknown> | null;
}

export interface DisplayRow {
  label: string;
  value: string;
  unit: string;
}

export interface CalculateResponse {
  backend_requested: string;
  backend_used: string;
  mixture: {
    components: ComponentInput[];
    fraction_type: FractionType;
    total_fraction: number;
  };
  result: CalculationResult;
  display_rows: DisplayRow[];
}

async function parseErrorDetail(res: Response): Promise<string> {
  try {
    const data = await res.json();
    if (typeof data?.detail === "string") return data.detail;
    if (Array.isArray(data?.detail)) {
      return data.detail
        .map((item: { loc?: unknown[]; msg?: string }) =>
          [Array.isArray(item.loc) ? item.loc.join(".") : "", item.msg]
            .filter(Boolean)
            .join(": ")
        )
        .join("; ");
    }
  } catch {
    // ignore non-JSON error body
  }
  return `Sunucu hatası (${res.status})`;
}

export async function fetchCatalog(): Promise<CatalogResponse> {
  const res = await fetch("/api/catalog");
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res));
  }
  return res.json();
}

export async function runCalculate(req: CalculateRequest): Promise<CalculateResponse> {
  const res = await fetch("/api/calculate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res));
  }
  return res.json();
}

export interface SweepRequest {
  components: ComponentInput[];
  fraction_type: FractionType;
  normalize: boolean;
  backend: string;
  sweep_axis: "pressure" | "temperature";
  start: number;
  end: number;
  steps: number;
  fixed_value: number;
  temperature_unit: string;
  pressure_unit: string;
}

export interface SweepPoint {
  axis_value?: number | null;
  t_k: number;
  p_pa: number;
  temperature_c: number;
  pressure_bar: number;
  z_factor: number | null;
  density: number | null;
  enthalpy: number | null;
  entropy: number | null;
  cp: number | null;
  cv: number | null;
  speed_of_sound: number | null;
  viscosity: number | null;
  jt_k_per_bar: number | null;
  error: string | null;
}

export interface SweepResponse {
  backend_used: string;
  sweep_axis: "pressure" | "temperature";
  points: SweepPoint[];
}

export async function exportReport(
  req: CalculateRequest,
  format: ExportFormat
): Promise<Blob> {
  const res = await fetch("/api/reports/export", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...req, format }),
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res));
  }
  return res.blob();
}

export async function runSweep(req: SweepRequest): Promise<SweepResponse> {
  const res = await fetch("/api/sweep", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res));
  }
  return res.json();
}
