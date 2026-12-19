"""
Thermodynamic calculator module.

Provides the core calculation engine using CoolProp, independent of UI.
"""

from typing import Any, Optional, Tuple, List, Dict
from functools import lru_cache
import logging
import math
import os
import time
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError

from natural_gas_main.config.settings import config
from natural_gas_main.core.exceptions import (
    BackendNotAvailableError,
    StateUpdateError,
    HeatingValueError,
    CalculationConvergenceError,
    ThermoCalculationError,
)
from natural_gas_main.models.gas_data import GasMixture
from natural_gas_main.core.validators import (
    validate_temperature,
    validate_pressure,
    validate_volume,
)
from natural_gas_main.models.calculation_result import (
    CalculationResult,
    ActualConditionResults,
    StandardConditionResults,
    HeatingValues,
    VolumeConversion,
    PhaseEnvelopeData,
    ZFactorComparison,
    HydrateResults
)
from natural_gas_main.models.heating_value_db import get_reference_heating_values
from natural_gas_main.models.z_factor import StandingKatzZFactor
from natural_gas_main.models.cubic_bips import apply_cubic_bips
from natural_gas_main.models.aga8_calculator import (
    AGA8_MAPPING,
    PYAGA8_AVAILABLE,
    calculate_aga8,
    estimate_gas_viscosity_cp,
    estimate_thermal_conductivity_w_mk,
    lee_gonzalez_eakin_viscosity_cp,
)
from natural_gas_main.models.iso6976 import (
    calculate_iso6976_full,
    calculate_iso6976_heating_values,
    is_iso6976_compatible,
)
from natural_gas_main.models.neqsim_calculator import (
    calculate_neqsim,
    NEQSIM_AVAILABLE,
    NEQSIM_AVAILABLE_BACKENDS,
    NEQSIM_EOS_REGISTRY,
    NEQSIM_GAS_MAPPING,
    get_neqsim_iso6976,
    get_neqsim_hydrate_temperature,
)

CP: Any = None
COOLPROP_AVAILABLE = False

try:
    import CoolProp.CoolProp as _cp
    CP = _cp
    COOLPROP_AVAILABLE = True
    CP.set_debug_level(0)
    logging.info("CoolProp başarıyla yüklendi")
except ImportError as e:
    logging.error(f"CoolProp içe aktarılamadı: {e}")
    CP = None


class ThermoCalculator:
    """
    Thermodynamic properties calculator.
    
    Handles all thermodynamic calculations using CoolProp library.
    Provides fallback mechanisms for different backends.
    """
    
    def __init__(self):
        """
        Initialize calculator.
        
        Raises:
            BackendNotAvailableError: If CoolProp is not installed
        """
        if not COOLPROP_AVAILABLE:
            raise BackendNotAvailableError("CoolProp")
        
        self.logger = logging.getLogger(__name__)
        self.z_factor_estimator = StandingKatzZFactor(CP)
        self._molar_mass_cache: Dict[str, float] = {}
        self._air_density_cache: Dict[Tuple[float, float], float] = {}
        self._phase_envelope_cache: Dict[Tuple[str, Tuple[float, ...], str, str], PhaseEnvelopeData] = {}

    def _air_density(self, pressure_pa: float, temperature_k: float) -> float:
        """Calculate dry air density using ISO 6976:2016 near 1 atm or CoolProp."""
        if not math.isfinite(temperature_k) or temperature_k <= 0:
            raise ThermoCalculationError(
                f"Hava yoğunluğu hesaplanamadı: geçersiz sıcaklık T={temperature_k}K"
            )
        if not math.isfinite(pressure_pa) or pressure_pa <= 0:
            raise ThermoCalculationError(
                f"Hava yoğunluğu hesaplanamadı: geçersiz basınç P={pressure_pa}Pa"
            )

        key = (round(pressure_pa, 4), round(temperature_k, 4))
        if key in self._air_density_cache:
            return self._air_density_cache[key]

        # Near atmospheric reference conditions (<= 200 kPa), align with ISO 6976:2016 dry air
        # (M_air = 28.96546 g/mol) to avoid CoolProp Air 0.038% SG offset.
        if pressure_pa <= 200_000.0 and 250.0 <= temperature_k <= 330.0:
            from natural_gas_main.models.iso6976 import _M_AIR, _P0_PA, _R_GAS, _SQRT_B_AIR, _interp_sqrt_b

            sqrt_b_air = _interp_sqrt_b(_SQRT_B_AIR, temperature_k)
            z_air = max(0.5, 1.0 - (pressure_pa / _P0_PA) * (sqrt_b_air ** 2))
            val_iso = (pressure_pa * (_M_AIR / 1000.0)) / (z_air * _R_GAS * temperature_k)
            if math.isfinite(val_iso) and val_iso > 0:
                if len(self._air_density_cache) >= 128:
                    self._air_density_cache.pop(next(iter(self._air_density_cache)))
                self._air_density_cache[key] = val_iso
                return val_iso

        try:
            val = CP.PropsSI('D', 'T', temperature_k, 'P', pressure_pa, 'Air')
            if val is not None and math.isfinite(val) and val > 0:
                if len(self._air_density_cache) >= 128:
                    self._air_density_cache.pop(next(iter(self._air_density_cache)))
                self._air_density_cache[key] = val
                return val
            self.logger.debug(
                f"CoolProp Air density returned invalid value ({val}); "
                f"using ideal gas fallback."
            )
        except Exception as e:
            self.logger.debug(f"CoolProp Air density failed ({e}); using ideal gas fallback.")
        return pressure_pa / (287.058 * temperature_k)

    def _get_molar_mass(self, component_name: str) -> float:
        """Get component molar mass with instance-level caching."""
        if component_name in self._molar_mass_cache:
            return self._molar_mass_cache[component_name]
        # Delegate to the process-wide LRU cache (single CoolProp query per fluid).
        m = get_cached_molar_mass(component_name)
        self._molar_mass_cache[component_name] = m
        return m
        
    def calculate_properties(
        self,
        mixture: GasMixture,
        temperature_k: float,
        pressure_pa: float,
        backend: str = "HEOS",
        volume_m3: Optional[float] = None,
        standard_T: float = config.T_STANDARD,
        standard_P: float = config.P_STANDARD,
        standard_name: Optional[str] = None
    ) -> CalculationResult:
        """
        Calculate thermodynamic properties for gas mixture.
        
        Args:
            mixture: Gas mixture definition
            temperature_k: Temperature in Kelvin
            pressure_pa: Pressure in Pascals
            backend: CoolProp backend (HEOS, SRK, PR)
            volume_m3: Optional volume in cubic meters for conversion
            standard_T: Reference standard temperature (K)
            standard_P: Reference standard pressure (Pa)
            standard_name: Optional name of the standard used
            
        Returns:
            Complete calculation results
            
        Raises:
            StateUpdateError: If state update fails
            Various exceptions from validation
        """
        # Validate mixture total + physical inputs early so that
        # NaN/inf/zero/negative T/P fail fast with a clear ValidationError
        # instead of a cryptic CoolProp StateUpdateError or ZeroDivisionError.
        mixture.validate_total()
        validate_temperature(temperature_k)
        validate_pressure(pressure_pa)
        if volume_m3 is not None:
            validate_volume(volume_m3)

        # Get backend to use
        backend = self._select_backend(mixture, backend)
        
        try:
            # Calculate properties
            result = self._calculate_with_backend(
                mixture,
                temperature_k,
                pressure_pa,
                volume_m3,
                backend,
                standard_T,
                standard_P,
                standard_name
            )
            
            return result
            
        except Exception as e:
            self.logger.error(f"Calculation failed with {backend}: {e}")
            raise
    
    def calculate_with_fallback(
        self,
        mixture: GasMixture,
        temperature_k: float,
        pressure_pa: float,
        preferred_backend: str = "HEOS",
        volume_m3: Optional[float] = None,
        standard_T: float = config.T_STANDARD,
        standard_P: float = config.P_STANDARD,
        standard_name: Optional[str] = None
    ) -> Tuple[CalculationResult, str]:
        """
        Calculate with automatic backend fallback.

        Tries backends in order: [preferred, SRK, PR]
        HEOS is skipped if mixture is incompatible.

        Args:
            mixture: Gas mixture
            temperature_k: Temperature (K)
            pressure_pa: Pressure (Pa)
            preferred_backend: Preferred backend to try first
            volume_m3: Optional volume (m³)
            standard_T: Reference standard temperature (K)
            standard_P: Reference standard pressure (Pa)
            
        Returns:
            Tuple of (result, backend_used) or (None, "")
        """
        # Validate total fractions + physical inputs once, before trying
        # any backend. ValidationError propagates directly (it is NOT treated
        # as a backend failure) so users get a clear message.
        mixture.validate_total()
        validate_temperature(temperature_k)
        validate_pressure(pressure_pa)
        if volume_m3 is not None:
            validate_volume(volume_m3)
        # Determine backend order
        backends = self._get_backend_order(mixture, preferred_backend)
        
        result = None
        used_backend = ""
        failures: List[str] = []
        neqsim_broken = False
        
        for backend in backends:
            if neqsim_broken and backend.startswith("neqsim-"):
                continue
            try:
                self.logger.info(f"Trying backend: {backend}")
                result = self._calculate_with_backend(
                    mixture,
                    temperature_k,
                    pressure_pa,
                    volume_m3,
                    backend,
                    standard_T,
                    standard_P,
                    standard_name
                )
                used_backend = backend
                self.logger.info(f"Successfully calculated with {backend}")
                break
                
            except Exception as e:
                # Broad safety net: backend failures surface as many types
                # (StateUpdateError, ValueError, but also ZeroDivisionError /
                # TypeError / KeyError / AttributeError from poisoned
                # intermediate values). Catching Exception (not BaseException)
                # keeps the fallback chain alive; the error is recorded and
                # surfaced via backend_fallback_info.
                failures.append(f"{backend}: {e}")
                self.logger.warning(f"Backend {backend} failed: {e}")
                if isinstance(e, BackendNotAvailableError) and backend.startswith("neqsim-"):
                    if "bulunamadı" in str(e) or "desteklemiyor" in str(e):
                        if not neqsim_broken:
                            neqsim_broken = True
                            self.logger.warning(
                                "NeqSim JVM/sınıf hatası — kalan NeqSim arka uçları atlanıyor."
                            )
                continue
        if result is None:
            result = self._calculate_z_only_fallback(
                mixture,
                temperature_k,
                pressure_pa,
                volume_m3,
                standard_T,
                standard_P,
                standard_name
            )
            if result is not None:
                used_backend = "Standing-Katz ANN10"
            else:
                raise ThermoCalculationError(
                    "Hesaplama tüm yöntemlerle (HEOS, SRK, PR, AGA8, ANN10) tamamlanamadı."
                )

        # Surface the fallback reason for transparent reporting (UI + reports).
        if result is not None and failures:
            result.backend_fallback_info = (
                "İstenen model başarısız olduğu için alternatif bir modelle "
                "hesaplandı. Başarısız girişimler: " + "; ".join(failures)
            )

        return result, used_backend
    
    def _select_backend(self, mixture: GasMixture, requested_backend: str) -> str:
        """
        Select appropriate backend based on mixture compatibility.
        
        Args:
            mixture: Gas mixture to check
            requested_backend: Backend requested
            
        Returns:
            Backend name to use
        """
        if requested_backend == "HEOS":
            incompatible = mixture.check_heos_compatibility()
            if incompatible:
                self.logger.warning(
                    f"HEOS incompatible gases: {incompatible}. "
                    "Consider using SRK or PR."
                )

        if self._is_neqsim_backend(requested_backend):
            if not NEQSIM_AVAILABLE:
                self.logger.warning(
                    f"NeqSim backend '{requested_backend}' is not available "
                    "(neqsim package not installed). Falling back."
                )

        return requested_backend
    
    @staticmethod
    def _is_neqsim_backend(backend: str) -> bool:
        """Check if a backend name is a NeqSim EOS."""
        return backend.startswith("neqsim-")

    @staticmethod
    def _has_non_aga8_components(mixture: GasMixture) -> bool:
        """Check if mixture contains positive-fraction components outside AGA8."""
        for gas in mixture.effective_components():
            coolprop_name = GasMixture._format_gas_name_for_coolprop(gas.name).lower()
            if coolprop_name not in AGA8_MAPPING:
                return True
        return False

    def _get_backend_order(self, mixture: GasMixture, preferred: str) -> List[str]:
        """
        Get prioritized list of backends to try.
        
        Args:
            mixture: Gas mixture
            preferred: Preferred backend
            
        Returns:
            Ordered list of backend names
        """
        if self._is_neqsim_backend(preferred) and not NEQSIM_AVAILABLE:
            backends = []
        else:
            backends = [preferred]

        is_neqsim_preferred = self._is_neqsim_backend(preferred) and NEQSIM_AVAILABLE

        heos_incompatible = mixture.check_heos_compatibility()
        if heos_incompatible and preferred == "HEOS":
            backends = []

        non_aga8 = self._has_non_aga8_components(mixture)
        if non_aga8:
            self.logger.info(
                "Non-AGA8 bileşenler tespit edildi, GERG-2008/AGA8-Detail atlanıyor."
            )
        if non_aga8 and preferred in ("GERG-2008", "AGA8-Detail"):
            backends = []

        if is_neqsim_preferred:
            # If NeqSim is preferred, fallback through other NeqSim EOS first,
            # then CoolProp/AGA8, then Z-only
            neqsim_fallbacks = [
                b for b in NEQSIM_AVAILABLE_BACKENDS
                if b != preferred
            ]
            legacy_fallbacks = ["GERG-2008", "AGA8-Detail", "HEOS", "SRK", "PR"]

            for fb in neqsim_fallbacks:
                if fb not in backends:
                    backends.append(fb)
            for fb in legacy_fallbacks:
                if fb == "HEOS" and heos_incompatible:
                    continue
                if fb in ("GERG-2008", "AGA8-Detail") and non_aga8:
                    continue
                if fb not in backends:
                    backends.append(fb)
        else:
            all_fallbacks = ["GERG-2008", "AGA8-Detail", "HEOS", "SRK", "PR"]
            for fb in all_fallbacks:
                if fb == "HEOS" and heos_incompatible:
                    continue
                if fb in ("GERG-2008", "AGA8-Detail") and non_aga8:
                    continue
                if fb not in backends:
                    backends.append(fb)

        return backends

    @staticmethod
    def _check_aga8_pt_validity(
        method: str,
        temperature_k: float,
        pressure_pa: float,
    ) -> tuple[bool, Optional[str]]:
        """Validate T/P against GERG-2008 and AGA8-Detail published envelopes."""
        if method == "GERG-2008":
            if not (90.0 <= temperature_k <= 450.0) or pressure_pa > 35e6:
                return (
                    False,
                    f"GERG-2008 standart aralığı dışında (90–450 K, ≤35 MPa; "
                    f"T={temperature_k:.1f} K, P={pressure_pa / 1e5:.1f} bar)",
                )
            return True, None
        if not (130.0 <= temperature_k <= 475.0) or pressure_pa > 280e6:
            return (
                False,
                f"AGA8-Detail geniş aralığı dışında (130–475 K, ≤280 MPa; "
                f"T={temperature_k:.1f} K, P={pressure_pa / 1e5:.1f} bar)",
            )
        if not (265.0 <= temperature_k <= 335.0) or pressure_pa > 12e6:
            return (
                True,
                "Normal AGA8-Detail boru hattı aralığı (265–335 K, ≤12 MPa) dışında; "
                "genişletilmiş bölgede çalışılıyor.",
            )
        return True, None

    @staticmethod
    def _is_point_inside_envelope(
        temperature_k: float,
        pressure_pa: float,
        envelope: Optional[PhaseEnvelopeData],
    ) -> bool:
        """Ray-casting check to test whether (T, P) lies inside a traced phase envelope."""
        if envelope is None or len(envelope.temperature_k) < 4 or len(envelope.pressure_pa) < 4:
            return False
        t_arr = envelope.temperature_k
        p_arr = envelope.pressure_pa
        n = min(len(t_arr), len(p_arr))
        if n < 4:
            return False
        if (
            temperature_k < min(t_arr)
            or temperature_k > max(t_arr)
            or pressure_pa < min(p_arr)
            or pressure_pa > max(p_arr)
        ):
            return False
        inside = False
        j = n - 1
        for i in range(n):
            ti, pi = t_arr[i], p_arr[i]
            tj, pj = t_arr[j], p_arr[j]
            if (pi > pressure_pa) != (pj > pressure_pa):
                denom = pj - pi
                if abs(denom) > 1e-12:
                    x_intersect = (tj - ti) * (pressure_pa - pi) / denom + ti
                    if temperature_k < x_intersect:
                        inside = not inside
            j = i
        return inside

    def _calculate_z_factor_comparison(
        self,
        mixture: GasMixture,
        temperature_k: float,
        pressure_pa: float,
        main_actual: Optional[ActualConditionResults] = None,
        main_backend: Optional[str] = None,
        standard_T: float = config.T_STANDARD,
        standard_P: float = config.P_STANDARD,
    ) -> List[ZFactorComparison]:
        """Return comprehensive Z-factor comparisons across all backends.

        Args:
            mixture: Gas mixture to evaluate.
            temperature_k: Temperature in Kelvin.
            pressure_pa: Pressure in Pascals.
            main_actual: ActualConditionResults from the primary calculation.
                          When provided the corresponding backend is not
                          recomputed.
            main_backend: Backend name that produced *main_actual*.

        Returns:
            List of ZFactorComparison entries for display.
        """
        comparisons = []

        # 1. Standing-Katz and DAK
        try:
            estimates = self.z_factor_estimator.estimates(mixture, temperature_k, pressure_pa)
            for est in estimates:
                comparisons.append(ZFactorComparison(
                    method=est.method,
                    z_factor=est.z_factor,
                    ppr=est.ppr,
                    tpr=est.tpr,
                    valid=est.valid,
                    warning=est.warning
                ))
        except Exception as e:
            self.logger.info(f"Standing-Katz/DAK Z comparison unavailable: {e}")

        # Helper to get pseudo criticals for valid flag
        try:
            pseudo = self.z_factor_estimator.pseudo_critical(mixture)
            ppr = pressure_pa / pseudo.pressure_pa
            tpr = temperature_k / pseudo.temperature_k
        except (ValueError, ZeroDivisionError, AttributeError):
            ppr, tpr = float('nan'), float('nan')
            self.logger.debug("Pseudo-critical properties could not be calculated")

        # 2.5 Add NeqSim backends for comparison (serial: JVM/JPype is not
        # thread-safe, so NeqSim is deliberately excluded from the pool below).
        if NEQSIM_AVAILABLE:
            for method in ["neqsim-gerg2008", "neqsim-srk", "neqsim-pr", "neqsim-srk-cpa"]:
                if self._is_neqsim_backend(main_backend or "") and method == main_backend:
                    if main_actual is not None:
                        dh, ds = None, None
                        try:
                            std_res, _ = calculate_neqsim(mixture, standard_T, standard_P, method)
                            dh = main_actual.enthalpy - std_res.enthalpy
                            ds = main_actual.entropy - std_res.entropy
                        except Exception:
                            pass
                        comparisons.append(ZFactorComparison(
                            method=method,
                            z_factor=main_actual.compressibility_factor,
                            density=main_actual.density,
                            molar_mass=main_actual.molar_mass,
                            enthalpy=main_actual.enthalpy,
                            entropy=main_actual.entropy,
                            delta_enthalpy=dh,
                            delta_entropy=ds,
                            reference_datum="NeqSim standart durum referansı",
                            cp=main_actual.cp,
                            cv=main_actual.cv,
                            ppr=ppr, tpr=tpr, valid=True, warning=None
                        ))
                    continue
                try:
                    res, _ = calculate_neqsim(mixture, temperature_k, pressure_pa, method)
                    dh, ds = None, None
                    try:
                        std_res, _ = calculate_neqsim(mixture, standard_T, standard_P, method)
                        dh = res.enthalpy - std_res.enthalpy
                        ds = res.entropy - std_res.entropy
                    except Exception:
                        pass
                    comparisons.append(ZFactorComparison(
                        method=method,
                        z_factor=res.compressibility_factor,
                        density=res.density,
                        molar_mass=res.molar_mass,
                        enthalpy=res.enthalpy,
                        entropy=res.entropy,
                        delta_enthalpy=dh,
                        delta_entropy=ds,
                        reference_datum="NeqSim standart durum referansı",
                        cp=res.cp,
                        cv=res.cv,
                        ppr=ppr, tpr=tpr, valid=True, warning=None
                    ))
                except Exception as e:
                    self.logger.info(f"NeqSim {method} comparison skipped (NeqSim/JVM may not be available): {e}")

        # 2.6 + 3. GERG-2008, AGA8-Detail, HEOS, SRK and PR run in parallel.
        # These backends are independent (CoolProp AbstractState / pyaga8
        # engines are thread-safe for separate instances), which speeds up the
        # comparison matrix without touching the non-thread-safe NeqSim bridge.
        def _build_aga8(method: str) -> Optional[ZFactorComparison]:
            if self._has_non_aga8_components(mixture):
                return None
            valid_aga8, warn_aga8 = self._check_aga8_pt_validity(method, temperature_k, pressure_pa)
            datum = "İdeal gaz @ 298.15 K (pyaga8)"
            if method == main_backend and main_actual is not None:
                a = main_actual
                dh, ds = None, None
                try:
                    std_res = calculate_aga8(mixture, standard_T, standard_P, method)
                    dh = a.enthalpy - std_res.enthalpy
                    ds = a.entropy - std_res.entropy
                except Exception:
                    pass
                return ZFactorComparison(
                    method=method,
                    z_factor=a.compressibility_factor,
                    density=a.density,
                    molar_mass=a.molar_mass,
                    enthalpy=a.enthalpy,
                    entropy=a.entropy,
                    delta_enthalpy=dh,
                    delta_entropy=ds,
                    reference_datum=datum,
                    cp=a.cp,
                    cv=a.cv,
                    ppr=ppr, tpr=tpr, valid=valid_aga8, warning=warn_aga8
                )
            try:
                res = calculate_aga8(mixture, temperature_k, pressure_pa, method)
                dh, ds = None, None
                try:
                    std_res = calculate_aga8(mixture, standard_T, standard_P, method)
                    dh = res.enthalpy - std_res.enthalpy
                    ds = res.entropy - std_res.entropy
                except Exception:
                    pass
                return ZFactorComparison(
                    method=method,
                    z_factor=res.compressibility_factor,
                    density=res.density,
                    molar_mass=res.molar_mass,
                    enthalpy=res.enthalpy,
                    entropy=res.entropy,
                    delta_enthalpy=dh,
                    delta_entropy=ds,
                    reference_datum=datum,
                    cp=res.cp,
                    cv=res.cv,
                    ppr=ppr, tpr=tpr, valid=valid_aga8, warning=warn_aga8
                )
            except Exception as e:
                self.logger.debug(f"AGA8 {method} comparison unavailable: {e}")
                return None

        def _build_coolprop(method: str) -> Optional[ZFactorComparison]:
            if method == "HEOS" and mixture.check_heos_compatibility():
                return None
            datum = f"CoolProp {method} akışkan referansı (NBP/IIR)"
            if method == main_backend and main_actual is not None:
                # Reuse already-computed values instead of a second state
                a = main_actual
                dh, ds = None, None
                try:
                    std_state = self._create_state(mixture, standard_T, standard_P, method)
                    dh = a.enthalpy - (std_state.hmass() / 1000.0)
                    ds = a.entropy - (std_state.smass() / 1000.0)
                except Exception:
                    pass
                return ZFactorComparison(
                    method=method,
                    z_factor=a.compressibility_factor,
                    density=a.density,
                    molar_mass=a.molar_mass,
                    enthalpy=a.enthalpy,
                    entropy=a.entropy,
                    delta_enthalpy=dh,
                    delta_entropy=ds,
                    reference_datum=datum,
                    cp=a.cp,
                    cv=a.cv,
                    ppr=ppr, tpr=tpr,
                    valid=(a.phase_warning is None),
                    warning=a.phase_warning,
                )
            try:
                state = self._create_state(mixture, temperature_k, pressure_pa, method)
                res = self._calculate_actual_conditions(state, mixture=mixture)
                dh, ds = None, None
                try:
                    std_state = self._create_state(mixture, standard_T, standard_P, method)
                    dh = res.enthalpy - (std_state.hmass() / 1000.0)
                    ds = res.entropy - (std_state.smass() / 1000.0)
                except Exception:
                    pass
                return ZFactorComparison(
                    method=method,
                    z_factor=res.compressibility_factor,
                    density=res.density,
                    molar_mass=res.molar_mass,
                    enthalpy=res.enthalpy,
                    entropy=res.entropy,
                    delta_enthalpy=dh,
                    delta_entropy=ds,
                    reference_datum=datum,
                    cp=res.cp,
                    cv=res.cv,
                    ppr=ppr, tpr=tpr,
                    valid=(res.phase_warning is None),
                    warning=res.phase_warning,
                )
            except Exception as e:
                self.logger.debug(f"{method} comparison skipped: {e}")
                return None

        parallel_methods = ["GERG-2008", "AGA8-Detail", "HEOS", "SRK", "PR"]
        by_method: Dict[str, ZFactorComparison] = {}
        max_workers = min(5, (os.cpu_count() or 4))
        z_timeout = config.Z_COMPARISON_TIMEOUT_S
        deadline = time.monotonic() + z_timeout
        executor = ThreadPoolExecutor(max_workers=max_workers)
        try:
            future_to_method: Dict[Future[Optional[ZFactorComparison]], str] = {}
            for method in parallel_methods:
                if method in ("GERG-2008", "AGA8-Detail"):
                    future_to_method[executor.submit(_build_aga8, method)] = method
                else:
                    future_to_method[executor.submit(_build_coolprop, method)] = method
            for future, method in future_to_method.items():
                remaining = max(0.0, deadline - time.monotonic())
                try:
                    comp = future.result(timeout=remaining)
                except FuturesTimeoutError:
                    self.logger.warning(
                        f"Z comparison backend '{method}' timed out "
                        f"after {z_timeout}s; skipping."
                    )
                    continue
                except Exception as e:
                    self.logger.debug(f"Z comparison backend '{method}' failed: {e}")
                    continue
                if comp is not None:
                    by_method[comp.method] = comp
        finally:
            executor.shutdown(wait=False, cancel_futures=True)
        for method in parallel_methods:
            if method in by_method:
                comparisons.append(by_method[method])

        return comparisons

    def _calculate_z_only_fallback(
        self,
        mixture: GasMixture,
        temperature_k: float,
        pressure_pa: float,
        volume_m3: Optional[float],
        standard_T: float,
        standard_P: float,
        standard_name: Optional[str]
    ) -> Optional[CalculationResult]:
        """
        Return a limited result when all CoolProp backends fail.

        Only Z, density, molar mass, SG and volume conversion are estimated.
        Enthalpy/entropy/Cp/Cv/phase information are intentionally left as NaN.
        """
        try:
            comparisons = self._calculate_z_factor_comparison(mixture, temperature_k, pressure_pa)
            ann10 = next(
                (
                    item for item in comparisons
                    if item.method == "Standing-Katz ANN10"
                    and item.valid
                    and item.z_factor is not None
                    and item.z_factor > 0
                ),
                None
            )
            if ann10 is None or ann10.z_factor is None:
                self.logger.warning("Standing-Katz ANN10 fallback unavailable or outside validity range")
                return None

            pseudo = self.z_factor_estimator.pseudo_critical(mixture)
            z_actual = float(ann10.z_factor)
            density = self._density_from_z(pressure_pa, temperature_k, pseudo.molar_mass_kg_mol, z_actual)

            # Standard conditions – only need ANN10 Z; skip full comparison
            std_estimates = self.z_factor_estimator.estimates(mixture, standard_T, standard_P)
            std_ann10 = next(
                (
                    item for item in std_estimates
                    if item.method == "Standing-Katz ANN10"
                    and item.valid
                    and item.z_factor is not None
                    and item.z_factor > 0
                ),
                None
            )
            z_std = float(std_ann10.z_factor) if (std_ann10 is not None and std_ann10.z_factor is not None) else 1.0
            rho_std = self._density_from_z(standard_P, standard_T, pseudo.molar_mass_kg_mol, z_std)

            rho_air = self._air_density(standard_P, standard_T)
            sg = rho_std / rho_air

            actual_results = ActualConditionResults(
                temperature=temperature_k,
                pressure=pressure_pa,
                density=density,
                molar_mass=pseudo.molar_mass_kg_mol,
                compressibility_factor=z_actual,
                internal_energy=math.nan,
                enthalpy=math.nan,
                entropy=math.nan,
                cp=math.nan,
                cv=math.nan,
                isentropic_exponent=None,
                speed_of_sound=None
            )
            standard_results = StandardConditionResults(
                density_std=rho_std,
                specific_gravity=sg,
                reference_temperature=standard_T,
                reference_pressure=standard_P,
                standard_name=standard_name
            )

            heating_results = None
            try:
                if is_iso6976_compatible(mixture, GasMixture._format_gas_name_for_coolprop):
                    iso_res = calculate_iso6976_full(
                        mixture,
                        GasMixture._format_gas_name_for_coolprop,
                        T_combustion_k=standard_T,
                        T_metering_k=standard_T,
                        P_metering_pa=standard_P,
                    )
                    if iso_res is not None and iso_res["hhv_mass"] > 0:
                        p_scf = 101559.77 if abs(standard_P - 101559.77) < 50.0 else 101325.0
                        iso_scf = calculate_iso6976_full(
                            mixture,
                            GasMixture._format_gas_name_for_coolprop,
                            T_combustion_k=288.7055556,
                            T_metering_k=288.7055556,
                            P_metering_pa=p_scf,
                        )
                        scf_btu = (
                            iso_scf["hhv_vol"] * config.MMBTU_PER_MJ / config.M3_TO_SCF * 1e6
                            if iso_scf is not None
                            else None
                        )
                        heating_results = self._package_heating_values(
                            iso_res["hhv_mass"],
                            iso_res["lhv_mass"],
                            iso_res["density_real"],
                            iso_res["relative_density"],
                            "ISO 6976:2016",
                            T_ref=standard_T,
                            P_ref=standard_P,
                            hhv_btu_scf_override=scf_btu,
                        )
                if heating_results is None:
                    hhv_mass, lhv_mass, missing = self._calculate_heating_values_reference(mixture)
                    heating_results = self._package_heating_values(
                        hhv_mass,
                        lhv_mass,
                        rho_std,
                        sg,
                        "Referans veri tabanı",
                        missing=missing,
                        T_ref=standard_T,
                        P_ref=standard_P,
                    )
            except Exception as e:
                self.logger.info(f"Heating values unavailable in Z-only fallback: {e}")

            volume_results = None
            if volume_m3 is not None:
                mass = density * volume_m3
                volume_results = VolumeConversion(
                    actual_volume=volume_m3,
                    mass=mass,
                    standard_volume=mass / rho_std,
                    normal_volume=None,
                    normal_volume_error="Z-only fallback normal hacim hesaplamaz"
                )

            hydrate_results = self._calculate_hydrate_formation(
                temperature_k,
                pressure_pa,
                sg
            )

            return CalculationResult(
                backend_used="Standing-Katz ANN10 (Z-only fallback)",
                actual=actual_results,
                standard=standard_results,
                heating=heating_results,
                volume_conversion=volume_results,
                phase_envelope=None,
                z_factor_comparison=comparisons,
                z_fallback_warning=(
                    "CoolProp HEOS/SRK/PR başarısız oldu; yalnızca Standing-Katz ANN10 "
                    "ile Z ve yoğunluk tahmini yapıldı. Entalpi, entropi, Cp/Cv ve faz "
                    "bilgileri bu fallbackte hesaplanmaz."
                ),
                hydrate=hydrate_results
            )
        except Exception as e:
            self.logger.warning(f"Standing-Katz ANN10 fallback failed: {e}")
            return None

    @staticmethod
    def _density_from_z(pressure_pa: float, temperature_k: float, molar_mass: float, z_factor: float) -> float:
        if not math.isfinite(temperature_k) or temperature_k <= 0:
            raise ThermoCalculationError(
                f"Yoğunluk hesaplanamadı: geçersiz sıcaklık T={temperature_k}K"
            )
        if not math.isfinite(z_factor) or z_factor <= 0:
            raise ThermoCalculationError(
                f"Yoğunluk hesaplanamadı: geçersiz Z faktörü Z={z_factor}"
            )
        if not math.isfinite(molar_mass) or molar_mass <= 0:
            raise ThermoCalculationError(
                f"Yoğunluk hesaplanamadı: geçersiz molar kütle M={molar_mass}"
            )
        return pressure_pa * molar_mass / (z_factor * 8.314462618 * temperature_k)
    
    def _calculate_with_backend(
        self,
        mixture: GasMixture,
        temperature_k: float,
        pressure_pa: float,
        volume_m3: Optional[float],
        backend: str,
        standard_T: float = config.T_STANDARD,
        standard_P: float = config.P_STANDARD,
        standard_name: Optional[str] = None
    ) -> CalculationResult:
        """Perform calculation with specific backend and package results."""

        if self._is_neqsim_backend(backend):
            return self._compute_neqsim(
                mixture, temperature_k, pressure_pa, volume_m3, backend,
                standard_T, standard_P, standard_name
            )
        elif backend in ["GERG-2008", "AGA8-Detail"]:
            actual_results, standard_results, phase_envelope = self._compute_aga8(
                mixture, temperature_k, pressure_pa, backend,
                standard_T, standard_P, standard_name
            )
        else:
            actual_results, standard_results, phase_envelope = self._compute_coolprop(
                mixture, temperature_k, pressure_pa, backend,
                standard_T, standard_P, standard_name
            )

        return self._finalize_result(
            mixture, actual_results, standard_results, phase_envelope,
            temperature_k, pressure_pa, volume_m3, backend,
            standard_T, standard_P
        )

    def _compute_aga8(
        self, mixture, temperature_k, pressure_pa, backend,
        standard_T, standard_P, standard_name
    ):
        """Actual + standard results using GERG-2008 / AGA8-Detail."""
        actual_results = calculate_aga8(mixture, temperature_k, pressure_pa, backend)
        standard_results = StandardConditionResults(
            density_std=None,
            specific_gravity=None,
            reference_temperature=standard_T, reference_pressure=standard_P,
            standard_name=standard_name
        )
        try:
            std_res = calculate_aga8(mixture, standard_T, standard_P, backend)
            standard_results.density_std = std_res.density
            rho_air = self._air_density(standard_P, standard_T)
            standard_results.specific_gravity = std_res.density / rho_air
        except Exception as e:
            self.logger.warning(f"Standard condition calculation failed with {backend}: {e}")

        phase_envelope = None
        try:
            if not mixture.check_heos_compatibility():
                pe_backend = "HEOS"
            else:
                pe_backend = "SRK"
            state = self._create_state(mixture, temperature_k, pressure_pa, pe_backend)
            phase_envelope = self._calculate_phase_envelope(state, pe_backend, mixture=mixture)
        except Exception as e:
            self.logger.debug(f"Phase envelope skipped: {e}")

        if (
            actual_results.phase_warning is None
            and phase_envelope is not None
            and self._is_point_inside_envelope(temperature_k, pressure_pa, phase_envelope)
        ):
            actual_results.phase_name = "twophase_warning"
            actual_results.has_liquid_hc_phase = True
            actual_results.phase_warning = (
                f"Çalışma noktası faz zarfı ({phase_envelope.eos_used or backend}) içinde yer alıyor; "
                f"tek-fazlı {backend} çözümü metastabil olabilir."
            )

        return actual_results, standard_results, phase_envelope

    def _compute_coolprop(
        self, mixture, temperature_k, pressure_pa, backend,
        standard_T, standard_P, standard_name
    ):
        """Actual + standard + phase results using CoolProp HEOS/SRK/PR."""
        state = self._create_state(mixture, temperature_k, pressure_pa, backend)
        actual_results = self._calculate_actual_conditions(state, mixture=mixture)
        standard_results = self._calculate_standard_conditions(
            mixture, backend, standard_T, standard_P, standard_name
        )
        phase_envelope = self._calculate_phase_envelope(state, backend, mixture=mixture)
        if (
            actual_results.phase_warning is None
            and phase_envelope is not None
            and self._is_point_inside_envelope(temperature_k, pressure_pa, phase_envelope)
        ):
            actual_results.phase_name = "twophase_warning"
            actual_results.has_liquid_hc_phase = True
            actual_results.phase_warning = (
                f"Çalışma noktası faz zarfı ({phase_envelope.eos_used or backend}) içinde yer alıyor; "
                f"tek-fazlı {backend} çözümü metastabil olabilir."
            )
        return actual_results, standard_results, phase_envelope

    def _compute_neqsim(
        self, mixture, temperature_k, pressure_pa, volume_m3,
        backend, standard_T, standard_P, standard_name
    ):
        """Full calculation using NeqSim backend (actual + standard + transport)."""
        if not NEQSIM_AVAILABLE:
            raise BackendNotAvailableError(backend)

        actual_results, transport = calculate_neqsim(
            mixture, temperature_k, pressure_pa, backend
        )

        standard_results = StandardConditionResults(
            density_std=None,
            specific_gravity=None,
            reference_temperature=standard_T,
            reference_pressure=standard_P,
            standard_name=standard_name
        )

        try:
            std_actual, _ = calculate_neqsim(mixture, standard_T, standard_P, backend)
            standard_results.density_std = std_actual.density
            rho_air = self._air_density(standard_P, standard_T)
            standard_results.specific_gravity = std_actual.density / rho_air
        except Exception as e:
            self.logger.warning(f"NeqSim standard condition failed with {backend}: {e}")

        result = self._finalize_result(
            mixture, actual_results, standard_results, None,
            temperature_k, pressure_pa, volume_m3, backend,
            standard_T, standard_P
        )

        result.transport = transport

        return result

    def _finalize_result(
        self, mixture, actual_results, standard_results, phase_envelope,
        temperature_k, pressure_pa, volume_m3, backend,
        standard_T, standard_P
    ):
        """Common post-processing: heating, volume, Z-comparison, packaging."""
        rho_std = standard_results.density_std
        sg = standard_results.specific_gravity

        if rho_std is None or sg is None:
            self.logger.warning(
                "Standard condition calculation failed; heating values and "
                "volume conversion will be limited."
            )

        heating_results = self._calculate_heating_values(
            mixture, rho_std, sg, backend, standard_T, standard_P
        )
        volume_results = None
        if volume_m3 is not None and rho_std is not None and rho_std > 0:
            volume_results = self._calculate_volume_conversion(
                volume_m3,
                actual_results.density,
                rho_std,
                mixture,
                backend,
                standard_T=standard_T,
                standard_P=standard_P,
            )
        hydrate_results = self._calculate_hydrate_formation(
            temperature_k, pressure_pa, sg, mixture, backend
        )
        result = CalculationResult(
            backend_used=backend,
            actual=actual_results,
            standard=standard_results,
            heating=heating_results,
            volume_conversion=volume_results,
            phase_envelope=phase_envelope,
            hydrate=hydrate_results
        )
        result.z_factor_comparison = self._calculate_z_factor_comparison(
            mixture, temperature_k, pressure_pa,
            main_actual=actual_results, main_backend=backend,
            standard_T=standard_T, standard_P=standard_P,
        )
        return result

    def _calculate_hydrate_formation(
        self,
        temperature_k: float,
        pressure_pa: float,
        specific_gravity: Optional[float],
        mixture: Optional[GasMixture] = None,
        backend: Optional[str] = None,
    ) -> Optional[HydrateResults]:
        """Calculate gas hydrate formation temperature.

        Args:
            temperature_k: Operating temperature in Kelvin
            pressure_pa: Operating pressure in Pascals
            specific_gravity: Gas specific gravity (dimensionless)
            mixture: Gas mixture (for NeqSim CPA-based calculation)
            backend: Backend used (to check if NeqSim available)

        Returns:
            HydrateResults object or None if calculation fails
        """
        try:
            if specific_gravity is None or pressure_pa <= 0 or specific_gravity <= 0:
                self.logger.warning(
                    f"Hydrate calculation skipped due to invalid inputs: "
                    f"pressure={pressure_pa} Pa, specific_gravity={specific_gravity}"
                )
                return None

            # Convert pressure from Pa to psia
            # 1 psi = 6894.757 Pa
            p_psia = pressure_pa / 6894.757
            if p_psia <= 0:
                return None

            # Calculate temperatures in Fahrenheit
            # 1. Hammerschmidt (1934): T(°F) = 8.9 * P(psia)^0.285
            t_f_hammerschmidt = 8.9 * (p_psia ** 0.285)

            # 2. Motiee (1991)
            log_p = math.log10(p_psia)
            t_f_motiee = (
                -238.24469
                + 78.99667 * log_p
                - 5.352544 * (log_p ** 2)
                + 349.473877 * specific_gravity
                - 150.854675 * (specific_gravity ** 2)
                - 27.604065 * log_p * specific_gravity
            )

            # 3. Towler & Mokhatab (2005)
            ln_p = math.log(p_psia)
            ln_gamma = math.log(specific_gravity)
            t_f_towler_mokhatab = (
                13.47 * ln_p
                + 34.27 * ln_gamma
                - 1.675 * ln_gamma * ln_p
                - 20.35
            )

            # Convert predicted temperatures to Kelvin
            t_k_hammerschmidt = (t_f_hammerschmidt - 32) * 5 / 9 + 273.15
            t_k_motiee = (t_f_motiee - 32) * 5 / 9 + 273.15
            t_k_towler_mokhatab = (t_f_towler_mokhatab - 32) * 5 / 9 + 273.15

            # 4. NeqSim CPA-based hydrate (if available)
            t_k_neqsim = None
            if NEQSIM_AVAILABLE and mixture is not None:
                try:
                    t_k_neqsim = get_neqsim_hydrate_temperature(mixture, temperature_k, pressure_pa)
                except Exception as e:
                    self.logger.debug(f"NeqSim hydrate calculation failed: {e}")

            # Empirical model validity ranges (SG, max pressure in psia).
            # Out-of-range models are excluded from the average to avoid
            # corrupting the result with a large extrapolation error.
            model_ranges = {
                "Hammerschmidt": (0.55, 0.70, 1500.0),
                "Motiee": (0.55, 0.90, 1500.0),
                "Towler-Mokhatab": (0.60, 1.00, 1500.0),
            }
            model_temps = {
                "Hammerschmidt": t_k_hammerschmidt,
                "Motiee": t_k_motiee,
                "Towler-Mokhatab": t_k_towler_mokhatab,
            }
            validity_warnings = []
            valid_temps = []
            for model_name, sg_limits in model_ranges.items():
                sg_min, sg_max, p_max_psia = sg_limits
                reasons = []
                if not (sg_min <= specific_gravity <= sg_max):
                    reasons.append(
                        f"SG={specific_gravity:.3f} ({sg_min}-{sg_max} aralığı dışında)"
                    )
                if p_psia < 14.7:
                    reasons.append(f"P={p_psia:.1f} psia (< 14.7 psia)")
                if p_psia > p_max_psia:
                    reasons.append(f"P={p_psia:.0f} psia (> {p_max_psia:.0f} psia)")
                if reasons:
                    validity_warnings.append(
                        f"{model_name} modeli geçerlilik dışı "
                        f"({'; '.join(reasons)}); ortalamadan çıkarıldı."
                    )
                else:
                    valid_temps.append(model_temps[model_name])

            # Average of the valid empirical models only
            if not valid_temps:
                validity_warnings.append(
                    "Hiçbir ampirik model geçerlilik aralığında değil; "
                    "tüm modellerin ortalaması gösterilir."
                )
                valid_temps = list(model_temps.values())
            t_k_average = sum(valid_temps) / len(valid_temps)

            # Composition-aware warnings, Bukacek water dew point, and Hammerschmidt inhibitor depression
            water_content_mg_sm3: Optional[float] = None
            water_dew_point_k: Optional[float] = None
            inhibitor_depression_k: Optional[float] = None

            def _bukacek_mg_sm3(t_val_k: float, p_val_psia: float) -> float:
                t_c = t_val_k - 273.15
                if t_c >= 0.0:
                    p_sat_pa = 611.21 * math.exp((18.678 - t_c / 234.5) * (t_c / (257.14 + t_c)))
                else:
                    p_sat_pa = 611.15 * math.exp((23.036 - t_c / 333.7) * (t_c / (279.82 + t_c)))
                p_sat_psia = p_sat_pa / 6894.757293168
                a_term = 47484.0 * p_sat_psia
                t_rankine = t_val_k * 1.8
                b_term = 10.0 ** (-3083.87 / t_rankine + 6.69449)
                w_lb_mmscf = a_term / max(p_val_psia, 1e-6) + b_term
                return w_lb_mmscf * 16.01846337

            wc_sat = _bukacek_mg_sm3(temperature_k, p_psia)
            if math.isfinite(wc_sat) and wc_sat >= 0:
                water_content_mg_sm3 = wc_sat

            if mixture is not None:
                try:
                    moles = mixture.to_molar_fractions()
                    by_cp: Dict[str, float] = {}
                    for raw_name, frac in moles.items():
                        cp_n = mixture._format_gas_name_for_coolprop(raw_name).lower()
                        by_cp[cp_n] = by_cp.get(cp_n, 0.0) + frac

                    y_h2s = by_cp.get("hydrogensulfide", 0.0)
                    y_co2 = by_cp.get("carbondioxide", 0.0)
                    y_n2 = by_cp.get("nitrogen", 0.0)
                    y_h2 = by_cp.get("hydrogen", 0.0)
                    y_h2o = by_cp.get("water", 0.0)

                    if y_h2s > 0.01:
                        validity_warnings.append(
                            f"Bileşim uyarısı: % {y_h2s * 100:.1f} H₂S içeriği nedeniyle "
                            "ampirik hidrat sıcaklığı gerçek değerin 8–12 K altında kalabilir."
                        )
                    if y_co2 > 0.05:
                        validity_warnings.append(
                            f"Bileşim uyarısı: % {y_co2 * 100:.1f} CO₂ içeriği SG bazlı ampirik "
                            "hidrat modellerinin hassasiyetini azaltır."
                        )
                    if y_n2 > 0.10 or y_h2 > 0.05:
                        validity_warnings.append(
                            "Bileşim uyarısı: Yüksek inert/H₂ (N₂ > %10 veya H₂ > %5) içeriğinde "
                            "SG bazlı ampirik hidrat modelleri sıcaklığı yüksek tahmin edebilir."
                        )

                    if y_h2o > 0.0:
                        # Actual water mass concentration at 15 °C, 1 atm (v_id = 0.0236445 Sm³/mol)
                        w_act_mg_sm3 = y_h2o * (18.01528 / 0.0236445) * 1000.0
                        lo_k, hi_k = 180.0, 480.0
                        w_lo = _bukacek_mg_sm3(lo_k, p_psia)
                        w_hi = _bukacek_mg_sm3(hi_k, p_psia)
                        if w_act_mg_sm3 <= w_lo:
                            water_dew_point_k = lo_k
                        elif w_act_mg_sm3 >= w_hi:
                            water_dew_point_k = hi_k
                        else:
                            for _ in range(50):
                                mid_k = 0.5 * (lo_k + hi_k)
                                if _bukacek_mg_sm3(mid_k, p_psia) < w_act_mg_sm3:
                                    lo_k = mid_k
                                else:
                                    hi_k = mid_k
                            water_dew_point_k = 0.5 * (lo_k + hi_k)

                        # Hammerschmidt inhibitor depression (MeOH/MEG/TEG in aqueous phase)
                        inh_specs = {
                            "methanol": (2335.0, 32.042),
                            "meg": (2700.0, 62.068),
                            "teg": (5400.0, 150.174),
                        }
                        m_water = y_h2o * 18.01528
                        m_inh_total = 0.0
                        km_num = 0.0
                        for inh_key, (k_h, mw_h) in inh_specs.items():
                            y_inh = by_cp.get(inh_key, 0.0)
                            if y_inh > 0:
                                m_i = y_inh * mw_h
                                m_inh_total += m_i
                                km_num += m_i * (k_h / mw_h)
                        if m_inh_total > 0 and (m_water + m_inh_total) > 0:
                            w_pct = min(50.0, (m_inh_total / (m_water + m_inh_total)) * 100.0)
                            km_eff = km_num / m_inh_total
                            dt_f = km_eff * w_pct / max(100.0 - w_pct, 1e-6)
                            inhibitor_depression_k = dt_f * 5.0 / 9.0
                except Exception as e:
                    self.logger.debug(f"Hydrate composition/water analysis skipped: {e}")

            # NeqSim CPA result shown separately (recommended)
            neqsim_result: Optional[float] = None
            neqsim_risk: Optional[bool] = None
            if t_k_neqsim is not None and not math.isnan(t_k_neqsim):
                neqsim_result = t_k_neqsim
                neqsim_risk = temperature_k <= t_k_neqsim

            # Hydrate formation risk assessment
            risk_hammerschmidt = temperature_k <= t_k_hammerschmidt
            risk_motiee = temperature_k <= t_k_motiee
            risk_towler_mokhatab = temperature_k <= t_k_towler_mokhatab
            risk_average = temperature_k <= t_k_average

            return HydrateResults(
                specific_gravity=specific_gravity,
                operating_temperature=temperature_k,
                operating_pressure=pressure_pa,
                t_hydrate_hammerschmidt=t_k_hammerschmidt,
                t_hydrate_motiee=t_k_motiee,
                t_hydrate_towler_mokhatab=t_k_towler_mokhatab,
                t_hydrate_average=t_k_average,
                t_hydrate_neqsim=neqsim_result,
                risk_neqsim=neqsim_risk,
                risk_hammerschmidt=risk_hammerschmidt,
                risk_motiee=risk_motiee,
                risk_towler_mokhatab=risk_towler_mokhatab,
                risk_average=risk_average,
                model_validity_warnings=validity_warnings,
                water_content_mg_sm3=water_content_mg_sm3,
                water_dew_point_k=water_dew_point_k,
                inhibitor_depression_k=inhibitor_depression_k,
            )
        except Exception as e:
            self.logger.error(f"Error calculating hydrate formation: {e}")
            return None
    def _create_state(
        self,
        mixture: GasMixture,
        temperature_k: float,
        pressure_pa: float,
        backend: str
    ) -> Any:
        """
        Create and update CoolProp state.
        
        Args:
            mixture: Gas mixture
            temperature_k: Temperature (K)
            pressure_pa: Pressure (Pa)
            backend: Backend name
            
        Returns:
            Updated CoolProp AbstractState
            
        Raises:
            StateUpdateError: If state creation/update fails
        """
        try:
            # Create state
            mixture_string = mixture.to_coolprop_string()
            self.logger.debug(f"Creating state: {backend}, {mixture_string}")
            
            state = CP.AbstractState(backend, mixture_string)

            # Apply standard binary interaction parameters (k_ij) for cubic EOS
            if backend in ("SRK", "PR"):
                cp_names = [
                    mixture._format_gas_name_for_coolprop(c.name)
                    for c in mixture.effective_components()
                ]
                apply_cubic_bips(state, cp_names, backend)

            # Set fractions
            fractions = mixture.get_decimal_fractions()
            if mixture.fraction_type == 'molar':
                state.set_mole_fractions(fractions)
            else:
                state.set_mass_fractions(fractions)
            
            # Update state
            state.update(CP.PT_INPUTS, pressure_pa, temperature_k)
            
            return state
            
        except Exception as e:
            raise StateUpdateError(backend, temperature_k, pressure_pa, e)
            
    def _calculate_phase_envelope(
        self,
        state: Any,
        backend: str,
        mixture: Optional[GasMixture] = None
    ) -> Optional[PhaseEnvelopeData]:
        """
        Calculate phase envelope for the gas mixture.
        Uses cached result when the same mixture and backend was previously computed.
        """
        cache_key = None
        if mixture is not None:
            try:
                cache_key = (
                    mixture.to_coolprop_string(),
                    tuple(round(f, 6) for f in mixture.get_decimal_fractions()),
                    mixture.fraction_type,
                    backend
                )
                if cache_key in self._phase_envelope_cache:
                    self.logger.debug(f"Phase envelope cache hit for {backend}")
                    return self._phase_envelope_cache[cache_key]
            except Exception:
                cache_key = None

        try:
            self.logger.debug(f"Attempting phase envelope calculation with {backend}")

            # Isolate the blocking C++ call with a timeout so a hung envelope
            # cannot freeze the whole calculation; on timeout the main
            # thermodynamic results are still returned (envelope=None).
            def _build_blocking():
                # Try to build the phase envelope. Sometimes this fails for heavy mixtures.
                state.build_phase_envelope("")
                return state.get_phase_envelope_data()

            pe_timeout = config.PHASE_ENVELOPE_TIMEOUT_S
            pe_executor = ThreadPoolExecutor(max_workers=1)
            try:
                try:
                    pe_data = pe_executor.submit(_build_blocking).result(
                        timeout=pe_timeout
                    )
                except FuturesTimeoutError:
                    self.logger.warning(
                        f"Phase envelope timed out after {pe_timeout}s "
                        f"with {backend}; continuing without envelope."
                    )
                    return None
            finally:
                pe_executor.shutdown(wait=False, cancel_futures=True)

            # Extract finite, physical phase-envelope coordinates without artificial lobe splitting
            raw_T = list(pe_data.T)
            raw_P = list(pe_data.p)
            valid_pairs = [
                (t, p)
                for t, p in zip(raw_T, raw_P)
                if math.isfinite(t) and math.isfinite(p) and t > 0 and p > 0
            ]
            if not valid_pairs:
                return None

            T_array = [t for t, _ in valid_pairs]
            P_array = [p for _, p in valid_pairs]

            i_tmax = getattr(pe_data, "iTsat_max", -1)
            if (
                isinstance(i_tmax, int)
                and 0 <= i_tmax < len(raw_T)
                and math.isfinite(raw_T[i_tmax])
                and raw_T[i_tmax] > 0
            ):
                cricondentherm_t = raw_T[i_tmax]
            else:
                cricondentherm_t = max(T_array)

            i_pmax = getattr(pe_data, "ipsat_max", -1)
            if (
                isinstance(i_pmax, int)
                and 0 <= i_pmax < len(raw_P)
                and i_pmax < len(raw_T)
                and math.isfinite(raw_P[i_pmax])
                and math.isfinite(raw_T[i_pmax])
                and raw_P[i_pmax] > 0
                and raw_T[i_pmax] > 0
            ):
                cricondenbar_p = raw_P[i_pmax]
                cricondenbar_t = raw_T[i_pmax]
            else:
                max_p_idx = P_array.index(max(P_array))
                cricondenbar_p = P_array[max_p_idx]
                cricondenbar_t = T_array[max_p_idx]

            # Extract positive-pressure critical point (avoid spurious multi-root exception)
            critical_t: Optional[float] = None
            critical_p: Optional[float] = None
            try:
                pts = state.all_critical_points()
                positive_pts = [
                    pt for pt in pts
                    if math.isfinite(pt.T) and math.isfinite(pt.p) and pt.T > 0 and pt.p > 0
                ]
                if positive_pts:
                    stable_pts = [pt for pt in positive_pts if getattr(pt, "stable", False)]
                    chosen = stable_pts[0] if stable_pts else positive_pts[0]
                    critical_t = float(chosen.T)
                    critical_p = float(chosen.p)
            except Exception as e:
                self.logger.debug(f"all_critical_points failed: {e}")

            if critical_t is None or critical_p is None:
                try:
                    t_c = state.keyed_output(CP.iT_critical)
                    p_c = state.keyed_output(CP.iP_critical)
                    if math.isfinite(t_c) and math.isfinite(p_c) and t_c > 0 and p_c > 0:
                        critical_t = t_c
                        critical_p = p_c
                except Exception as e:
                    self.logger.debug(f"Critical point extraction failed: {e}")

            envelope_result = PhaseEnvelopeData(
                temperature_k=T_array,
                pressure_pa=P_array,
                cricondentherm_t=cricondentherm_t,
                cricondenbar_p=cricondenbar_p,
                cricondenbar_t=cricondenbar_t,
                critical_t=critical_t,
                critical_p=critical_p,
                eos_used=backend,
            )

            if cache_key is not None:
                if len(self._phase_envelope_cache) >= 32:
                    self._phase_envelope_cache.pop(next(iter(self._phase_envelope_cache)))
                self._phase_envelope_cache[cache_key] = envelope_result

            return envelope_result
        except Exception as e:
            self.logger.info(
                f"Phase envelope unavailable with {backend}; main thermodynamic results are still valid. "
                f"Reason: {e}"
            )
            return None
    
    def _calculate_actual_conditions(
        self,
        state: 'CP.AbstractState',
        mixture: Optional[GasMixture] = None,
    ) -> ActualConditionResults:
        """
        Calculate properties at actual operating conditions.
        
        Args:
            state: CoolProp state at operating conditions
            
        Returns:
            Actual condition results
        """
        # Inspect CoolProp phase and vapor quality before reading derived properties
        phase_name: Optional[str] = None
        vapor_quality: Optional[float] = None
        phase_warning: Optional[str] = None
        has_liquid_hc: Optional[bool] = None
        is_twophase = False
        try:
            phase_idx = state.phase()
            phase_map = {
                CP.iphase_liquid: "liquid",
                CP.iphase_supercritical: "supercritical",
                CP.iphase_supercritical_gas: "supercritical_gas",
                CP.iphase_supercritical_liquid: "supercritical_liquid",
                CP.iphase_critical_point: "critical_point",
                CP.iphase_gas: "gas",
                CP.iphase_twophase: "twophase",
            }
            phase_name = phase_map.get(phase_idx)
            q_raw = state.Q()
            if phase_idx == CP.iphase_twophase or (math.isfinite(q_raw) and 0.0 <= q_raw <= 1.0):
                is_twophase = True
                phase_name = "twophase"
                vapor_quality = float(q_raw) if math.isfinite(q_raw) and 0.0 <= q_raw <= 1.0 else None
                has_liquid_hc = True
                q_txt = f" (Q={vapor_quality:.3f})" if vapor_quality is not None else ""
                phase_warning = (
                    f"İki fazlı bölge tespit edildi{q_txt}; tek-faz ısı kapasitesi, "
                    "ses hızı ve izentropik üs değerleri güvenilir değildir."
                )
        except Exception as e:
            self.logger.debug(f"Phase inspection unavailable: {e}")

        # Basic properties
        density = state.rhomass()
        molar_mass = state.molar_mass()
        z_factor = state.compressibility_factor()
        
        # Thermodynamic properties (convert J to kJ)
        u = state.umass() / 1000.0  # kJ/kg
        h = state.hmass() / 1000.0  # kJ/kg
        s = state.smass() / 1000.0  # kJ/(kg·K)
        cp = state.cpmass() / 1000.0  # kJ/(kg·K)
        cv = state.cvmass() / 1000.0  # kJ/(kg·K)

        speed_sound = None
        if not is_twophase:
            try:
                ss_val = state.speed_sound()
                if ss_val is not None and math.isfinite(ss_val) and ss_val > 0:
                    speed_sound = ss_val
            except Exception as e:
                self.logger.warning(f"Speed of sound calculation failed: {e}")

        # Real-gas isentropic exponent: kappa = (rho / P) * a^2
        # Only valid for physical single-phase states (cp > 0 and cv > 1e-10).
        k = None
        if (
            not is_twophase
            and math.isfinite(cp)
            and math.isfinite(cv)
            and cp > 0
            and cv > 1e-10
        ):
            p_actual = state.p()
            if speed_sound is not None and density > 0 and p_actual > 0:
                k_real = (density / p_actual) * (speed_sound ** 2)
                if math.isfinite(k_real) and k_real > 0:
                    k = k_real
            if k is None:
                k = cp / cv

        # Transport properties (CoolProp supports these for many pure fluids & mixtures)
        viscosity = None
        try:
            viscosity = state.viscosity() / 0.001  # Pa·s → cP
        except Exception as e:
            self.logger.debug(f"CoolProp viscosity unavailable: {e}")
        if viscosity is None or not math.isfinite(viscosity):
            viscosity = estimate_gas_viscosity_cp(
                mixture, state.T(), state.p(), density, molar_mass
            )

        thermal_conductivity = None
        try:
            thermal_conductivity = state.conductivity()  # W/m·K
        except Exception as e:
            self.logger.debug(f"CoolProp thermal conductivity unavailable: {e}")
        if thermal_conductivity is None or not math.isfinite(thermal_conductivity):
            thermal_conductivity = estimate_thermal_conductivity_w_mk(
                mixture,
                state.T(),
                state.p(),
                density,
                molar_mass,
                cp,
                cv,
                viscosity,
            )

        joule_thomson = None
        try:
            joule_thomson = state.joule_thomson_coefficient()  # K/Pa
        except Exception as e:
            self.logger.debug(f"CoolProp Joule-Thomson coefficient unavailable: {e}")
        if joule_thomson is None or not math.isfinite(joule_thomson):
            try:
                jt_deriv = state.first_partial_deriv(CP.iT, CP.iP, CP.iHmass)
                if math.isfinite(jt_deriv):
                    joule_thomson = jt_deriv
            except Exception as e:
                self.logger.debug(f"CoolProp JT derivative unavailable: {e}")

        surface_tension_val = None
        try:
            surface_tension_val = state.surface_tension()  # N/m
        except Exception as e:
            self.logger.debug(f"CoolProp surface tension unavailable: {e}")
        
        return ActualConditionResults(
            temperature=state.T(),
            pressure=state.p(),
            density=density,
            molar_mass=molar_mass,
            compressibility_factor=z_factor,
            internal_energy=u,
            enthalpy=h,
            entropy=s,
            cp=cp,
            cv=cv,
            isentropic_exponent=k,
            speed_of_sound=speed_sound,
            viscosity=viscosity,
            thermal_conductivity=thermal_conductivity,
            joule_thomson_coefficient=joule_thomson,
            surface_tension=surface_tension_val,
            has_liquid_hc_phase=has_liquid_hc,
            phase_name=phase_name,
            vapor_quality=vapor_quality,
            phase_warning=phase_warning,
        )
    
    def _calculate_standard_conditions(
        self,
        mixture: GasMixture,
        backend: str,
        T_std: float,
        P_std: float,
        standard_name: Optional[str] = None
    ) -> StandardConditionResults:
        """
        Calculate properties at standard conditions.
        
        Args:
            mixture: Gas mixture
            backend: Backend to use
            T_std: Standard temperature (K)
            P_std: Standard pressure (Pa)
            standard_name: Name of standard used
            
        Returns:
            Standard condition results
        """
        # Create state at standard conditions
        state_std = self._create_state(mixture, T_std, P_std, backend)
        rho_std = state_std.rhomass()
        
        # Calculate specific gravity (relative to air at same conditions)
        rho_air = self._air_density(P_std, T_std)
        if rho_air != P_std / (287.058 * T_std):
            self.logger.debug(f"Air density at standard conditions: {rho_air:.3f} kg/m³")
        else:
            self.logger.warning(
                f"Could not get air density from CoolProp, using Ideal Gas Law "
                f"(rho={rho_air:.3f} kg/m3 for T={T_std}K, P={P_std}Pa)"
            )
        
        sg = rho_std / rho_air
        
        return StandardConditionResults(
            density_std=rho_std,
            specific_gravity=sg,
            reference_temperature=T_std,
            reference_pressure=P_std,
            standard_name=standard_name
        )
    
    def _calculate_heating_values(
        self,
        mixture: GasMixture,
        rho_std: Optional[float],
        sg: Optional[float],
        backend: str,
        T_ref: float,
        P_ref: float
    ) -> Optional[HeatingValues]:
        """Calculate heating values with multi-stage fallback.

        Args:
            mixture: Gas mixture
            rho_std: Standard density (kg/Sm³), may be None
            sg: Specific gravity, may be None
            backend: Backend being used
            T_ref: Reference temperature for combustion (K)
            P_ref: Reference pressure (Pa)

        Returns:
            Heating values or None if calculation fails
        """
        if rho_std is None or rho_std <= 0:
            self.logger.warning(
                "Standard density unavailable; skipping heating value calculation."
            )
            return None

        # Stage 0: NeqSim ISO 6976 (for NeqSim backends or generally)
        if NEQSIM_AVAILABLE:
            try:
                iso_data = get_neqsim_iso6976(mixture, T_ref, pressure_bara=P_ref / 1e5)
                if iso_data is not None and iso_data.get("gcv_kj_m3", 0) > 0:
                    hhv_vol = iso_data["gcv_kj_m3"] / 1000.0
                    lhv_vol = iso_data["lcv_kj_m3"] / 1000.0
                    iso_rho = iso_data.get("density_real")
                    denom_rho = (
                        iso_rho
                        if iso_rho is not None and math.isfinite(iso_rho) and iso_rho > 0
                        else rho_std
                    )
                    iso_sg = iso_data.get("relative_density")
                    denom_sg = (
                        iso_sg
                        if iso_sg is not None and math.isfinite(iso_sg) and iso_sg > 0
                        else sg
                    )
                    hhv_mass = hhv_vol / denom_rho if denom_rho > 0 else 0.0
                    lhv_mass = lhv_vol / denom_rho if denom_rho > 0 else 0.0
                    if hhv_mass > 0 and lhv_mass > 0:
                        self.logger.info("Using NeqSim ISO 6976 heating values")
                        return self._package_heating_values(
                            hhv_mass, lhv_mass, denom_rho, denom_sg, "NeqSim ISO 6976",
                            T_ref=T_ref, P_ref=P_ref,
                        )
            except Exception as e:
                self.logger.info(f"NeqSim ISO 6976 unavailable: {e}")

        # Stage 1: ISO 6976:2016 real-gas calorific standard (highest accuracy & fastest)
        try:
            if is_iso6976_compatible(mixture, GasMixture._format_gas_name_for_coolprop):
                iso_res = calculate_iso6976_full(
                    mixture,
                    GasMixture._format_gas_name_for_coolprop,
                    T_combustion_k=T_ref,
                    T_metering_k=T_ref,
                    P_metering_pa=P_ref,
                )
                if iso_res is not None and iso_res["hhv_mass"] > 0:
                    p_scf = 101559.77 if abs(P_ref - 101559.77) < 50.0 else 101325.0
                    iso_scf = calculate_iso6976_full(
                        mixture,
                        GasMixture._format_gas_name_for_coolprop,
                        T_combustion_k=288.7055556,
                        T_metering_k=288.7055556,
                        P_metering_pa=p_scf,
                    )
                    scf_btu = (
                        iso_scf["hhv_vol"] * config.MMBTU_PER_MJ / config.M3_TO_SCF * 1e6
                        if iso_scf is not None
                        else None
                    )
                    self.logger.info("Using ISO 6976:2016 real-gas standard heating values")
                    return self._package_heating_values(
                        iso_res["hhv_mass"],
                        iso_res["lhv_mass"],
                        iso_res["density_real"],
                        iso_res["relative_density"],
                        "ISO 6976:2016",
                        T_ref=T_ref,
                        P_ref=P_ref,
                        hhv_btu_scf_override=scf_btu,
                    )
        except Exception as e:
            self.logger.info(f"ISO 6976 HHV/LHV unavailable: {e}")

        # CoolProp API requires CoolProp backends
        if backend in ["GERG-2008", "AGA8-Detail"]:
            backend = "SRK" if mixture.check_heos_compatibility() else "HEOS"
        if self._is_neqsim_backend(backend):
            backend = "SRK" if mixture.check_heos_compatibility() else "HEOS"

        # Try Stage 2: Built-in CoolProp method (HEOS only)
        if backend == "HEOS":
            try:
                hhv_mass, lhv_mass = self._calculate_heating_values_builtin(
                    mixture,
                    backend,
                    T_ref,
                    P_ref
                )
                if hhv_mass > 0 and lhv_mass > 0:
                    return self._package_heating_values(
                        hhv_mass,
                        lhv_mass,
                        rho_std,
                        sg,
                        "CoolProp yerleşik",
                        T_ref=T_ref,
                        P_ref=P_ref,
                    )
            except Exception as e:
                self.logger.info(f"CoolProp built-in HHV/LHV unavailable: {e}")
        
        # Try Stage 2.5: Component-based CoolProp
        try:
            hhv_mass, lhv_mass, missing = self._calculate_heating_values_component_based(
                mixture,
                backend,
                T_ref,
                P_ref
            )
            if hhv_mass > 0 and lhv_mass > 0:
                return self._package_heating_values(
                    hhv_mass,
                    lhv_mass,
                    rho_std,
                    sg,
                    "Bileşen bazlı (CoolProp)",
                    missing=missing,
                    T_ref=T_ref,
                    P_ref=P_ref,
                )
        except Exception as e:
            self.logger.info(f"CoolProp component HHV/LHV unavailable: {e}")

        # Try Stage 3: Reference database
        try:
            # Note: Database values are typically at 15°C or 25°C.
            # If user selected a very different standard (e.g. 0°C),
            # this might introduce a small error.
            if abs(T_ref - 288.15) > 5.0 and abs(T_ref - 298.15) > 5.0:
                 self.logger.warning(
                     f"Using reference DB values (15°C/25°C base) for T={T_ref:.2f}K. "
                     "Result may have slight deviation."
                 )
            
            hhv_mass, lhv_mass, missing = self._calculate_heating_values_reference(
                mixture
            )
            if hhv_mass > 0 and lhv_mass > 0:
                self.logger.info("Using reference database heating values")
                return self._package_heating_values(
                    hhv_mass,
                    lhv_mass,
                    rho_std,
                    sg,
                    "Referans veri tabanı",
                    missing=missing,
                    T_ref=T_ref,
                    P_ref=P_ref,
                )
        except Exception as e:
            self.logger.warning(f"Reference database HHV/LHV failed: {e}")
        
        # All methods failed
        self.logger.error("All heating value calculation methods failed")
        return None
    
    def _calculate_heating_values_builtin(
        self,
        mixture: GasMixture,
        backend: str,
        T_ref: float,
        P_ref: float
    ) -> Tuple[float, float]:
        """
        Calculate heating values using CoolProp built-in method.
        """
        state_std = self._create_state(mixture, T_ref, P_ref, backend)
        if not hasattr(state_std, "HHVmass") or not hasattr(state_std, "LHVmass"):
            raise HeatingValueError(message="CoolProp AbstractState has no HHVmass/LHVmass API")
        
        hhv = state_std.HHVmass() / 1e6  # Convert J/kg to MJ/kg
        lhv = state_std.LHVmass() / 1e6
        
        if hhv < 1e-6 or lhv < 1e-6:
            raise HeatingValueError(message="Built-in method returned zero values")
        
        return hhv, lhv
    
    def _calculate_heating_values_component_based(
        self,
        mixture: GasMixture,
        backend: str,
        T_ref: float,
        P_ref: float
    ) -> Tuple[float, float, List[str]]:
        """Calculate heating values by summing component contributions.

        HHVmass()/LHVmass() returns J/kg, converted to MJ/kg.
        Weights are mass fractions; molar fractions are converted via
        _get_heating_value_mass_weights to match the mass-basis API.

        Returns:
            Tuple of (HHV, LHV) in MJ/kg plus the names of components
            excluded for lack of data (zero-fraction and inert components
            with legitimate zero values are NOT listed).
        """
        weights = self._get_heating_value_mass_weights(mixture)
        total_hhv = 0.0
        total_lhv = 0.0
        missing: List[str] = []
        missing_api_logged = False
        
        for component in mixture.components:
            try:
                component_name = GasMixture._format_gas_name_for_coolprop(component.name)
                state = CP.AbstractState(backend, component_name)
                state.update(CP.PT_INPUTS, P_ref, T_ref)

                if not hasattr(state, "HHVmass") or not hasattr(state, "LHVmass"):
                    if not missing_api_logged:
                        self.logger.info("CoolProp AbstractState has no per-component HHVmass/LHVmass API")
                        missing_api_logged = True
                    missing.append(component.name)
                    continue
                
                hhv = state.HHVmass() / 1e6
                lhv = state.LHVmass() / 1e6
                
                if hhv < 1e-6:
                    hhv = 0.0
                if lhv < 1e-6:
                    lhv = 0.0
                
                weight = weights.get(component.name, component.to_decimal())
                if weight <= 0:
                    continue
                total_hhv += weight * hhv
                total_lhv += weight * lhv
                
            except Exception as e:
                self.logger.warning(
                    f"Could not get heating values for {component.name}: {e}. "
                    "Using 0 contribution."
                )
                missing.append(component.name)
                continue
        
        if total_hhv < 1e-6:
            raise HeatingValueError(
                message="No combustible components with heating value data"
            )
            
        return total_hhv, total_lhv, missing
    
    def _calculate_heating_values_reference(
        self,
        mixture: GasMixture
    ) -> Tuple[float, float, List[str]]:
        """
        Calculate heating values using reference database.
        
        Args:
            mixture: Gas mixture
            
        Returns:
            Tuple of (HHV, LHV) in MJ/kg plus names of components absent
            from the database (their contribution is silently zero).
        """
        weights = self._get_heating_value_mass_weights(mixture)
        total_hhv = 0.0
        total_lhv = 0.0
        components_found = 0
        missing: List[str] = []
        
        for component in mixture.components:
            component_name = GasMixture._format_gas_name_for_coolprop(component.name)
            ref_values = get_reference_heating_values(component_name)
            
            if ref_values is not None:
                hhv, lhv = ref_values
                weight = weights.get(component.name, component.to_decimal())
                total_hhv += weight * hhv
                total_lhv += weight * lhv
                components_found += 1
                
                self.logger.debug(
                    f"Reference values for {component.name}: "
                    f"HHV={hhv:.2f}, LHV={lhv:.2f} MJ/kg, weight={weight:.6f}"
                )
            else:
                missing.append(component.name)
                self.logger.warning(
                    f"No reference heating values for {component.name}"
                )
        
        if components_found == 0:
            raise HeatingValueError(
                message="No reference data available for any component"
            )
        
        if total_hhv < 1e-6:
            raise HeatingValueError(
                message="No combustible components in reference database"
            )
        
        self.logger.info(
            f"Reference database calculation: HHV={total_hhv:.4f}, "
            f"LHV={total_lhv:.4f} MJ/kg ({components_found}/{len(mixture.components)} components found)"
        )
        
        return total_hhv, total_lhv, missing

    def _get_heating_value_mass_weights(self, mixture: GasMixture) -> dict:
        """
        Return component weights for mass-basis heating value averaging.

        Reference heating values are stored as MJ/kg. Mass fractions can be used
        directly; molar fractions must be converted to mass fractions first.
        """
        if mixture.fraction_type == "mass":
            return {component.name: component.to_decimal() for component in mixture.components}

        weighted_masses = {}
        total = 0.0

        for component in mixture.components:
            component_name = GasMixture._format_gas_name_for_coolprop(component.name)
            try:
                molar_mass = self._get_molar_mass(component_name)
            except ThermoCalculationError as e:
                raise HeatingValueError(
                    message=f"Could not convert molar fractions to mass fractions ({e})"
                )
            weighted_mass = component.to_decimal() * molar_mass
            weighted_masses[component.name] = weighted_mass
            total += weighted_mass

        if total <= 0:
            raise HeatingValueError(message="Could not convert molar fractions to mass fractions")

        return {
            component_name: weighted_mass / total
            for component_name, weighted_mass in weighted_masses.items()
        }
    
    def _package_heating_values(
        self,
        hhv_mass: float,
        lhv_mass: float,
        rho_std: float,
        sg: Optional[float],
        method: str,
        missing: Optional[List[str]] = None,
        T_ref: float = config.T_STANDARD,
        P_ref: float = config.P_STANDARD,
        z_ref: Optional[float] = None,
        z_scf: Optional[float] = None,
        hhv_btu_scf_override: Optional[float] = None,
    ) -> HeatingValues:
        """Package heating values into result model.

        Args:
            hhv_mass: HHV in MJ/kg
            lhv_mass: LHV in MJ/kg
            rho_std: Standard density (kg/Sm³)
            sg: Specific gravity (may be None)
            method: Calculation method description
            missing: Names of components excluded for lack of data
            T_ref: Reference metering temperature (K) used for rho_std
            P_ref: Reference metering pressure (Pa) used for rho_std
            z_ref: Optional gas compressibility at (T_ref, P_ref)
            z_scf: Optional gas compressibility at 60 °F / P_scf
            hhv_btu_scf_override: Exact Btu/SCF override when available
        """
        hhv_vol = hhv_mass * rho_std
        lhv_vol = lhv_mass * rho_std

        if sg is not None and sg > 0:
            wobbe = hhv_vol / (sg ** 0.5)
        else:
            wobbe = 0.0

        # Btu/SCF is evaluated at 60 °F (288.7055556 K) and 14.696 psia (or 14.73 psia for AGA).
        if hhv_btu_scf_override is not None and math.isfinite(hhv_btu_scf_override):
            hhv_btu_scf = hhv_btu_scf_override
        else:
            p_scf = 101559.77 if abs(P_ref - 101559.77) < 50.0 else 101325.0
            z_ratio = (
                z_ref / z_scf
                if z_ref is not None and z_scf is not None and z_ref > 0 and z_scf > 0
                else 1.0
            )
            scf_factor = (T_ref / 288.7055556) * (p_scf / P_ref) * z_ratio
            hhv_btu_scf = (hhv_vol * scf_factor) * config.MMBTU_PER_MJ / config.M3_TO_SCF * 1e6
        
        return HeatingValues(
            hhv_mass=hhv_mass,
            lhv_mass=lhv_mass,
            hhv_volume=hhv_vol,
            lhv_volume=lhv_vol,
            wobbe_index=wobbe,
            hhv_btu_scf=hhv_btu_scf,
            calculation_method=method,
            missing_components=list(missing or [])
        )
    
    def _calculate_volume_conversion(
        self,
        volume_actual: float,
        rho_actual: float,
        rho_std: float,
        mixture: GasMixture,
        backend: str,
        standard_T: Optional[float] = None,
        standard_P: Optional[float] = None,
    ) -> VolumeConversion:
        """
        Calculate volume conversion from actual to standard and normal conditions.
        
        Args:
            volume_actual: Actual volume (m³)
            rho_actual: Actual density (kg/m³)
            rho_std: Standard density (kg/Sm³)
            mixture: Gas mixture definition
            backend: Backend to use for normal density calculation
            standard_T: Standard temperature (K) used for SCM
            standard_P: Standard pressure (Pa) used for SCM
            
        Returns:
            Volume conversion results
        """
        mass = rho_actual * volume_actual  # kg
        volume_std = mass / rho_std  # Sm³

        # When SCM reference equals Normal (0 °C, 101.325 kPa), SCM == NCM identically.
        if (
            standard_T is not None
            and standard_P is not None
            and abs(standard_T - config.T_NORMAL) < 1e-3
            and abs(standard_P - config.P_NORMAL) < 1.0
        ):
            return VolumeConversion(
                actual_volume=volume_actual,
                mass=mass,
                standard_volume=volume_std,
                normal_volume=volume_std,
                normal_volume_error=None,
            )

        volume_norm = None
        error_msg = None

        # Prefer the primary AGA8/GERG-2008 backend for Normal conditions when compatible
        if (
            backend in ("GERG-2008", "AGA8-Detail")
            and PYAGA8_AVAILABLE
            and not self._has_non_aga8_components(mixture)
        ):
            try:
                norm_res = calculate_aga8(mixture, config.T_NORMAL, config.P_NORMAL, backend)
                if norm_res.density > 0 and math.isfinite(norm_res.density):
                    volume_norm = mass / norm_res.density
            except Exception as e:
                self.logger.debug(f"AGA8 NCM {backend} failed, falling back to CoolProp: {e}")

        if volume_norm is None:
            if self._is_neqsim_backend(backend) or backend in ("GERG-2008", "AGA8-Detail"):
                first = "SRK" if mixture.check_heos_compatibility() else "HEOS"
                norm_backends = [first, "SRK", "PR", "HEOS"]
            else:
                norm_backends = [backend, "SRK", "PR", "HEOS"]

            norm_backends = list(dict.fromkeys(norm_backends))

            last_err: Optional[Exception] = None
            for norm_backend in norm_backends:
                try:
                    state_norm = self._create_state(
                        mixture,
                        config.T_NORMAL,
                        config.P_NORMAL,
                        norm_backend,
                    )
                    rho_norm = state_norm.rhomass()
                    norm_val = mass / rho_norm
                    if norm_val is not None and math.isfinite(norm_val) and norm_val > 0:
                        volume_norm = norm_val
                        try:
                            if state_norm.phase() == CP.iphase_twophase:
                                q_norm = state_norm.Q()
                                error_msg = (
                                    f"Uyarı: Normal şartlarda (0°C, 1 atm) kısmi yoğuşma "
                                    f"(Q={q_norm:.3f}); NCM tek-faz gaz varsayımından sapabilir."
                                )
                        except Exception:
                            pass
                        break
                except Exception as e:
                    last_err = e
                    self.logger.debug(f"NCM backend {norm_backend} failed: {e}")
            else:
                self.logger.warning(f"Failed to calculate NCM volume: {last_err}")
                error_msg = (
                    "Normal hacim (NCM) hesaplanamadı: seçilen ve yedek "
                    "backend'ler başarısız oldu (0°C'de olası yoğuşma veya "
                    "bileşen uyumsuzluğu)."
                )
        
        return VolumeConversion(
            actual_volume=volume_actual,
            mass=mass,
            standard_volume=volume_std,
            normal_volume=volume_norm,
            normal_volume_error=error_msg
        )


def check_gas_backend_support(gas_name: str, backend: str) -> tuple:
    """
    Check if a single gas component is supported by the given backend.

    Args:
        gas_name: Display name of the gas (e.g. "Methane", "Cyclopentane").
        backend: Backend identifier (e.g. "HEOS", "GERG-2008", "neqsim-srk").

    Returns:
        Tuple of (is_supported: bool, reason: str or None).
    """
    coolprop_name = GasMixture._format_gas_name_for_coolprop(gas_name).lower()

    if backend in ("GERG-2008", "AGA8-Detail"):
        if coolprop_name in AGA8_MAPPING:
            return True, None
        return False, "AGA8 standardında tanımlı değil"

    if backend.startswith("neqsim-"):
        if coolprop_name in NEQSIM_GAS_MAPPING:
            return True, None
        return False, "NeqSim veritabanında yok"

    if backend == "HEOS":
        heos_compatible = [g.lower() for g in config.HEOS_COMPATIBLE_GASES]
        if coolprop_name in heos_compatible:
            return True, None
        return False, "HEOS ikili etkileşim parametresi eksik"

    return True, None


def get_unsupported_gases_for_backend(gas_names: list, backend: str) -> list:
    """
    Get list of gas display names not supported by the given backend.

    Args:
        gas_names: List of gas display names.
        backend: Backend identifier.

    Returns:
        List of unsupported gas display names.
    """
    unsupported = []
    for name in gas_names:
        supported, _ = check_gas_backend_support(name, backend)
        if not supported:
            unsupported.append(name)
    return unsupported


@lru_cache(maxsize=256)
def get_cached_molar_mass(cp_name: str) -> float:
    """Return CoolProp molar mass (kg/mol) with process-wide LRU cache.

    Molar masses are physical constants — caching turns the Molar% <-> Mass%
    UI toggle from N x PropsSI calls into O(1) lookups after the first call.
    Raises ThermoCalculationError on invalid values so callers can fall back
    per-component instead of aborting the whole conversion.
    """
    logger = logging.getLogger(__name__)
    m = None
    try:
        m = CP.PropsSI("M", cp_name)
    except Exception as e:
        logger.debug(f"PropsSI molar mass failed for {cp_name}: {e}")
        try:
            state = CP.AbstractState("HEOS", cp_name)
            m = state.molar_mass()
        except Exception as e2:
            logger.debug(f"AbstractState molar mass failed for {cp_name}: {e2}")
            m = None
    if m is not None and math.isfinite(m) and m > 0:
        return m
    raise ThermoCalculationError(
        f"'{cp_name}' için molar kütle hesaplanamadı (CoolProp geçersiz değer döndürdü)."
    )


def prewarm_molar_mass_cache(cp_names: list) -> None:
    """Warm the molar-mass LRU cache in a daemon thread (non-blocking).

    Call once at startup with the catalog gas list so the first
    Molar% <-> Kütlesel% toggle is already instant.
    """
    import threading

    def _warm():
        for name in cp_names:
            try:
                get_cached_molar_mass(name)
            except Exception:
                continue

    threading.Thread(target=_warm, name="molar-mass-prewarm", daemon=True).start()
