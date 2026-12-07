import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

from . import background, cleanup
from .sampling import SingleFlight
from . import action_help
from .appearance import TOKENS
from .design import FONT_SIZES, RADIUS, SPACE, font_spec
from .widgets import ACCENT, BG, BORDER, CARD, MUTED, SIDE, TEXT, fluent_button, label, set_textbox_content, themed_textbox, tile


def amount(size):
    if size < 1024:
        return f"{size} B"
    if size < 2**20:
        return f"{size/1024:.1f} KiB"
    if size < 2**30:
        return f"{size/2**20:.1f} MiB"
    return f"{size/2**30:.2f} GiB"


def inspect_pc():
    plan, issues = {}, []
    try:
        folders = cleanup.locations()
    except OSError as exc:
        folders = {}
        issues.append(f"Almacenamiento: {exc}")
    for category, folder in folders.items():
        try:
            plan[category] = (folder, cleanup.scan(folder, category))
        except FileNotFoundError:
            plan[category] = (folder, [])
        except OSError as exc:
            issues.append(f"{category}: {exc}")
    try:
        apps = background.review()
    except (OSError, RuntimeError, ImportError) as exc:
        apps = None
        issues.append(f"Inicio: {exc}")
    return plan, apps, issues


class HomeReview:
    def __init__(self, parent, open_cleanup, open_startup, manual):
        self.open_cleanup, self.open_startup, self.manual = open_cleanup, open_startup, manual
        self.job = self.token = None
        self.applying = False
        self.apps = None
        self.plan = {}
        self.issues = []
        self.frame, self.inner = tile(parent, padx=SPACE["xl"], pady=SPACE["lg"])
        self.frame.pack(fill="x", pady=(0, SPACE["md"]))
        self.title = label(self.inner, "Revisa tu equipo", size=FONT_SIZES["display"], bold=True)
        self.note = label(self.inner, "Comprueba cuánto espacio puedes recuperar y qué aplicaciones de inicio están abiertas.", color=MUTED)
        self.advice = action_help.Advice(self.inner,"Revisar mi equipo")
        self.progress = ttk.Progressbar(self.inner, mode="indeterminate")

        self.lamps = {}
        self.lamp_hints = {}
        lights = tk.Frame(self.inner, bg=CARD)
        lights.pack(fill="x", pady=(SPACE["sm"], SPACE["sm"]))
        default_hints = {
            "RAM": "Esperando lectura de memoria.",
            "Disco": "Esperando lectura del disco de Windows.",
            "Inicio": "Pulsa Revisar mi equipo para comprobar apps.",
        }
        for idx, key in enumerate(("RAM", "Disco", "Inicio")):
            lights.columnconfigure(idx, weight=1, uniform="lamps")
            box = tk.Frame(lights, bg=TOKENS["card_alt"], highlightbackground=BORDER, highlightthickness=1, padx=SPACE["md"], pady=SPACE["sm"])
            box.grid(row=0, column=idx, sticky="nsew", padx=(0, SPACE["xs"]) if idx < 2 else 0)
            lamp = tk.Label(box, text=f"○ {key}: sin lectura", fg=MUTED, bg=TOKENS["card_alt"], font=font_spec("body", bold=True, root=parent), anchor="w")
            lamp.pack(fill="x")
            hint_lbl = tk.Label(box, text=default_hints[key], fg=MUTED, bg=TOKENS["card_alt"], font=font_spec("caption", root=parent), anchor="w", justify="left", wraplength=260)
            hint_lbl.pack(fill="x", pady=(2, 0))
            self.lamps[key] = lamp
            self.lamp_hints[key] = hint_lbl

        self.details = tk.Frame(self.inner, bg=CARD)
        self.details.pack(fill="x")

        self.scope = tk.StringVar()
        self._scope_open = False
        scope_bar = tk.Frame(self.inner, bg=CARD)
        scope_bar.pack(fill="x", pady=(SPACE["xs"], 0))
        self.scope_toggle = ttk.Button(scope_bar, text="Ver detalle de categorías ▸", command=self._toggle_scope)
        self.scope_toggle.pack(anchor="w")
        self.scope_label = tk.Label(self.inner, textvariable=self.scope, bg=CARD, fg=MUTED, font=font_spec("body", root=parent), anchor="w", justify="left")

        self.buttons = tk.Frame(self.inner, bg=CARD)
        self.buttons.pack(fill="x", pady=(SPACE["md"], 0))
        self.primary = ttk.Button(self.buttons, text="Revisar mi equipo", command=self.start, style="Accent.TButton")
        self.primary.pack(side="left")
        self.secondary = ttk.Button(self.buttons)
        self.optimize = fluent_button(self.buttons, "Optimizar todo",
                                      lambda: self.preview(all_categories=True),
                                      variant="secondary", width=136, height=34)
        self.optimize.pack(side="left", padx=(SPACE["sm"], 0))
        self.optimize_hint = tk.Label(self.buttons, text="", bg=CARD, fg=MUTED, font=font_spec("caption", root=parent), anchor="w")
        self.optimize_hint.pack(side="left", padx=(SPACE["sm"], 0))
        self.describe_scope()

        summaries = tk.Frame(parent, bg=BG)
        summaries.pack(fill="x", pady=(0, SPACE["md"]))
        self.summary = []
        summary_cards = []
        for i, (title, action, fn) in enumerate((("Almacenamiento","Ver limpieza",open_cleanup),
                                                ("Aplicaciones de inicio","Gestionar inicio",open_startup))):
            outer_item, item = tile(summaries, padx=SPACE["lg"], pady=SPACE["md"])
            summary_cards.append(outer_item)
            header = tk.Frame(item, bg=CARD)
            header.pack(fill="x")
            tk.Label(header,text=("\ueeda","\ue7b8")[i],font=("Segoe MDL2 Assets",13),
                     bg=CARD,fg=ACCENT,takefocus=0).pack(side="left",padx=(0, SPACE["sm"]),anchor="n")
            label(header,title,size=FONT_SIZES["subtitle"],bold=True)
            value = label(item,"Pendiente de revisión",size=FONT_SIZES["body"],color=MUTED)
            self.summary.append(value)
            ttk.Button(item,text=action,command=fn).pack(anchor="w")

        def _reflow_summaries(event):
            cols = 2 if event.width >= 600 else 1
            if getattr(summaries, "_cols", None) == cols:
                return
            summaries._cols = cols
            for col in (0, 1):
                summaries.columnconfigure(col, weight=1 if col < cols else 0, uniform="summary" if col < cols else "")
            for idx, card_w in enumerate(summary_cards):
                card_w.grid_forget()
                card_w.grid(row=idx // cols, column=idx % cols, sticky="nsew",
                            padx=(0, SPACE["xs"]) if cols == 2 and idx == 0 else (SPACE["xs"], 0) if cols == 2 else 0,
                            pady=SPACE["xs"])

        summaries.bind("<Configure>", _reflow_summaries)

    def _toggle_scope(self):
        self._scope_open = not self._scope_open
        if self._scope_open:
            self.scope_toggle.configure(text="Ocultar detalle de categorías ▾")
            self.scope_label.pack(fill="x", before=self.buttons, pady=(SPACE["xs"], 0))
        else:
            self.scope_toggle.configure(text="Ver detalle de categorías ▸")
            self.scope_label.pack_forget()

    def set_lamp(self, key, text, color, pct=None):
        self.lamps[key].configure(text=text, fg=color)
        if key == "RAM":
            msg = ("Sin lectura de memoria." if pct is None else
                   "Queda muy poca RAM libre; cierra pestañas o apps en segundo plano." if pct < 5 else
                   "Memoria ajustada; evita abrir programas pesados a la vez." if pct < 15 else
                   "Memoria suficiente para trabajar con fluidez.")
        else:
            msg = ("Esperando lectura del disco." if pct is None else
                   "Poco espacio libre; revisa temporales o archivos grandes." if pct < 5 else
                   "Espacio moderado; conviene liberar temporales." if pct < 15 else
                   "Espacio suficiente en la unidad de Windows.")
        self.lamp_hints[key].configure(text=msg)

    def describe_scope(self, measured=False):
        lines = ["Limpieza incluida en Optimizar todo"]
        available = False
        for category in cleanup.CATEGORIES:
            if not measured:
                lines.append("• " + category)
            elif category not in self.plan:
                lines.append(f"• {category}: sin lectura")
            else:
                _,items = self.plan[category]
                size = sum(item.identity[2] for item in items)
                lines.append(f"• {category}: {len(items)} archivos · {amount(size)}")
                available |= bool(items)
        lines.append("Elige Revisar mi equipo para calcular el espacio." if not measured else
                     "Podrás elegir las categorías y confirmar antes de eliminar.")
        self.scope.set("\n".join(lines))
        if available:
            self.optimize.configure(state="normal", fg_color=TOKENS["accent"], text_color=TOKENS["accent_fg"],
                                    hover_color=TOKENS["accent_hover"], border_color=TOKENS["accent"])
            self.optimize_hint.configure(text="")
        else:
            self.optimize.configure(state="disabled", fg_color=TOKENS["btn_sec_disabled_bg"],
                                    text_color=TOKENS["btn_sec_fg"], border_color=BORDER)
            self.optimize_hint.configure(text="Sin archivos candidatos para limpiar." if measured else "Ejecuta una revisión primero.")

    def optimize_all(self):
        def ready(result):
            self.reviewed(result)
            if any(items for folder,items in self.plan.values()):
                self.preview(all_categories=True)
        self.run(inspect_pc,ready,"Preparando el plan de limpieza…")

    def reset_details(self):
        for child in self.details.winfo_children():
            child.destroy()

    def action(self, text, command, alternative=None):
        self.primary.configure(text=text,command=command)
        self.primary.state(["!disabled"])
        self.secondary.pack_forget()
        if alternative:
            self.secondary.configure(text=alternative[0],command=alternative[1])
            self.secondary.pack(side="left", padx=6)

    def run(self, work, done, title):
        if self.job:
            return
        self.advice.show("Limpiar temporales antiguos" if self.applying else "Revisar mi equipo")
        self.describe_scope()
        self.reset_details()
        self.title.configure(text=title, fg=TEXT)
        self.note.configure(text="")
        self.primary.state(["disabled"])
        self.secondary.pack_forget()
        self.progress.pack(fill="x", before=self.details, pady=(2,10))
        self.progress.start(65)
        self.job = SingleFlight(work, finish_on_exit=self.applying)
        self.job.request()
        def poll():
            result = self.job.take()
            if result is None:
                self.token = self.frame.after(100,poll)
                return
            self.token = None
            self.job.close()
            self.job = None
            self.applying = False
            self.progress.stop()
            self.progress.pack_forget()
            data, error = result
            if error:
                self.title.configure(text="Revisión interrumpida")
                self.note.configure(text=error)
                self.action("Volver a revisar", self.start)
            else:
                done(data)
        self.token = self.frame.after(100,poll)

    def start(self):
        self.run(inspect_pc,self.reviewed,"Revisando tu equipo…")

    def reviewed(self,result):
        self.plan, self.apps, self.issues = result
        self.describe_scope(measured=True)
        self.overview()

    def overview(self):
        self.advice.show("Vista previa")
        self.reset_details()
        count = sum(len(items) for _, items in self.plan.values())
        size = sum(item.identity[2] for _, items in self.plan.values() for item in items)
        self.title.configure(text=f"Puedes recuperar {amount(size)}" if count else
                             "Revisión parcial" if self.issues else "Revisión completada", fg=TEXT)
        self.summary[0].configure(text=f"{count} archivos encontrados" if self.plan else "Sin lectura")
        apps = len(self.apps or [])
        if self.apps is None:
            lamp_text, lamp_color = "○ Inicio: sin lectura", MUTED
            lamp_msg = "No se pudo consultar el registro Run."
        elif apps:
            lamp_text, lamp_color = f"▲ Inicio: {apps} para revisar", TOKENS["status_warn"]
            lamp_msg = "Hay apps de inicio abiertas ahora; puedes pasarlas a inicio manual."
        else:
            lamp_text, lamp_color = "✓ Inicio: sin coincidencias", TOKENS["status_ok"]
            lamp_msg = "No hay apps de inicio ocupando sesión ahora."
        self.lamps["Inicio"].configure(text=lamp_text, fg=lamp_color)
        self.lamp_hints["Inicio"].configure(text=lamp_msg)
        self.summary[1].configure(text=f"{apps} coincidencias en Run" if self.apps is not None else "Sin lectura")
        messages = [f"{count} archivos disponibles para revisar." if count else "Sin archivos candidatos en las categorías consultadas."]
        if self.apps is not None:
            messages.append(f"{apps} entradas Run coinciden con procesos de tu cuenta." if apps else
                            "Sin coincidencias entre las entradas Run de tu cuenta y los procesos abiertos.")
        self.note.configure(text="\n".join(messages+self.issues))
        if count:
            self.action("Ver archivos", self.preview, ("Ver inicio",self.preview_apps) if apps else ("Revisar de nuevo",self.start))
        elif apps:
            self.action("Ver inicio", self.preview_apps, ("Revisar de nuevo",self.start))
        else:
            self.action("Revisar de nuevo", self.start)

    def preview_apps(self):
        self.advice.show("Inicio manual")
        self.reset_details()
        self.title.configure(text="Aplicaciones que puedes abrir manualmente")
        self.note.configure(text="La memoria corresponde a la lectura actual. El cambio afecta a futuros inicios de sesión.")
        for entry, size in self.apps or []:
            row = tk.Frame(self.details,bg=CARD)
            row.pack(fill="x",pady=3)
            ttk.Button(row,text="Abrir manualmente",command=lambda e=entry:self.manual(e)).pack(side="right")
            label(row,f"{entry.name} · {amount(size)}")
        self.action("Volver",self.overview)

    def preview(self, all_categories=False):
        self.advice.show("Limpiar temporales antiguos")
        self.reset_details()
        self.title.configure(text="Elige qué eliminar")
        self.note.configure(text="Revisa las rutas. La eliminación es definitiva.")
        chosen = {}
        def selection():
            return {k:self.plan[k] for k,v in chosen.items() if v.get()}
        def render_paths(text):
            set_textbox_content(listing, text)
        def update():
            pages.reset(selection().values())
            self.primary.configure(text=f"Eliminar {pages.total} " + ("archivo" if pages.total==1 else "archivos"))
            self.primary.state(["!disabled"] if pages.total else ["disabled"])
        for k, (_,items) in self.plan.items():
            if items:
                chosen[k]=tk.BooleanVar(value=all_categories or k==cleanup.DEFAULT)
                ttk.Checkbutton(self.details,text=f"{k} · {len(items)}",variable=chosen[k],command=update).pack(anchor="w")
        box_wrap, listing = themed_textbox(self.details, height=5, empty_text="Selecciona una categoría para ver las rutas.")
        box_wrap.pack(fill="x",pady=SPACE["sm"])
        from .preview import PreviewPages
        pages = PreviewPages(self.details,render_paths)
        def apply():
            approved=selection()
            if approved and not self.job and action_help.confirm(self.details,"Limpiar temporales antiguos",f"{pages.total} archivos seleccionados"):
                self.applying=True
                def work():
                    return [(category,*cleanup.clean(folder,items,category))
                            for category,(folder,items) in approved.items()]
                self.run(work,self.finished,"Aplicando limpieza…")
        self.action("Eliminar",apply,("Cancelar",self.overview))
        update()

    def finished(self, results):
        self.plan = {}
        self.optimize.configure(state="disabled", fg_color=TOKENS["btn_sec_disabled_bg"], border_color=BORDER)
        deleted = sum(row[1] for row in results)
        size = sum(row[2] for row in results)
        skipped = sum(row[3] for row in results)
        self.title.configure(text=f"{amount(size)} eliminados" if deleted else "Sin archivos eliminados",
                             fg=TOKENS["status_ok"] if deleted else TEXT)
        self.note.configure(text=f"{deleted} archivos eliminados · {skipped} omitidos. Tamaño lógico de los archivos.")
        self.summary[0].configure(text=f"{amount(size)} eliminados")
        def result_details():
            self.reset_details()
            for category, count, total, omitted, reasons in results:
                label(self.details,f"{category} · {amount(total)} · eliminados {count} · omitidos {omitted} {reasons}",color=MUTED)
            self.action("Revisar de nuevo",self.start)
        self.action("Ver resultado",result_details,("Revisar de nuevo",self.start))

    def close(self):
        try:
            self.progress.stop()
        except tk.TclError:
            pass
        if self.token is not None:
            self.frame.after_cancel(self.token)
        if self.job:
            self.job.close()
