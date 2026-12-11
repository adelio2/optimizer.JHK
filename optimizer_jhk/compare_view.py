import csv
import tkinter as tk
from tkinter import filedialog, ttk
from tkinter.scrolledtext import ScrolledText

from .appearance import TOKENS
from .guided_view import Guided
from .sampling import SingleFlight
from .snapshot_rules import compare, diagnose
from .snapshots import capture, latest, save
from .widgets import CARD, TEXT, label


def display(value):
    return "N/D" if value is None else f"{value:.2f}"


def evidence(data):
    if not data:
        return ""
    findings=diagnose(data)
    lines=[f"{data['label']} · {data['date']}"]
    for f in findings:
        lines.extend([f"{f.cause} · confianza {f.confidence.lower()}",f.evidence,f"{f.owner}: {f.action}",""])
    if not findings:
        lines.append("Evidencia insuficiente para atribuir lentitud a una causa.")
    def names(entries):
        return "N/D" if entries is None else ", ".join(entries) or "Ninguno observado"
    lines.append("Disco: "+str(data.get("media") or "N/D"))
    lines.append("Reinicio pendiente: "+{True:"sí",False:"no",None:"N/D"}[data.get("restart")])
    lines.append("Inicio activo: "+names(data.get("startups")))
    lines.extend(data.get("startup_errors") or [])
    top=data.get("top")
    lines.append("Mayor RAM visible: "+names(None if top is None else
                 [f"{r['name']} ({r['rss']/2**20:.0f} MiB)" for r in top]))
    lines.append(f"Procesos omitidos: {data.get('skipped') if data.get('skipped') is not None else 'N/D'}")
    events=data.get("events")
    lines.append("Eventos asociados al arranque: "+names(None if events is None else
                 [f"{e['id']} · {e.get('name') or 'sin nombre'} · {e['delay_ms']} ms" for e in events]))
    return "\n".join(lines)


class CompareView:
    def __init__(self,parent,open_cleanup,open_startup):
        self.parent=parent
        self.job=self.token=None
        self.summary=""
        label(parent,"Antes y después",bold=True)
        label(parent,"Deja el equipo en reposo durante 30 segundos. Repite la medición con las mismas aplicaciones abiertas. Las capturas se guardan en tu cuenta.")
        bar=tk.Frame(parent,bg=parent.cget("bg"))
        bar.pack(fill="x")
        self.buttons=[]
        for tag in ("Antes","Después"):
            b=ttk.Button(bar,text=f"Medir {tag}",command=lambda t=tag:self.start(t))
            b.pack(side="left")
            self.buttons.append(b)
        self.status=tk.StringVar()
        label(parent,variable=self.status)
        self.guided=Guided(parent,open_cleanup,open_startup)
        self.data={}
        self.table=ttk.Treeview(parent,columns=("metric","before","after","delta","pct","direction"),show="headings",height=12)
        for key,title,width in zip(self.table["columns"],("Medida","Antes","Después","Diferencia","Cambio %","Sentido"),(195,78,78,84,82,95)):
            self.table.heading(key,text=title)
            self.table.column(key,width=width,minwidth=65)
        self.table.tag_configure("changed",foreground=TOKENS["accent"])
        self.table.tag_configure("missing",foreground=TOKENS["muted"])
        self.table.pack(fill="x")
        scroll=ttk.Scrollbar(parent,orient="horizontal",command=self.table.xview)
        scroll.pack(fill="x")
        self.table.configure(xscrollcommand=scroll.set)
        self.notes=ScrolledText(parent,height=10,wrap="word",bg=CARD,fg=TEXT)
        self.notes.pack(fill="x")
        commands=tk.Frame(parent,bg=parent.cget("bg"))
        commands.pack(fill="x")
        ttk.Button(commands,text="Copiar resumen",command=self.copy).pack(side="left")
        ttk.Button(commands,text="Exportar CSV",command=self.export).pack(side="left")
        parent.bind("<Destroy>",self.close,add="+")
        self.work(lambda:{tag:latest(tag) for tag in ("Antes","Después")},"Buscando capturas guardadas…")

    def start(self,tag):
        def measure():
            data=capture(tag)
            save(data)
            return {tag:data}
        self.work(measure,"Midiendo durante 30 segundos y consultando las fuentes de Windows…")

    def work(self,fn,message):
        if self.job:
            return
        self.job=SingleFlight(fn)
        self.job.request()
        self.status.set(message)
        for button in self.buttons:
            button.state(["disabled"])
        self.poll()

    def poll(self):
        reply=self.job.take()
        if reply is None:
            self.token=self.parent.after(200,self.poll)
            return
        self.token=None
        self.job.close()
        self.job=None
        for button in self.buttons:
            button.state(["!disabled"])
        values,error=reply
        if error:
            self.status.set(error)
            return
        self.data.update(values)
        self.render()

    def render(self):
        before,after=(self.data.get(key,{}) for key in ("Antes","Después"))
        self.guided.update(max((before,after),key=lambda s:s.get("date","")))
        warnings,rows=compare(before,after)
        status=("Falta medir "+("Antes" if not before else "Después")) if not (before and after) else (
            "Comparación condicionada: "+" ".join(warnings) if warnings else "Condiciones básicas comparables. Una diferencia aislada no demuestra causalidad.")
        self.status.set(status)
        self.table.delete(*self.table.get_children())
        self.csv_rows=[("Medida","Unidad","Antes","Después","Diferencia","Cambio %","Sentido")]
        for title,unit,a,b,d,pct in rows:
            direction="N/D" if d is None else "↑ Sube" if d>0 else "↓ Baja" if d<0 else "= Igual"
            values=[display(x) for x in (a,b,d,pct)]
            tag = "missing" if d is None else "changed" if d else ""
            self.table.insert("","end",values=(f"{title} ({unit})",*values,direction),tags=(tag,))
            self.csv_rows.append((title,unit,*values,direction))
        details="\n\n".join(filter(None,(evidence(before),evidence(after))))
        self.summary="\n".join([status,*(" | ".join(row) for row in self.csv_rows),details])
        self.notes.configure(state="normal")
        self.notes.delete("1.0","end")
        self.notes.insert("end",details or "Todavía no hay capturas.")
        self.notes.configure(state="disabled")

    def copy(self):
        if self.summary:
            self.parent.clipboard_clear()
            self.parent.clipboard_append(self.summary)

    def export(self):
        if not self.summary:
            return
        path=filedialog.asksaveasfilename(parent=self.parent,defaultextension=".csv",filetypes=[("CSV","*.csv")])
        if path:
            try:
                with open(path,"w",newline="",encoding="utf-8-sig") as stream:
                    writer=csv.writer(stream)
                    writer.writerow(("Comparabilidad",self.status.get()))
                    writer.writerow(("Fecha Antes",self.data.get("Antes",{}).get("date","")))
                    writer.writerow(("Fecha Después",self.data.get("Después",{}).get("date","")))
                    writer.writerows(self.csv_rows)
            except OSError as error:
                self.status.set(str(error))

    def close(self,event):
        if event.widget is self.parent:
            if self.token:
                self.parent.after_cancel(self.token)
            if self.job:
                self.job.close()

