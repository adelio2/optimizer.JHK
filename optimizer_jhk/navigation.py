import tkinter as tk
from tkinter import ttk

from .widgets import ACCENT, BG, BORDER, CARD, MUTED, SIDE, TEXT


SECTIONS = ("Equipo", "Procesos", "Inicio", "Mantenimiento", "Análisis", "Informe")


class Workspace:
    def __init__(self, root):
        self.root = root
        self.rail = tk.Frame(root, bg=SIDE, width=196)
        self.rail.pack(side="left", fill="y")
        self.rail.pack_propagate(False)
        brand = tk.Frame(self.rail, bg=SIDE)
        brand.pack(fill="x", padx=10, pady=(24, 30))
        mark = tk.Canvas(brand, width=34, height=34, bg=SIDE, highlightthickness=0)
        mark.pack(side="left", padx=(0, 8))
        mark.create_rectangle(1,1,33,33, fill="#1d304e", outline="")
        mark.create_line(6,20,10,24,16,18,16,9, fill=ACCENT, width=3)
        mark.create_line(20,24,20,17,27,10, fill="#81cadf", width=3)
        tk.Label(brand, text="optimizer.JHK", bg=SIDE, fg=TEXT,
                 font=("Segoe UI", 11, "bold")).pack(side="left")
        self.nav = []
        self.heading(self.rail, "ESPACIO DE TRABAJO")
        for i, title in enumerate(SECTIONS):
            if i == 3:
                tk.Frame(self.rail, bg=BORDER, height=1).pack(fill="x", padx=15, pady=10)
                self.heading(self.rail, "HERRAMIENTAS")
            strip = tk.Frame(self.rail, bg=SIDE)
            strip.pack(fill="x", padx=8, pady=2)
            indicator = tk.Frame(strip, width=3, bg=SIDE)
            indicator.pack(side="left", fill="y")
            button = self.link(strip, title, lambda n=i: self.tabs.select(n))
            self.nav.append((indicator, button))
        self.main = tk.Frame(root, bg=BG, padx=18, pady=14)
        self.main.pack(side="left", fill="both", expand=True)
        bar = tk.Frame(self.main, bg=BG)
        bar.pack(fill="x", pady=(0, 12))
        self.title = tk.Label(bar, bg=BG, fg=TEXT, font=("Segoe UI", 22, "bold"))
        self.title.pack(side="left")
        self.menu_button = ttk.Menubutton(bar, text="Menú")
        menu = tk.Menu(self.menu_button, tearoff=False, bg=CARD, fg=TEXT)
        for index, title in enumerate(SECTIONS):
            menu.add_command(label=title, command=lambda i=index: self.tabs.select(i))
        self.menu_button.configure(menu=menu)
        self.tabs = ttk.Notebook(self.main, style="Workspace.TNotebook")
        self.tabs.pack(fill="both", expand=True)
        self.tabs.bind("<<NotebookTabChanged>>", self.selected, add="+")
        self.compact = None
        root.bind("<Configure>", self.resize, add="+")

    @staticmethod
    def heading(parent, title):
        tk.Label(parent, text=title, bg=SIDE, fg=MUTED, anchor="w",
                 font=("Segoe UI", 8, "bold")).pack(fill="x", padx=16, pady=(0,6))

    @staticmethod
    def link(parent, title, action):
        button = tk.Button(parent, text=title, command=action, bg=SIDE, fg=TEXT,
                           activebackground=CARD, activeforeground=ACCENT, relief="flat",
                           bd=0, highlightthickness=0, anchor="w", padx=15, pady=9,
                           cursor="hand2", font=("Segoe UI",10))
        button.pack(fill="x")
        return button

    def selected(self, *_):
        index = self.tabs.index("current")
        self.title.configure(text=("Mi equipo", "Procesos", "Inicio de sesión", "Mantenimiento", "Análisis del equipo", "Informe del equipo")[index])
        for i, (line, button) in enumerate(self.nav):
            line.configure(bg=ACCENT if i==index else SIDE)
            button.configure(bg="#233551" if i==index else SIDE, fg=ACCENT if i==index else TEXT)

    def resize(self, event):
        if event.widget is not self.root:
            return
        compact = event.width < max(850, self.root.winfo_fpixels("560p"))
        if compact == self.compact:
            return
        self.compact = compact
        if compact:
            self.rail.pack_forget()
            self.menu_button.pack(side="right")
        else:
            self.rail.pack(side="left", fill="y", before=self.main)
            self.menu_button.pack_forget()
