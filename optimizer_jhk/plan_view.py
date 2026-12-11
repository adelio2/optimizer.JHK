import tkinter as tk
from tkinter import ttk

from . import action_help
from .guided_view import Guided
from .ram_plan import journal, ranked, restrictions
from .snapshot_rules import diagnose
from .snapshots import latest
from .startup_sources import list_sources, toggle
from .widgets import label


class PlanView(Guided):
    def __init__(self,parent,back):
        super().__init__(parent,back,back)
        self.back=back

    def refresh(self):
        if self.job:
            return
        def read():
            data=latest("Antes")
            history=journal(data["date"]) if data else []
            entries,errors=list_sources() if any(f.cause=="Presión de memoria" for f in diagnose(data)) else ([],[])
            return data,history,ranked(entries,data.get("events")),errors+restrictions()
        for child in self.frame.winfo_children():
            child.destroy()
        self.status=tk.StringVar(value="Leyendo el plan…")
        label(self.frame,variable=self.status)
        self.run(read,self.paint)

    def paint(self,result):
        data,history,rows,errors=result
        self.snapshot=data
        pressure=next((f for f in diagnose(data) if f.cause=="Presión de memoria"),None)
        ttk.Button(self.frame,text="Volver a Comparar",command=self.back).pack(anchor="w")
        if history:
            label(self.frame,"Cambios desde Antes: "+" · ".join(history))
        if not pressure:
            self.status.set("Mide Antes para preparar el plan." if not data else "La muestra no acredita presión de memoria.")
            return
        self.status.set(f"Antes · {data['date']} · {pressure.evidence}")
        reminder="Si la presión es sostenida, ampliar la RAM física suele tener el mayor efecto."
        label(self.frame,"Aplicaciones de inicio",bold=True)
        label(self.frame,"El cambio afecta al siguiente inicio de sesión. "+reminder)
        tree=ttk.Treeview(self.frame,columns=("name","state","impact"),show="headings",height=6,selectmode="browse")
        for col,title in (("name","Entrada"),("state","Estado"),("impact","Retraso medido")):
            tree.heading(col,text=title)
            tree.column(col,width=120,minwidth=70)
        tree.pack(fill="x")
        for i,(entry,ms) in enumerate(rows):
            tree.insert("","end",iid=str(i),values=(entry.name,entry.windows_state or ("Activa" if entry.enabled else "Desactivada"),"Sin medición" if ms is None else f"{ms} ms"))
        if errors:
            label(self.frame,"Lectura parcial: "+" · ".join(errors))
        button=ttk.Button(self.frame,text="Revisar cambio de inicio",state="disabled")
        button.pack(anchor="w")
        def selected():
            return rows[int(tree.selection()[0])][0] if tree.selection() else None
        def eligible(e):
            return e and e.editable and not e.windows_state and e.source in ("Registro","Inicio personal")
        tree.bind("<<TreeviewSelect>>",lambda _:button.state(["!disabled"] if eligible(selected()) else ["disabled"]))
        def apply():
            e=selected()
            if self.job or not eligible(e):
                return
            if action_help.confirm(self.frame,"Inicio manual" if e.enabled else "Reactivar inicio",f"{e.name} · {e.source}. El efecto se observa en el siguiente arranque."):
                def work():
                    toggle(e)
                    journal(data["date"],f"{e.name}: inicio "+("desactivado" if e.enabled else "restaurado")+"; comprueba tras el siguiente arranque.")
                self.run(work,lambda _:self.refresh())
        button.configure(command=apply)
        label(self.frame,"Navegadores",bold=True)
        usage=data.get("browser_usage")
        if usage is None:
            label(self.frame,"La captura no contiene rutas verificadas. Repite Medir Antes.")
        else:
            for name,v in usage.items():
                pct=f"{v['pct']:.1f} %" if v["pct"] is not None else "N/D"
                label(self.frame,f"{name}: {v['count']} procesos identificados · {v['rss']/2**20:.0f} MiB · {pct}")
            label(self.frame,"Revisa las pestañas abiertas, las extensiones y el ahorro de memoria del navegador. "+reminder)
        label(self.frame,"Cerrar una ventana permite liberar recursos si la aplicación termina. "+reminder)
        ttk.Button(self.frame,text="Elegir una ventana para cerrar",command=self.list_windows).pack(anchor="w")
        self.options=tk.Frame(self.frame,bg=self.frame.cget("bg"))
        self.options.pack(fill="x")
        label(self.frame,"Segundo plano y Game Bar: pendiente de verificar en esta versión de Windows.")

    def run(self,fn,done):
        def finish(value):
            if isinstance(value,str) and self.snapshot:
                try:
                    journal(self.snapshot["date"],value+" No requiere reiniciar.")
                except OSError as error:
                    self.status.set(f"{value} · No se pudo guardar el resultado: {error}")
                    return
            done(value)
        super().run(fn,finish)

