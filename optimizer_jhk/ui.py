"""Active UI: real metrics only, on demand, with optional bounded refresh."""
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
from .widgets import ACCENT, BG, BLUE, BORDER, CARD, MUTED, SIDE, TEXT, ScrollPage, card, label


class Application:
    def __init__(self, root, sampler=None, *, initial_read=True):
        self.root = root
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
        self.page, processes_page, startup_page, maintenance_page, health_page, report_page, self.performance = pages
        self.health = None
        self.report = None
        self.premium = Premium(root, tabs, self.performance, processes_page)
        self.can_close, open_cleanup, open_tool = build_maintenance(maintenance_page.body, lambda name: tabs.select(SECTIONS.index(name)))
        root.bind("<MouseWheel>", lambda e: pages[tabs.index("current")].wheel(e))
        body = self.page.body
        build = sys.getwindowsversion().build
        self.device_name = f"{processor_name()} · Windows {build}"
        self.device_line = tk.StringVar(value=self.device_name)
        label(body, variable=self.device_line, color=MUTED, size=10)
        self.home = HomeReview(body, open_cleanup, lambda: tabs.select(startup_page.frame), self.manual_start)
        body = self.performance.body
        routes = tk.Frame(body,bg=BG)
        routes.pack(fill="x",pady=(0,8))
        self.process_link = ttk.Button(routes,text="Ver procesos",command=lambda:tabs.select(processes_page.frame))
        self.process_link.pack(side="left")
        ttk.Button(routes,text="Análisis del equipo",command=lambda:tabs.select(health_page.frame)).pack(side="left",padx=5)
        ttk.Button(processes_page.body,text="Volver a rendimiento",command=self.open_performance).pack(anchor="w")
        ttk.Button(health_page.body,text="Volver a rendimiento",command=self.open_performance).pack(anchor="w")
        book = ttk.Notebook(body, style="Performance.TNotebook")
        book.pack(fill="both", expand=True, pady=(2,8))
        for key, title in (("live","En vivo"),("tools","Optimizar"),("hardware","Hardware"),("manual","Lectura manual")):
            panel = tk.Frame(book, bg=BG, padx=4, pady=10)
            book.add(panel,text=title)
            setattr(self.performance,key,panel)
        self.performance.book = book
        from .extra_ui import ExtraTools
        extra=tk.Frame(book,bg=BG,padx=6,pady=8)
        book.add(extra,text="Herramientas")
        self.extra=ExtraTools(extra)
        body = self.performance.manual
        buttons = tk.Frame(body, bg=BG)
        buttons.pack(fill="x", pady=(10, 8))
        self.read_button = ttk.Button(buttons, text="Actualizar", command=self.request)
        self.read_button.pack(side="left")
        self.auto = tk.BooleanVar(value=False)
        ttk.Checkbutton(buttons, text="Actualizar cada 3 s", variable=self.auto, command=self.auto_changed).pack(side="left", padx=12)
        self.status = tk.StringVar(value="Sin lecturas todavía.")
        label(body, variable=self.status, color=MUTED, size=9)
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
            label(inner, variable=self.values[key], size=25, bold=True, family="JetBrains Mono")
            bar = ttk.Progressbar(inner, maximum=100, length=96,
                                  style="Disk.Horizontal.TProgressbar" if key=="disk" else "Horizontal.TProgressbar")
            bar.pack(fill="x", pady=(2,9))
            if key=="ram":
                self.meter = bar
            else:
                self.disk_meter = bar
            label(inner, variable=self.hints[key], color=MUTED, size=9)
            if key == "ram":
                label(inner, variable=self.observations, color=TEXT)
            elif key == "disk":
                ttk.Button(inner, text="Revisar almacenamiento", command=open_cleanup).pack(anchor="w", side="bottom")
        self.grid.bind("<Configure>", self.reflow)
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
        self.show_protected = tk.BooleanVar()
        ttk.Checkbutton(inner,text="Incluir entradas de solo lectura", variable=self.show_protected,
                        command=self.filter_startup).pack(anchor="w")
        listing = tk.Frame(inner, bg=BORDER)
        listing.pack(fill="x", pady=(0,8))
        self.startup_box = ttk.Treeview(listing, columns=("app","state","running"), show="headings",
                                        height=6, selectmode="browse")
        self.startup_box.heading("app",text="Programa")
        self.startup_box.heading("running",text="Ahora")
        self.startup_box.column("running",width=120,minwidth=70)
        self.startup_box.heading("state",text="Al iniciar sesión")
        self.startup_box.column("app",width=190,minwidth=95)
        self.startup_box.column("state",width=155,minwidth=95)
        scroll = ttk.Scrollbar(listing, command=self.startup_box.yview)
        scroll.pack(side="right", fill="y")
        self.startup_box.configure(yscrollcommand=scroll.set)
        self.startup_box.pack(fill="x", expand=True)
        actions.pack_forget()
        actions.pack(fill="x", pady=(0,8))
        timing = ttk.Frame(inner)
        timing.pack(anchor="w")
        self.delay_minutes = tk.StringVar(value="15")
        ttk.Combobox(timing, values=("0","5","15","30","60"), textvariable=self.delay_minutes,
                     width=4, state="readonly").pack(side="left")
        self.delay_button = ttk.Button(timing, text="Aplazar tarea (min)", command=self.delay_task, state="disabled")
        self.delay_button.pack(side="left")
        for widget,key in ((self.disable_button,"Inicio manual"),(self.restore_button,"Reactivar inicio"),(self.delay_button,"Programar inicio")):
            startup_advice.bind(widget,key)
        self.startup_box.bind("<<TreeviewSelect>>", self.startup_selected)
        self.startup_entries = []
        self.startup_list = tk.StringVar(value="Esperando la lectura del registro.")
        self.startup_search.trace_add("write",lambda *_: self.filter_startup())
        label(inner, variable=self.startup_list, color=MUTED)
        self.startup_job = None
        self.startup_token = None
        self.startup_errors = []
        self.startup_loaded = False

        def load_session(_event):
            if tabs.select() == str(self.performance.frame):
                self.premium.enable(self.performance)
            if tabs.select() == str(health_page.frame) and self.health is None:
                self.health = HealthView(health_page.body, open_tool)
                self.health.start()
            elif tabs.select() == str(report_page.frame) and self.report is None:
                self.report = ReportView(report_page.body)
                self.report.refresh()
            if tabs.select() == str(startup_page.frame) and not self.startup_loaded:
                self.read_startup()

        tabs.bind("<<NotebookTabChanged>>", load_session, add="+")
        self.reflow()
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
            self.startup_work(entry)

    def open_performance(self):
        self.workspace.tabs.select(self.performance.frame)

    def _styles(self):
        self.root.option_add("*Font", ("Segoe UI", 10))
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", background=CARD, foreground=TEXT, bordercolor=BORDER, lightcolor=CARD, darkcolor=CARD,
                        focuscolor=ACCENT, troughcolor=BG, font=("Segoe UI",10))
        style.configure("TFrame", background=CARD)
        style.configure("TCombobox",borderwidth=1, padding=5)
        self.root.option_add("*TCombobox*Listbox.background", CARD)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT)
        style.configure("Performance.TNotebook", background=BG, borderwidth=0, tabmargins=0)
        style.configure("Performance.TNotebook.Tab", padding=(12,8), font=("Segoe UI",10,"bold"))
        style.map("Performance.TNotebook.Tab", background=[("selected",CARD),("!selected",BG)],
                  foreground=[("selected",ACCENT),("!selected",MUTED)])
        style.layout("Workspace.TNotebook.Tab", [("null", {"sticky": ""})])
        style.configure("Workspace.TNotebook", background=BG, borderwidth=0, tabmargins=0)
        style.configure("Treeview", background=SIDE, fieldbackground=SIDE, foreground=TEXT, rowheight=max(27, int(self.root.winfo_fpixels("18p"))))
        style.map("Treeview", background=[("selected", "#2e4975")])
        style.configure("Treeview.Heading", background="#26354b", foreground=TEXT, padding=(5,6), font=("Segoe UI",9,"bold"))
        style.configure("TEntry",fieldbackground=SIDE,foreground=TEXT,insertcolor=TEXT,padding=6)
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=CARD, foreground=MUTED, padding=(9, 6))
        style.map("TNotebook.Tab", foreground=[("selected", TEXT)], background=[("selected", BORDER)])
        style.configure("TCombobox", fieldbackground=CARD, foreground=TEXT, background=BORDER, arrowcolor=TEXT)
        style.map("TCombobox", fieldbackground=[("readonly", CARD)], foreground=[("readonly", TEXT)])
        style.configure("TMenubutton", background=CARD, foreground=TEXT, padding=8)
        style.configure("TButton", padding=(14, 10), background="#2b393d", foreground=TEXT,
                        borderwidth=0, font=("Segoe UI", 10))
        style.map("TButton", background=[("disabled", "#242d3d"), ("active", "#394c69")],
                  foreground=[("disabled", "#77869a")])
        style.configure("Accent.TButton", background=ACCENT, foreground=SIDE)
        style.map("Accent.TButton", background=[("disabled", "#293853"), ("active", "#aec7ff")],
                  foreground=[("disabled", "#94a4be"), ("!disabled", SIDE)])
        style.configure("TCheckbutton", background=BG, foreground=TEXT, font=("Segoe UI", 10), padding=6)
        style.map("TCheckbutton", background=[("active", BG)],
                  indicatorbackground=[("selected", ACCENT), ("!selected", BORDER)])
        style.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=BORDER,
                        borderwidth=0, lightcolor=ACCENT, darkcolor=ACCENT)
        style.configure("Disk.Horizontal.TProgressbar",background=BLUE,lightcolor=BLUE,darkcolor=BLUE)
        style.configure("Vertical.TScrollbar", background=BORDER, troughcolor=BG, arrowcolor=MUTED)
        from .appearance import LIGHT
        if LIGHT:
            style.configure("TButton",background="#d7e3e6",foreground=TEXT)
            style.map("TButton",background=[("disabled",BG),("active","#c0d6db")],foreground=[("disabled",MUTED)])
            style.configure("Treeview.Heading",background=BORDER,foreground=TEXT)
            style.map("Treeview",background=[("selected","#c0dadc")],foreground=[("selected",TEXT)])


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
        if event.widget is self.root and self.auto.get() and not self.closed:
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
                self.status.set("La lectura tarda más de lo esperado. Automático detenido; puedes cerrar la ventana.")
            self.poll_token = self.root.after(150, self.poll)
            return
        snapshot, error = result
        self.read_button.state(["!disabled"])
        if error is not None:
            self.unavailable()
            self.auto.set(False)
            self.status.set("Lectura fallida · automático detenido. Puedes reintentar.")
            self.observations.set(error)
        else:
            self.show(snapshot)
        if self.auto.get() and self.root.winfo_viewable():
            self.refresh_token = self.root.after(3000, self.request)

    def unavailable(self):

        for key in self.values:
            self.values[key].set("No disponible")
            self.hints[key].set("No se obtuvo un valor en esta consulta")
        self.meter["value"] = 0
        self.disk_meter["value"] = 0

    def show(self, snapshot):
        from .appearance import level
        memory = snapshot.memory
        for key,pct in (("RAM",100-memory.used_percent if memory else None),
                        ("Disco",100*snapshot.disk[1].free/snapshot.disk[1].total if snapshot.disk and snapshot.disk[1].total else None)):
            name,color = level(pct)
            self.home.lamps[key].configure(text=f"● {key}: {name}",fg=color)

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
        self.startup_list.set("Verificando el cambio…" if entry else "Consultando registro, carpetas y tareas…")
        self.startup_selected()
        def poll():
            result = self.startup_job.take()
            if result is None:
                self.startup_token = self.root.after(150, poll)
                return
            self.startup_token = None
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
                    self.home.title.configure(text="Inicio actualizado",fg="#92d5ae")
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
        if self.extra.applying or getattr(self.premium, "action", None):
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


def create_root():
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
