"""Active UI: real metrics only, on demand, with optional bounded refresh."""
import time
import tkinter as tk
from tkinter import ttk

from .diagnostics import GIB, assess
from .live_metrics import LiveSampler
from .sampling import SingleFlight
from .widgets import ACCENT, BG, BLUE, BORDER, MUTED, SIDE, TEXT, ScrollPage, card, label


class Application:
    def __init__(self, root, sampler=None, *, initial_read=True):
        self.root = root
        self.closed = False
        self.refresh_token = None
        self.poll_token = None
        self.columns = None
        self.sampler = sampler if sampler is not None else LiveSampler()
        self.worker = SingleFlight(self.sampler.sample)
        root.title("optimizer.JHK · Métricas reales")
        root.geometry("1050x820")
        root.minsize(620, 560)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self._styles()
        shell = tk.Frame(root, bg=BG, padx=24, pady=20)
        shell.pack(fill="both", expand=True)
        top = tk.Frame(shell, bg=BG)
        top.pack(fill="x")
        tk.Label(top, text="optimizer.JHK", bg=BG, fg=TEXT, font=("Segoe UI", 20, "bold")).pack(side="left")
        tk.Label(top, text=" SOLO LECTURA ", bg="#173e42", fg=ACCENT,
                 font=("Segoe UI", 9, "bold"), padx=8, pady=7).pack(side="right")
        label(shell, "Métricas reales · consultas locales, sin cambios en Windows", color=MUTED)
        buttons = tk.Frame(shell, bg=BG)
        buttons.pack(fill="x", pady=(10, 8))
        self.read_button = ttk.Button(buttons, text="Actualizar métricas", style="Accent.TButton", command=self.request)
        self.read_button.pack(side="left")
        self.auto = tk.BooleanVar(value=False)
        ttk.Checkbutton(buttons, text="Actualizar cada 3 s", variable=self.auto, command=self.auto_changed).pack(side="left", padx=12)
        self.status = tk.StringVar(value="Sin lecturas todavía.")
        label(shell, variable=self.status, color=BLUE, size=9)
        self.page = ScrollPage(shell)
        self.page.frame.pack(fill="both", expand=True, pady=(8, 0))
        root.bind("<MouseWheel>", self.page.wheel)
        body = self.page.body
        self.grid = tk.Frame(body, bg=BG)
        self.grid.pack(fill="x")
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
            outer, inner = card(self.grid, title, "")
            self.cards.append(outer)
            self.values[key] = tk.StringVar(value="—")
            self.hints[key] = tk.StringVar(value=hint)
            label(inner, variable=self.values[key], size=25, bold=True)
            label(inner, variable=self.hints[key], color=MUTED, size=9)
        self.grid.bind("<Configure>", self.reflow)
        outer, inner = card(body, "Interpretación", "Lectura de memoria")
        outer.pack(fill="x", pady=(12, 4))
        self.meter = ttk.Progressbar(inner, maximum=100)
        self.meter.pack(fill="x", pady=(0, 12))
        self.observations = tk.StringVar(value="Los valores aparecerán al finalizar una consulta. No se usan ejemplos ficticios.")
        label(inner, variable=self.observations, color=MUTED)
        label(body, "La CPU se calcula entre lecturas. En modo manual, vuelve a actualizar después de unos segundos. "
              "Al desactivar la actualización automática no se programan nuevas consultas.", size=9, color=MUTED)
        self.reflow()
        if initial_read:
            self.refresh_token = root.after(100, self.request)

    def _styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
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
        # Remove old grid placements before recalculating the number of columns.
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
        # Replace every field: failed metrics must not retain stale values.
        self.unavailable()
        memory = snapshot.memory
        messages = []
        if memory is not None:
            self.values["ram"].set(f"{memory.used_percent:.1f} %")
            self.hints["ram"].set(f"{memory.total_bytes / GIB:.2f} GiB utilizables por Windows")
            self.values["available"].set(f"{memory.available_bytes / GIB:.2f} GiB")
            self.hints["available"].set("Memoria disponible para otras aplicaciones")
            self.values["commit"].set(f"{memory.committed_bytes / GIB:.1f} / {memory.commit_limit_bytes / GIB:.1f} GiB")
            self.hints["commit"].set("Asignada / límite; no equivale a RAM ocupada")
            self.meter["value"] = memory.used_percent
            messages.extend(assess(memory))
        if snapshot.cpu_percent is not None:
            self.values["cpu"].set(f"{snapshot.cpu_percent:.1f} %")
            self.hints["cpu"].set(f"Promedio entre lecturas ({snapshot.cpu_interval_seconds:.1f} s). Puede diferir del Administrador de tareas.")
        elif "CPU" not in snapshot.errors:
            self.values["cpu"].set("Esperando intervalo")
            self.hints["cpu"].set("Vuelve a actualizar en unos segundos")
        if snapshot.disk is not None:
            drive, disk = snapshot.disk
            self.values["disk"].set(f"{disk.free / GIB:.1f} GiB")
            self.hints["disk"].set(f"Unidad {drive} · {disk.total / GIB:.1f} GiB totales. No mide actividad.")
        if snapshot.own_working_set_bytes is not None:
            self.values["own"].set(f"{snapshot.own_working_set_bytes / 1024 ** 2:.1f} MiB")
            self.hints["own"].set("Proceso actual: conjunto de trabajo privado y compartido")
        for name, message in snapshot.errors.items():
            messages.append(f"{name}: {message}")
        self.observations.set("\n\n".join(messages))
        partial = " · lectura parcial" if snapshot.errors else ""
        self.status.set(f"Última lectura: {snapshot.sampled_at} · consulta: {snapshot.elapsed_ms:.0f} ms{partial}")

    def close(self):
        self.closed = True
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
