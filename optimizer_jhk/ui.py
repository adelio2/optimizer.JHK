"""Active UI: real metrics only, on demand, with optional bounded refresh."""
import ctypes
import sys
import time
from pathlib import Path

import tkinter as tk
from tkinter import messagebox, ttk

from .diagnostics import GIB
from .live_metrics import LiveSampler
from .sampling import SingleFlight
from .report import ReportView, processor_name
from .premium_ui import Premium
from .navigation import SECTIONS, Workspace
from .health_view import HealthView
from .maintenance import build_maintenance
from .startup import describe_startup
from .home_review import HomeReview
from .startup_sources import list_sources, toggle
from . import action_help
from .appearance import TOKENS
from .design import FONT_SIZES, SPACE, font_spec
from .widgets import ACCENT, BG, BLUE, BORDER, CARD, MUTED, TEXT, ScrollPage, card, fluent_select, label, tile


class Application:
    def __init__(self, root, sampler=None, *, initial_read=True):
        self.root = root
        root._app = self
        self.initial_read = initial_read
        self.closed = False
        self.refresh_token = None
        self.poll_token = None
        self.columns = None
        self.sampler = sampler if sampler is not None else LiveSampler()
        self.worker = SingleFlight(self.sampler.sample)
        root.title("optimizer.JHK · Diagnóstico y mantenimiento")
        root.iconbitmap(default=str(Path(__file__).with_name("jhk.ico")))
        root.geometry(f"{min(1050, root.winfo_screenwidth()-40)}x{min(820, root.winfo_screenheight()-90)}")
        root.minsize(520, 420)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self._styles()
        self.workspace = Workspace(root)
        tabs = self.workspace.tabs
        pages = []
        for name in SECTIONS:
            page = ScrollPage(tabs)
            tabs.add(page.frame, text=name)
            pages.append(page)
        self.page, processes_page, startup_page, maintenance_page, health_page, report_page, self.performance, game, session, hardware, tools, comparison, plan = pages
        self.health = self.report = self.extra = None
        self.startup_job = self.startup_token = None
        self.built = {0}
        self.pending_startup = None
        self.can_close = lambda: True
        def navigate_section(name):
            tabs.select(SECTIONS.index(name))
        def maintenance():
            if 3 not in self.built:
                self.can_close, self.cleanup_link, self.tool_link = build_maintenance(maintenance_page.body, navigate_section)
                self.built.add(3)
        def open_cleanup():
            maintenance()
            self.cleanup_link()
        def open_tool(name):
            maintenance()
            self.tool_link(name)
        root.bind("<MouseWheel>", lambda e: pages[tabs.index("current")].wheel(e))
        body = self.page.body
        build = sys.getwindowsversion().build
        self.device_name = f"{processor_name()} · Windows {build}"
        self.device_line = tk.StringVar(value=self.device_name)
        hw_outer, hw_inner = tile(body, padx=SPACE["lg"], pady=SPACE["sm"])
        hw_outer.pack(fill="x", pady=(0, SPACE["sm"]))
        hw_row = tk.Frame(hw_inner, bg=CARD)
        hw_row.pack(fill="x")
        tk.Label(hw_row, text="\ue770", font=("Segoe MDL2 Assets", 15), bg=CARD, fg=ACCENT, takefocus=0).pack(side="left", padx=(0, SPACE["sm"]))
        tk.Label(hw_row, textvariable=self.device_line, bg=CARD, fg=TEXT, font=font_spec("body", bold=True, root=root), anchor="w", justify="left").pack(side="left", fill="x", expand=True)
        self.home = HomeReview(body, open_cleanup, lambda: tabs.select(startup_page.frame), self.manual_start)

        self.premium = Premium(root, tabs, self.performance, processes_page)
        self.premium.enabled.update(str(pages[i].frame) for i in (6,7,8,9))
        self.premium.game_page = game
        self.premium.session_page = session
        self.premium.hardware_page = hardware
        self.process_link = ttk.Button(body,text="Ver procesos",command=lambda:tabs.select(1))
        self.process_link.pack(anchor="w")
        self.auto = tk.BooleanVar(value=False)
        self.last_snapshot = None
        def build_manual():
            body = hardware.body
            buttons = tk.Frame(body, bg=BG)
            buttons.pack(fill="x", pady=(10, 8))
            self.read_button = ttk.Button(buttons, text="Actualizar", command=self.request)
            self.read_button.pack(side="left")
            ttk.Checkbutton(buttons, text="Actualizar cada 3 s", variable=self.auto, command=self.auto_changed).pack(side="left", padx=12)
            self.status = tk.StringVar(value="Sin lecturas todavía.")
            label(body, variable=self.status, color=MUTED, size=FONT_SIZES["caption"])
            self.observations = tk.StringVar(value="Esperando la primera lectura.")
            self.grid = tk.Frame(body, bg=BG)
            self.grid.pack(fill="x")
            self.cards = []
            self.values = {}
            self.hints = {}
            for key, title, hint in [
                ("ram", "RAM ocupada", "Esperando una lectura real"),
                ("disk", "Espacio libre en disco", "Esperando una lectura real"),
            ]:
                outer, inner = card(self.grid, title, "")
                self.cards.append(outer)
                self.values[key] = tk.StringVar(value="—")
                self.hints[key] = tk.StringVar(value=hint)
                label(inner, variable=self.values[key], size=FONT_SIZES["metric"], bold=True, mono=True)
                bar = ttk.Progressbar(inner, maximum=100, length=96,
                                      style="Disk.Horizontal.TProgressbar" if key=="disk" else "Horizontal.TProgressbar")
                bar.pack(fill="x", pady=(SPACE["xs"], SPACE["sm"]))
                if key=="ram":
                    self.meter = bar
                else:
                    self.disk_meter = bar
                label(inner, variable=self.hints[key], color=MUTED, size=FONT_SIZES["caption"])
                if key == "ram":
                    label(inner, variable=self.observations, color=TEXT)
                elif key == "disk":
                    ttk.Button(inner, text="Revisar almacenamiento", command=open_cleanup).pack(anchor="w", side="bottom")
            self.grid.bind("<Configure>", self.reflow)
            self.reflow()
            if self.last_snapshot:
                self.show(self.last_snapshot)
        def build_startup():
            outer, inner = card(startup_page.body, "Tu sesión", "Programas que se abren al entrar en Windows")
            outer.pack(fill="x", pady=8)
            label(inner, "Selecciona una entrada para revisar su origen y el efecto del cambio.", color=MUTED)
            startup_advice = action_help.Advice(inner,"Programas de inicio")
            actions = tk.Frame(inner, bg=CARD)
            actions.pack(fill="x", pady=(0, 8))
            ttk.Button(actions, text="Actualizar lista", command=self.read_startup).pack(side="left")
            self.disable_button = ttk.Button(actions, text="Desactivar inicio", command=self.disable_startup)
            self.disable_button.pack(side="left", padx=8)
            self.restore_button = ttk.Button(actions, text="Reactivar inicio", command=self.restore_startup)
            self.restore_button.pack(side="left")
            self.disable_button.state(["disabled"])
            self.restore_button.state(["disabled"])
            search = tk.Frame(inner, bg=CARD)
            search.pack(fill="x", pady=(4,8))
            tk.Label(search,text="Buscar programa",bg=CARD,fg=MUTED).pack(side="left",padx=(0,10))
            self.startup_search = tk.StringVar()
            ttk.Entry(search,textvariable=self.startup_search).pack(side="left", fill="x", expand=True)
            import customtkinter as ctk
            self.show_protected = tk.BooleanVar()
            ctk.CTkCheckBox(
                inner,
                text="Incluir entradas de solo lectura",
                variable=self.show_protected,
                command=self.filter_startup,
                fg_color=ACCENT,
                hover_color=TOKENS["accent_hover"],
                checkmark_color=TOKENS["accent_fg"],
                border_color=TOKENS["border_strong"],
                text_color=TEXT,
                bg_color=CARD,
                font=font_spec("body", root=root),
            ).pack(anchor="w", pady=(0, SPACE["sm"]))
            listing = tk.Frame(inner, bg=BORDER)
            listing.pack(fill="x", pady=(0, SPACE["sm"]))
            self.startup_box = ttk.Treeview(listing, columns=("app","state","running"), show="headings",
                                            height=6, selectmode="browse")
            self.startup_box.heading("app",text="Programa")
            self.startup_box.heading("running",text="Ahora")
            self.startup_box.column("running",width=120,minwidth=70)
            self.startup_box.heading("state",text="Al iniciar sesión")
            self.startup_box.column("app",width=190,minwidth=95)
            self.startup_box.column("state",width=155,minwidth=95)
            scroll = ctk.CTkScrollbar(listing, orientation="vertical", command=self.startup_box.yview,
                                      fg_color=TOKENS["input_bg"], button_color=BORDER, button_hover_color=TOKENS["border_strong"], width=12)
            scroll.pack(side="right", fill="y")
            self.startup_box.configure(yscrollcommand=scroll.set)
            self.startup_box.pack(fill="x", expand=True)
            timing = tk.Frame(inner, bg=CARD)
            timing.pack(anchor="w")
            self.delay_minutes = tk.StringVar(value="15")
            fluent_select(timing, ("0","5","15","30","60"), variable=self.delay_minutes, width=84).pack(side="left", padx=(0, SPACE["xs"]))
            self.delay_button = ttk.Button(timing, text="Aplazar tarea (min)", command=self.delay_task, state="disabled")
            self.delay_button.pack(side="left")
            for widget,key in ((self.disable_button,"Inicio manual"),(self.restore_button,"Reactivar inicio"),(self.delay_button,"Programar inicio")):
                startup_advice.bind(widget,key)
            self.startup_box.bind("<<TreeviewSelect>>", self.startup_selected)
            self.startup_entries = []
            self.startup_progress = ttk.Progressbar(inner, mode="indeterminate")
            self.startup_list = tk.StringVar(value="Esperando la lectura del registro.")
            self.startup_search.trace_add("write",lambda *_: self.filter_startup())
            label(inner, variable=self.startup_list, color=MUTED)
            self.startup_job = None
            self.startup_token = None
            self.startup_errors = []
            self.startup_loaded = False

        def load_session(_event):
            idx = tabs.index("current")
            if idx != 0 or hasattr(self,"read_button"):
                self.cancel_refresh()
            if idx != 4 and self.health and self.health.worker.busy:
                self.health.cancel.set()
            if idx != 10 and self.extra and not self.extra.applying:
                self.extra.cancel.set()
            if idx not in self.built:
                if idx == 2:
                    build_startup()
                    self.startup_work(self.pending_startup)
                    self.pending_startup = None
                elif idx == 3:
                    maintenance()
                elif idx == 4:
                    self.health = HealthView(health_page.body, open_tool)
                elif idx == 5:
                    self.report = ReportView(report_page.body)
                    self.report.refresh()
                elif idx == 9:
                    build_manual()
                    ttk.Button(hardware.body,text="Análisis del equipo",command=lambda:tabs.select(4)).pack(anchor="w")
                elif idx == 11:
                    from .compare_view import CompareView
                    ttk.Button(comparison.body,text="Abrir plan para poca RAM",command=lambda:tabs.select(12)).pack(anchor="w")
                    self.comparison = CompareView(comparison.body,open_cleanup,lambda:tabs.select(2))
                elif idx == 12:
                    from .plan_view import PlanView
                    self.plan = PlanView(plan.body,lambda:tabs.select(11))
                elif idx == 10:
                    from .extra_ui import ExtraTools
                    self.extra = ExtraTools(tools.body)
                self.built.add(idx)
            if idx == 12:
                self.plan.refresh()
            if idx == 9 and self.auto.get():
                self.auto_changed()
        tabs.bind("<<NotebookTabChanged>>", load_session, add="+")
        for event in ("<Map>", "<Unmap>"):
            root.bind(event, self.visibility_changed, add="+")
        if initial_read:
            self.refresh_token = root.after(100, self.request)

    def manual_start(self, entry):
        if self.startup_job:
            messagebox.showinfo("Inicio","Hay una consulta en curso. Vuelve a intentar.",parent=self.root)
            return
        if action_help.confirm(self.root,"Inicio manual",
                f"¿Desactivar la entrada de inicio {entry.name}? La sesión actual sigue abierta. Puedes restaurarla desde Inicio."):
            self.workspace.tabs.select(SECTIONS.index("Inicio"))
            if 2 in self.built:
                self.startup_work(entry)
            else:
                self.pending_startup = entry

    def open_performance(self):
        self.workspace.tabs.select(self.performance.frame)

    def _styles(self):
        base_font = font_spec("body", root=self.root)
        bold_font = font_spec("body", bold=True, root=self.root)
        self.root.option_add("*Font", base_font)
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", background=CARD, foreground=TEXT, bordercolor=BORDER, lightcolor=CARD, darkcolor=CARD,
                        focuscolor=TOKENS["focus_ring"], troughcolor=BG, font=base_font)
        style.configure("TFrame", background=CARD)
        style.configure("TCombobox", borderwidth=1, padding=SPACE["xs"])
        self.root.option_add("*TCombobox*Listbox.background", CARD)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT)
        style.layout("Performance.TNotebook.Tab", [("null", {"sticky": ""})])
        style.configure("Performance.TNotebook", background=BG, borderwidth=0, tabmargins=0)
        style.layout("Workspace.TNotebook.Tab", [("null", {"sticky": ""})])
        style.configure("Workspace.TNotebook", background=BG, borderwidth=0, tabmargins=0)
        style.configure("Treeview", background=TOKENS["input_bg"], fieldbackground=TOKENS["input_bg"], foreground=TEXT,
                        rowheight=max(28, int(self.root.winfo_fpixels("19p"))))
        style.map("Treeview", background=[("selected", TOKENS["selection_bg"])],
                  foreground=[("selected", TOKENS["selection_fg"])])
        style.configure("Treeview.Heading", background=TOKENS["card_alt"], foreground=TEXT,
                        padding=(SPACE["xs"], SPACE["sm"]), font=bold_font)
        style.configure("TEntry", fieldbackground=TOKENS["input_bg"], foreground=TEXT,
                        insertcolor=TEXT, padding=SPACE["sm"], bordercolor=BORDER)
        style.map("TEntry", bordercolor=[("focus", TOKENS["focus_ring"]), ("!focus", BORDER)])
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=CARD, foreground=MUTED, padding=(SPACE["sm"], SPACE["xs"]))
        style.map("TNotebook.Tab", foreground=[("selected", TEXT)], background=[("selected", TOKENS["card_alt"])])
        style.configure("TCombobox", fieldbackground=TOKENS["input_bg"], foreground=TEXT,
                        background=TOKENS["btn_sec_bg"], arrowcolor=TEXT, bordercolor=BORDER)
        style.map("TCombobox", fieldbackground=[("readonly", TOKENS["input_bg"])],
                  foreground=[("readonly", TEXT)],
                  bordercolor=[("focus", TOKENS["focus_ring"]), ("!focus", BORDER)])
        style.configure("TMenubutton", background=TOKENS["btn_sec_bg"], foreground=TOKENS["btn_sec_fg"], padding=SPACE["sm"])
        style.configure("TButton", padding=(SPACE["md"], SPACE["sm"]), background=TOKENS["btn_sec_bg"],
                        foreground=TOKENS["btn_sec_fg"], borderwidth=1, bordercolor=BORDER,
                        focusthickness=2, focuscolor=TOKENS["focus_ring"], font=base_font)
        style.map("TButton",
                  background=[("disabled", TOKENS["btn_sec_disabled_bg"]), ("pressed", TOKENS["btn_sec_pressed"]), ("active", TOKENS["btn_sec_hover"])],
                  foreground=[("disabled", TOKENS["btn_sec_disabled_fg"])],
                  bordercolor=[("focus", TOKENS["focus_ring"]), ("!focus", BORDER)])
        style.configure("Accent.TButton", background=ACCENT, foreground=TOKENS["accent_fg"],
                        bordercolor=ACCENT, focusthickness=2, focuscolor=TOKENS["focus_ring"], font=bold_font)
        style.map("Accent.TButton",
                  background=[("disabled", TOKENS["btn_sec_disabled_bg"]), ("pressed", TOKENS["accent_pressed"]), ("active", TOKENS["accent_hover"])],
                  foreground=[("disabled", TOKENS["btn_sec_disabled_fg"]), ("!disabled", TOKENS["accent_fg"])],
                  bordercolor=[("focus", TEXT), ("!focus", ACCENT)])
        style.configure("Danger.TButton", background=TOKENS["danger"], foreground=TOKENS["danger_fg"],
                        bordercolor=TOKENS["danger"], focusthickness=2, focuscolor=TOKENS["focus_ring"], font=bold_font)
        style.map("Danger.TButton",
                  background=[("disabled", TOKENS["btn_sec_disabled_bg"]), ("pressed", TOKENS["danger_pressed"]), ("active", TOKENS["danger_hover"])],
                  foreground=[("disabled", TOKENS["btn_sec_disabled_fg"]), ("!disabled", TOKENS["danger_fg"])],
                  bordercolor=[("focus", TEXT), ("!focus", TOKENS["danger"])])
        style.configure("TCheckbutton", background=BG, foreground=TEXT, font=base_font, padding=SPACE["xs"])
        style.map("TCheckbutton", background=[("active", BG)],
                  indicatorbackground=[("selected", ACCENT), ("!selected", BORDER)])
        style.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=TOKENS["card_alt"],
                        borderwidth=0, lightcolor=ACCENT, darkcolor=ACCENT)
        style.configure("Disk.Horizontal.TProgressbar", background=BLUE, lightcolor=BLUE, darkcolor=BLUE)
        style.configure("Vertical.TScrollbar", background=TOKENS["btn_sec_bg"], troughcolor=BG, arrowcolor=MUTED)


    def reflow(self, event=None):
        width = event.width if event is not None else self.grid.winfo_width()
        columns = 2 if width >= max(620, self.root.winfo_fpixels("420p")) else 1
        if columns == self.columns:
            return
        self.columns = columns
        for widget in self.cards:
            widget.grid_forget()
        for column in (0, 1):
            self.grid.columnconfigure(column, weight=1 if column < columns else 0,
                                      uniform="metric" if column < columns else "", minsize=0)
        for index, widget in enumerate(self.cards):
            widget.grid(row=index // columns, column=index % columns, sticky="nsew",
                        padx=(0, 8) if columns == 2 and index % 2 == 0 else (8, 0) if columns == 2 else 0,
                        pady=6)

    def visibility_changed(self, event):
        if event.widget is self.root and not self.closed and self.auto.get() and self.workspace.tabs.index("current") == 9:
            self.cancel_refresh()
            if self.root.winfo_viewable() and not self.worker.busy:
                self.refresh_token = self.root.after(100, self.request)

    def cancel_refresh(self):
        if self.refresh_token is not None:
            self.root.after_cancel(self.refresh_token)
            self.refresh_token = None

    def auto_changed(self):
        self.cancel_refresh()
        if self.auto.get():
            if not self.worker.busy:
                self.request()
        elif not self.worker.busy:
            self.status.set("Modo manual · se conservan los valores de la última lectura.")

    def request(self):
        if self.closed:
            return
        self.cancel_refresh()
        if not self.worker.request():
            return
        self.started = time.monotonic()
        if hasattr(self,"read_button"):
            self.read_button.state(["disabled"])
            self.status.set("Consultando Windows… la ventana sigue disponible.")
        self.poll_token = self.root.after(80, self.poll)

    def poll(self):
        self.poll_token = None
        if self.closed:
            return
        result = self.worker.take()
        if result is None:
            if time.monotonic() - self.started > 5:
                self.auto.set(False)
                if hasattr(self,"status"): self.status.set("La lectura tarda más de lo esperado. Automático detenido; puedes cerrar la ventana.")
            self.poll_token = self.root.after(150, self.poll)
            return
        snapshot, error = result
        if not hasattr(self,"read_button"):
            if snapshot:
                self.show(snapshot)
            return
        self.read_button.state(["!disabled"])
        if error is not None:
            self.unavailable()
            self.auto.set(False)
            self.status.set("Lectura fallida · automático detenido. Puedes reintentar.")
            self.observations.set(error)
        else:
            self.show(snapshot)
        if self.workspace.tabs.index("current") == 9 and self.auto.get() and self.root.winfo_viewable():
            self.refresh_token = self.root.after(3000, self.request)

    def unavailable(self):

        for key in self.values:
            self.values[key].set("No disponible")
            self.hints[key].set("No se obtuvo un valor en esta consulta")
        self.meter["value"] = 0
        self.disk_meter["value"] = 0

    def show(self, snapshot):
        from .appearance import level_badge
        memory = snapshot.memory
        for key,pct in (("RAM",100-memory.used_percent if memory else None),
                        ("Disco",100*snapshot.disk[1].free/snapshot.disk[1].total if snapshot.disk and snapshot.disk[1].total else None)):
            icon,name,color = level_badge(pct)
            self.home.set_lamp(key, f"{icon} {key}: {name}", color, pct)

        self.last_snapshot = snapshot
        if not hasattr(self,"meter"):
            return
        messages = []
        missing = []
        if memory is None:
            missing.append("ram")
            self.meter["value"] = 0
        if snapshot.disk is None:
            missing.append("disk")
            self.disk_meter["value"] = 0
        for key in missing:
            self.values[key].set("No disponible")
            self.hints[key].set("No se obtuvo un valor en esta consulta")
        if memory is not None:
            self.device_line.set(f"{self.device_name} · {memory.total_bytes/GIB:.1f} GiB de RAM utilizable")
            self.values["ram"].set(f"{memory.used_percent:.1f} %")
            self.hints["ram"].set(f"{memory.available_bytes / GIB:.2f} GiB disponibles de {memory.total_bytes / GIB:.2f} GiB")
            self.meter["value"] = memory.used_percent
            messages.append("Queda menos del 15 % disponible en esta lectura."
                            if memory.available_bytes / memory.total_bytes < .15
                            else "Hay memoria disponible.")
        if snapshot.disk is not None:
            drive, disk = snapshot.disk
            self.disk_meter["value"] = 100*disk.free/disk.total if disk.total else 0
            self.values["disk"].set(f"{disk.free / GIB:.1f} GiB")
            self.hints["disk"].set(f"Unidad {drive} · {disk.total / GIB:.1f} GiB en total.")
        if memory is None:
            messages.append("Windows no pudo leer la memoria. Puedes volver a actualizar.")
        self.observations.set("\n\n".join(messages))
        partial = " · lectura parcial" if snapshot.errors else ""
        self.status.set(f"Actualizado a las {time.strftime('%H:%M:%S')}{partial}")

    def read_startup(self):
        self.startup_work()

    def delay_task(self):
        entry = self.selected_startup()
        if not entry or not entry.can_delay:
            return
        minutes = int(self.delay_minutes.get())
        if action_help.confirm(self.root,"Programar inicio", f"{entry.name}: retraso actual {entry.delay or '0 min'}. ¿Ejecutar {minutes} minutos después de iniciar sesión?"):
            self.startup_work(entry, minutes)

    def startup_work(self, entry=None, minutes=None):
        if self.startup_job:
            return
        def work():
            if minutes is not None:
                from .startup_sources import tasks
                tasks(dict(path=entry.command, signature=entry.signature, enabled=entry.enabled, minutes=minutes))
            elif entry is not None:
                toggle(entry)
                from .premium_services import record
                record("startup_disable_verified" if entry.enabled else "startup_restore_verified")
            return list_sources()
        self.startup_job = SingleFlight(work, finish_on_exit=entry is not None)
        self.startup_job.request()
        self.startup_progress.pack(fill="x", pady=(SPACE["xs"], SPACE["xs"]))
        self.startup_progress.start(90)
        self.startup_list.set("Verificando el cambio…" if entry else "Consultando registro, carpetas y tareas…")
        self.startup_selected()
        def poll():
            result = self.startup_job.take()
            if result is None:
                self.startup_token = self.root.after(150, poll)
                return
            self.startup_token = None
            self.startup_progress.stop()
            self.startup_progress.pack_forget()
            self.startup_job.close()
            self.startup_job = None
            data, error = result
            if error:
                self.startup_selected()
                self.startup_list.set(error)
                return
            self.startup_entries, self.startup_errors = data
            self.startup_loaded = True
            self.filter_startup()
            if minutes is not None:
                self.startup_list.set(f"Retraso verificado en Windows: {minutes} minutos.")
                return
            if entry:
                match = next((i for i,e in enumerate(self.startup_entries) if e.name == entry.name and e.source == entry.source and e.enabled != entry.enabled
                              and (entry.source != "Tarea de inicio" or entry.command == e.command)), None)
                if match is None:
                    self.startup_list.set("El cambio se aplicó, pero la nueva lista no confirma su estado. Actualiza la lista.")
                    return
                if self.startup_box.exists(str(match)):
                    self.startup_box.selection_set(str(match))
                    self.startup_box.see(str(match))
                if self.home.apps is not None and not self.home.job:
                    self.home.apps = None
                    self.home.plan.clear()
                    self.home.describe_scope()
                    self.home.reset_details()
                    self.home.title.configure(text="Inicio actualizado",fg=TOKENS["status_ok"])
                    self.home.note.configure(text=f"{entry.name} · cambio verificado. Revisa el equipo para actualizar las lecturas.")
                    self.home.summary[1].configure(text="Cambio verificado")
                    self.home.summary[0].configure(text="Pendiente de revisión")
                    self.home.action("Revisar mi equipo",self.home.start)
                self.startup_list.set("Cambio verificado. " + self.startup_list.get())
        self.startup_token = self.root.after(100, poll)

    def filter_startup(self):
        self.startup_box.delete(*self.startup_box.get_children())
        self.delay_button.state(["disabled"])
        query = self.startup_search.get().strip().casefold()
        for index,entry in enumerate(self.startup_entries):
            if query in entry.name.casefold() and (entry.editable or self.show_protected.get()):
                self.startup_box.insert("", "end", iid=str(index),
                                        values=(entry.name, entry.windows_state or ("Activado" if entry.enabled else "Desactivado"), entry.running))
        self.disable_button.state(["disabled"])
        self.restore_button.state(["disabled"])
        count=len(self.startup_box.get_children())
        self.startup_list.set(f"{count} programas. Selecciona uno para ver su origen." if count else
                              "Sin coincidencias." if query else "No hay entradas de inicio en esta lista.")

        protected = sum(not e.editable for e in self.startup_entries)
        if protected and not self.show_protected.get():
            self.startup_list.set(self.startup_list.get()+f" · {protected} de solo lectura ocultas.")
        if self.startup_errors:
            self.startup_list.set(self.startup_list.get()+" · "+" · ".join(self.startup_errors))

    def selected_startup(self):
        selection = self.startup_box.selection()
        return self.startup_entries[int(selection[0])] if selection else None

    def startup_selected(self, _event=None):
        entry = self.selected_startup()
        self.delay_button.state(["!disabled"] if entry and entry.can_delay and not self.startup_job else ["disabled"])
        self.disable_button.state(["!disabled"] if entry and entry.editable and not self.startup_job and entry.enabled else ["disabled"])
        self.restore_button.state(["!disabled"] if entry and entry.editable and not self.startup_job and not entry.enabled else ["disabled"])
        if entry and not self.startup_job:
            self.startup_list.set(describe_startup(entry))

    def disable_startup(self):
        entry = self.selected_startup()
        if not entry or not entry.editable or not entry.enabled:
            return
        approved = action_help.confirm(self.root,
            "Inicio manual",
            f"¿Desactivar '{entry.name}' del inicio de tu sesión?\n\n"
            "La aplicación no se desinstalará. Podrás restaurarla desde esta misma lista.")
        if approved:
            self.startup_work(entry)

    def restore_startup(self):
        entry = self.selected_startup()
        if not entry or not entry.editable or entry.enabled:
            return
        approved = action_help.confirm(self.root,
            "Reactivar inicio",
            f"¿Volver a activar '{entry.name}' al iniciar tu sesión?")
        if approved:
            self.startup_work(entry)

    def close(self):
        if (self.extra and self.extra.applying) or getattr(self.premium, "action", None):
            messagebox.showinfo("Operación en curso", "Espera a que termine la operación antes de salir.", parent=self.root)
            return
        if self.home.applying:
            self.workspace.tabs.select(0)
            return
        if not self.can_close():
            return
        if self.startup_job:
            self.startup_job.close()
        if self.startup_token is not None:
            self.root.after_cancel(self.startup_token)
        if self.extra:
            self.extra.cancel.set()
        self.home.close()
        self.closed = True
        self.premium.close()
        self.cancel_refresh()
        if self.poll_token is not None:
            self.root.after_cancel(self.poll_token)
            self.poll_token = None
        self.worker.close()
        self.root.destroy()

    def reload_appearance(self):
        """Apply updated theme/accent live on the same root window without restarting."""
        if (self.extra and self.extra.applying) or getattr(self.premium, "action", None) or self.home.applying:
            messagebox.showinfo("Apariencia", "Espera a que termine la operación en curso para aplicar el cambio.", parent=self.root)
            return
        if not self.can_close():
            return
        try:
            active_tab = self.workspace.tabs.index("current")

        except tk.TclError:
            active_tab = 0
        if self.startup_job:
            self.startup_job.close()
        if self.startup_token is not None:
            self.root.after_cancel(self.startup_token)
        if self.extra:
            self.extra.cancel.set()
        self.home.close()
        self.premium.close()
        self.cancel_refresh()
        if self.poll_token is not None:
            self.root.after_cancel(self.poll_token)
            self.poll_token = None
        self.worker.close()

        self.closed = True
        import importlib
        import customtkinter as ctk
        from . import appearance, design, widgets, navigation, action_help, home_review, maintenance, health_view, extra_ui, report, premium_ui, ui as ui_mod
        importlib.reload(appearance)
        design.clear_font_cache()
        ctk.set_appearance_mode("light" if appearance.LIGHT else "dark")
        for mod in (widgets, navigation, action_help, home_review, maintenance, health_view, extra_ui, report, premium_ui, ui_mod):
            importlib.reload(mod)

        for child in list(self.root.winfo_children()):
            child.destroy()

        new_app = ui_mod.Application(self.root, sampler=self.sampler, initial_read=self.initial_read)
        if active_tab:
            new_app.workspace.tabs.select(active_tab)
        return new_app


def create_root():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    import customtkinter as ctk
    from .appearance import LIGHT
    ctk.set_appearance_mode('light' if LIGHT else 'dark')
    ctk.AppearanceModeTracker.update_loop_interval = 1000
    ctk.ScalingTracker.update_loop_interval = 400
    return ctk.CTk()


def launch():
    root = create_root()
    app=Application(root)
    if "--weekly-review" in sys.argv:
        def scheduled():
            if action_help.confirm(root,"Programar revisión semanal","Aviso semanal: ¿preparar la vista previa ahora?"):
                app.home.optimize_all()
            else:
                app.close()
        root.after(250,scheduled)
    root.mainloop()
