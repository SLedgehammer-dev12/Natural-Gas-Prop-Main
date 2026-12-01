"""
Input panel component.

Handles user inputs for gas composition, thermodynamic conditions, and calculation settings.
"""

import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
from typing import Callable, List, Tuple, Optional
import logging
import math
import warnings
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from natural_gas_main.models.gas_data import GasComponent, GasMixture
from natural_gas_main.models.neqsim_calculator import NEQSIM_EOS_REGISTRY
from natural_gas_main.models.calculator import check_gas_backend_support, get_unsupported_gases_for_backend
from natural_gas_main.core.exceptions import ValidationError
from natural_gas_main.core import validators
from natural_gas_main.core import converters
from natural_gas_main.core.converters import VolumeUnit, convert_volume_to_m3
from natural_gas_main.config.settings import config


class InputPanel(ctk.CTkFrame):
    """
    Input panel for gas composition and calculation parameters.
    
    Provides widgets for:
    - Gas component selection and composition
    - Temperature and pressure inputs with unit selection
    - Volume input (optional)
    - Backend method selection
    """
    
    def __init__(self, parent, gas_list: List[str], on_change: Optional[Callable[[], None]] = None, *args, **kwargs):
        """
        Initialize input panel.
        
        Args:
            parent: Parent widget
            gas_list: List of available gas names
            on_change: Optional callback when any input value changes
        """
        super().__init__(parent, *args, **kwargs)
        
        self.gas_list = gas_list
        self.logger = logging.getLogger(__name__)
        self._on_change = on_change
        self._pie_chart_scheduled = None
        
        self.create_widgets()
    
    def create_widgets(self):
        """Create and layout all input widgets."""
        self._create_composition_section()
        self._create_standard_section()
        self._create_conditions_section()
        self._create_volume_method_section()
    
    def _create_composition_section(self):
        """Create gas composition input widgets."""
        comp_frame = ctk.CTkFrame(self)
        comp_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Title
        ctk.CTkLabel(comp_frame, text="1. Gaz Kompozisyonu", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=10, pady=(5, 0))
        
        # Layout: Left (Gas List), Right (Composition)
        paned = tk.PanedWindow(comp_frame, orient=tk.HORIZONTAL, bg="gray20", sashwidth=4)
        paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Left Panel: Gas Selection
        left_frame = ctk.CTkFrame(paned, fg_color="transparent")
        paned.add(left_frame, minsize=200)
        
        # Search box
        ctk.CTkLabel(left_frame, text="Gaz Ara:").pack(anchor="w")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", self._on_gas_search)
        search_entry = ctk.CTkEntry(left_frame, textvariable=self.search_var)
        search_entry.pack(fill=tk.X, pady=(0, 5))
        
        # Filter toggle
        self.filter_var = ctk.BooleanVar(value=True) # True = Common, False = All
        self.filter_switch = ctk.CTkSwitch(
            left_frame, 
            text="Sadece Yaygın Gazlar", 
            variable=self.filter_var,
            font=ctk.CTkFont(size=11),
            command=self._on_gas_search
        )
        self.filter_switch.pack(anchor="w", pady=(0, 5))

        # Backend compatibility filter toggle
        self.backend_filter_var = ctk.BooleanVar(value=True)
        self.backend_filter_switch = ctk.CTkSwitch(
            left_frame,
            text="Yalnızca Yöntem Gazları",
            variable=self.backend_filter_var,
            font=ctk.CTkFont(size=11),
            command=self._on_gas_search
        )
        self.backend_filter_switch.pack(anchor="w", pady=(0, 2))

        # Gas count label
        self.gas_count_label = ctk.CTkLabel(
            left_frame,
            text="",
            font=ctk.CTkFont(size=10),
            text_color="gray"
        )
        self.gas_count_label.pack(anchor="w", pady=(0, 5))
        
        # Gas Listbox (fallback to standard tk.Listbox for now, CTk doesn't have a native one)
        list_frame = ctk.CTkFrame(left_frame, fg_color="transparent")
        list_frame.pack(fill=tk.BOTH, expand=True)
        
        is_dark = ctk.get_appearance_mode() == "Dark"
        self.gas_listbox = tk.Listbox(
            list_frame,
            selectmode=tk.SINGLE,
            bg="#2b2b2b" if is_dark else "white",
            fg="white" if is_dark else "black",
            selectbackground="#1f538d",
            relief="flat",
            height=6
        )
        self.gas_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        scrollbar = ctk.CTkScrollbar(list_frame, command=self.gas_listbox.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.gas_listbox.configure(yscrollcommand=scrollbar.set)
        
        # Initial population
        self._update_gas_list()
        
        # Add Button
        ctk.CTkButton(
            left_frame,
            text="Ekle >>",
            command=self._on_add_gas
        ).pack(fill=tk.X, pady=(5, 2))
        
        # Paste gas composition from clipboard (Excel / chromatograph)
        ctk.CTkButton(
            left_frame,
            text="Panodan Yapıştır",
            command=self._on_paste_from_clipboard,
            fg_color="#37474F",
            hover_color="#263238"
        ).pack(fill=tk.X, pady=2)
        
        # Double-click a gas name to add it; Enter adds the selected gas
        # (keyboard-only users can select with arrow keys then press Enter).
        self.gas_listbox.bind("<Double-Button-1>", lambda e: self._on_add_gas())
        self.gas_listbox.bind("<Return>", lambda e: self._on_add_gas())
        
        # Right Panel: Selected Composition (Inline Editing)
        right_frame = ctk.CTkFrame(paned, fg_color="transparent")
        paned.add(right_frame, minsize=250)
        
        # Headers
        header_frame = ctk.CTkFrame(right_frame, fg_color="transparent")
        header_frame.pack(fill=tk.X, padx=5, pady=(0, 2))
        ctk.CTkLabel(header_frame, text="Bileşen", width=120, anchor="w").pack(side=tk.LEFT)
        ctk.CTkLabel(header_frame, text="Oran (%)", width=80, anchor="w").pack(side=tk.LEFT)
        
        # Scrollable Frame for rows
        self.comp_scroll_frame = ctk.CTkScrollableFrame(right_frame, height=150)
        self.comp_scroll_frame.pack(fill=tk.BOTH, expand=True)
        
        # Dictionary to store row widgets: gas_name -> {'frame': frame, 'entry': entry, 'var': var}
        self.comp_rows = {}
        
        btn_frame = ctk.CTkFrame(right_frame, fg_color="transparent")
        btn_frame.pack(fill=tk.X, pady=5)
        
        # Presets
        ctk.CTkLabel(btn_frame, text="Şablon:").pack(side=tk.LEFT, padx=(0, 5))
        
        self._active_custom_preset: Optional[str] = None
        self.preset_var = tk.StringVar(value="Seçiniz...")
        self.preset_combo = ctk.CTkComboBox(
            btn_frame, 
            variable=self.preset_var,
            values=["Seçiniz...", "Tipik Doğal Gaz", "BOTAŞ Standardı", "Zengin Gaz (LNG)"],
            state="readonly",
            command=self._on_preset_selected,
            width=135
        )
        self.preset_combo.pack(side=tk.LEFT)
        self._refresh_preset_combo()
        
        # Custom preset manager (save / delete user templates)
        ctk.CTkButton(
            btn_frame,
            text="Şablon Kaydet",
            command=self._on_save_custom_preset,
            width=90,
            font=ctk.CTkFont(size=11)
        ).pack(side=tk.LEFT, padx=(5, 0))
        ctk.CTkButton(
            btn_frame,
            text="Şablon Sil",
            command=self._on_delete_custom_preset,
            width=80,
            fg_color="#455A64",
            hover_color="#37474F",
            font=ctk.CTkFont(size=11)
        ).pack(side=tk.LEFT, padx=(2, 0))
        
        ctk.CTkButton(
            btn_frame,
            text="Temizle",
            command=self._on_clear_all,
            fg_color="#F44336",
            hover_color="#D32F2F",
            width=60
        ).pack(side=tk.RIGHT)
        
        # Auto-normalize to exactly 100%
        ctk.CTkButton(
            btn_frame,
            text="100%'e Normalleştir",
            command=self._on_normalize_fractions,
            fg_color="#1565C0",
            hover_color="#0D47A1",
            width=130,
            font=ctk.CTkFont(size=11)
        ).pack(side=tk.RIGHT, padx=(0, 5))
        
        # Total label
        self.total_label = ctk.CTkLabel(
            comp_frame,
            text="Toplam: 0.00%",
            font=ctk.CTkFont(size=12, weight="bold")
        )
        self.total_label.pack(anchor="e", padx=10, pady=(0, 5))
        
        # Fraction type selector
        type_frame = ctk.CTkFrame(comp_frame, fg_color="transparent")
        type_frame.pack(fill=tk.X, padx=10, pady=(0, 10))
        
        ctk.CTkLabel(type_frame, text="Oran Tipi:").pack(side=tk.LEFT)
        
        self.fraction_type_var = tk.StringVar(value="molar")
        ctk.CTkRadioButton(
            type_frame,
            text="Molar %",
            variable=self.fraction_type_var,
            value="molar",
            command=self._on_fraction_type_change
        ).pack(side=tk.LEFT, padx=10)
        
        ctk.CTkRadioButton(
            type_frame,
            text="Kütlesel %",
            variable=self.fraction_type_var,
            value="mass",
            command=self._on_fraction_type_change
        ).pack(side=tk.LEFT)
        
        # Third Panel: Pie Chart
        pie_frame = ctk.CTkFrame(paned, fg_color="transparent")
        paned.add(pie_frame, minsize=200)

        self.pie_fig = Figure(figsize=(3, 3), dpi=80)
        self.pie_ax = self.pie_fig.add_subplot(111)

        self._update_pie_bg()

        self.pie_canvas = FigureCanvasTkAgg(self.pie_fig, master=pie_frame)
        self.pie_canvas.draw()
        self.pie_canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        # Responsive resize: keep the figure tightly wrapped inside its frame
        def _on_pie_resize(event):
            w = event.width / self.pie_fig.dpi
            h = event.height / self.pie_fig.dpi
            if w > 1.0 and h > 1.0:
                self.pie_fig.set_size_inches(w, h)
                self.pie_canvas.draw_idle()
        pie_frame.bind("<Configure>", _on_pie_resize, "+")

        # Initial draw
        self._update_pie_chart()

    def _create_standard_section(self):
        """Create standard condition selection widgets."""
        frame = ctk.CTkFrame(self)
        frame.pack(fill=tk.X, pady=(0, 10))
        
        ctk.CTkLabel(frame, text="2. Referans Standart Koşullar", font=ctk.CTkFont(weight="bold")).grid(row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(5, 5))
        
        # Standard Selection
        ctk.CTkLabel(frame, text="Standart Seçimi:").grid(row=1, column=0, sticky="w", padx=10, pady=(0, 5))
        
        self.standard_var = ctk.StringVar()
        standards = list(config.STANDARD_CONDITIONS.keys()) + ["Özel..."]
        
        self.standard_combo = ctk.CTkComboBox(
            frame,
            variable=self.standard_var,
            values=standards,
            state="readonly",
            width=250,
            command=self._on_standard_change
        )
        self.standard_combo.grid(row=1, column=1, sticky="w", padx=10, pady=(0, 5))
        self.standard_combo.set(standards[0])  # Select first (ISO)
        
        # Info label
        self.std_info_label = ctk.CTkLabel(
            frame,
            text="",
            font=ctk.CTkFont(size=11),
            text_color="gray"
        )
        self.std_info_label.grid(row=2, column=0, columnspan=2, sticky="w", padx=10, pady=(0, 5))
        
        # Trigger initial update
        self._on_standard_change()

    def _create_conditions_section(self):
        """Create thermodynamic conditions input widgets."""
        frame = ctk.CTkFrame(self)
        frame.pack(fill=tk.X, pady=(0, 10))
        
        ctk.CTkLabel(frame, text="3. İşletme Koşulları", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=10, pady=(5, 5))
        
        inputs_frame = ctk.CTkFrame(frame, fg_color="transparent")
        inputs_frame.pack(fill=tk.X, padx=10, pady=(0, 10))
        
        # Temperature
        ctk.CTkLabel(inputs_frame, text="Sıcaklık:").grid(row=0, column=0, sticky="w", padx=(0, 5))
        
        self.temp_var = tk.StringVar(value="15.0")
        self.temp_var.trace_add("write", lambda *a: self._on_change() if self._on_change else None)
        ctk.CTkEntry(inputs_frame, textvariable=self.temp_var, width=80).grid(row=0, column=1, padx=(0, 5))
        
        self.temp_unit_var = ctk.StringVar(value="°C")
        temp_units = ["°C", "°F", "K"]
        ctk.CTkComboBox(
            inputs_frame,
            variable=self.temp_unit_var,
            values=temp_units,
            state="readonly",
            width=70
        ).grid(row=0, column=2, padx=(0, 15))
        
        # Pressure
        ctk.CTkLabel(inputs_frame, text="Basınç:").grid(row=0, column=3, sticky="w", padx=(0, 5))
        
        self.press_var = tk.StringVar(value="1.01325")
        self.press_var.trace_add("write", lambda *a: self._on_change() if self._on_change else None)
        ctk.CTkEntry(inputs_frame, textvariable=self.press_var, width=80).grid(row=0, column=4, padx=(0, 5))
        
        self.press_unit_var = ctk.StringVar(value="bar(a)")
        press_units = ["bar(a)", "bar(g)", "kPa", "MPa", "psi(a)", "psi(g)", "atm"]
        ctk.CTkComboBox(
            inputs_frame,
            variable=self.press_unit_var,
            values=press_units,
            state="readonly",
            width=90
        ).grid(row=0, column=5)
    
    def _create_volume_method_section(self):
        """Create volume and method selection widgets."""
        volume_frame = ctk.CTkFrame(self)
        volume_frame.pack(fill=tk.X, pady=(0, 10))
        
        ctk.CTkLabel(volume_frame, text="4. Hacim ve Metot", font=ctk.CTkFont(weight="bold")).grid(row=0, column=0, columnspan=3, padx=10, pady=(5, 5), sticky="w")
        
        # Volume (optional)
        ctk.CTkLabel(volume_frame, text="Hacim (ACM - Gerçek m³):").grid(
            row=1, column=0, padx=10, pady=(0, 5), sticky="w"
        )
        
        self.volume_entry = ctk.CTkEntry(volume_frame, width=100)
        self.volume_entry.grid(row=1, column=1, padx=(0, 5), pady=(0, 5), sticky="w")
        
        self.vol_unit_var = ctk.StringVar(value="m³")
        vol_units = [u.value for u in VolumeUnit]
        ctk.CTkComboBox(
            volume_frame,
            variable=self.vol_unit_var,
            values=vol_units,
            state="readonly",
            width=70
        ).grid(row=1, column=2, padx=(0, 10), pady=(0, 5), sticky="w")
        
        # Backend method
        ctk.CTkLabel(volume_frame, text="Yöntem:").grid(row=2, column=0, padx=10, pady=(0, 10), sticky="w")
        
        self.method = ctk.StringVar(value=config.DEFAULT_BACKEND)
        methods = config.get_available_backends()
        self.method_combo = ctk.CTkComboBox(
            volume_frame,
            variable=self.method,
            values=methods,
            state="readonly",
            width=220
        )
        self.method_combo.grid(row=2, column=1, columnspan=2, padx=(0, 10), pady=(0, 10), sticky="w")
        
        # Backend info label (shows EOS description)
        self.backend_info_label = ctk.CTkLabel(
            volume_frame,
            text="",
            font=ctk.CTkFont(size=10),
            text_color="gray"
        )
        self.backend_info_label.grid(row=3, column=1, columnspan=2, padx=(0, 10), pady=(0, 5), sticky="w")

        # Compatibility status label
        self.compat_status_label = ctk.CTkLabel(
            volume_frame,
            text="",
            font=ctk.CTkFont(size=10, weight="bold")
        )
        self.compat_status_label.grid(row=4, column=1, columnspan=2, padx=(0, 10), pady=(0, 5), sticky="w")
        
        # Trace backend selection to show description
        self.method.trace_add("write", self._on_backend_change)
        self._on_backend_change()

    def _get_filtered_gas_list(self):
        """Return the gas list based on filter switch and backend compatibility."""
        common = set(config.NATURAL_GAS_FOCUS_LIST)
        if self.filter_var.get():
            result = [g for g in self.gas_list if g in common]
        else:
            result = list(self.gas_list)

        if self.backend_filter_var.get() and hasattr(self, 'method'):
            backend = self.method.get()
            result = [g for g in result if check_gas_backend_support(g, backend)[0]]

        return result

    def _get_backend_compatible_gas_list(self):
        """Return only gases compatible with the currently selected backend."""
        if not hasattr(self, 'method'):
            return list(self.gas_list)
        backend = self.method.get()
        return [g for g in self.gas_list if check_gas_backend_support(g, backend)[0]]

    def _update_gas_list(self):
        """Update gas listbox with available gases and count label."""
        self.gas_listbox.delete(0, tk.END)
        filtered = self._get_filtered_gas_list()
        for gas in filtered:
            self.gas_listbox.insert(tk.END, gas)
        total = len(self.gas_list)
        shown = len(filtered)
        if shown < total:
            self.gas_count_label.configure(text=f"{shown}/{total} gaz gösteriliyor")
        else:
            self.gas_count_label.configure(text=f"{total} gaz")
    
    # Event handlers
    
    def _on_gas_search(self, *args):
        """Handle gas search box key release and switch toggle."""
        search_term = self.search_var.get().lower()
        
        self.gas_listbox.delete(0, tk.END)
        base_list = self._get_filtered_gas_list()
        
        if search_term:
            filtered = [gas for gas in base_list if search_term in gas.lower()]
            for gas in filtered:
                self.gas_listbox.insert(tk.END, gas)
        else:
            for gas in base_list:
                self.gas_listbox.insert(tk.END, gas)
        shown = len(self.gas_listbox.get(0, tk.END))
        self.gas_count_label.configure(text=f"{shown} gaz listeleniyor")
    
    def _on_add_gas(self):
        """Handle add gas button click."""
        selection = self.gas_listbox.curselection()
        if not selection:
            from natural_gas_main.ui.dialogs import show_warning
            show_warning("Giriş Hatası", "Lütfen bir gaz seçin.")
            return

        gas_name = self.gas_listbox.get(selection[0])
        
        # Check for duplicates
        if gas_name in self.comp_rows:
            from natural_gas_main.ui.dialogs import show_warning
            show_warning("Giriş Hatası", f"{gas_name} zaten ekli.")
            return

        # Calculate remaining percentage for default value
        current_total = 0.0
        for row in self.comp_rows.values():
            try:
                current_total += float(row['var'].get().replace(',', '.'))
            except ValueError:
                pass
        remaining = max(0.0, 100.0 - current_total)
        default_val = f"{remaining:.4f}" if remaining > 0 else "0.0000"
        
        self._add_gas_row(gas_name, default_val)
        self._update_total_label()

    def _add_gas_row(self, gas_name: str, fraction_value: str):
        """Add a row to the composition scrollable frame."""
        row_frame = ctk.CTkFrame(self.comp_scroll_frame, fg_color="transparent")
        row_frame.pack(fill=tk.X, pady=2)
        
        # Name Label
        name_label = ctk.CTkLabel(row_frame, text=gas_name, width=110, anchor="w")
        name_label.pack(side=tk.LEFT)
        
        # Compatibility indicator
        compat_label = ctk.CTkLabel(row_frame, text="", width=18, font=("", 10))
        compat_label.pack(side=tk.LEFT)
        
        # Fraction Entry
        var = ctk.StringVar(value=fraction_value)
        var.trace_add("write", lambda *args: self._update_total_label())
        
        entry = ctk.CTkEntry(row_frame, textvariable=var, width=80)
        entry.pack(side=tk.LEFT, padx=(0, 5))
        # Enter moves focus to the next fraction row
        entry.bind("<Return>", lambda e, g=gas_name: self._on_fraction_enter(g))
        
        # Remove button
        def remove_row():
            self._on_remove_gas(gas_name)
            
        rm_btn = ctk.CTkButton(row_frame, text="X", width=30, fg_color="transparent", text_color="#F44336", hover_color="#303030", command=remove_row)
        rm_btn.pack(side=tk.LEFT)
        
        self.comp_rows[gas_name] = {
            'frame': row_frame,
            'entry': entry,
            'var': var,
            'name_label': name_label,
            'compat_label': compat_label
        }
        self._update_backend_compatibility()

    def _on_remove_gas(self, gas_name: str):
        """Handle remove gas button click."""
        if gas_name in self.comp_rows:
            self.comp_rows[gas_name]['frame'].destroy()
            del self.comp_rows[gas_name]
            self._update_total_label()
        self._update_backend_compatibility()
        self._on_gas_search()

    def _on_clear_all(self):
        """Clear all gases from composition."""
        for row in list(self.comp_rows.values()):
            row['frame'].destroy()
        self.comp_rows.clear()
        self._update_total_label()
        self._update_backend_compatibility()
        
    def _on_preset_selected(self, choice):
        """Auto-fill gas composition based on selected preset (built-in or custom)."""
        if choice == "Seçiniz...":
            self._active_custom_preset = None
            return
            
        custom = self._get_custom_presets()
        if choice in custom:
            self._on_clear_all()
            for gas, val in custom[choice].items():
                self._add_gas_row(gas, f"{val:.6f}")
            self._update_total_label()
            self._active_custom_preset = choice
            return
            
        presets = {
            "Tipik Doğal Gaz": {"Methane": 94.0, "Ethane": 4.0, "Propane": 1.0, "Nitrogen": 0.5, "CarbonDioxide": 0.5},
            "Zengin Gaz (LNG)": {"Methane": 88.0, "Ethane": 8.0, "Propane": 3.0, "n-Butane": 1.0},
            "BOTAŞ Standardı": {"Methane": 92.5, "Ethane": 5.0, "Propane": 1.5, "n-Butane": 0.5, "Nitrogen": 0.5}
        }
        
        if choice in presets:
            self._on_clear_all()
            for gas, val in presets[choice].items():
                # Ensure the gas is added even if not in the visible listbox
                self._add_gas_row(gas, str(val))
            self._update_total_label()
            
        self._active_custom_preset = None
        self.preset_var.set("Seçiniz...")
    
    # --- Custom preset management -----------------------------------------

    PRESET_PREFS_KEY = "custom_presets"

    def _get_custom_presets(self) -> dict:
        """Return the user's saved composition templates."""
        from natural_gas_main.config import preferences
        presets = preferences.get_preference(self.PRESET_PREFS_KEY, {})
        return presets if isinstance(presets, dict) else {}

    def _refresh_preset_combo(self) -> None:
        """Reload the preset dropdown including custom templates."""
        values = ["Seçiniz...", "Tipik Doğal Gaz", "BOTAŞ Standardı", "Zengin Gaz (LNG)"]
        values += sorted(self._get_custom_presets().keys())
        self.preset_combo.configure(values=values)
        self.preset_var.set("Seçiniz...")

    def _on_save_custom_preset(self) -> None:
        """Save the current composition as a named, reusable template."""
        import tkinter.simpledialog as sd
        from natural_gas_main.ui.dialogs import show_warning, show_info
        from natural_gas_main.config import preferences

        name = sd.askstring("Şablon Kaydet", "Şablon adı:", parent=self)
        if not name or not name.strip():
            return
        name = name.strip()

        comp = {}
        for gas_name, row in self.comp_rows.items():
            try:
                comp[gas_name] = float(row['var'].get().replace(',', '.') or 0)
            except ValueError:
                comp[gas_name] = 0.0
        if not comp:
            show_warning("Şablon", "Kaydedilecek gaz bileşeni yok.")
            return

        presets = self._get_custom_presets()
        presets[name] = comp
        preferences.set_preference(self.PRESET_PREFS_KEY, presets)
        self._refresh_preset_combo()
        show_info("Şablon", f"'{name}' şablonu kaydedildi.")

    def _on_delete_custom_preset(self) -> None:
        """Delete the currently selected custom template."""
        from natural_gas_main.config import preferences
        from natural_gas_main.ui.dialogs import show_warning, show_info

        presets = self._get_custom_presets()
        if not presets:
            show_warning("Şablon", "Kayıtlı özel şablon yok.")
            return
        name = self.preset_var.get()
        if name not in presets and self._active_custom_preset in presets:
            name = self._active_custom_preset
        if name in presets:
            del presets[name]
            preferences.set_preference(self.PRESET_PREFS_KEY, presets)
            self._active_custom_preset = None
            self._refresh_preset_combo()
            show_info("Şablon", f"'{name}' şablonu silindi.")
        else:
            show_warning("Şablon", "Lütfen açılır menüden silinecek özel şablonu seçin.")

    # --- Composition ergonomics -------------------------------------------

    def _on_normalize_fractions(self) -> None:
        """Scale all fractions so the total is exactly 100%."""
        from natural_gas_main.ui.dialogs import show_warning, show_info

        raw_fractions = []
        for gas_name, row in self.comp_rows.items():
            try:
                frac = float(row['var'].get().replace(',', '.') or 0)
            except ValueError:
                frac = 0.0
            if not math.isfinite(frac) or frac < 0:
                frac = 0.0
            raw_fractions.append((gas_name, frac))
        if not raw_fractions:
            return

        total = sum(frac for _, frac in raw_fractions)
        if total <= 0:
            show_warning("Normalleştirme", "Toplam yüzde sıfır veya negatif olduğu için normalleştirme yapılamıyor.")
            return

        try:
            scale = 100.0 / total
            components = [
                GasComponent(name=gas_name, fraction=round(frac * scale, 6))
                for gas_name, frac in raw_fractions
            ]
            normalized = GasMixture(
                components=components,
                fraction_type=self.fraction_type_var.get()
            )
        except Exception as e:
            show_warning("Normalleştirme", f"Normalleştirme yapılamadı: {e}")
            return

        for comp in normalized.components:
            if comp.name in self.comp_rows:
                self.comp_rows[comp.name]['var'].set(f"{comp.fraction:.6f}")
        self._update_total_label()
        show_info("Normalleştirme", "Tüm oranlar toplamı %100 olacak şekilde ölçeklendi.")

    def _on_paste_from_clipboard(self) -> None:
        """Parse gas composition pasted from Excel / chromatograph clipboard."""
        from natural_gas_main.ui.dialogs import show_warning, show_info

        try:
            text = self.clipboard_get()
        except Exception:
            show_warning("Pano", "Panoda metin bulunamadı.")
            return

        parsed = self._parse_composition_text(text)
        if not parsed:
            show_warning(
                "Pano",
                "Panodan gaz bileşeni ayrıştırılamadı.\n"
                "Örn. 'Metan 92.5' veya 'CO2\\t0.5' biçimlerini kullanın."
            )
            return

        added = 0
        updated = 0
        for name, frac in parsed:
            if name in self.comp_rows:
                self.comp_rows[name]['var'].set(f"{frac:.6f}")
                updated += 1
            else:
                self._add_gas_row(name, f"{frac:.6f}")
                added += 1
        self._update_total_label()
        show_info("Pano", f"{added} gaz eklendi, {updated} gaz güncellendi.")

    def _parse_composition_text(self, text: str) -> List[Tuple[str, float]]:
        """Parse 'Name number' / 'CO2<TAB>0.5' lines into (CoolProp_name, percent)."""
        import re as _re
        from natural_gas_main.models.gas_data import COOLPROP_NAME_MAP

        result = []
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            tokens = [t for t in _re.split(r'[\t,;:]|\s+', line) if t]
            i = 0
            while i < len(tokens):
                tok = tokens[i]
                cleaned = tok.replace(',', '.').replace('%', '')
                try:
                    number = float(cleaned)
                    # Number followed by name: "92.5 Metan"
                    if i + 1 < len(tokens) and math.isfinite(number) and 0 <= number <= 100:
                        name_tok = tokens[i + 1]
                        cp_name = GasMixture._exact_coolprop_name(name_tok)
                        if cp_name is not None:
                            result.append((cp_name, number))
                            i += 2
                            continue
                    i += 1
                except ValueError:
                    # Name followed by number: "Metan 92.5"
                    if i + 1 < len(tokens):
                        num_tok = tokens[i + 1].replace(',', '.').replace('%', '')
                        try:
                            number = float(num_tok)
                        except ValueError:
                            i += 1
                            continue
                        cp_name = GasMixture._exact_coolprop_name(tok)
                        if cp_name is not None and math.isfinite(number) and 0 <= number <= 100:
                            result.append((cp_name, number))
                        i += 2
                        continue
                    i += 1
        return result

    def _on_fraction_enter(self, current_name: str) -> None:
        """Move focus to the next fraction entry on Enter."""
        names = list(self.comp_rows.keys())
        try:
            idx = names.index(current_name)
        except ValueError:
            return
        if idx + 1 < len(names):
            self.comp_rows[names[idx + 1]]['entry'].focus_set()

    def _on_fraction_type_change(self) -> None:
        """Convert existing fractions when switching between molar and mass basis."""
        from natural_gas_main.ui.dialogs import show_warning
        from natural_gas_main.models.calculator import get_cached_molar_mass

        target = self.fraction_type_var.get()
        rows = {}
        for gas_name, row in self.comp_rows.items():
            try:
                rows[gas_name] = float(row['var'].get().replace(',', '.') or 0)
            except ValueError:
                rows[gas_name] = 0.0
        if not rows or all(v == 0 for v in rows.values()):
            return

        # Cached per-component lookup: one CoolProp query per fluid ever,
        # then O(1). A single bad gas no longer aborts the whole conversion.
        molar_masses = {}
        failed = []
        for name in rows:
            cp_name = GasMixture._format_gas_name_for_coolprop(name)
            try:
                molar_masses[name] = get_cached_molar_mass(cp_name)
            except Exception as e:
                failed.append(name)
                self.logger.warning(f"Molar mass unavailable for {name}: {e}")

        if not molar_masses:
            prev = "mass" if target == "molar" else "molar"
            self.fraction_type_var.set(prev)
            show_warning(
                "Oran Dönüşümü",
                "Molar/kütlesel dönüşüm yapılamadı (CoolProp hatası). "
                "Değerler korundu."
            )
            return

        total_basis = 0.0
        converted = {}
        for name, frac in rows.items():
            if name not in molar_masses:
                continue  # failed gas keeps its original value
            if target == "mass":
                # molar % -> mass %
                converted[name] = frac * molar_masses[name]
            else:
                # mass % -> molar %
                converted[name] = frac / molar_masses[name]
            total_basis += converted[name]

        if total_basis <= 0:
            return

        # Preserve the original total instead of silently normalizing
        original_total = sum(rows.values())
        for name, value in converted.items():
            self.comp_rows[name]['var'].set(
                f"{value / total_basis * original_total:.6f}"
            )
        self._update_total_label()
        if failed:
            show_warning(
                "Oran Dönüşümü",
                f"Bazı gazlar dönüştürülemedi ({', '.join(failed)}); "
                f"bu satırlar eski değerinde bırakıldı."
            )
        
    def _update_total_label(self):
        """Update total composition label."""
        total = 0.0
        for gas_name, row in self.comp_rows.items():
            try:
                val = float((row['var'].get() or '0').replace(',', '.'))
                total += val
            except ValueError:
                pass
            
        self.total_label.configure(text=f"Toplam: {total:.4f}%")
        if abs(total - 100.0) > 0.0001:
            # Symbol prefix keeps the state readable without relying on colour
            # (colour-blind accessibility); red is a redundant reinforcement.
            self.total_label.configure(text=f"⚠ Toplam: {total:.4f}%", text_color="#F44336") # Red
        else:
            self.total_label.configure(text=f"✓ Toplam: {total:.4f}%", text_color="#4CAF50") # Green
            
        self._update_pie_chart()
        if self._on_change:
            self._on_change()
            
    def _update_pie_chart(self):
        """Update pie chart representation of gas mixture (auto-throttled)."""
        if self._pie_chart_scheduled is not None:
            return
        self._pie_chart_scheduled = self.after(60, self._draw_pie_chart)

    def _draw_pie_chart(self):
        self._pie_chart_scheduled = None
        self.pie_ax.clear()
        labels = []
        sizes = []
        for gas_name, row in self.comp_rows.items():
            try:
                val = float(row['var'].get().replace(',', '.') or 0)
                if val > 0.01:
                    labels.append(gas_name.split(' ')[0])
                    sizes.append(val)
            except ValueError:
                pass
        
        is_dark = ctk.get_appearance_mode() == "Dark"
        text_color = 'white' if is_dark else 'black'
        bg_col = '#2b2b2b' if is_dark else '#f0f0f0'
        
        if sum(sizes) > 0:
            wedges, texts, autotexts = self.pie_ax.pie(
                sizes, labels=labels, autopct='%1.1f%%', 
                startangle=90, textprops={'fontsize': 8}
            )
            for text in texts: text.set_color(text_color)
            for autotext in autotexts: autotext.set_color(text_color)
        else:
            # Empty state
            wedges, texts = self.pie_ax.pie([1], labels=["Bileşen Yok"], colors=[bg_col])
            for text in texts: text.set_color(text_color)
            
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            self.pie_fig.tight_layout()
        self.pie_canvas.draw()
    
    # Public methods for getting inputs
    
    def _update_pie_bg(self):
        """Update pie chart background to match current theme."""
        is_dark = ctk.get_appearance_mode() == "Dark"
        bg_col = '#2b2b2b' if is_dark else '#f0f0f0'
        self.pie_fig.patch.set_facecolor(bg_col)
        self.pie_ax.set_facecolor(bg_col)

    def _update_theme_colors(self):
        """Refresh theme-dependent widgets (gas listbox and pie chart) on mode change."""
        is_dark = ctk.get_appearance_mode() == "Dark"
        if hasattr(self, "gas_listbox"):
            self.gas_listbox.configure(
                bg="#2b2b2b" if is_dark else "white",
                fg="white" if is_dark else "black",
            )
        if hasattr(self, "pie_fig"):
            self._update_pie_bg()
            self._draw_pie_chart()

    def _on_standard_change(self, event=None):
        """Handle standard selection change and sync T/P fields."""
        selected = self.standard_var.get()
        
        if selected in config.STANDARD_CONDITIONS:
            params = config.STANDARD_CONDITIONS[selected]
            t_val = params["T"]
            p_val = params["P"]
            
            t_c = t_val - 273.15
            p_kpa = p_val / 1000.0
            p_psi = p_val / 6894.757
            
            info_text = f"Referans: {t_c:.2f}°C, {p_kpa:.3f} kPa ({p_psi:.3f} psi)"
            self.std_info_label.configure(text=info_text)

            if not hasattr(self, "temp_unit_var"):
                return

            temp_unit = self.temp_unit_var.get()
            if temp_unit == "°C":
                self.temp_var.set(f"{t_c:.2f}")
            elif temp_unit == "°F":
                self.temp_var.set(f"{t_c * 9 / 5 + 32:.2f}")
            elif temp_unit == "K":
                self.temp_var.set(f"{t_val:.2f}")

            # NOTE: must use the unit-aware inverse converter so gauge units
            # (bar(g)/psi(g)) get the atmospheric offset subtracted. Writing
            # the absolute standard pressure into a gauge field silently
            # doubles the operating pressure (~202650 Pa instead of 101325 Pa).
            press_unit = self.press_unit_var.get()
            p_display = converters.convert_pressure_from_Pa(p_val, press_unit)
            self.press_var.set(f"{p_display:.5f}")
        else:
            self.std_info_label.configure(text="Özel tanımlı standart koşullar")

    def get_mixture(self) -> GasMixture:
        """
        Get gas mixture from composition inputs.
        
        Returns:
            GasMixture object
            
        Raises:
            ValidationError: If composition is invalid
        """
        # Collect components
        components = []
        for gas_name, row in self.comp_rows.items():
            try:
                fraction_str = row['var'].get().replace(',', '.')
                fraction = float(fraction_str)
                components.append(GasComponent(name=gas_name, fraction=fraction))
            except ValueError:
                raise ValidationError("Gaz Kompozisyonu", f"{gas_name} için geçersiz sayısal değer.")
        
        if not components:
            raise ValidationError("Gaz Kompozisyonu", "En az bir gaz bileşeni eklemelisiniz.")
        
        # Create mixture
        mixture = GasMixture(
            components=components,
            fraction_type=self.fraction_type_var.get()
        )
        
        # Validate total
        mixture.validate_total()
        
        return mixture
    
    def get_standard_conditions(self) -> Tuple[float, float, str]:
        """
        Get selected standard conditions.
        
        Returns:
            Tuple of (Temperature K, Pressure Pa, Standard Name)
        """
        selected = self.standard_var.get()
        
        if selected in config.STANDARD_CONDITIONS:
            params = config.STANDARD_CONDITIONS[selected]
            return params["T"], params["P"], selected
        else:
            # Custom or fallback
            return config.T_STANDARD, config.P_STANDARD, "Özel"

    def get_temperature_k(self) -> float:
        """
        Get temperature in Kelvin.
        
        Returns:
            Temperature in Kelvin
            
        Raises:
            ValidationError: If temperature is invalid
        """
        try:
            val = float(self.temp_var.get().replace(',', '.'))
            unit = self.temp_unit_var.get()
            temp_k = converters.convert_temperature_to_K(val, unit)
        except Exception as e:
            if isinstance(e, ValidationError): raise
            raise ValidationError("Sıcaklık", "Geçersiz değer")
        # Range/finite check is shared with the calculation engine so the UI
        # rejects unphysical values before a calculation is ever started.
        validators.validate_temperature(temp_k)
        return temp_k

    def get_pressure_pa(self) -> float:
        """
        Get pressure in Pascals.
        
        Returns:
            Pressure in Pascals
            
        Raises:
            ValidationError: If pressure is invalid
        """
        try:
            val = float(self.press_var.get().replace(',', '.'))
            unit = self.press_unit_var.get()
            press_pa = converters.convert_pressure_to_Pa(val, unit)
        except Exception as e:
            if isinstance(e, ValidationError): raise
            raise ValidationError("Basınç", "Geçersiz değer")
        validators.validate_pressure(press_pa)
        return press_pa

    def get_volume_m3(self) -> Optional[float]:
        """
        Get volume in cubic meters (optional).
        
        Returns:
            Volume in m³ or None if not provided
            
        Raises:
            ValidationError: If volume is invalid
        """
        # Assuming self.volume_entry is still the entry widget for volume
        vol_str = self.volume_entry.get().strip()
        
        if not vol_str:
            return None
            
        try:
            val = float(vol_str.replace(',', '.'))
            unit = self.vol_unit_var.get()
            
            # Convert to m3
            val_m3 = convert_volume_to_m3(val, unit)
        except ValueError:
            raise ValidationError("Hacim", "Geçersiz sayısal değer")
        
        # Shared finite + range validation (config-driven bounds).
        validators.validate_volume(val_m3)
        return val_m3
    
    def get_backend(self) -> str:
        """
        Get selected backend.
        
        Returns:
            Backend name
            
        Raises:
            ValidationError: If backend is invalid
        """
        backend = self.method.get() # Assuming self.method is still the correct variable
        validators.validate_backend(backend)
        return backend
    
    def set_backend(self, backend: str) -> None:
        """
        Set backend selection.
        
        Args:
            backend: Backend name to set
        """
        self.method.set(backend)
    
    def _on_backend_change(self, *args):
        """Update backend info label and compatibility indicators when selection changes."""
        backend = self.method.get()
        if backend in NEQSIM_EOS_REGISTRY:
            info = NEQSIM_EOS_REGISTRY[backend]
            self.backend_info_label.configure(
                text=f"[{info['group']}] {info['desc']}"
            )
        else:
            groups = {
                "GERG-2008": "AGA8 (pyaga8)",
                "AGA8-Detail": "AGA8 (pyaga8)",
                "HEOS": "CoolProp Helmholtz",
                "SRK": "CoolProp SRK",
                "PR": "CoolProp PR",
            }
            group = groups.get(backend, "CoolProp/AGA8")
            self.backend_info_label.configure(text=f"[{group}]")
        self._update_backend_compatibility()
        self._on_gas_search()

    def _update_backend_compatibility(self):
        """Update gas row color indicators and status label based on backend support."""
        if not hasattr(self, 'method'):
            return
        backend = self.method.get()
        unsupported = []
        is_dark = ctk.get_appearance_mode() == "Dark"
        default_fg = "#DCE4EE" if is_dark else "#1A1A1A"
        for gas_name, row in self.comp_rows.items():
            supported, reason = check_gas_backend_support(gas_name, backend)
            if supported:
                row['name_label'].configure(text_color=default_fg)
                row['compat_label'].configure(text="✓", text_color="#4CAF50")
            else:
                row['name_label'].configure(text_color="#FF9800")
                row['compat_label'].configure(text="✗", text_color="#F44336")
                unsupported.append(gas_name)

        if unsupported:
            names = ", ".join(unsupported)
            total = len(self.comp_rows)
            self.compat_status_label.configure(
                text=f"⚠ {len(unsupported)}/{total} bileşen desteklenmiyor: {names}",
                text_color="#FF9800"
            )
        elif self.comp_rows:
            self.compat_status_label.configure(
                text="✓ Tüm bileşenler bu yöntemle uyumlu",
                text_color="#4CAF50"
            )
        else:
            self.compat_status_label.configure(text="")

    def get_all_inputs(self) -> dict:
        """
        Get all inputs as dictionary.
        
        Returns:
            Dictionary with all input values
        """
        return {
            'mixture': self.get_mixture(),
            'temperature_k': self.get_temperature_k(),
            'pressure_pa': self.get_pressure_pa(),
            'volume_m3': self.get_volume_m3(),
            'backend': self.get_backend(),
        }
    
    def get_save_data(self) -> dict:
        """
        Get all inputs in a format suitable for saving to file.
        
        Returns:
            Dictionary with serializable input values
        """
        # Collect composition
        composition = []
        for gas_name, row in self.comp_rows.items():
            try:
                fraction = float(row['var'].get().replace(',','.'))
            except Exception: fraction = 0.0
            composition.append({
                "name": gas_name,
                "fraction": fraction
            })
        
        # Collect other settings
        data = {
            "composition": composition,
            "fraction_type": self.fraction_type_var.get(),
            "standard": self.standard_var.get(),
            "temperature": {
                "value": self.temp_var.get(),
                "unit": self.temp_unit_var.get()
            },
            "pressure": {
                "value": self.press_var.get(),
                "unit": self.press_unit_var.get()
            },
            "volume": {
                "value": self.volume_entry.get().strip(),
                "unit": self.vol_unit_var.get()
            },
            "backend": self.method.get()
        }
        
        return data
    
    def set_load_data(self, data: dict) -> None:
        """
        Load inputs from a dictionary (typically from a saved file).
        
        Args:
            data: Dictionary with saved input values
        """
        # Clear existing composition
        self._on_clear_all()
        
        # Load composition
        composition = data.get("composition", [])
        for comp in composition:
            name = comp.get("name", "")
            fraction = comp.get("fraction", 0.0)
            self._add_gas_row(name, f"{fraction:.4f}")
        
        self._update_total_label()
        
        # Load fraction type
        if "fraction_type" in data:
            self.fraction_type_var.set(data["fraction_type"])
        
        # Load standard
        if "standard" in data:
            self.standard_var.set(data["standard"])
            self._on_standard_change()
        
        # Load temperature
        if "temperature" in data:
            temp_data = data["temperature"]
            if "value" in temp_data:
                self.temp_var.set(temp_data["value"])
            if "unit" in temp_data:
                self.temp_unit_var.set(temp_data["unit"])
        
        # Load pressure
        if "pressure" in data:
            press_data = data["pressure"]
            if "value" in press_data:
                self.press_var.set(press_data["value"])
            if "unit" in press_data:
                self.press_unit_var.set(press_data["unit"])
        
        # Load volume (always clear stale entry even if saved volume is empty)
        self.volume_entry.delete(0, "end")
        if "volume" in data:
            vol_data = data["volume"]
            if isinstance(vol_data, dict):
                if "value" in vol_data and vol_data["value"] not in (None, ""):
                    self.volume_entry.insert(0, str(vol_data["value"]))
                if "unit" in vol_data:
                    self.vol_unit_var.set(vol_data["unit"])
            elif vol_data not in (None, ""):
                self.volume_entry.insert(0, str(vol_data))
        
        # Load backend
        if "backend" in data:
            self.method.set(data["backend"])

