import ctypes
import os
import sys
import time
import tkinter as tk
import winreg
from tkinter import ttk

from .diagnostics import GIB, assess
from .live_metrics import LiveSampler
from .processes import top_processes
from .sampling import SingleFlight
from .startup import list_startup
from .design import SPACE, font_spec
from .widgets import BG, CARD, MUTED, TEXT, card, fluent_select, label


def registry_text(path, name):
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
            value = winreg.QueryValueEx(key, name)[0]
            return value.strip() if isinstance(value, str) else ""
    except OSError:
        return ""


def processor_name():
    return registry_text(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString") or "Modelo de CPU no disponible"


def graphics_rows():
    class DisplayDevice(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("device", ctypes.c_wchar * 32),
                    ("model", ctypes.c_wchar * 128), ("flags", ctypes.c_uint32),
                    ("identifier", ctypes.c_wchar * 128), ("key", ctypes.c_wchar * 128)]

    device = DisplayDevice()
    device.size = ctypes.sizeof(device)
    rows, seen = [], set()
    index = 0
    while ctypes.windll.user32.EnumDisplayDevicesW(None, index, ctypes.byref(device), 0):
        index += 1
        if device.key in seen or not device.model:
            continue
        seen.add(device.key)
        path = device.key
        prefix = "\\Registry\\Machine\\"
        driver = registry_text(path[len(prefix):], "DriverVersion") if path.lower().startswith(prefix.lower()) else ""
        rows.append(("Adaptador", device.model))
        if driver:
            rows.append(("Controlador", driver))
    return rows or [("Adaptadores", "Sin lectura disponible")]


def collect_report():
    sampler = LiveSampler()
    sampler.sample()
    time.sleep(.5)
    snap = sampler.sample()
    build = sys.getwindowsversion().build
    edition = registry_text(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "EditionID")
    system = [("Sistema operativo", f"Windows · {edition or 'edición sin identificar'} · compilación {build}"),
              ("Procesador", processor_name()), ("Procesadores lógicos", str(os.cpu_count() or "Sin lectura"))]
    memory = snap.memory
    resources = [
        ("Uso de CPU", f"{snap.cpu_percent:.1f} %" if snap.cpu_percent is not None else "Sin lectura"),
        ("Memoria utilizable", f"{memory.total_bytes/GIB:.2f} GiB" if memory else "Sin lectura"),
        ("Memoria disponible", f"{memory.available_bytes/GIB:.2f} GiB" if memory else "Sin lectura"),
        ("Memoria comprometida", f"{memory.committed_bytes/GIB:.2f} de {memory.commit_limit_bytes/GIB:.2f} GiB" if memory else "Sin lectura"),
        ("Almacenamiento", f"{snap.disk[0]} · {snap.disk[1].free/GIB:.1f} GiB libres de {snap.disk[1].total/GIB:.1f} GiB" if snap.disk else "Sin lectura"),
    ]
    try:
        processes, skipped = top_processes()
        usage = [(f"PID {r.pid}", f"{r.working_set/2**20:.1f} MiB") for r in processes]
        usage.append(("Procesos omitidos", str(skipped)))
    except OSError:
        usage = [("Procesos", "Sin lectura disponible")]
    try:
        entries = list_startup()
        active = sum(e.enabled for e in entries)
        session = [("Inicio de la cuenta", f"{active} activos · {len(entries)-active} desactivados")]
    except OSError:
        session = [("Inicio de la cuenta", "Sin lectura disponible")]
    if memory:
        session.extend(("Memoria", note) for note in assess(memory))
    return snap.sampled_at, [("Sistema", system), ("Gráficos", graphics_rows()), ("Recursos", resources),
                            ("Procesos con mayor uso de RAM", usage), ("Sesión y observaciones", session)]


class ReportView:
    def __init__(self, parent):
        self.parent = parent
        self.worker = SingleFlight(collect_report)
        self.token = None
        self.text = ""
        bar = tk.Frame(parent, bg=BG)
        bar.pack(fill="x", pady=(0, 8))
        self.refresh_button = ttk.Button(bar, text="Actualizar", command=self.refresh)
        self.refresh_button.pack(side="left")
        from .action_help import Advice
        Advice(bar.master,"Copiar informe")
        self.copy_button = ttk.Button(bar, text="Copiar informe", style="Accent.TButton", command=self.copy, state="disabled")
        self.copy_button.pack(side="right")
        self.status = tk.StringVar()
        label(parent, variable=self.status, color=MUTED)
        picker = tk.Frame(parent,bg=BG)
        picker.pack(fill="x",pady=(0,8))
        tk.Label(picker,text="Mostrar sección",bg=BG,fg=MUTED,font=font_spec("body", root=parent)).pack(side="left",padx=(0,SPACE["sm"]))
        self.section = fluent_select(picker, ("Todas",), command=lambda _v: self.filter_sections(), width=220)
        self.section.set("Todas")
        self.section.pack(side="left",fill="x",expand=True)
        self.panels = {}
        self.sheet = tk.Frame(parent, bg=BG)
        self.sheet.pack(fill="x")
        parent.bind("<Destroy>", self.close, add="+")

    def refresh(self):
        if self.worker.request():
            self.refresh_button.state(["disabled"])
            self.status.set("Consultando el equipo…")
            self.token = self.parent.after(120, self.poll)

    def poll(self):
        self.token = None
        reply = self.worker.take()
        if reply is None:
            self.token = self.parent.after(120, self.poll)
            return
        self.refresh_button.state(["!disabled"])
        result, error = reply
        if error:
            self.status.set(f"No se pudo actualizar. {error}")
            return
        stamp, groups = result
        for child in self.sheet.winfo_children():
            child.destroy()
        self.panels.clear()
        lines = ["optimizer.JHK", stamp]
        for heading, rows in groups:
            panel, inner = card(self.sheet, heading, "")
            panel.pack(fill="x", pady=(0, 8))
            self.panels[heading] = panel
            lines.extend(("", heading))
            for field, value in rows:
                row = tk.Frame(inner, bg=CARD)
                row.pack(fill="x", pady=3)
                row.columnconfigure(0, weight=2, uniform="fields")
                row.columnconfigure(1, weight=3, uniform="fields")
                for col, content in enumerate((field, value)):
                    item = tk.Label(row, text=content, bg=CARD, fg=TEXT if col else MUTED,
                                    anchor="nw", justify="left", wraplength=120)
                    item.grid(row=0, column=col, sticky="new", padx=(0, 8))
                    item.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(50, e.width-4))
                              if int(e.widget.cget("wraplength")) != max(50, e.width-4) else None)
                lines.append(f"{field} · {value}")
        self.section.configure(values=("Todas", *self.panels))
        if self.section.get() not in self.panels:
            self.section.set("Todas")
        self.filter_sections()
        self.text = "\n".join(lines)
        self.status.set(f"Lectura del equipo · {stamp}")
        self.copy_button.state(["!disabled"])

    def filter_sections(self, *_):
        for name, panel in self.panels.items():
            panel.pack_forget()
        for name, panel in self.panels.items():
            if self.section.get() in ("Todas", name):
                panel.pack(fill="x",pady=(0,8))

    def copy(self):
        if self.text:
            try:
                self.parent.clipboard_clear()
                self.parent.clipboard_append(self.text)
                self.status.set("Informe copiado al portapapeles.")
            except tk.TclError:
                self.status.set("Portapapeles ocupado. Vuelve a intentar.")

    def close(self, event):
        if event.widget is self.parent:
            self.worker.close()
            if self.token is not None:
                self.parent.after_cancel(self.token)
