import tkinter as tk
from tkinter import ttk

from . import action_help
from .guided import Windows
from .sampling import SingleFlight
from .snapshot_rules import diagnose
from .widgets import label


class Guided:
    def __init__(self,parent,open_cleanup,open_startup):
        self.parent=parent
        self.frame=tk.Frame(parent,bg=parent.cget("bg"))
        self.frame.pack(fill="x")
        self.open_cleanup=open_cleanup
        self.open_startup=open_startup
        self.job=self.token=None
        self.windows=[]
        self.snapshot={}
        self.frame.bind("<Destroy>",self.destroy,add="+")

    def update(self,snapshot):
        self.snapshot=snapshot
        if self.job:
            return
        for child in self.frame.winfo_children():
            child.destroy()
        self.windows=[]
        if not snapshot:
            return
        findings={f.cause:f for f in diagnose(snapshot)}
        label(self.frame,"Opciones según tu última medición",bold=True)
        offered=False
        for cause,caption,command in (
            ("Presión de memoria","Elegir una ventana para cerrar",self.list_windows),
            ("Poco espacio libre","Revisar archivos recuperables",self.open_cleanup),
            ("Carga de aplicaciones al arrancar","Revisar aplicaciones de inicio",self.open_startup)):
            if cause in findings:
                offered=True
                label(self.frame,findings[cause].evidence)
                ttk.Button(self.frame,text=caption,command=command).pack(anchor="w")
        if not offered:
            label(self.frame,"Esta muestra no justifica cerrar aplicaciones, limpiar el disco ni cambiar el inicio.")
        self.options=tk.Frame(self.frame,bg=self.frame.cget("bg"))
        self.options.pack(fill="x")
        self.status=tk.StringVar()
        label(self.frame,variable=self.status)

    def list_windows(self):
        if self.job:
            return
        for child in self.options.winfo_children():
            child.destroy()
        self.status.set("Buscando ventanas abiertas de tu cuenta…")
        self.run(lambda:Windows().list(),self.show_windows)

    def run(self,fn,done):
        self.job=SingleFlight(fn)
        self.job.request()
        def poll():
            result=self.job.take()
            if result is None:
                self.token=self.frame.after(100,poll)
                return
            self.token=None
            self.job.close()
            self.job=None
            data,error=result
            if error:
                self.status.set(error)
            else:
                done(data)
        poll()

    def show_windows(self,windows):
        self.windows=windows
        self.status.set("Elige una ventana que ya no necesites." if windows else "No se encontraron ventanas administrables en esta sesión.")
        if not windows:
            return
        choices=ttk.Combobox(self.options,state="readonly",values=[w.describe() for w in windows])
        choices.pack(fill="x")
        button=ttk.Button(self.options,text="Revisar cierre",state="disabled")
        button.pack(anchor="w")
        choices.bind("<<ComboboxSelected>>",lambda _:button.state(["!disabled"]))
        def review():
            idx=choices.current()
            if self.job or idx<0:
                return
            window=windows[idx]
            if action_help.confirm(self.frame,"Cerrar ventana",window.describe()):
                button.state(["disabled"])
                choices.configure(state="disabled")
                self.status.set("Esperando la respuesta de la aplicación…")
                self.run(lambda:Windows().close(window),lambda msg:self.status.set(msg+" Después puedes pulsar Medir Después."))
        button.configure(command=review)

    def destroy(self,event):
        if event.widget is self.frame:
            if self.token:
                self.frame.after_cancel(self.token)
            if self.job:
                self.job.close()

