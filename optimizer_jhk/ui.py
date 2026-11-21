"""Active UI: real metrics only, on demand, with optional bounded refresh."""
import time

import tkinter as tk
from tkinter import messagebox, ttk

from .diagnostics import GIB
from .live_metrics import LiveSampler
from .sampling import SingleFlight
from .report import open_report
from .premium_ui import Premium
from .health_view import open_health
from .maintenance import maintenance_window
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
        root.geometry(f"{min(1050, root.winfo_screenwidth()-40)}x{min(820, root.winfo_screenheight()-90)}")
        root.minsize(520, 420)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self._styles()
        shell = tk.Frame(root, bg=BG, padx=24, pady=20)
        shell.pack(fill="both", expand=True)
        top = tk.Frame(shell, bg=BG)
        top.pack(fill="x")
        tk.Label(top, text="optimizer.JHK", bg=BG, fg=TEXT, font=("Inter", 18, "bold")).pack(side="left")
        menu_button = ttk.Menubutton(top, text="Herramientas")
        menu = tk.Menu(menu_button, tearoff=False, bg=CARD, fg=TEXT)
        menu.add_command(label="Mantenimiento", command=lambda: maintenance_window(root))
        menu.add_command(label="Informe del equipo", command=lambda: open_report(root))
        menu_button.configure(menu=menu)
        menu_button.pack(side="right")
        tabs = ttk.Notebook(shell)
        tabs.pack(fill="both", expand=True, pady=(12, 0))
        pages = []
        for name in ("Equipo", "Aplicaciones"):
            page = ScrollPage(tabs)
            tabs.add(page.frame, text=name)
            pages.append(page)
        self.page, startup_page = pages
        self.premium = Premium(root, tabs, self.page, startup_page)
        root.bind("<MouseWheel>", lambda e: pages[tabs.index("current")].wheel(e))
        body = self.page.body
        buttons = tk.Frame(body, bg=BG)
        buttons.pack(fill="x", pady=(10, 8))
        self.read_button = ttk.Button(buttons, text="Actualizar resumen", style="Accent.TButton", command=self.request)
        self.read_button.pack(side="left")
        self.auto = tk.BooleanVar(value=False)
        ttk.Checkbutton(buttons, text="Actualizar cada 3 s", variable=self.auto, command=self.auto_changed).pack(side="left", padx=12)
        self.status = tk.StringVar(value="Sin lecturas todavía.")
        ttk.Button(buttons, text="Analizar equipo", style="Accent.TButton", command=lambda: open_health(root)).pack(side="right")
        label(body, variable=self.status, color=BLUE, size=9)
        self.grid = tk.Frame(body, bg=BG)
        self.grid.pack(fill="x")
        details=tk.Frame(body,bg=BG)
        self.cards = []
        self.values = {}
        self.hints = {}
        for key, title, hint in [
            ("ram", "RAM ocupada", "Esperando una lectura real"),
            ("available", "RAM disponible", "Esperando una lectura real"),
            ("cpu", "CPU · tiempo ocupado", "Se necesitan dos lecturas para calcular el uso"),
            ("disk", "Espacio libre en disco", "Capacidad; no mide actividad ni velocidad"),
            ("commit", "Memoria comprometida", "Memoria asignada / límite"),
            ("own", "RAM de optimizer.JHK", "Conjunto de trabajo: memoria privada y compartida"),
        ]:
            simple = key in ("ram", "disk")
            outer, inner = card(self.grid if simple else details, title, "")
            if simple:
                self.cards.append(outer)
            else:
                outer.pack(fill="x", pady=4)
            self.values[key] = tk.StringVar(value="—")
            self.hints[key] = tk.StringVar(value=hint)
            label(inner, variable=self.values[key], size=25, bold=True, family="JetBrains Mono")
            label(inner, variable=self.hints[key], color=MUTED, size=9)
        self.grid.bind("<Configure>", self.reflow)
        outer, inner = card(body, "Memoria", "¿Qué significa?")
        outer.pack(fill="x", pady=8)
        self.meter = ttk.Progressbar(inner, maximum=100)
        self.meter.pack(fill="x", pady=(0, 12))
        self.observations = tk.StringVar(value="Esperando la primera lectura.")
        label(inner, variable=self.observations, color=MUTED)
        controls=tk.Frame(body,bg=BG)
        controls.pack(fill="x")
        def toggle_details():
            if details.winfo_manager():
                details.pack_forget()
                details_button.configure(text="Ver detalles")
            else:
                details.pack(fill="x",after=controls)
                details_button.configure(text="Ocultar detalles")
        details_button=ttk.Button(controls,text="Ver detalles",command=toggle_details)
        details_button.pack(side="left")
        ttk.Button(controls,text="Ver rendimiento en vivo",command=lambda:self.premium.enable(self.page)).pack(side="left",padx=5)
        outer, inner = card(startup_page.body, "Tu sesión", "Programas que se abren al entrar en Windows")
        outer.pack(fill="x", pady=8)
        label(inner, "Windows guarda esta lista en el registro de tu cuenta. Selecciona un programa para ver de dónde viene.", color=MUTED)
        actions = tk.Frame(inner, bg=CARD)
        actions.pack(fill="x", pady=(0, 8))
        ttk.Button(actions, text="Ver programas", command=self.read_startup).pack(side="left")
        self.disable_button = ttk.Button(actions, text="Desactivar", command=self.disable_startup)
        self.disable_button.pack(side="left", padx=8)
        self.restore_button = ttk.Button(actions, text="Restaurar", command=self.restore_startup)
        self.restore_button.pack(side="left")
        self.disable_button.state(["disabled"])
        self.restore_button.state(["disabled"])
        self.startup_box = tk.Listbox(inner, height=8, bg=SIDE, fg=TEXT,
                                      selectbackground="#264a58", selectforeground=TEXT,
                                      highlightbackground=BORDER, highlightthickness=1,
                                      relief="flat", font=("Segoe UI", 10), exportselection=False)
        self.startup_box.pack(fill="x", pady=(0, 8))
        self.startup_box.bind("<<ListboxSelect>>", self.startup_selected)
        self.startup_entries = []
        self.startup_list = tk.StringVar(value="")
        label(inner, variable=self.startup_list, color=MUTED)
        ttk.Button(startup_page.body,text="Ver procesos y consumo de memoria",
                   command=lambda:self.premium.enable(startup_page)).pack(anchor="w",pady=6)
        self.reflow()
        if initial_read:
            self.refresh_token = root.after(100, self.request)

    def _styles(self):
        self.root.option_add("*Font", ("Inter", 10))
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("Treeview", background=SIDE, fieldbackground=SIDE, foreground=TEXT, rowheight=25)
        style.map("Treeview", background=[("selected", "#25465a")])
        style.configure("Treeview.Heading", background=CARD, foreground=TEXT)
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=CARD, foreground=MUTED, padding=(9, 6))
        style.map("TNotebook.Tab", foreground=[("selected", TEXT)], background=[("selected", BORDER)])
        style.configure("TMenubutton", background=CARD, foreground=TEXT, padding=8)
        style.configure("TButton", padding=(14, 10), background="#26364c", foreground=TEXT,
                        borderwidth=0, font=("Segoe UI", 10))
        style.map("TButton", background=[("disabled", "#202a38"), ("active", "#354d6b")],
                  foreground=[("disabled", "#77869a")])
        style.configure("Accent.TButton", background=ACCENT, foreground=SIDE)
        style.map("Accent.TButton", background=[("disabled", "#263b3c"), ("active", "#91efdb")],
                  foreground=[("disabled", "#7d9994"), ("!disabled", SIDE)])
        style.configure("TCheckbutton", background=BG, foreground=TEXT, font=("Segoe UI", 10), padding=6)
        style.map("TCheckbutton", background=[("active", BG)],
                  indicatorbackground=[("selected", ACCENT), ("!selected", BORDER)])
        style.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=BORDER,
                        borderwidth=0, lightcolor=ACCENT, darkcolor=ACCENT)
        style.configure("Vertical.TScrollbar", background=BORDER, troughcolor=BG, arrowcolor=MUTED)

    def reflow(self, event=None):
        width = event.width if event is not None else self.grid.winfo_width()
        columns = 2 if width >= 690 else 1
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
        if self.auto.get():
            self.refresh_token = self.root.after(3000, self.request)

    def unavailable(self):

        for key in self.values:
            self.values[key].set("No disponible")
            self.hints[key].set("No se obtuvo un valor en esta consulta")
        self.meter["value"] = 0

    def show(self, snapshot):
        memory = snapshot.memory

        messages = []
        missing = []
        if memory is None:
            missing.extend(("ram", "available", "commit"))
            self.meter["value"] = 0
        if snapshot.disk is None:
            missing.append("disk")
        if snapshot.own_working_set_bytes is None:
            missing.append("own")
        if "CPU" in snapshot.errors:
            missing.append("cpu")
        for key in missing:
            self.values[key].set("No disponible")
            self.hints[key].set("No se obtuvo un valor en esta consulta")
        if memory is not None:
            self.values["ram"].set(f"{memory.used_percent:.1f} %")
            self.hints["ram"].set(f"{memory.total_bytes / GIB:.2f} GiB utilizables por Windows")
            self.values["available"].set(f"{memory.available_bytes / GIB:.2f} GiB")
            self.hints["available"].set("Memoria disponible para otras aplicaciones")
            self.values["commit"].set(f"{memory.committed_bytes / GIB:.1f} / {memory.commit_limit_bytes / GIB:.1f} GiB")
            self.hints["commit"].set("Asignada / límite; no equivale a RAM ocupada")
            self.meter["value"] = memory.used_percent
            messages.append("Queda poca memoria disponible. Si notas lentitud, revisa la pestaña Uso de memoria."
                            if memory.available_bytes / memory.total_bytes < .15
                            else "Hay memoria disponible para seguir trabajando.")
        if snapshot.cpu_percent is not None:
            self.values["cpu"].set(f"{snapshot.cpu_percent:.1f} %")
            self.hints["cpu"].set(f"Promedio entre lecturas ({snapshot.cpu_interval_seconds:.1f} s). Puede diferir del Administrador de tareas.")
        elif "CPU" not in snapshot.errors:
            self.values["cpu"].set("Esperando intervalo")
            self.hints["cpu"].set("Vuelve a actualizar en unos segundos")
        if snapshot.disk is not None:
            drive, disk = snapshot.disk
            self.values["disk"].set(f"{disk.free / GIB:.1f} GiB")
            self.hints["disk"].set(f"Unidad {drive} · {disk.total / GIB:.1f} GiB en total.")
        if snapshot.own_working_set_bytes is not None:
            self.values["own"].set(f"{snapshot.own_working_set_bytes / 1024 ** 2:.1f} MiB")
            self.hints["own"].set("Proceso actual: conjunto de trabajo privado y compartido")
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
        self.startup_entries = entries
        self.startup_box.delete(0, "end")
        for entry in entries:
            self.startup_box.insert("end", f"{'REGISTRADO' if entry.enabled else 'GUARDADO'}   ·   {entry.name}")
        self.disable_button.state(["disabled"])
        self.restore_button.state(["disabled"])
        self.startup_list.set(f"{len(entries)} entradas encontradas. Selecciona una para ver el cambio."
                              if entries else "No hay entradas de inicio para tu usuario.")

    def selected_startup(self):
        selection = self.startup_box.curselection()
        return self.startup_entries[selection[0]] if selection else None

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
