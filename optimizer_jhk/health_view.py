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
from .appearance import TOKENS
from .design import FONT_SIZES, SPACE, font_spec
from .widgets import card, label, set_textbox_content, themed_textbox, ACCENT, BG, CARD, MUTED, SIDE, TEXT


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
    def __init__(self, root, open_tool):
        self.open_tool = open_tool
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
        summary, inner = card(win, "Salud del equipo", "")
        summary.pack(fill="x", pady=(0,8))
        from .action_help import Advice
        Advice(inner,"Salud del equipo")
        self.score = label(inner, "Pendiente de análisis", color=TEXT, size=FONT_SIZES["title"], bold=True)
        self.status = tk.StringVar(value="Fuentes locales de Windows")
        label(inner, variable=self.status, color=MUTED)
        self.progress = ttk.Progressbar(inner, mode="indeterminate", maximum=100)
        self.progress.pack(fill="x", pady=(0,8))
        bar = tk.Frame(inner,bg=CARD)
        bar.pack(fill="x")
        self.button = ttk.Button(bar, text="Analizar equipo", command=self.start, style="Accent.TButton")
        self.button.pack(side="left")
        self.stop = ttk.Button(bar, text="Cancelar", command=self.cancel.set)
        self.book = book = ttk.Notebook(win)
        book.pack(fill="both", expand=True, padx=12, pady=8)
        panels = []
        for title in ("Hallazgos", "Comprobaciones", "Actividad"):
            frame = tk.Frame(book, bg=CARD)
            book.add(frame, text=title)
            panels.append(frame)
        self.table = self.table_widget(panels[0], ("Gravedad", "Hallazgo"), (95, 440))
        self.table.bind("<<TreeviewSelect>>", self.select)
        self.detail = self.text_widget(panels[0])
        self.checks = self.table_widget(panels[1], ("Área", "Puntos", "Evidencia"), (125, 60, 350))
        self.check_action = ttk.Button(panels[1], text="Revisar comprobación", state="disabled")
        self.check_action.pack(anchor="w", pady=5)
        self.check_detail = self.text_widget(panels[1])
        self.checks.bind("<<TreeviewSelect>>", self.select_check)
        self.write(self.check_detail, FORMULA)
        self.tool = ttk.Button(panels[0],text="Revisar hallazgo",state="disabled")
        self.tool.pack(anchor="w",pady=5)
        self.activity = self.text_widget(panels[2])
        self.write(self.detail, "Pulsa Analizar equipo para consultar las fuentes.")
        win.bind("<Destroy>", self.destroy)

    @staticmethod
    def table_widget(parent, columns, widths):
        frame = tk.Frame(parent, bg=CARD)
        frame.pack(fill="x")
        import customtkinter as ctk
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=6, selectmode="browse")
        bar = ctk.CTkScrollbar(frame, orientation="vertical", command=tree.yview,
                               fg_color=TOKENS["input_bg"], button_color=TOKENS["border"], button_hover_color=TOKENS["border_strong"], width=12)
        tree.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        tree.pack(fill="x")
        for col, width in zip(columns, widths):
            tree.heading(col, text=col)
            tree.column(col, width=width, minwidth=45)
        return tree

    @staticmethod
    def text_widget(parent):
        wrap, view = themed_textbox(parent, height=7, empty_text="Sin datos todavía.")
        wrap.pack(fill="both", expand=True, pady=(SPACE["xs"], 0))
        return view

    @staticmethod
    def write(view, text):
        set_textbox_content(view, text)

    def start(self):
        if self.worker.busy:
            return
        self.cancel.clear()
        self.started = time.monotonic()
        self.stage = "Leyendo el equipo"
        self.stop.pack(side="right", padx=4)
        self.worker.request()
        self.button.state(["disabled"])
        self.progress.configure(mode="indeterminate",value=0)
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
        measured = sum(c.earned is not None for c in result.checks)
        self.progress.configure(mode="determinate", value=100*measured/max(1,len(result.checks)))
        self.result = result
        score = "cobertura insuficiente" if result.score is None else f"{result.score}/100"
        self.score.configure(text=f"{measured} de {len(result.checks)} comprobaciones con lectura")
        self.status.set(f"{result.timestamp} · índice orientativo: {score} · {len(result.findings)} recomendaciones")
        self.checks.delete(*self.checks.get_children())
        self.table.delete(*self.table.get_children())
        self.check_action.state(["disabled"])
        self.write(self.check_detail, FORMULA)
        for i, c in enumerate(result.checks):
            value = "—" if c.earned is None else f"{c.earned}/{c.weight}"
            self.checks.insert("", "end", iid=str(i), values=(c.area, value, c.evidence))
        if result.checks:
            first = next((i for i, c in enumerate(result.checks) if c.earned is None), 0)
            self.checks.selection_set(str(first))
            self.select_check()
        for n, f in enumerate(result.findings):
            self.table.insert("", "end", iid=str(n), values=(f.severity, f.problem))
        if result.findings:
            self.table.selection_set("0")
            self.select()
        else:
            self.tool.state(["disabled"])
            if result.checks:
                self.tool.configure(text="Ver comprobaciones", command=lambda: self.book.select(1))
                self.tool.state(["!disabled"])
            missing = [c.area for c in result.checks if c.earned is None]
            self.write(self.detail, "Sin hallazgos en los datos disponibles." + ("\nPendiente de comprobar: " + ", ".join(missing) if missing else ""))
        self.write(self.activity, "\n".join(tuple(self.log.events)))

    def select_check(self, *_):
        selected = self.checks.selection()
        if not selected or not self.result:
            return
        check = self.result.checks[int(selected[0])]
        name = {"Espacio": "Limpiar temporales antiguos", "Imagen de Windows": "DISM · analizar imagen",
                "Actualizaciones (caché)": "Windows Update", "Mantenimiento": "Windows Update",
                "Inicio (Run)": "Programas de inicio"}.get(check.area)
        self.write(self.check_detail, f"{check.area}\n{check.evidence}\n\n{FORMULA}")
        if name:
            self.check_action.configure(text=f"Abrir · {name}", command=lambda: self.open_tool(name))
            self.check_action.state(["!disabled"])
        else:
            self.check_action.state(["disabled"])

    def select(self, *_):
        selected = self.table.selection()
        if not selected or not self.result:
            return
        f = self.result.findings[int(selected[0])]
        self.tool.configure(text=f"Revisar · {f.tool}",command=lambda:self.open_tool(f.tool))
        self.tool.state(["!disabled"])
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
