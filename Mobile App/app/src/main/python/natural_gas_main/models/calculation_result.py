"""
Calculation result models.

Defines structured data models for storing thermodynamic calculation results.
"""

from typing import Optional, Dict, List, Tuple, Any
import math
from pydantic import BaseModel, Field

from natural_gas_main.utils.result_unit_converter import ResultUnitConverter, UnitSystem
from natural_gas_main.core.converters import convert_temperature_from_K, convert_pressure_from_Pa


class ActualConditionResults(BaseModel):
    """Results at actual (operating) conditions."""
    temperature: float = Field(..., description="Operating temperature (K)")
    pressure: float = Field(..., description="Operating pressure (Pa)")
    density: float = Field(..., description="Mass density (kg/m³)")
    molar_mass: float = Field(..., description="Molar mass (kg/mol)")
    compressibility_factor: float = Field(..., description="Z-factor (dimensionless)")
    internal_energy: float = Field(..., description="Specific internal energy (kJ/kg)")
    enthalpy: float = Field(..., description="Specific enthalpy (kJ/kg)")
    entropy: float = Field(..., description="Specific entropy (kJ/kg·K)")
    cp: float = Field(..., description="Specific heat at constant pressure (kJ/kg·K)")
    cv: float = Field(..., description="Specific heat at constant volume (kJ/kg·K)")
    isentropic_exponent: Optional[float] = Field(default=None, description="k = Cp/Cv (dimensionless)")
    speed_of_sound: Optional[float] = Field(default=None, description="Speed of sound (m/s)")
    viscosity: Optional[float] = Field(default=None, description="Dynamic viscosity (cP)")
    thermal_conductivity: Optional[float] = Field(default=None, description="Thermal conductivity (W/mK)")
    joule_thomson_coefficient: Optional[float] = Field(default=None, description="Joule-Thomson coefficient (K/Pa)")
    surface_tension: Optional[float] = Field(default=None, description="Surface tension (N/m)")
    has_aqueous_phase: Optional[bool] = Field(default=None, description="Whether an aqueous phase is present")
    has_liquid_hc_phase: Optional[bool] = Field(default=None, description="Whether a liquid hydrocarbon phase is present")
    phase_name: Optional[str] = Field(default=None, description="Detected fluid phase")
    vapor_quality: Optional[float] = Field(default=None, description="Vapor quality Q in [0, 1] when two-phase")
    phase_warning: Optional[str] = Field(default=None, description="Two-phase or metastable phase warning")

    model_config = {"frozen": False}


class TransportProperties(BaseModel):
    """Transport properties calculated by NeqSim."""
    viscosity_cp: Optional[float] = Field(default=None, description="Dynamic viscosity (cP)")
    thermal_conductivity: Optional[float] = Field(default=None, description="Thermal conductivity (W/mK)")
    joule_thomson_coefficient: Optional[float] = Field(default=None, description="Joule-Thomson coefficient (K/Pa)")
    surface_tension: Optional[float] = Field(default=None, description="Surface tension (N/m)")
    has_aqueous_phase: Optional[bool] = Field(default=None, description="Aqueous phase present")
    has_liquid_hc_phase: Optional[bool] = Field(default=None, description="Liquid HC phase present")

    model_config = {"frozen": False}


class StandardConditionResults(BaseModel):
    """
    Results at standard conditions (e.g., 15°C, 101.325 kPa).
    
    Attributes:
        density_std: Density at standard conditions (kg/Sm³)
        specific_gravity: Specific gravity relative to air (dimensionless)
        reference_temperature: Reference temperature used (K)
        reference_pressure: Reference pressure used (Pa)
        standard_name: Name of the standard used
    """
    
    density_std: Optional[float] = Field(default=None, description="Density at standard conditions (kg/Sm³)")
    specific_gravity: Optional[float] = Field(default=None, description="Specific gravity relative to air (dimensionless)")
    
    # Metadata about the standard used
    reference_temperature: float = Field(..., description="Reference temperature used (K)")
    reference_pressure: float = Field(..., description="Reference pressure used (Pa)")
    standard_name: Optional[str] = Field(default=None, description="Name of the standard used")
    
    model_config = {
        "frozen": False,
        "validate_assignment": True
    }


class HeatingValues(BaseModel):
    """Heating value calculation results."""
    
    hhv_mass: float = Field(..., description="Higher heating value, mass basis (MJ/kg)")
    lhv_mass: float = Field(..., description="Lower heating value, mass basis (MJ/kg)")
    hhv_volume: float = Field(..., description="HHV, volumetric basis (MJ/Sm³)")
    lhv_volume: float = Field(..., description="LHV, volumetric basis (MJ/Sm³)")
    wobbe_index: float = Field(..., description="Wobbe index (MJ/Sm³)")
    hhv_btu_scf: float = Field(..., description="HHV in industrial units (Btu/SCF)")
    calculation_method: str = Field(..., description="Method used for calculation")
    missing_components: List[str] = Field(
        default_factory=list,
        description="Components excluded from HHV/LHV (no data); values may be underestimated"
    )
    
    model_config = {"frozen": False}


class VolumeConversion(BaseModel):
    """Volume conversion results."""
    
    actual_volume: float = Field(..., description="Actual volume (ACM) (m³)")
    mass: float = Field(..., description="Total mass (kg)")
    standard_volume: float = Field(..., description="Standard volume (SCM) (Sm³)")
    normal_volume: Optional[float] = Field(default=None, description="Normal volume (NCM) (Nm³)")
    normal_volume_error: Optional[str] = Field(default=None, description="Error message if normal volume calculation fails")
    
    model_config = {"frozen": False}


class PhaseEnvelopeData(BaseModel):
    """Phase envelope (dew point and bubble point curve) data."""

    temperature_k: List[float] = Field(..., description="Temperatures in Kelvin")
    pressure_pa: List[float] = Field(..., description="Pressures in Pascals")
    cricondentherm_t: Optional[float] = Field(default=None, description="Maximum temperature on the envelope")
    cricondenbar_p: Optional[float] = Field(default=None, description="Maximum pressure on the envelope")
    cricondenbar_t: Optional[float] = Field(default=None, description="Temperature at cricondenbar pressure")
    critical_t: Optional[float] = Field(default=None, description="Critical point temperature")
    critical_p: Optional[float] = Field(default=None, description="Critical point pressure")
    eos_used: Optional[str] = Field(default=None, description="EOS backend used to trace envelope")

    model_config = {"frozen": False}


class ZFactorComparison(BaseModel):
    """Optional engineering Z-factor estimate for comparison/fallback."""

    method: str = Field(..., description="Z-factor estimation method")
    z_factor: Optional[float] = Field(default=None, description="Estimated Z-factor")
    density: Optional[float] = Field(default=None, description="Mass density (kg/m³)")
    molar_mass: Optional[float] = Field(default=None, description="Molar mass (kg/mol)")
    enthalpy: Optional[float] = Field(default=None, description="Specific enthalpy (kJ/kg)")
    entropy: Optional[float] = Field(default=None, description="Specific entropy (kJ/kg·K)")
    delta_enthalpy: Optional[float] = Field(default=None, description="h(T,P) - h(T_std,P_std) in kJ/kg")
    delta_entropy: Optional[float] = Field(default=None, description="s(T,P) - s(T_std,P_std) in kJ/(kg·K)")
    reference_datum: Optional[str] = Field(default=None, description="EOS reference state note")
    cp: Optional[float] = Field(default=None, description="Specific heat at constant pressure (kJ/kg·K)")
    cv: Optional[float] = Field(default=None, description="Specific heat at constant volume (kJ/kg·K)")
    ppr: float = Field(..., description="Pseudo-reduced pressure")
    tpr: float = Field(..., description="Pseudo-reduced temperature")
    valid: bool = Field(..., description="True if within method validity range")
    warning: Optional[str] = Field(default=None, description="Validity or calculation warning")

    model_config = {"frozen": False}


class HydrateResults(BaseModel):
    """Hydrate analysis results and predictions."""
    specific_gravity: float = Field(..., description="Gas specific gravity (dimensionless)")
    operating_temperature: float = Field(..., description="Operating temperature (K)")
    operating_pressure: float = Field(..., description="Operating pressure (Pa)")
    
    # Predicted hydrate formation temperatures in Kelvin
    t_hydrate_hammerschmidt: float = Field(..., description="Hammerschmidt predicted temperature (K)")
    t_hydrate_motiee: float = Field(..., description="Motiee predicted temperature (K)")
    t_hydrate_towler_mokhatab: float = Field(..., description="Towler-Mokhatab predicted temperature (K)")
    
    # Average of the three empirical predictions
    t_hydrate_average: float = Field(..., description="Average predicted temperature (K)")

    # NeqSim CPA-based prediction (recommended), shown separately
    t_hydrate_neqsim: Optional[float] = Field(default=None, description="NeqSim CPA predicted temperature (K)")
    risk_neqsim: Optional[bool] = Field(default=None, description="Risk based on NeqSim CPA")

    # Hydrate formation risk assessment
    risk_hammerschmidt: bool = Field(..., description="Risk of hydrate formation using Hammerschmidt")
    risk_motiee: bool = Field(..., description="Risk of hydrate formation using Motiee")
    risk_towler_mokhatab: bool = Field(..., description="Risk of hydrate formation using Towler-Mokhatab")
    risk_average: bool = Field(..., description="Risk of hydrate formation based on average temperature")

    # Validity warnings for the empirical models (e.g. SG / pressure out of range)
    model_validity_warnings: List[str] = Field(
        default_factory=list,
        description="Warnings when an empirical model is outside its validity range"
    )
    water_content_mg_sm3: Optional[float] = Field(default=None, description="Bukacek saturated water content (mg/Sm³)")
    water_dew_point_k: Optional[float] = Field(default=None, description="Estimated water dew point (K) when Water present")
    inhibitor_depression_k: Optional[float] = Field(default=None, description="Hammerschmidt hydrate depression (K) when MeOH/MEG/TEG present")
    
    model_config = {"frozen": False}


class CalculationResult(BaseModel):
    """
    Complete calculation results container.
    
    Aggregates all results from thermodynamic calculations.
    """
    
    backend_used: str = Field(..., description="Thermodynamic backend used (HEOS, SRK, PR)")
    backend_fallback_info: Optional[str] = Field(
        default=None,
        description="Explanation of why a fallback backend was used instead of the requested one"
    )
    actual: ActualConditionResults = Field(..., description="Actual condition results")
    standard: StandardConditionResults = Field(..., description="Standard condition results")
    heating: Optional[HeatingValues] = Field(default=None, description="Heating values (if calculable)")
    volume_conversion: Optional[VolumeConversion] = Field(default=None, description="Volume conversion (if provided)")
    phase_envelope: Optional[PhaseEnvelopeData] = Field(default=None, description="Phase envelope data for plotting")
    z_factor_comparison: List[ZFactorComparison] = Field(default_factory=list, description="Standing-Katz/DAK Z estimates")
    z_fallback_warning: Optional[str] = Field(default=None, description="Warning if result is Z-only fallback")
    hydrate: Optional[HydrateResults] = Field(default=None, description="Hydrate analysis results")
    transport: Optional[TransportProperties] = Field(default=None, description="Transport properties from NeqSim")
    
    def to_display_list(self, unit_system: str = "SI") -> List[Tuple[str, str, str]]:
        """
        Convert results to display format for UI TreeView.
        
        Args:
            unit_system: Unit system for display ("SI", "Imperial", or "Mixed")
        
        Returns:
            List of (property_name, value, unit_string) tuples
        """
        results = []
        
        # Get unit preferences based on system
        try:
            unit_sys = UnitSystem(unit_system)
        except ValueError:
            unit_sys = UnitSystem.SI
        
        prefs = ResultUnitConverter.get_unit_preferences(unit_sys)
        
        # Header - Actual Conditions
        results.append(("- GERÇEK KOŞULLAR SONUÇLARI -", "", ""))
        results.append(("Hesaplama Yöntemi (Termo)", self.backend_used, ""))
        if self.z_fallback_warning:
            results.append(("Sınırlı Fallback Uyarısı", self.z_fallback_warning, ""))
        if self.backend_fallback_info:
            results.append(("Model Değişikliği", self.backend_fallback_info, ""))
        if self.actual.phase_warning:
            results.append(("Faz Uyarısı", self.actual.phase_warning, ""))
        
        # Density
        density_val, density_unit = ResultUnitConverter.convert_density(
            self.actual.density, prefs['density']
        )
        results.append(("Yoğunluk (Gerçek - ρ)", self._format_float(density_val, 4), density_unit))
        
        results.append(("Mol Kütlesi (Karışım - M)", self._format_float(self.actual.molar_mass, 5), "kg/mol"))
        results.append(("Sıkıştırılabilirlik Faktörü (Z)", self._format_float(self.actual.compressibility_factor, 5), "-"))

        # Energy properties
        u_val, u_unit = ResultUnitConverter.convert_energy_mass(
            self.actual.internal_energy, prefs['energy_mass']
        )
        h_val, h_unit = ResultUnitConverter.convert_energy_mass(
            self.actual.enthalpy, prefs['energy_mass']
        )
        s_val, s_unit = ResultUnitConverter.convert_entropy(
            self.actual.entropy, prefs['entropy']
        )
        cp_val, cp_unit = ResultUnitConverter.convert_entropy(
            self.actual.cp, prefs['entropy']
        )
        cv_val, cv_unit = ResultUnitConverter.convert_entropy(
            self.actual.cv, prefs['entropy']
        )
        
        results.append(("İç Enerji (u)", self._format_float(u_val, 4), u_unit))
        results.append(("Entalpi (h)", self._format_float(h_val, 4), h_unit))
        results.append(("Entropi (s)", self._format_float(s_val, 4), s_unit))
        results.append(("Cp", self._format_float(cp_val, 4), cp_unit))
        results.append(("Cv", self._format_float(cv_val, 4), cv_unit))
        
        if self.actual.isentropic_exponent is not None:
            results.append(("İzotropik Üs (k)", self._format_float(self.actual.isentropic_exponent, 4), "-"))
        else:
            results.append(("İzotropik Üs (k)", "Hesaplanamadı", "-"))
        
        if self.actual.speed_of_sound is not None:
            speed_val, speed_unit = ResultUnitConverter.convert_speed(
                self.actual.speed_of_sound, prefs['speed']
            )
            results.append(("Ses Hızı (a)", self._format_float(speed_val, 2), speed_unit))
        else:
            results.append(("Ses Hızı (a)", "Hesaplanamadı", "-"))
        
        # Header - Standard Conditions
        std_t_k = self.standard.reference_temperature
        std_p_pa = self.standard.reference_pressure
        results.append(("- STANDART ÇEVRİM BİLGİLERİ -", "", ""))
        results.append(("Standart Koşullar", f"{std_t_k:.2f} K, {std_p_pa / 1000.0:.3f} kPa", "-"))
        
        # Standard density
        if self.standard.density_std is not None:
            std_density_val, std_density_unit = ResultUnitConverter.convert_density(
                self.standard.density_std, prefs['density']
            )
            if 'm³' in std_density_unit:
                std_density_unit = std_density_unit.replace('m³', 'Sm³')
            elif 'ft³' in std_density_unit:
                std_density_unit = std_density_unit.replace('ft³', 'SCF')
            results.append(("Yoğunluk (SCM - ρ_std)", self._format_float(std_density_val, 4), std_density_unit))
        else:
            results.append(("Yoğunluk (SCM - ρ_std)", "Hesaplanamadı", "-"))
        if self.standard.specific_gravity is not None:
            results.append(("Bağıl Yoğunluk (SG - Hava=1)", self._format_float(self.standard.specific_gravity, 4), "-"))
        else:
            results.append(("Bağıl Yoğunluk (SG - Hava=1)", "Hesaplanamadı", "-"))
        
        # Header - Heating Values
        if self.heating:
            results.append(("- ISIL DEĞERLER (SCM) -", "", ""))
            results.append(("Hesaplama Yöntemi (HHV/LHV)", self.heating.calculation_method, ""))
            
            # Mass-based heating values
            hhv_m_val, hhv_m_unit = ResultUnitConverter.convert_heating_value_mass(
                self.heating.hhv_mass, prefs['heating_value_mass']
            )
            lhv_m_val, lhv_m_unit = ResultUnitConverter.convert_heating_value_mass(
                self.heating.lhv_mass, prefs['heating_value_mass']
            )
            
            results.append(("Üst Isıl Değer (HHV)", self._format_float(hhv_m_val, 4), hhv_m_unit))
            results.append(("Alt Isıl Değer (LHV)", self._format_float(lhv_m_val, 4), lhv_m_unit))
            
            # Volume-based heating values: Btu/SCF uses reference T/P-scaled hhv_btu_scf directly
            if prefs['heating_value_volume'] == 'Btu/SCF':
                hhv_v_val = self.heating.hhv_btu_scf
                ratio_lhv = (
                    self.heating.lhv_volume / self.heating.hhv_volume
                    if self.heating.hhv_volume > 0
                    else 0.0
                )
                ratio_wobbe = (
                    self.heating.wobbe_index / self.heating.hhv_volume
                    if self.heating.hhv_volume > 0
                    else 0.0
                )
                lhv_v_val = hhv_v_val * ratio_lhv
                wobbe_val = hhv_v_val * ratio_wobbe
                hhv_v_unit = "Btu/SCF"
                lhv_v_unit = "Btu/SCF"
                wobbe_unit = "Btu/SCF"
            else:
                hhv_v_val, hhv_v_unit = ResultUnitConverter.convert_heating_value_volume(
                    self.heating.hhv_volume, prefs['heating_value_volume']
                )
                lhv_v_val, lhv_v_unit = ResultUnitConverter.convert_heating_value_volume(
                    self.heating.lhv_volume, prefs['heating_value_volume']
                )
                wobbe_val, wobbe_unit = ResultUnitConverter.convert_heating_value_volume(
                    self.heating.wobbe_index, prefs['heating_value_volume']
                )
            
            results.append(("HHV (Hacimsel)", self._format_float(hhv_v_val, 4), hhv_v_unit))
            results.append(("LHV (Hacimsel)", self._format_float(lhv_v_val, 4), lhv_v_unit))
            results.append(("Wobbe İndeksi", self._format_float(wobbe_val, 2), wobbe_unit))
            
            # Always show Btu/SCF for reference if not already in that unit
            if prefs['heating_value_volume'] != 'Btu/SCF':
                results.append(("HHV (Endüstriyel)", self._format_float(self.heating.hhv_btu_scf, 2), "Btu/SCF"))

            # Completeness warning: excluded components make HHV/Wobbe low
            if self.heating.missing_components:
                results.append((
                    "Eksik Bileşen Uyarısı",
                    f"{', '.join(self.heating.missing_components)} için veri yok — "
                    "HHV düşük tahmin olabilir",
                    ""
                ))
        else:
            results.append(("- ISIL DEĞERLER (SCM) -", "", ""))
            results.append(("Hesaplama Yöntemi (HHV/LHV)", "Veri/Yöntem Yok", ""))
            results.append(("Üst Isıl Değer (HHV)", "Hesaplanamadı", "-"))
            results.append(("Alt Isıl Değer (LHV)", "Hesaplanamadı", "-"))
            results.append(("Wobbe İndeksi", "Hesaplanamadı", "-"))
            results.append(("HHV (Endüstriyel)", "Hesaplanamadı", "-"))
        
        # Header - Volume Conversion
        if self.volume_conversion:
            results.append(("- HACİM DÖNÜŞÜMÜ -", "", ""))
            
            vol_act_val, vol_act_unit = ResultUnitConverter.convert_volume(
                self.volume_conversion.actual_volume, prefs['volume']
            )
            mass_val, mass_unit = ResultUnitConverter.convert_mass(
                self.volume_conversion.mass, prefs['mass']
            )
            vol_std_val, vol_std_unit = ResultUnitConverter.convert_volume(
                self.volume_conversion.standard_volume, prefs['volume']
            )
            
            # Add 'S' prefix for standard volume if using m³
            if 'm³' in vol_std_unit:
                vol_std_unit = vol_std_unit.replace('m³', 'Sm³')
            elif 'ft³' in vol_std_unit:
                vol_std_unit = vol_std_unit.replace('ft³', 'SCF')
            
            results.append(("Girilen Hacim (ACM)", self._format_float(vol_act_val, 4), vol_act_unit))
            results.append(("Toplam Kütle", self._format_float(mass_val, 4), mass_unit))
            results.append(("Standart Hacim (SCM)", self._format_float(vol_std_val, 4), vol_std_unit))
            
            # Normal Volume (NCM)
            if self.volume_conversion.normal_volume is not None:
                vol_norm_val, vol_norm_unit = ResultUnitConverter.convert_volume(
                    self.volume_conversion.normal_volume, prefs['volume']
                )
                if 'm³' in vol_norm_unit:
                    vol_norm_unit = 'Nm³'
                elif 'ft³' in vol_norm_unit:
                    vol_norm_unit = 'NCF'
                
                results.append(("Normal Hacim (NCM)", self._format_float(vol_norm_val, 4), vol_norm_unit))
                results.append(("", "@ 0°C, 101.325 kPa", "(Normal)"))
            elif self.volume_conversion.normal_volume_error:
                results.append(("Normal Hacim (NCM)", "Hesaplanamadı", "-"))
                results.append(("Hata Detayı", self.volume_conversion.normal_volume_error, ""))
        
        # Transport Properties
        neqsim = self.transport
        actual = self.actual
        viscosity = neqsim.viscosity_cp if neqsim and neqsim.viscosity_cp is not None else actual.viscosity
        conductivity = (
            neqsim.thermal_conductivity if neqsim and neqsim.thermal_conductivity is not None
            else actual.thermal_conductivity
        )
        jt = (
            neqsim.joule_thomson_coefficient if neqsim and neqsim.joule_thomson_coefficient is not None
            else actual.joule_thomson_coefficient
        )
        surface_tension = (
            neqsim.surface_tension if neqsim and neqsim.surface_tension is not None
            else actual.surface_tension
        )

        transport_values = [viscosity, conductivity, jt, surface_tension]
        has_coolprop_transport = any(
            v is not None for v in (actual.viscosity, actual.thermal_conductivity,
                                    actual.joule_thomson_coefficient, actual.surface_tension)
        )
        if neqsim is not None or has_coolprop_transport or any(v is not None for v in transport_values):
            results.append(("- TAŞINIM ÖZELLİKLERİ -", "", ""))

            def _transport_row(label: str, value, unit: str, decimals: int):
                if value is None:
                    return (label, "Model Desteklemiyor", unit)
                return (label, self._format_float(value, decimals), unit)

            transport_source = (
                "NeqSim"
                if neqsim
                else (
                    f"{self.backend_used} / LGE"
                    if self.backend_used in ("GERG-2008", "AGA8-Detail")
                    else "CoolProp"
                )
            )
            results.append(("Taşınım Kaynağı", transport_source, ""))
            results.append(_transport_row("Viskozite (μ)", viscosity, "cP", 4))
            results.append(_transport_row("Termal İletkenlik (k)", conductivity, "W/mK", 4))
            if jt is not None and math.isfinite(jt):
                if unit_sys == UnitSystem.IMPERIAL:
                    jt_disp = jt * 6894.757293168 * 1.8
                    jt_unit = "°F/psi"
                else:
                    jt_disp = jt * 1e5
                    jt_unit = "K/bar"
                results.append(_transport_row("Joule-Thomson Katsayısı", jt_disp, jt_unit, 4))
            else:
                results.append(_transport_row("Joule-Thomson Katsayısı", None, "K/bar", 4))
            results.append(_transport_row("Yüzey Gerilimi (σ)", surface_tension, "N/m", 4))
            if neqsim and neqsim.has_aqueous_phase:
                results.append(("Sulu Faz", "Mevcut", ""))
            if neqsim and neqsim.has_liquid_hc_phase:
                results.append(("Sıvı HC Faz", "Mevcut", ""))

        # Hydrate Analysis
        if self.hydrate:
            results.append(("- HİDRAT OLUŞUM ANALİZİ -", "", ""))
            
            # Decide units based on unit system
            if unit_sys == UnitSystem.IMPERIAL:
                t_unit = "°F"
                p_unit = "psi(a)"
            else:
                t_unit = "°C"
                p_unit = "bar(a)"
                
            # Convert values
            op_temp_disp = convert_temperature_from_K(self.hydrate.operating_temperature, t_unit)
            op_pres_disp = convert_pressure_from_Pa(self.hydrate.operating_pressure, p_unit)
            
            t_hamm_disp = convert_temperature_from_K(self.hydrate.t_hydrate_hammerschmidt, t_unit)
            t_mot_disp = convert_temperature_from_K(self.hydrate.t_hydrate_motiee, t_unit)
            t_towl_disp = convert_temperature_from_K(self.hydrate.t_hydrate_towler_mokhatab, t_unit)
            t_avg_disp = convert_temperature_from_K(self.hydrate.t_hydrate_average, t_unit)
            
            results.append(("İşletme Sıcaklığı", self._format_float(op_temp_disp, 2), t_unit))
            results.append(("İşletme Basıncı", self._format_float(op_pres_disp, 3), p_unit))
            results.append(("Bağıl Yoğunluk (SG)", self._format_float(self.hydrate.specific_gravity, 4), "-"))
            
            results.append(("Hammerschmidt Limit Sıcaklığı", self._format_float(t_hamm_disp, 2), t_unit))
            results.append(("Motiee Limit Sıcaklığı", self._format_float(t_mot_disp, 2), t_unit))
            results.append(("Towler-Mokhatab Limit Sıcaklığı", self._format_float(t_towl_disp, 2), t_unit))
            results.append(("Ortalama Limit Sıcaklığı", self._format_float(t_avg_disp, 2), t_unit))

            # Risk messages helper
            def format_risk(risk_bool: Optional[bool]) -> str:
                return "RİSK VAR" if risk_bool else "GÜVENLİ"

            # NeqSim CPA (shown separately as recommended method)
            if self.hydrate.t_hydrate_neqsim is not None:
                t_neqsim_disp = convert_temperature_from_K(self.hydrate.t_hydrate_neqsim, t_unit)
                results.append(("NeqSim CPA Limit Sıcaklığı (Önerilen)", self._format_float(t_neqsim_disp, 2), t_unit))
                results.append(("NeqSim CPA Riski", format_risk(self.hydrate.risk_neqsim), ""))

            results.append(("Hammerschmidt Riski", format_risk(self.hydrate.risk_hammerschmidt), ""))
            results.append(("Motiee Riski", format_risk(self.hydrate.risk_motiee), ""))
            results.append(("Towler-Mokhatab Riski", format_risk(self.hydrate.risk_towler_mokhatab), ""))
            results.append(("Hidrat Oluşum Riski (Ortalama)", format_risk(self.hydrate.risk_average), ""))

            if self.hydrate.water_content_mg_sm3 is not None:
                if unit_sys == UnitSystem.IMPERIAL:
                    wc_disp = self.hydrate.water_content_mg_sm3 / 16.01846337
                    wc_unit = "lb/MMscf"
                else:
                    wc_disp = self.hydrate.water_content_mg_sm3
                    wc_unit = "mg/Sm³"
                results.append(("Doygun Su İçeriği (Bukacek)", self._format_float(wc_disp, 2), wc_unit))
            if self.hydrate.water_dew_point_k is not None:
                wdp_disp = convert_temperature_from_K(self.hydrate.water_dew_point_k, t_unit)
                results.append(("Su Çiy Noktası (Bukacek)", self._format_float(wdp_disp, 2), t_unit))
            if self.hydrate.inhibitor_depression_k is not None:
                inh_disp = (
                    self.hydrate.inhibitor_depression_k * 1.8
                    if unit_sys == UnitSystem.IMPERIAL
                    else self.hydrate.inhibitor_depression_k
                )
                results.append(("İnhibitör Sıcaklık Düşümü (ΔT)", self._format_float(inh_disp, 2), t_unit))

            # Validity warnings for out-of-range empirical models
            for warning in self.hydrate.model_validity_warnings:
                results.append(("Geçerlilik Uyarısı", warning, ""))
        
        return results
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary format.
        
        Returns:
            Dictionary representation of all results
        """
        return self.model_dump()

    @staticmethod
    def _format_float(value: float, decimals: int) -> str:
        """Format finite floats and hide unavailable fallback-only properties."""
        if value is None or not math.isfinite(value):
            return "Hesaplanamadı"
        return f"{value:.{decimals}f}"
    
    model_config = {"frozen": False}
