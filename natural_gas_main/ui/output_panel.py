"""
Output panel component.

Displays calculation results in a TreeView widget with selectable unit systems.
"""

import logging
import math
import queue
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
from typing import List, Tuple, Optional
from threading import Lock
from collections import deque
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
import numpy as np

from natural_gas_main.models.calculation_result import CalculationResult, PhaseEnvelopeData


class OutputPanel(ctk.CTkFrame):
    """
    Output panel for displaying calculation results.
    
    Shows results in a TreeView with columns: Property, Value, Unit
    """
    
    def __init__(self, parent, *args, **kwargs):
        """
        Initialize output panel.
        
        Args:
            parent: Parent widget
        """
        super().__init__(parent, *args, **kwargs)
        
        # Store current result for re-displaying with different units
        self.current_result: Optional[CalculationResult] = None
        
        self.create_widgets()
    
    def create_widgets(self):
        """Create and layout widgets."""
        # Main label frame
        main_frame = ctk.CTkFrame(self)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        ctk.CTkLabel(main_frame, text="5. Hesaplama Sonuçları", font=ctk.CTkFont(weight="bold")).pack(anchor="w", padx=10, pady=(5, 5))
        
        # Notebook for tabs
        self.notebook = ctk.CTkTabview(main_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        
        # ============== TAB 1: Results ==============
        self.notebook.add("Sonuçlar")
        results_tab = self.notebook.tab("Sonuçlar")
        
        # --- KPI DASHBOARD ---
        self.kpi_frame = ctk.CTkFrame(results_tab, fg_color="transparent")
        self.kpi_frame.pack(fill=tk.X, pady=(0, 10))
        
        # KPI variables
        self.kpis = {
            "Z-Faktörü": {"var": ctk.StringVar(value="-"), "unit": "", "title_var": ctk.StringVar(value="Z-Faktörü")},
            "Yoğunluk": {"var": ctk.StringVar(value="-"), "unit": "kg/m³", "title_var": ctk.StringVar(value="Yoğunluk")},
            "Mol Kütlesi": {"var": ctk.StringVar(value="-"), "unit": "kg/mol", "title_var": ctk.StringVar(value="Mol Kütlesi")},
            "HHV": {"var": ctk.StringVar(value="-"), "unit": "MJ/Sm³", "title_var": ctk.StringVar(value="HHV")}
        }
        
        for i, (title, data) in enumerate(self.kpis.items()):
            card = ctk.CTkFrame(self.kpi_frame, corner_radius=10, fg_color=("gray85", "gray25"))
            card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)
            
            ctk.CTkLabel(card, textvariable=data["title_var"], font=ctk.CTkFont(size=12)).pack(pady=(5, 0))
            ctk.CTkLabel(
                card, 
                textvariable=data["var"], 
                font=ctk.CTkFont(size=18, weight="bold"),
                text_color="#4CAF50"
            ).pack()
            
            # Unit label var since we want to change it dynamically
            data["unit_var"] = ctk.StringVar(value=data["unit"])
            ctk.CTkLabel(card, textvariable=data["unit_var"], font=ctk.CTkFont(size=10)).pack(pady=(0, 5))

        # --- NOTICE BANNER (non-modal info, replaces success-path popups) ---
        self.notice_frame = ctk.CTkFrame(results_tab, fg_color=("gray85", "gray25"))
        self.notice_var = ctk.StringVar(value="")
        self._notice_visible = False
        notice_inner = ctk.CTkFrame(self.notice_frame, fg_color="transparent")
        notice_inner.pack(fill=tk.X, padx=5, pady=5)
        ctk.CTkLabel(
            notice_inner,
            text="ⓘ Bilgi:",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(side=tk.LEFT, padx=(5, 5))
        self.notice_label = ctk.CTkLabel(
            notice_inner,
            textvariable=self.notice_var,
            font=ctk.CTkFont(size=11),
            wraplength=600,
            justify="left",
        )
        self.notice_label.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        ctk.CTkButton(
            notice_inner,
            text="Kapat ✕",
            width=70,
            command=self.clear_notices,
        ).pack(side=tk.RIGHT, padx=5)
        
        # --- UNIT SELECTOR & TREEVIEW ---
        unit_select_frame = ctk.CTkFrame(results_tab, fg_color="transparent")
        self._unit_select_frame = unit_select_frame
        unit_select_frame.pack(fill=tk.X, pady=(0, 5))
        
        ctk.CTkLabel(unit_select_frame, text="Birim Sistemi:").pack(side=tk.LEFT, padx=(0, 5))
        
        self.unit_system_var = ctk.StringVar(value="SI")
        unit_combo = ctk.CTkComboBox(
            unit_select_frame,
            variable=self.unit_system_var,
            values=["SI", "Imperial", "Mixed"],
            state="readonly",
            width=150,
            command=self._on_unit_change
        )
        unit_combo.pack(side=tk.LEFT)
        
        self._update_treeview_style()

        # TreeView with columns
        cols = ("Özellik", "Değer", "Birim")
        self.results_tree = ttk.Treeview(
            results_tab,
            columns=cols,
            show="headings",
            height=15
        )
        
        # Configure columns
        self.results_tree.heading("Özellik", text="Özellik")
        self.results_tree.heading("Değer", text="Değer")
        self.results_tree.heading("Birim", text="Birim")
        
        self.results_tree.column("Özellik", width=250, minwidth=120)
        self.results_tree.column("Değer", width=170, minwidth=80)
        self.results_tree.column("Birim", width=120, minwidth=60)
        
        # Scrollbar for results
        scrollbar = ttk.Scrollbar(
            results_tab,
            orient=tk.VERTICAL,
            command=self.results_tree.yview
        )
        self.results_tree.configure(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.results_tree.pack(fill=tk.BOTH, expand=True)
        
        # Right-click context menu: copy table to clipboard (TSV/Excel friendly)
        self._results_menu = tk.Menu(self, tearoff=0)
        self._results_menu.add_command(
            label="Tabloyu Kopyala (TSV)",
            command=self._copy_table_to_clipboard
        )
        self.results_tree.bind("<Button-3>", self._show_results_menu)
        self.results_tree.bind("<Button-2>", self._show_results_menu)
        self.results_tree.bind("<Control-Button-1>", self._show_results_menu)
        
        # Auto-resize columns on window resize
        results_tab.bind("<Configure>", lambda e: self._auto_resize_columns())
        
        # --- SECONDARY TREEVIEW FOR COMPARISON ---
        comp_frame = ctk.CTkFrame(results_tab, fg_color="transparent")
        comp_frame.pack(fill=tk.X, pady=(10, 0))
        ctk.CTkLabel(comp_frame, text="Yöntem Karşılaştırması (Z-Faktörü ve Temel Değerler)", font=ctk.CTkFont(weight="bold")).pack(anchor="w")

        # Container so the comparison matrix can scroll both vertically and
        # horizontally (13 columns do not fit a narrow panel).
        comp_container = ctk.CTkFrame(results_tab, fg_color="transparent")
        comp_container.pack(fill=tk.X, pady=(5, 5))
        comp_container.grid_rowconfigure(0, weight=1)
        comp_container.grid_columnconfigure(0, weight=1)

        comp_cols = ("Özellik", "Birim", "NQ-GERG", "NQ-SRK", "NQ-PR", "NQ-CPA", "GERG", "AGA8", "HEOS", "SRK", "PR", "Katz", "DAK")
        self.comp_tree = ttk.Treeview(
            comp_container,
            columns=comp_cols,
            show="headings",
            height=6
        )
        
        for col in comp_cols:
            self.comp_tree.heading(col, text=col)
            # Fixed-ish widths with stretch disabled: when the panel is narrow
            # the columns keep a readable width and scroll horizontally instead
            # of being squashed into unreadable slivers.
            if col == "Özellik":
                self.comp_tree.column(col, width=130, minwidth=110, stretch=False)
            elif col == "Birim":
                self.comp_tree.column(col, width=55, minwidth=45, stretch=False)
            else:
                self.comp_tree.column(col, width=72, minwidth=60, stretch=False)

        self.comp_tree.grid(row=0, column=0, sticky="nsew")

        comp_vscroll = ttk.Scrollbar(
            comp_container,
            orient=tk.VERTICAL,
            command=self.comp_tree.yview
        )
        comp_vscroll.grid(row=0, column=1, sticky="ns")

        comp_hscroll = ttk.Scrollbar(
            comp_container,
            orient=tk.HORIZONTAL,
            command=self.comp_tree.xview
        )
        comp_hscroll.grid(row=1, column=0, sticky="ew")

        self.comp_tree.configure(
            yscrollcommand=comp_vscroll.set,
            xscrollcommand=comp_hscroll.set
        )
        
        # Configure tag styles
        self.results_tree.tag_configure(
            'header',
            background='#3c3c3c' if ctk.get_appearance_mode() == "Dark" else '#E0E0E0',
            font=('TkDefaultFont', 9, 'bold')
        )
        self.results_tree.tag_configure(
            'error_header',
            background='#5c2b2b' if ctk.get_appearance_mode() == "Dark" else '#FFCCCC',
            foreground='white' if ctk.get_appearance_mode() == "Dark" else 'black',
            font=('TkDefaultFont', 9, 'bold')
        )
        
        # ============== TAB 2: Faz Diyagramı ==============
        self.notebook.add("Faz Diyagramı")
        phase_tab = self.notebook.tab("Faz Diyagramı")
        
        self.phase_fig = Figure(figsize=(5, 4), dpi=100)
        self.phase_ax = self.phase_fig.add_subplot(111)
        
        # Theme configuration for plot
        bg_col = '#2b2b2b' if ctk.get_appearance_mode() == "Dark" else '#f0f0f0'
        fg_col = 'white' if ctk.get_appearance_mode() == "Dark" else 'black'
        
        self.phase_fig.patch.set_facecolor(bg_col)
        self.phase_ax.set_facecolor(bg_col)
        self.phase_ax.tick_params(colors=fg_col)
        for spine in self.phase_ax.spines.values():
            spine.set_edgecolor(fg_col)
        self.phase_ax.xaxis.label.set_color(fg_col)
        self.phase_ax.yaxis.label.set_color(fg_col)
        
        # Add canvas
        self.phase_canvas = FigureCanvasTkAgg(self.phase_fig, master=phase_tab)
        self.phase_canvas.draw()
        
        # Add toolbar
        toolbar_frame = ctk.CTkFrame(phase_tab)
        toolbar_frame.pack(side=tk.TOP, fill=tk.X)
        self.phase_toolbar = NavigationToolbar2Tk(self.phase_canvas, toolbar_frame)
        self.phase_toolbar.update()
        
        self.phase_canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # Responsive resize for phase diagram
        def _on_phase_resize(event):
            w = event.width / self.phase_fig.dpi
            h = event.height / self.phase_fig.dpi
            if w > 3.0 and h > 2.0:
                self.phase_fig.set_size_inches(w, h)
                self.phase_canvas.draw_idle()
        phase_tab.bind("<Configure>", _on_phase_resize, "+")

        # ============== TAB 3: Loglar ==============
        self.notebook.add("Loglar")
        logs_tab = self.notebook.tab("Loglar")
        
        # Log level filter
        filter_frame = ctk.CTkFrame(logs_tab, fg_color="transparent")
        filter_frame.pack(fill=tk.X, pady=(0, 5))
        
        ctk.CTkLabel(filter_frame, text="Seviye:").pack(side=tk.LEFT, padx=(0, 5))
        
        self.log_level_var = ctk.StringVar(value="Tümü")
        level_combo = ctk.CTkComboBox(
            filter_frame,
            variable=self.log_level_var,
            values=["Tümü", "DEBUG", "INFO", "UYARI", "HATA"],
            state="readonly",
            width=100,
            command=self._on_log_level_change
        )
        level_combo.pack(side=tk.LEFT)
        
        # Clear button
        ctk.CTkButton(
            filter_frame,
            text="Temizle",
            command=self._clear_logs,
            width=80
        ).pack(side=tk.RIGHT, padx=5)
        
        # Auto-scroll checkbox
        self.auto_scroll_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            filter_frame,
            text="Otomatik Kaydır",
            variable=self.auto_scroll_var
        ).pack(side=tk.RIGHT, padx=10)
        
        # Log text widget
        log_frame = ctk.CTkFrame(logs_tab)
        log_frame.pack(fill=tk.BOTH, expand=True)
        
        self.log_text = tk.Text(
            log_frame,
            wrap=tk.WORD,
            height=20,
            font=('Consolas', 9),
            state=tk.DISABLED,
            bg="#1e1e1e" if ctk.get_appearance_mode() == "Dark" else "white",
            fg="#d4d4d4" if ctk.get_appearance_mode() == "Dark" else "black",
            relief="flat",
            padx=5, pady=5
        )
        
        log_scrollbar = ctk.CTkScrollbar(log_frame, command=self.log_text.yview)
        log_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.configure(yscrollcommand=log_scrollbar.set)
        
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Configure log text tags for colors
        is_dark = ctk.get_appearance_mode() == "Dark"
        self.log_text.tag_configure("DEBUG", foreground="#888888")
        self.log_text.tag_configure("INFO", foreground="#d4d4d4" if is_dark else "#000000")
        self.log_text.tag_configure("WARNING", foreground="#CC8800")
        self.log_text.tag_configure("ERROR", foreground="#CC0000")
        self.log_text.tag_configure("CRITICAL", foreground="#FF0000", background="#FFEEEE")
        
        # Setup logging handler
        self._setup_log_handler()
    
    def _setup_log_handler(self):
        """Setup custom logging handler to capture logs to Text widget."""
        self.log_records = deque(maxlen=2000)
        self._log_lock = Lock()
        self._pending_logs: queue.SimpleQueue = queue.SimpleQueue()
        self._log_poll_after_id = None
        
        # Level name to numeric mapping
        self.level_map = {
            "Tümü": 0,
            "DEBUG": logging.DEBUG,
            "INFO": logging.INFO,
            "UYARI": logging.WARNING,
            "HATA": logging.ERROR
        }
        
        panel = self  # Reference for inner class
        
        class TextHandler(logging.Handler):
            def emit(self, record):
                msg = self.format(record)
                level = record.levelname
                with panel._log_lock:
                    panel.log_records.append((msg, level, record.levelno))
                panel._pending_logs.put((msg, level, record.levelno))
        
        # Create and add handler
        self.text_handler = TextHandler()
        self.text_handler.setFormatter(
            logging.Formatter('%(asctime)s [%(levelname)s] %(name)s: %(message)s', datefmt='%H:%M:%S')
        )
        
        # Remove existing TextHandlers to prevent memory leaks and duplicates
        root_logger = logging.getLogger()
        for handler in root_logger.handlers[:]:
            if handler.__class__.__name__ == 'TextHandler':
                root_logger.removeHandler(handler)
                
        # Add to root logger
        root_logger.addHandler(self.text_handler)
        self._drain_log_queue()

    def _drain_log_queue(self):
        """Drain queued log records on the main Tkinter thread."""
        try:
            if not self.winfo_exists():
                return
            selected_level = self.log_level_var.get()
            min_level = self.level_map.get(selected_level, 0)
            appended = False
            while True:
                try:
                    msg, level, levelno = self._pending_logs.get_nowait()
                except queue.Empty:
                    break
                if levelno >= min_level:
                    if not appended:
                        self.log_text.configure(state=tk.NORMAL)
                        appended = True
                    self.log_text.insert(tk.END, msg + '\n', level)
            if appended:
                # Cap widget lines at 2000 to prevent unbounded memory growth
                line_count = int(self.log_text.index("end-1c").split(".")[0])
                if line_count > 2000:
                    self.log_text.delete("1.0", f"{line_count - 2000 + 1}.0")
                if self.auto_scroll_var.get():
                    self.log_text.see(tk.END)
                self.log_text.configure(state=tk.DISABLED)
            self._log_poll_after_id = self.after(100, self._drain_log_queue)
        except tk.TclError:
            self._log_poll_after_id = None
    
    def _on_log_level_change(self, event=None):
        """Handle log level filter change - refresh display."""
        selected_level = self.log_level_var.get()
        min_level = self.level_map.get(selected_level, 0)
        
        # Clear and re-display filtered logs
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        
        for msg, level, levelno in list(self.log_records):
            if levelno >= min_level:
                self.log_text.insert(tk.END, msg + '\n', level)
        
        if self.auto_scroll_var.get():
            self.log_text.see(tk.END)
        
        self.log_text.configure(state=tk.DISABLED)
    
    def _clear_logs(self):
        """Clear log text widget."""
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        with self._log_lock:
            self.log_records.clear()
        self.log_text.configure(state=tk.DISABLED)
    
    def display_results(self, result: CalculationResult) -> None:
        """
        Display calculation results in tree view.

        Args:
            result: Calculation result object
        """
        # Clear existing results
        self.clear_results()

        # Store result for unit switching
        self.current_result = result

        # Main table + KPIs depend on the unit system; comparison matrix and
        # phase envelope do not, so they are rendered once here.
        self._render_main_results(result)
        self._render_comparison(result)
        self._render_phase(result)

    def _render_main_results(self, result: CalculationResult) -> None:
        """Render the main results table + KPI cards (unit-system dependent)."""
        # Clear only the main results tree; keep comparison/phase intact so
        # unit switches don't rebuild the (unit-independent) comparison matrix.
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)

        # Get current unit system
        unit_system = self.unit_system_var.get()
        
        # Display Standard Info header
        std_info = "Standart: "
        if result.standard.standard_name:
            std_info += f"{result.standard.standard_name} "
        
        # Format T and P for display info
        t_c = result.standard.reference_temperature - 273.15
        p_kpa = result.standard.reference_pressure / 1000.0
        
        std_info += f"({t_c:.2f}°C, {p_kpa:.3f} kPa)"
        
        self.results_tree.insert(
            "",
            tk.END,
            values=(f"--- {std_info} ---", "", ""),
            tags=('header',)
        )
        
        # Get formatted results with selected unit system
        results_list = result.to_display_list(unit_system=unit_system)
        
        # Update KPIs
        # Reset KPIs
        for k in self.kpis: 
            self.kpis[k]["var"].set("-")
            
        self.kpis["Z-Faktörü"]["title_var"].set(f"Z-Faktörü\n({result.backend_used})")
        self.kpis["Yoğunluk"]["title_var"].set(f"Yoğunluk\n({result.backend_used})")
        self.kpis["Mol Kütlesi"]["title_var"].set(f"Mol Kütlesi\n({result.backend_used})")
        
        heating_method = result.heating.calculation_method if result.heating else "Bulunamadı"
        self.kpis["HHV"]["title_var"].set(f"HHV\n({heating_method})")
        
        # Find required values in display list
        for prop, val, unit in results_list:
            if "Sıkıştırılabilirlik" in prop:
                self.kpis["Z-Faktörü"]["var"].set(val)
            elif "Gerçek - ρ" in prop:
                self.kpis["Yoğunluk"]["var"].set(val)
                self.kpis["Yoğunluk"]["unit_var"].set(unit) # Update unit
            elif "Mol Kütlesi" in prop:
                self.kpis["Mol Kütlesi"]["var"].set(val)
            elif "(Hacimsel)" in prop and "HHV" in prop:
                self.kpis["HHV"]["var"].set(val)
                self.kpis["HHV"]["unit_var"].set(unit)
        
        # Insert into tree
        for prop_name, value, unit in results_list:
            if prop_name.startswith('-'):
                # Header row
                self.results_tree.insert("", tk.END, values=(prop_name, value, unit), tags=('header',))
            else:
                # Normal row
                self.results_tree.insert("", tk.END, values=(prop_name, value, unit))

    def _render_comparison(self, result: CalculationResult) -> None:
        """Render the Z-factor / property comparison matrix (unit-independent)."""
        # Clear comparison tree
        if hasattr(self, 'comp_tree'):
            for item in self.comp_tree.get_children():
                self.comp_tree.delete(item)

        # Populate Comparison Tree
        if hasattr(self, 'comp_tree') and result.z_factor_comparison:
            comp_methods = [
                ("neqsim-gerg2008", "NeqSim GERG-2008"),
                ("neqsim-srk", "NeqSim SRK"),
                ("neqsim-pr", "NeqSim PR"),
                ("neqsim-srk-cpa", "NeqSim CPA"),
                ("GERG-2008", "GERG-2008"),
                ("AGA8-Detail", "AGA8-Detail"),
                ("HEOS", "HEOS"),
                ("SRK", "SRK"),
                ("PR", "PR"),
                ("Standing-Katz ANN10", "Katz ANN10"),
                ("Dranchuk-Abou-Kassem", "DAK"),
            ]
            comp_map = {c.method: c for c in result.z_factor_comparison}
            
            def _get_val(method_name, attr_name, decimals):
                c = comp_map.get(method_name)
                if not c: return "-"
                val = getattr(c, attr_name, None)
                if val is None or (isinstance(val, float) and not math.isfinite(val)):
                    return "-"
                return f"{val:.{decimals}f}"
                
            rows = [
                ("Z-Faktörü", "-", "z_factor", 5),
                ("Yoğunluk (ρ)", "kg/m³", "density", 4),
                ("Mol Kütlesi (M)", "kg/mol", "molar_mass", 4),
                ("Entalpi (h)", "kJ/kg", "enthalpy", 4),
                ("Entropi (s)", "kJ/kg·K", "entropy", 4),
                ("İzobarik Isı Kap. (Cp)", "kJ/kg·K", "cp", 4),
            ]
            
            for row_name, unit, attr_name, decimals in rows:
                row_vals = [row_name, unit]
                for method_key, _ in comp_methods:
                    row_vals.append(_get_val(method_key, attr_name, decimals))
                self.comp_tree.insert("", tk.END, values=row_vals)

    def _render_phase(self, result: CalculationResult) -> None:
        """Render the phase envelope plot (unit-independent, always °C/bar)."""
        # Update Phase Envelope
        if result.phase_envelope:
            self._plot_phase_envelope(
                result.phase_envelope, 
                result.actual.temperature, 
                result.actual.pressure
            )
        else:
            self.phase_ax.clear()
            msg = "Faz diyagramı oluşturulamadı.\n1. Karışım HEOS için uygun olmayabilir.\n2. SRK/PR algoritmaları grafiği oluşturamamış olabilir."
            self.phase_ax.text(0.5, 0.5, msg, ha='center', va='center', color='red', transform=self.phase_ax.transAxes)
            self.phase_canvas.draw()
    
    def _on_unit_change(self, event=None) -> None:
        """
        Handle unit system change event.
        
        Only the main results table + KPIs depend on the unit system, so
        re-render just those. The comparison matrix (fixed SI) and the phase
        envelope (°C/bar) are deliberately left untouched to avoid a costly
        full rebuild and a redundant matplotlib redraw.
        """
        if self.current_result is not None:
            self._render_main_results(self.current_result)
    
    def display_error(self, error_message: str, log_lines: Optional[List[str]] = None) -> None:
        """
        Display error message and optional log lines.
        
        Args:
            error_message: Main error message
            log_lines: Optional list of log lines to display
        """
        self.clear_results()
        
        # Error header
        self.results_tree.insert(
            "",
            tk.END,
            values=("--- KRİTİK HESAPLAMA HATASI ---", "", ""),
            tags=('error_header',)
        )
        
        # Error message
        self.results_tree.insert(
            "",
            tk.END,
            values=("Hata Mesajı", str(error_message), "")
        )
        
        # Log lines if provided
        if log_lines:
            self.results_tree.insert(
                "",
                tk.END,
                values=("- SON HATA LOGU (İPUCU) -", "", ""),
                tags=('error_header',)
            )
            
            for line in log_lines:
                self.results_tree.insert(
                    "",
                    tk.END,
                    values=(line.strip(), "", "")
                )
    
    def show_notices(self, messages: List[str]) -> None:
        """Show non-modal info notices (replaces success-path popups).

        Args:
            messages: List of notice strings (empty hides the banner).
        """
        cleaned = [m.strip() for m in (messages or []) if m and m.strip()]
        if not cleaned:
            self.clear_notices()
            return
        self.notice_var.set(" • ".join(cleaned))
        if not self._notice_visible:
            try:
                unit_frame = getattr(self, "_unit_select_frame", None)
                if unit_frame is not None:
                    self.notice_frame.pack(
                        fill=tk.X, pady=(0, 5), before=unit_frame
                    )
                else:
                    self.notice_frame.pack(fill=tk.X, pady=(0, 5))
            except Exception:
                self.notice_frame.pack(fill=tk.X, pady=(0, 5))
            self._notice_visible = True

    def clear_notices(self) -> None:
        """Hide the notice banner."""
        self.notice_var.set("")
        if self._notice_visible:
            try:
                self.notice_frame.pack_forget()
            except Exception:
                pass
            self._notice_visible = False

    def clear_results(self) -> None:
        """Clear all results from tree view."""
        self.clear_notices()
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        if hasattr(self, 'comp_tree'):
            for item in self.comp_tree.get_children():
                self.comp_tree.delete(item)
    
    def get_results_as_list(self) -> List[Tuple[str, str, str]]:
        """
        Get current results as list of tuples.
        
        Returns:
            List of (property, value, unit) tuples
        """
        results = []
        for item in self.results_tree.get_children():
            values = self.results_tree.item(item)['values']
            results.append(tuple(values))
        return results

    def get_comparison_as_list(self) -> List[List[str]]:
        """
        Get the Z-factor / property comparison matrix (header + rows).

        Returns:
            List of lists where the first row is the column header.
        """
        if not hasattr(self, 'comp_tree'):
            return []
        rows: List[List[str]] = []
        columns = list(self.comp_tree["columns"])
        rows.append([str(c) for c in columns])
        for item in self.comp_tree.get_children():
            rows.append([str(v) for v in self.comp_tree.item(item)['values']])
        return rows

    def _show_results_menu(self, event) -> None:
        """Show the results-tree context menu at the pointer."""
        try:
            self._results_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self._results_menu.grab_release()

    def _copy_table_to_clipboard(self) -> None:
        """Copy the results table to the clipboard as TSV (Excel-compatible)."""
        lines = []
        for item in self.results_tree.get_children():
            values = self.results_tree.item(item)['values']
            lines.append("\t".join(str(v) for v in values))
        text = "\n".join(lines)
        self.clipboard_clear()
        self.clipboard_append(text)

    def shutdown(self) -> None:
        """Unregister the logging handler; call before the window is destroyed."""
        if getattr(self, "_log_poll_after_id", None) is not None:
            try:
                self.after_cancel(self._log_poll_after_id)
            except Exception:
                pass
            self._log_poll_after_id = None
        root_logger = logging.getLogger()
        try:
            root_logger.removeHandler(self.text_handler)
        except Exception:
            pass

    def _auto_resize_columns(self):
        """Dynamically resize tree columns to fit available width."""
        try:
            avail = self.results_tree.winfo_width() - 20
            if avail < 100:
                return
            self.results_tree.column("Özellik", width=int(avail * 0.46))
            self.results_tree.column("Değer", width=int(avail * 0.31))
            self.results_tree.column("Birim", width=int(avail * 0.23))

            avail_c = self.comp_tree.winfo_width() - 20
            if avail_c < 200:
                return
            # Keep Özellik/Birim readable and grow method columns only when
            # there is spare room; never shrink below the readable minimum so
            # the horizontal scrollbar (not column squash) handles narrow panels.
            self.comp_tree.column("Özellik", width=130)
            self.comp_tree.column("Birim", width=55)
            method_w = max(72, int((avail_c - 130 - 55) / 11))
            for col in ("NQ-GERG", "NQ-SRK", "NQ-PR", "NQ-CPA", "GERG", "AGA8", "HEOS", "SRK", "PR", "Katz", "DAK"):
                self.comp_tree.column(col, width=method_w)
        except tk.TclError:
            pass

    def _update_treeview_style(self):
        """Apply dark/light theme styling to Treeview widget."""
        style = ttk.Style()
        is_dark = ctk.get_appearance_mode() == "Dark"
        bg_color = "#2b2b2b" if is_dark else "#f0f0f0"
        fg_color = "white" if is_dark else "black"
        sel_bg = "#1f538d"
        
        style.theme_use("default")
        style.configure("Treeview",
                        background=bg_color,
                        foreground=fg_color,
                        rowheight=25,
                        fieldbackground=bg_color)
        style.map('Treeview', background=[('selected', sel_bg)])
        style.configure("Treeview.Heading",
                        background="#3c3c3c" if is_dark else "#d9d9d9",
                        foreground=fg_color,
                        relief="flat")
        style.map("Treeview.Heading",
                  background=[('active', "#4c4c4c" if is_dark else "#e0e0e0")])

    def _update_theme_colors(self):
        """Update phase envelope figure, log widget, and Treeview colours when appearance mode changes."""
        self._update_treeview_style()
        is_dark = ctk.get_appearance_mode() == "Dark"
        if hasattr(self, "results_tree"):
            self.results_tree.tag_configure(
                "header",
                background="#3c3c3c" if is_dark else "#E0E0E0",
                font=("TkDefaultFont", 9, "bold"),
            )
            self.results_tree.tag_configure(
                "error_header",
                background="#5c2b2b" if is_dark else "#FFCCCC",
                foreground="white" if is_dark else "black",
                font=("TkDefaultFont", 9, "bold"),
            )
        if hasattr(self, "log_text"):
            self.log_text.configure(
                bg="#1e1e1e" if is_dark else "white",
                fg="#d4d4d4" if is_dark else "black",
            )
            self.log_text.tag_configure("INFO", foreground="#d4d4d4" if is_dark else "#000000")
        bg_col = '#2b2b2b' if is_dark else '#f0f0f0'
        fg_col = 'white' if is_dark else 'black'
        self.phase_fig.patch.set_facecolor(bg_col)
        self.phase_ax.set_facecolor(bg_col)
        self.phase_ax.tick_params(colors=fg_col)
        for spine in self.phase_ax.spines.values():
            spine.set_edgecolor(fg_col)
        self.phase_ax.xaxis.label.set_color(fg_col)
        self.phase_ax.yaxis.label.set_color(fg_col)
        self.phase_ax.title.set_color(fg_col)
        legend = self.phase_ax.get_legend()
        if legend is not None:
            for text in legend.get_texts():
                text.set_color(fg_col)
        self.phase_canvas.draw()

    def _plot_phase_envelope(self, phase_env_data: PhaseEnvelopeData, current_t: float, current_p: float):
        """Plot phase envelope data."""
        self.phase_ax.clear()
        self._update_theme_colors()
        
        is_dark = ctk.get_appearance_mode() == "Dark"
        text_color = 'white' if is_dark else 'black'
        grid_color = '#444444' if is_dark else '#dddddd'
        
        # Convert K to C, Pa to bar for plotting
        T = np.array(phase_env_data.temperature_k) - 273.15
        p = np.array(phase_env_data.pressure_pa) / 100000.0
        
        # Operating point
        op_t = current_t - 273.15
        op_p = current_p / 100000.0
        
        # Plot full curve
        self.phase_ax.plot(T, p, 'b-', linewidth=2, label='Faz Sınırı (Çiğlenme/Kaynama)')
        
        # Plot critical point if exists
        if phase_env_data.critical_t and phase_env_data.critical_p:
            crit_t = phase_env_data.critical_t - 273.15
            crit_p = phase_env_data.critical_p / 100000.0
            self.phase_ax.plot(crit_t, crit_p, 'rD', markersize=8, label='Kritik Nokta')
            
        # Plot operating point
        self.phase_ax.plot(op_t, op_p, 'g*', markersize=12, label='İşletme Noktası')
        
        # Setup graph details
        self.phase_ax.set_title("Faz Diyagramı", color=text_color, fontweight='bold')
        self.phase_ax.set_xlabel("Sıcaklık (°C)", color=text_color)
        self.phase_ax.set_ylabel("Basınç (bar)", color=text_color)
        self.phase_ax.grid(True, linestyle='--', color=grid_color)
        
        self.phase_ax.set_yscale("log")
        from matplotlib.ticker import ScalarFormatter
        formatter = ScalarFormatter()
        formatter.set_scientific(False)
        self.phase_ax.yaxis.set_major_formatter(formatter)
        
        legend = self.phase_ax.legend(loc='best')
        if is_dark:
            for text in legend.get_texts():
                text.set_color("white")
                
        self.phase_fig.tight_layout()
        self.phase_canvas.draw()
        
    def save_phase_envelope_plot(self, file_path: str) -> bool:
        """Save current phase envelope plot to image file."""
        is_dark = ctk.get_appearance_mode() == "Dark"
        legend = self.phase_ax.get_legend()
        try:
            if is_dark:
                self.phase_fig.patch.set_facecolor('white')
                self.phase_ax.set_facecolor('white')
                self.phase_ax.tick_params(colors='black')
                for spine in self.phase_ax.spines.values():
                    spine.set_edgecolor('black')
                self.phase_ax.xaxis.label.set_color('black')
                self.phase_ax.yaxis.label.set_color('black')
                self.phase_ax.title.set_color('black')
                if legend is not None:
                    for text in legend.get_texts():
                        text.set_color('black')

            self.phase_fig.savefig(file_path, dpi=150, bbox_inches='tight')
            return True
        except Exception as e:
            logging.getLogger(__name__).error(f"Error saving plot: {e}")
            return False
        finally:
            if is_dark:
                bg_col = '#2b2b2b'
                fg_col = 'white'
                self.phase_fig.patch.set_facecolor(bg_col)
                self.phase_ax.set_facecolor(bg_col)
                self.phase_ax.tick_params(colors=fg_col)
                for spine in self.phase_ax.spines.values():
                    spine.set_edgecolor(fg_col)
                self.phase_ax.xaxis.label.set_color(fg_col)
                self.phase_ax.yaxis.label.set_color(fg_col)
                self.phase_ax.title.set_color(fg_col)
                if legend is not None:
                    for text in legend.get_texts():
                        text.set_color(fg_col)
                try:
                    self.phase_canvas.draw()
                except Exception:
                    pass
