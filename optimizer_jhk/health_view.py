import logging
import time
from queue import SimpleQueue
import tkinter as tk
from collections import deque
from threading import Event
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

from .intelligence import Analyzer
from .sampling import SingleFlight
from .widgets import ACCENT, BG, CARD, MUTED, SIDE, TEXT


class SessionLog(logging.Handler):
    def __init__(self):
        super().__init__()
        self.events = deque(maxlen=128)
        self.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S"))

    def emit(self, record):
        self.events.append(self.format(record))


FORMULA = (
    "Puntuación = 100 × puntos obtenidos / peso comprobado, redondeada. "
    "Se muestra a partir de 50 puntos de cobertura. Las fuentes desconocidas se excluyen.\n\n"
    "Espacio (30): 0 si quedan <2 GiB y <3 %; 15 si quedan <10 GiB y <10 %; 30 en otro caso.\n"
    "Imagen (30): 30 sin marca DISM, 10 reparable, 0 no reparable. CheckHealth consulta la marca registrada.\n"
    "Actualizaciones (20): 20 si la caché local registra cero asignadas pendientes; 10 si registra alguna. "
    "La fecha del catálogo puede diferir de la del servidor.\n"
    "Inicio (10): 10 si los comandos de texto activos del Run del usuario tienen contenido; 5 si hay vacíos.\n"
    "Mantenimiento (10): 5 si Windows Update solicita reinicio; 10 en otro caso.\n\n"
    "Escala propia de optimizer.JHK. Los hallazgos de memoria son informativos. "
    "Para observar una tendencia, realiza tres análisis que abarquen al menos un minuto."
)


class HealthView:
    def __init__(self, root):
        self.win = win = root
        self.analyzer = Analyzer()
        self.cancel = Event()
        self.stages = SimpleQueue()
        self.worker = SingleFlight(lambda: self.analyzer.collect(self.cancel, self.stages.put))
        self.log = SessionLog()
        self.logger = logging.getLogger("optimizer_jhk.intelligence")
        self.logger.setLevel(logging.INFO)
        self.logger.addHandler(self.log)
        self.token = None
        self.result = None
        bar = tk.Frame(win, bg=BG, padx=12, pady=8)
        bar.pack(fill="x")
        self.button = ttk.Button(bar, text="Analizar equipo", command=self.start)
        self.button.pack(side="right")
        self.stop = ttk.Button(bar, text="Cancelar", command=self.cancel.set)
        self.score = tk.Label(bar, text="Salud del equipo", bg=BG, fg=ACCENT, font=("Segoe UI", 12, "bold"))
        self.score.pack(anchor="w")
        self.status = tk.StringVar(value="Fuentes locales de Windows · análisis bajo demanda")
        tk.Label(win, textvariable=self.status, bg=BG, fg=MUTED, anchor="w").pack(fill="x", padx=12)
        self.progress = ttk.Progressbar(win, mode="indeterminate")
        self.progress.pack(fill="x", padx=12, pady=6)
        book = ttk.Notebook(win)
        book.pack(fill="both", expand=True, padx=12, pady=8)
        panels = []
        for title in ("Recomendaciones", "Puntuación", "Actividad"):
            frame = tk.Frame(book, bg=CARD)
            book.add(frame, text=title)
            panels.append(frame)
        self.table = self.table_widget(panels[0], ("Gravedad", "Hallazgo"), (95, 440))
        self.table.bind("<<TreeviewSelect>>", self.select)
        self.detail = self.text_widget(panels[0])
        self.checks = self.table_widget(panels[1], ("Área", "Puntos", "Evidencia"), (125, 60, 350))
        self.write(self.text_widget(panels[1]), FORMULA)
        self.activity = self.text_widget(panels[2])
        self.write(self.detail, "Pulsa Analizar equipo para consultar las fuentes.")
        win.bind("<Destroy>", self.destroy)

    @staticmethod
    def table_widget(parent, columns, widths):
        frame = tk.Frame(parent, bg=CARD)
        frame.pack(fill="x")
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=6, selectmode="browse")
        bar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        tree.pack(fill="x")
        for col, width in zip(columns, widths):
            tree.heading(col, text=col)
            tree.column(col, width=width, minwidth=45)
        return tree

    @staticmethod
    def text_widget(parent):
        view = ScrolledText(parent, width=25, height=7, bg=SIDE, fg=TEXT, relief="flat",
                            font=("Segoe UI", 10), wrap="word", padx=12, pady=10, state="disabled")
        view.pack(fill="both", expand=True)
        return view

    @staticmethod
    def write(view, text):
        view.configure(state="normal")
        view.delete("1.0", "end")
        view.insert("1.0", text)
        view.configure(state="disabled")

    def start(self):
        if self.worker.busy:
            return
        self.cancel.clear()
        self.started = time.monotonic()
        self.stage = "Leyendo el equipo"
        self.stop.pack(side="right", padx=4)
        self.worker.request()
        self.button.state(["disabled"])
        self.progress.start(90)
        self.status.set("Consultando disco, procesos y estado local de Windows…")
        self.token = self.win.after(150, self.poll)

    def poll(self):
        self.token = None
        reply = self.worker.take()
        while not self.stages.empty():
            self.stage = self.stages.get()
        if reply is None:
            self.status.set(f"{self.stage} · {int(time.monotonic()-self.started)} s")
            self.token = self.win.after(180, self.poll)
            return
        self.progress.stop()
        self.stop.pack_forget()
        self.button.state(["!disabled"])
        result, error = reply
        if error or self.cancel.is_set():
            self.status.set("Análisis cancelado. Puedes reintentarlo." if self.cancel.is_set() else f"No se pudo completar el análisis. {error}")
            return
        self.result = result
        score = "cobertura insuficiente" if result.score is None else f"{result.score}/100"
        self.score.configure(text=f"Salud · {score}")
        self.status.set(f"{result.timestamp} · cobertura {result.coverage}/100 · {len(result.findings)} recomendaciones")
        self.checks.delete(*self.checks.get_children())
        self.table.delete(*self.table.get_children())
        for c in result.checks:
            value = "—" if c.earned is None else f"{c.earned}/{c.weight}"
            self.checks.insert("", "end", values=(c.area, value, c.evidence))
        for n, f in enumerate(result.findings):
            self.table.insert("", "end", iid=str(n), values=(f.severity, f.problem))
        if result.findings:
            self.table.selection_set("0")
            self.select()
        else:
            self.write(self.detail, "Ninguna regla se activó con la evidencia disponible.")
        self.write(self.activity, "\n".join(tuple(self.log.events)))

    def select(self, *_):
        selected = self.table.selection()
        if not selected or not self.result:
            return
        f = self.result.findings[int(selected[0])]
        self.write(self.detail, f"{f.problem} · {f.severity}\n\nEvidencia · {f.evidence}\n\n"
                   f"Solución · {f.solution}\n\nBeneficio esperado · {f.benefit}\n\n"
                   f"Riesgos · {f.risk}\n\nReversión · {f.reversal}")

    def destroy(self, event):
        if event.widget is self.win:
            self.cancel.set()
            self.worker.close()
            self.logger.removeHandler(self.log)
            if self.token is not None:
                self.win.after_cancel(self.token)
