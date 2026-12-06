import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

from . import background, cleanup
from .sampling import SingleFlight
from . import action_help
from .widgets import ACCENT, BG, BORDER, CARD, MUTED, SIDE, TEXT, label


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
        self.frame = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        self.frame.pack(fill="x", pady=(4,12))
        tk.Frame(self.frame, bg=ACCENT, width=4).pack(side="left", fill="y")
        self.inner = tk.Frame(self.frame, bg=CARD, padx=22, pady=18)
        self.inner.pack(fill="both", expand=True)
        self.title = label(self.inner, "Revisa tu equipo", size=21, bold=True)
        self.note = label(self.inner, "Comprueba cuánto espacio puedes recuperar y qué aplicaciones de inicio están abiertas.", color=MUTED)
        self.advice = action_help.Advice(self.inner,"Revisar mi equipo")
        self.progress = ttk.Progressbar(self.inner, mode="indeterminate")
        self.details = tk.Frame(self.inner, bg=CARD)
        self.details.pack(fill="x")
        self.buttons = tk.Frame(self.inner, bg=CARD)
        self.buttons.pack(fill="x", pady=(5,0))
        import customtkinter as ctk
        self.lamps = {}
        lights = tk.Frame(self.inner,bg=CARD)
        lights.pack(fill="x",before=self.buttons)
        for key in ("RAM","Disco","Inicio"):
            lamp = tk.Label(lights,text=f"● {key}: sin lectura",fg=MUTED,bg=CARD)
            lamp.pack(side="left",padx=4)
            self.lamps[key] = lamp
        self.scope = tk.StringVar()
        scope_label = label(self.inner, variable=self.scope, color=TEXT)
        scope_label.pack(before=self.buttons,fill="x",pady=5)
        self.optimize = ctk.CTkButton(self.buttons,text="Optimizar todo",width=116,fg_color="#196653",
                                      command=lambda:self.preview(all_categories=True))
        self.optimize.pack(side="right")
        self.describe_scope()
        self.primary = ttk.Button(self.buttons, text="Revisar mi equipo", command=self.start, style="Accent.TButton")
        self.primary.pack(side="left")
        self.secondary = ttk.Button(self.buttons)
        summaries = tk.Frame(parent, bg=BG)
        summaries.pack(fill="x")
        self.summary = []
        for i, (title, action, fn) in enumerate((("Almacenamiento","Ver limpieza",open_cleanup),
                                                ("Aplicaciones de inicio","Gestionar inicio",open_startup))):
            summaries.columnconfigure(i, weight=1, uniform="summary")
            item = tk.Frame(summaries, bg=CARD, padx=12, pady=12)
            item.grid(row=0,column=i,sticky="nsew",padx=(0,4) if i==0 else (4,0))
            header = tk.Frame(item, bg=CARD)
            header.pack(fill="x")
            tk.Label(header,text=("\ueeda","\ue7b8")[i],font=("Segoe MDL2 Assets",13),
                     bg=CARD,fg=ACCENT).pack(side="left",padx=(0,7),anchor="n")
            label(header,title,size=11,bold=True)
            value = label(item,"Pendiente de revisión",size=10,color=MUTED)
            self.summary.append(value)
            ttk.Button(item,text=action,command=fn).pack(anchor="w")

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
        self.scope.set("\\n".join(lines))
        self.optimize.configure(state="normal" if available else "disabled")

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
        self.lamps["Inicio"].configure(text="● Inicio: " + ("sin lectura" if self.apps is None else f"{apps} para revisar" if apps else "sin coincidencias"),fg=MUTED if self.apps is None else "#c18a26" if apps else "#329778")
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
            listing.configure(state="normal")
            listing.delete("1.0","end")
            listing.insert("1.0",text)
            listing.configure(state="disabled")
        def update():
            pages.reset(selection().values())
            self.primary.configure(text=f"Eliminar {pages.total} " + ("archivo" if pages.total==1 else "archivos"))
            self.primary.state(["!disabled"] if pages.total else ["disabled"])
        for k, (_,items) in self.plan.items():
            if items:
                chosen[k]=tk.BooleanVar(value=all_categories or k==cleanup.DEFAULT)
                ttk.Checkbutton(self.details,text=f"{k} · {len(items)}",variable=chosen[k],command=update).pack(anchor="w")
        listing=ScrolledText(self.details, height=5,width=1,wrap="word", bg=SIDE,fg=TEXT,relief="flat",font=("Segoe UI",9))
        listing.pack(fill="x",pady=7)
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
        deleted = sum(row[1] for row in results)
        size = sum(row[2] for row in results)
        skipped = sum(row[3] for row in results)
        self.title.configure(text=f"{amount(size)} eliminados" if deleted else "Sin archivos eliminados",
                             fg="#92d5ae" if deleted else TEXT)
        self.note.configure(text=f"{deleted} archivos eliminados · {skipped} omitidos. Tamaño lógico de los archivos.")
        self.summary[0].configure(text=f"{amount(size)} eliminados")
        def result_details():
            self.reset_details()
            for category, count, total, omitted, reasons in results:
                label(self.details,f"{category} · {amount(total)} · eliminados {count} · omitidos {omitted} {reasons}",color=MUTED)
            self.action("Revisar de nuevo",self.start)
        self.action("Ver resultado",result_details,("Revisar de nuevo",self.start))

    def close(self):
        if self.token is not None:
            self.frame.after_cancel(self.token)
        if self.job:
            self.job.close()
