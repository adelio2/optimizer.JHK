import tkinter as tk
from tkinter import ttk

from .widgets import ACCENT, BG, BORDER, CARD, MUTED, SIDE, TEXT


SECTIONS = ("Equipo", "Procesos", "Inicio", "Mantenimiento", "Análisis", "Informe", "Rendimiento")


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
        self.primary_routes = ((0,"Mi equipo"),(3,"Limpieza"),(2,"Inicio"),(6,"Rendimiento"))
        for i, title in self.primary_routes:
            strip = tk.Frame(self.rail, bg=SIDE)
            strip.pack(fill="x", padx=8, pady=2)
            indicator = tk.Frame(strip, width=3, bg=SIDE)
            indicator.pack(side="left", fill="y")
            symbol = ("\ue770", "\ue9d9", "\ue7e8", "\ue90f", "\ue9d2", "\ue8a5", "\ue9d9")[i]
            icon = tk.Label(strip, text=symbol, font=("Segoe MDL2 Assets", 12), bg=SIDE, fg=MUTED, padx=7)
            icon.pack(side="left", fill="y")
            icon.bind("<Button-1>", lambda event,n=i: self.tabs.select(n))
            button = self.link(strip, title, lambda n=i: self.tabs.select(n))
            self.nav.append((i, indicator, button, icon))
        self.main = tk.Frame(root, bg=BG, padx=18, pady=14)
        self.main.pack(side="left", fill="both", expand=True)
        bar = tk.Frame(self.main, bg=BG)
        bar.pack(fill="x", pady=(0, 12))
        self.title = tk.Label(bar, bg=BG, fg=TEXT, font=("Segoe UI", 18, "bold"))
        self.title.pack(side="left")
        tk.Frame(self.main, height=1, bg=BORDER).pack(fill="x", pady=(0,8))
        import customtkinter as ctk
        from .appearance import LIGHT, toggle_theme
        from . import action_help
        def change_theme():
            if action_help.confirm(root,"Tema","Cambiar al tema " + ("oscuro" if LIGHT else "claro")):
                toggle_theme()
                from tkinter import messagebox
                messagebox.showinfo("Tema","El nuevo tema se aplicará al abrir JHK de nuevo.",parent=root)
        ctk.CTkButton(bar,text="Tema",width=54,height=30,fg_color=SIDE,text_color=TEXT,
                      hover_color=BORDER,command=change_theme).pack(side="right",padx=3)
        from .action_help import show_guide
        ttk.Button(bar,text="Guía",command=lambda:show_guide(root)).pack(side="right",padx=4)
        ttk.Button(bar,text="Informe",command=lambda:self.tabs.select(5)).pack(side="right")
        self.menu_button = ttk.Menubutton(bar, text="Menú")
        menu = tk.Menu(self.menu_button, tearoff=False, bg=CARD, fg=TEXT)
        for index, title in self.primary_routes:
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
        import customtkinter as ctk
        button = ctk.CTkButton(parent,text=title,command=action,fg_color=SIDE,text_color=TEXT,
                               hover_color=BORDER,anchor="w",height=36,corner_radius=5)
        button.pack(fill="x")
        return button

    def selected(self, *_):
        index = self.tabs.index("current")
        self.title.configure(text=("Mi equipo", "Procesos", "Inicio de sesión", "Limpieza y mantenimiento", "Análisis del equipo", "Informe del equipo", "Rendimiento")[index])
        active = 6 if index in (1,4) else index
        for i, line, button, icon in self.nav:
            icon.configure(bg=CARD if i==active else SIDE, fg=ACCENT if i==active else MUTED)
            line.configure(bg=ACCENT if i==active else SIDE)
            button.configure(fg_color=CARD if i==active else SIDE, text_color=ACCENT if i==active else TEXT)

    def resize(self, event):
        if event.widget is not self.root:
            return
        compact = event.width < max(850, self.root.winfo_fpixels("560p"))
        if compact == self.compact:
            return
        self.compact = compact
        if compact:
            self.rail.pack_forget()
            self.menu_button.pack(side="right",padx=4)
        else:
            self.rail.pack(side="left", fill="y", before=self.main)
            self.menu_button.pack_forget()
