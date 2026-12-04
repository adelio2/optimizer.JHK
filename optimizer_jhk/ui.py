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
from .startup import describe_startup, disable, list_startup, restore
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
        self.page, processes_page, startup_page, maintenance_page, health_page, report_page = pages
        self.health = None
        self.report = None
        self.premium = Premium(root, tabs, self.page, processes_page)
        self.can_close = build_maintenance(maintenance_page.body, lambda name: tabs.select(SECTIONS.index(name)))
        root.bind("<MouseWheel>", lambda e: pages[tabs.index("current")].wheel(e))
        body = self.page.body
        build = sys.getwindowsversion().build
        label(body, f"Windows · compilación {build}     /     {processor_name()}", color=MUTED, size=10)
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
                self.process_link = ttk.Button(inner, text="Ver qué usa la RAM", style="Accent.TButton",
                                              command=lambda: tabs.select(processes_page.frame))
                self.process_link.pack(anchor="w", side="bottom")
            elif key == "disk":
                ttk.Button(inner, text="Revisar almacenamiento",
                           command=lambda: tabs.select(maintenance_page.frame)).pack(anchor="w", side="bottom")
        self.grid.bind("<Configure>", self.reflow)
        ttk.Button(body, text="Rendimiento", command=self.open_performance).pack(anchor="w", pady=6)
        outer, inner = card(startup_page.body, "Tu sesión", "Programas que se abren al entrar en Windows")
        outer.pack(fill="x", pady=8)
        label(inner, "Windows guarda esta lista en el registro de tu cuenta. Selecciona un programa para ver de dónde viene.", color=MUTED)
        actions = tk.Frame(inner, bg=CARD)
        actions.pack(fill="x", pady=(0, 8))
        ttk.Button(actions, text="Actualizar lista", command=self.read_startup).pack(side="left")
        self.disable_button = ttk.Button(actions, text="Desactivar", command=self.disable_startup)
        self.disable_button.pack(side="left", padx=8)
        self.restore_button = ttk.Button(actions, text="Restaurar", command=self.restore_startup)
        self.restore_button.pack(side="left")
        self.disable_button.state(["disabled"])
        self.restore_button.state(["disabled"])
        search = tk.Frame(inner, bg=CARD)
        search.pack(fill="x", pady=(4,8))
        tk.Label(search,text="Buscar programa",bg=CARD,fg=MUTED).pack(side="left",padx=(0,10))
        self.startup_search = tk.StringVar()
        ttk.Entry(search,textvariable=self.startup_search).pack(side="left", fill="x", expand=True)
        self.startup_box = ttk.Treeview(inner, columns=("app","state"), show="headings",
                                        height=6, selectmode="browse")
        self.startup_box.heading("app",text="Programa")
        self.startup_box.heading("state",text="Estado en el registro")
        self.startup_box.column("app",width=190,minwidth=95)
        self.startup_box.column("state",width=155,minwidth=95)
        self.startup_box.pack(fill="x", pady=(0, 8))
        self.startup_box.bind("<<TreeviewSelect>>", self.startup_selected)
        self.startup_entries = []
        self.startup_list = tk.StringVar(value="Esperando la lectura del registro.")
        self.startup_search.trace_add("write",lambda *_: self.filter_startup())
        label(inner, variable=self.startup_list, color=MUTED)
        self.startup_loaded = False

        def load_session(_event):
            if tabs.select() == str(health_page.frame) and self.health is None:
                self.health = HealthView(health_page.body)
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

    def open_performance(self):
        self.premium.enable(self.page)
        panel = getattr(self.premium, "performance_panel", None)
        if panel is not None:
            canvas = self.page.canvas
            canvas.update_idletasks()
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.yview_moveto(panel.winfo_y() / max(1, self.page.body.winfo_height()))


    def _styles(self):
        self.root.option_add("*Font", ("Inter", 10))
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.layout("Workspace.TNotebook.Tab", [("null", {"sticky": ""})])
        style.configure("Workspace.TNotebook", background=BG, borderwidth=0, tabmargins=0)
        style.configure("Treeview", background=SIDE, fieldbackground=SIDE, foreground=TEXT, rowheight=25)
        style.map("Treeview", background=[("selected", "#2e4975")])
        style.configure("Treeview.Heading", background=CARD, foreground=TEXT)
        style.configure("TEntry",fieldbackground=SIDE,foreground=TEXT,insertcolor=TEXT,padding=6)
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=CARD, foreground=MUTED, padding=(9, 6))
        style.map("TNotebook.Tab", foreground=[("selected", TEXT)], background=[("selected", BORDER)])
        style.configure("TCombobox", fieldbackground=CARD, foreground=TEXT, background=BORDER, arrowcolor=TEXT)
        style.map("TCombobox", fieldbackground=[("readonly", CARD)], foreground=[("readonly", TEXT)])
        style.configure("TMenubutton", background=CARD, foreground=TEXT, padding=8)
        style.configure("TButton", padding=(14, 10), background="#2b3850", foreground=TEXT,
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
        memory = snapshot.memory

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
        try:
            entries = list_startup()
        except OSError as error:
            self.startup_list.set(str(error))
            return
        self.startup_loaded = True
        self.startup_entries = entries
        self.filter_startup()

    def filter_startup(self):
        self.startup_box.delete(*self.startup_box.get_children())
        query = self.startup_search.get().strip().casefold()
        for index,entry in enumerate(self.startup_entries):
            if query in entry.name.casefold():
                self.startup_box.insert("", "end", iid=str(index),
                                        values=(entry.name, "Registrado" if entry.enabled else "Guardado para restaurar"))
        self.disable_button.state(["disabled"])
        self.restore_button.state(["disabled"])
        count=len(self.startup_box.get_children())
        self.startup_list.set(f"{count} programas. Selecciona uno para ver su origen." if count else
                              "Sin coincidencias." if query else "No hay entradas de inicio en esta lista.")

    def selected_startup(self):
        selection = self.startup_box.selection()
        return self.startup_entries[int(selection[0])] if selection else None

    def startup_selected(self, _event=None):
        entry = self.selected_startup()
        self.disable_button.state(["!disabled"] if entry and entry.enabled else ["disabled"])
        self.restore_button.state(["!disabled"] if entry and not entry.enabled else ["disabled"])
        if entry:
            self.startup_list.set(describe_startup(entry))

    def disable_startup(self):
        entry = self.selected_startup()
        if not entry or not entry.enabled:
            return
        approved = messagebox.askyesno(
            "Confirmar cambio",
            f"¿Desactivar '{entry.name}' del inicio de tu sesión?\n\n"
            "La aplicación no se desinstalará. Podrás restaurarla desde esta misma lista.",
            parent=self.root)
        if approved:
            if self.apply_startup(lambda: disable(entry.name, entry.command), "Entrada desactivada correctamente."):
                from .premium_services import record
                record("startup_disable_verified")

    def restore_startup(self):
        entry = self.selected_startup()
        if not entry or entry.enabled:
            return
        approved = messagebox.askyesno(
            "Confirmar restauración",
            f"¿Volver a activar '{entry.name}' al iniciar tu sesión?",
            parent=self.root)
        if approved:
            self.apply_startup(lambda: restore(entry.name), "Entrada restaurada correctamente.")

    def apply_startup(self, action, success):
        try:
            action()
        except (OSError, ValueError, RuntimeError) as error:
            messagebox.showerror("No se aplicó el cambio", str(error), parent=self.root)
            self.read_startup()
            return False
        else:
            messagebox.showinfo("Cambio verificado", success, parent=self.root)
        self.read_startup()
        return True

    def close(self):
        if not self.can_close():
            return
        self.closed = True
        self.premium.close()
        self.cancel_refresh()
        if self.poll_token is not None:
            self.root.after_cancel(self.poll_token)
            self.poll_token = None
        self.worker.close()
        self.root.destroy()


def launch():
    root = tk.Tk()
    Application(root)
    root.mainloop()
