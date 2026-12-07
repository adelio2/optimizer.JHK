import tkinter as tk
from tkinter import ttk

from .appearance import TOKENS
from .design import FONT_SIZES, RADIUS, SPACE, font_spec
from .widgets import ACCENT, BG, BORDER, CARD, MUTED, SIDE, TEXT, fluent_button


SECTIONS = ("Equipo", "Procesos", "Inicio", "Mantenimiento", "Análisis", "Informe", "Rendimiento", "Modo juego", "Sesión y energía", "Equipo y discos", "Herramientas")
SECTION_ICONS = ("\ue770", "\ue9f5", "\ue7e8", "\ue74d", "\ue9d2", "\ue8a5", "\ue9d9","\ue7fc","\ue945","\ueeda","\ue90f")


class Workspace:
    def __init__(self, root):
        self.root = root
        self.rail = tk.Frame(root, bg=SIDE, width=196)
        self.rail.pack(side="left", fill="y")
        self.rail.pack_propagate(False)
        brand = tk.Frame(self.rail, bg=SIDE)
        brand.pack(fill="x", padx=10, pady=(24, 30))
        mark = tk.Canvas(brand, width=34, height=34, bg=SIDE, highlightthickness=0, takefocus=0)
        mark.pack(side="left", padx=(0, 8))
        mark.create_rectangle(1,1,33,33, fill=TOKENS["brand_bg"], outline="")
        mark.create_line(6,20,10,24,16,18,16,9, fill=ACCENT, width=3)
        mark.create_line(20,24,20,17,27,10, fill=TOKENS["brand_highlight"], width=3)
        tk.Label(brand, text="optimizer.JHK", bg=SIDE, fg=TEXT,
                 font=font_spec("body", bold=True, root=root)).pack(side="left")
        self.heading(self.rail, "NAVEGACIÓN")
        self.nav = []
        self.primary_routes = ((0,"Mi equipo"),(3,"Limpieza"),(2,"Inicio"),(6,"Rendimiento"),(1,"Procesos"),(7,"Modo juego"),(8,"Sesión y energía"),(9,"Equipo y discos"),(10,"Herramientas"))
        for i, title in self.primary_routes:
            strip = tk.Frame(self.rail, bg=SIDE)
            strip.pack(fill="x", padx=SPACE["sm"], pady=2)
            indicator = tk.Frame(strip, width=4, bg=SIDE)
            indicator.pack(side="left", fill="y", pady=SPACE["xs"])
            symbol = SECTION_ICONS[i]
            icon = tk.Label(strip, text=symbol, font=("Segoe MDL2 Assets", 13), bg=SIDE, fg=MUTED, padx=SPACE["sm"])
            icon.pack(side="left", fill="y")
            icon.bind("<Button-1>", lambda event, n=i: self.tabs.select(n))
            button = self.link(strip, title, lambda n=i: self.tabs.select(n))
            self.nav.append((i, strip, indicator, button, icon))
        self.main = tk.Frame(root, bg=BG, padx=SPACE["lg"], pady=SPACE["md"])
        self.main.pack(side="left", fill="both", expand=True)
        bar = tk.Frame(self.main, bg=BG)
        bar.pack(fill="x", padx=SPACE["lg"], pady=(SPACE["xs"], SPACE["md"]))
        self.previous = []
        self.current = 0
        self.back = ttk.Button(bar, text="Volver", command=self.go_back)
        self.back.pack(side="left",padx=4)
        self.title = tk.Label(bar, bg=BG, fg=TEXT, font=font_spec("title", bold=True, root=root))
        self.title.pack(side="left", pady=SPACE["xs"])
        tk.Frame(self.main, height=1, bg=BORDER).pack(fill="x", padx=SPACE["lg"], pady=(0, SPACE["sm"]))
        from .appearance import ACCENT_NAME, LIGHT, set_accent, toggle_theme
        from .design import ACCENT_PRESETS
        from . import action_help
        def change_theme():
            mode_key = "light" if LIGHT else "dark"
            panel = tk.Frame(root, bg=CARD, highlightbackground=ACCENT, highlightthickness=1, padx=SPACE["xl"], pady=SPACE["lg"])
            panel.place(relx=.5, rely=.5, anchor="center", width=min(420, max(280, root.winfo_width() - 32)))
            panel.lift()
            tk.Label(panel, text="Apariencia", bg=CARD, fg=ACCENT, font=font_spec("subtitle", bold=True, root=root), anchor="w").pack(fill="x", pady=(0, SPACE["xs"]))
            tk.Label(panel, text="Se aplicará al instante en toda la ventana.", bg=CARD, fg=MUTED, font=font_spec("caption", root=root), anchor="w").pack(fill="x", pady=(0, SPACE["md"]))
            mode_var = tk.StringVar(value=mode_key)
            accent_var = tk.StringVar(value=ACCENT_NAME if ACCENT_NAME in ACCENT_PRESETS else "teal")
            import customtkinter as ctk
            tk.Label(panel, text="Tema", bg=CARD, fg=TEXT, font=font_spec("body", bold=True, root=root), anchor="w").pack(fill="x")
            mode_row = tk.Frame(panel, bg=CARD)
            mode_row.pack(fill="x", pady=(SPACE["xs"], SPACE["md"]))
            for key, label_txt in (("dark", "Oscuro"), ("light", "Claro")):
                ctk.CTkRadioButton(mode_row, text=label_txt, variable=mode_var, value=key, fg_color=ACCENT, text_color=TEXT, font=font_spec("body", root=root)).pack(side="left", padx=(0, SPACE["lg"]))
            tk.Label(panel, text="Color de acento", bg=CARD, fg=TEXT, font=font_spec("body", bold=True, root=root), anchor="w").pack(fill="x")
            acc_row = tk.Frame(panel, bg=CARD)
            acc_row.pack(fill="x", pady=(SPACE["xs"], SPACE["lg"]))
            for key, label_txt in (("teal", "Verde azulado"), ("blue", "Azul Fluent"), ("indigo", "Índigo")):
                swatch = ACCENT_PRESETS[key][mode_key]["accent"]
                ctk.CTkRadioButton(acc_row, text=label_txt, variable=accent_var, value=key, fg_color=swatch, text_color=TEXT, font=font_spec("body", root=root)).pack(side="left", padx=(0, SPACE["md"]))
            btn_row = tk.Frame(panel, bg=CARD)
            btn_row.pack(fill="x")
            def close_panel():
                panel.destroy()
            def save_panel():
                if (mode_var.get() == "light") != LIGHT:
                    toggle_theme()
                set_accent(accent_var.get())
                panel.destroy()
                app_ref = getattr(root, "_app", None)
                if app_ref is not None and hasattr(app_ref, "reload_appearance"):
                    app_ref.reload_appearance()
                else:
                    from tkinter import messagebox
                    messagebox.showinfo("Apariencia", "La nueva apariencia se aplicará al abrir JHK de nuevo.", parent=root)
            ttk.Button(btn_row, text="Cancelar", command=close_panel).pack(side="right")
            ttk.Button(btn_row, text="Guardar", style="Accent.TButton", command=save_panel).pack(side="right", padx=(0, SPACE["sm"]))
            panel.bind("<Escape>", lambda _e: close_panel())
            panel.grab_set()
            root.wait_window(panel)
        from .action_help import show_guide
        self.theme_button = fluent_button(bar, "Tema", change_theme, variant="secondary", width=88, height=34)
        self.theme_button.pack(side="right", padx=(SPACE["xs"], 0))
        self.guide_button = fluent_button(bar, "Guía", lambda: show_guide(root), variant="secondary", width=88, height=34)
        self.guide_button.pack(side="right", padx=SPACE["xs"])
        self.report_button = fluent_button(bar, "Informe", lambda: self.tabs.select(5), variant="secondary", width=88, height=34)
        self.report_button.pack(side="right", padx=SPACE["xs"])
        self.menu_button = ttk.Menubutton(bar, text="Menú")
        menu = tk.Menu(self.menu_button, tearoff=False, bg=CARD, fg=TEXT,
                       activebackground=TOKENS["selection_bg"], activeforeground=TOKENS["selection_fg"],
                       font=font_spec("body", root=root))
        for index, title in self.primary_routes:
            menu.add_command(label=title, command=lambda i=index: self.tabs.select(i))
        menu.add_separator()
        for index, title in ((4, "Análisis"), (5, "Informe")):
            menu.add_command(label=title, command=lambda i=index: self.tabs.select(i))
        self.menu_button.configure(menu=menu)
        self.tabs = ttk.Notebook(self.main, style="Workspace.TNotebook")
        self.tabs.pack(fill="both", expand=True)
        self.tabs.bind("<<NotebookTabChanged>>", self.selected, add="+")
        self.compact = None
        root.bind("<Configure>", self.resize, add="+")
        for idx in range(min(9,len(SECTIONS))):
            key = str(idx + 1)
            root.bind(f"<Control-Key-{key}>", lambda _e, n=idx: self.tabs.select(n), add="+")
            root.bind(f"<Alt-Key-{key}>", lambda _e, n=idx: self.tabs.select(n), add="+")
        root.bind("<F1>", lambda _e: show_guide(root), add="+")

    @staticmethod
    def heading(parent, title):
        tk.Label(parent, text=title, bg=SIDE, fg=MUTED, anchor="w",
                 font=font_spec("caption", bold=True, root=parent)).pack(fill="x", padx=SPACE["lg"], pady=(0, SPACE["xs"]))

    @staticmethod
    def link(parent, title, action):
        import customtkinter as ctk
        button = ctk.CTkButton(
            parent, text=title, command=action,
            fg_color=SIDE, text_color=TEXT, hover_color=TOKENS["card_alt"],
            border_width=1, border_color=SIDE,
            anchor="w", height=36, corner_radius=RADIUS["sm"],
            font=font_spec("body", root=parent),
        )
        button.pack(fill="x", expand=True)
        button.bind("<FocusIn>", lambda _e: button.configure(border_color=TOKENS["focus_ring"]), add="+")
        button.bind("<FocusOut>", lambda _e: button.configure(border_color=SIDE), add="+")
        button.bind("<Return>", lambda _e: action(), add="+")
        button.bind("<space>", lambda _e: action(), add="+")
        return button

    def selected(self, *_):
        index = self.tabs.index("current")
        if index != self.current:
            self.previous.append(self.current)
            self.current = index
        self.back.state(["!disabled"] if self.previous else ["disabled"])
        self.title.configure(text="Mi equipo" if index == 0 else SECTIONS[index])
        active = index
        for i, strip, line, button, icon in self.nav:
            is_active = i == active
            row_bg = CARD if is_active else SIDE
            strip.configure(bg=row_bg)
            icon.configure(bg=row_bg, fg=ACCENT if is_active else MUTED)
            line.configure(bg=ACCENT if is_active else SIDE)
            button.configure(
                fg_color=row_bg,
                text_color=ACCENT if is_active else TEXT,
                border_color=row_bg,
                font=font_spec("body", bold=is_active, root=self.root),
            )

    def go_back(self):
        if self.previous:
            self.current = self.previous.pop()
            self.tabs.select(self.current)

    def resize(self, event):
        if event.widget is not self.root:
            return
        compact = event.height < 640 or event.width < max(850, self.root.winfo_fpixels("560p"))
        if compact == self.compact:
            return
        self.compact = compact
        if compact:
            self.rail.pack_forget()
            self.menu_button.pack(side="right",padx=4)
        else:
            self.rail.pack(side="left", fill="y", before=self.main)
            self.menu_button.pack_forget()
