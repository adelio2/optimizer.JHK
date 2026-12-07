from threading import Event
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog
from tkinter.scrolledtext import ScrolledText
import customtkinter as ctk
from . import extra_files as files, windows_options as win, action_help
from .session_tools import energy
from .sampling import SingleFlight
from .appearance import TOKENS
from .design import FONT_SIZES, RADIUS, SPACE, font_spec
from .widgets import CARD, TEXT, MUTED, fluent_button, fluent_select, label, set_textbox_content, themed_textbox
from .preview import PreviewPages

LARGE="Archivos grandes"
DUP="Duplicados"
ACTIONS={
    "Aplicaciones por tamaño": (win.installed,False),
    "Abrir desinstalador de Windows": (win.uninstall_settings,True),
    "Discos y fiabilidad": (win.disks,False),
    "Estado de red y adaptadores": (win.network_status,False),
    "Reducir efectos visuales": (win.effects,True),
    "Restaurar efectos visuales": (lambda:win.effects(True),True),
    "Plan de ahorro": (lambda:energy(saver=True),True),
    "Restaurar plan": (lambda:energy(True),True),
    "Programar revisión semanal": (win.weekly,True),
    "Cancelar revisión semanal": (lambda:win.weekly(True),True),
}

class ExtraTools:
    def __init__(self,parent):
        self.parent=parent
        self.job=None
        self.cancel=Event()
        self.plan=None
        self.applying=False
        label(parent,"Herramientas avanzadas",size=FONT_SIZES["title"],bold=True)
        controls_row=tk.Frame(parent,bg=parent.cget("bg"))
        controls_row.pack(fill="x",pady=(0,SPACE["xs"]))
        self.choice=fluent_select(controls_row,(*files.CACHES,LARGE,DUP,*ACTIONS),command=lambda _v:self.reset(),width=290)
        self.choice.set(files.CACHES[0])
        self.choice.pack(side="left",padx=(0,SPACE["sm"]))
        self.button=fluent_button(controls_row,"Consultar",self.start,variant="primary",height=34)
        self.button.pack(side="left")
        self.stop=ttk.Button(controls_row,text="Cancelar consulta",command=self.cancel.set)
        self.advice=action_help.Advice(parent,"Vista previa")
        self.progress=ttk.Progressbar(parent,mode="indeterminate")
        self.status=tk.StringVar()
        label(parent,variable=self.status,color=MUTED)
        empty_msg="Selecciona una herramienta arriba y pulsa Preparar vista previa o Consultar."
        self.output_wrap,self.output=themed_textbox(parent,height=8,empty_text=empty_msg)
        self.output_wrap.pack(fill="both",expand=True)
        self.pages=PreviewPages(parent,self.show)
        self.reset()

    def show(self,text):
        set_textbox_content(self.output,text)

    def reset(self):
        self.plan=None
        kind=self.choice.get()
        self.advice.show("Vista previa" if kind in files.CACHES else kind)
        if kind in files.CACHES:
            self.advice.note.configure(text=f"Primero se enumeran archivos. Si luego confirmas: {action_help.GUIDE[kind][0]}")
        self.button.configure(text="Preparar vista previa" if kind in files.CACHES else "Revisar acción" if ACTIONS.get(kind,(None,False))[1] else "Consultar")
        self.status.set("Requiere administrador. No detiene servicios." if kind==files.UPDATE else "")
        self.pages.reset(())

    def start(self):
        if self.job:
            return
        kind=self.choice.get()
        self.cancel.clear()
        self.applying=False
        if kind in files.CACHES:
            if self.plan is None:
                fn=lambda:files.inventory(kind,self.cancel)
            else:
                rows=self.plan
                if not action_help.confirm(self.parent,kind,f"{len(rows)} archivos seleccionados"):
                    return
                self.applying=True
                self.plan=None
                fn=lambda:files.apply_cache(kind,rows,self.cancel)
        elif kind in (LARGE,DUP):
            folder=filedialog.askdirectory(parent=self.parent)
            if not folder:
                return
            fn=lambda:files.inspect_files(Path(folder),self.cancel,kind==DUP)
        else:
            fn,change=ACTIONS[kind]
            if change and not action_help.confirm(self.parent,kind,kind):
                return
            self.applying=change
        self.choice.configure(state="disabled")
        self.button.configure(state="disabled")
        if not self.applying:
            self.stop.pack(side="left",padx=5)
        self.status.set("Trabajando… la ventana sigue disponible.")
        self.progress.pack(fill="x",before=self.output_wrap,pady=(0,SPACE["xs"]))
        self.progress.start(90)
        self.job=SingleFlight(fn,finish_on_exit=self.applying)
        self.job.request()
        self.parent.after(120,self.poll)

    def poll(self):
        reply=self.job.take()
        if reply is None:
            self.parent.after(120,self.poll)
            return
        self.job.close()
        self.job=None
        self.applying=False
        self.progress.stop()
        self.progress.pack_forget()
        self.choice.configure(state="normal")
        self.button.configure(state="normal")
        self.stop.pack_forget()
        result,error=reply
        self.reset()
        if error or self.cancel.is_set():
            self.status.set(f"Error: {error}" if error else "Consulta cancelada por el usuario.")
        elif isinstance(result,list) and result:
            self.plan=result
            self.advice.show(self.choice.get())
            groups={}
            for path,item,_ in result:
                groups.setdefault(path.parent,[]).append(item)
            self.pages.reset(groups.items())
            self.status.set(f"{len(result)} archivos · {sum(r[1].identity[2] for r in result)/2**20:.1f} MiB")
            self.button.configure(text="Revisar eliminación")
        else:
            self.show(result if isinstance(result,str) else "Sin candidatos compatibles.")
