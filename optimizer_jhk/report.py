import os
import sys
import time
import tkinter as tk
import winreg
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

from .diagnostics import GIB, assess
from .live_metrics import LiveSampler
from .processes import top_processes
from .sampling import SingleFlight
from .startup import list_startup


def collect_report():
    sampler = LiveSampler()
    sampler.sample()
    time.sleep(0.5)
    snap = sampler.sample()
    lines = ["optimizer.JHK", snap.sampled_at, f"Windows · compilación {sys.getwindowsversion().build}"]
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            lines.append("CPU · " + winreg.QueryValueEx(key, "ProcessorNameString")[0].strip())
    except OSError:
        lines.append("Modelo de CPU · No disponible")
    cores = os.cpu_count()
    if cores:
        lines.append(f"Procesadores lógicos · {cores}")
    if snap.cpu_percent is not None:
        lines.append(f"Uso de CPU · {snap.cpu_percent:.1f} %")
    if snap.memory:
        m = snap.memory
        lines += [f"RAM · {m.total_bytes/GIB:.2f} GiB utilizables, {m.available_bytes/GIB:.2f} GiB disponibles",
                  f"Memoria comprometida · {m.committed_bytes/GIB:.2f} / {m.commit_limit_bytes/GIB:.2f} GiB"]
    if snap.disk:
        disk = snap.disk[1]
        lines.append(f"Disco · {disk.free/GIB:.1f} GiB libres de {disk.total/GIB:.1f} GiB")
    lines.extend(f"{name} · No disponible" for name in snap.errors)
    try:
        processes, skipped = top_processes()
        lines += ["", "Procesos con mayor RAM (PID · memoria)"]
        lines.extend(f"{row.pid} · {row.working_set/2**20:.1f} MiB" for row in processes)
        lines.append(f"Procesos omitidos por acceso o cierre · {skipped}")
    except OSError:
        lines.append("Procesos · No disponible")
    try:
        entries = list_startup()
        active = sum(entry.enabled for entry in entries)
        lines += ["", f"Inicio del usuario (Run) · {active} activos, {len(entries)-active} desactivados"]
    except OSError:
        lines.append("Inicio del usuario · No disponible")
    if snap.memory:
        lines += ["", "Observaciones", *assess(snap.memory)]
    return "\n".join(lines)


def open_report(root):
    existing = root.children.get("report")
    if existing is not None:
        existing.lift()
        return
    dialog = tk.Toplevel(root, name="report")
    dialog.title("Informe del equipo · optimizer.JHK")
    dialog.transient(root)
    view = ScrolledText(dialog, width=72, height=23, wrap="word", padx=12, pady=12)
    view.pack(fill="both", expand=True)
    view.insert("1.0", "Consultando Windows…")
    view.configure(state="disabled")
    status = tk.StringVar(dialog)
    worker = SingleFlight(collect_report)

    def copy():
        try:
            root.clipboard_clear()
            root.clipboard_append(view.get("1.0", "end-1c"))
            status.set("Informe copiado.")
        except tk.TclError:
            status.set("Portapapeles ocupado. Vuelve a intentar.")

    button = ttk.Button(dialog, text="Copiar informe", command=copy, state="disabled")
    button.pack(side="left", padx=8, pady=8)
    ttk.Label(dialog, textvariable=status).pack(side="left")

    token = [None]

    def poll():
        token[0] = None
        result = worker.take()
        if result is None:
            token[0] = dialog.after(100, poll)
            return
        data, error = result
        view.configure(state="normal")
        view.delete("1.0", "end")
        view.insert("1.0", "Error al recopilar el informe." if error else data)
        view.configure(state="disabled")
        if not error:
            button.state(["!disabled"])

    def close(event):
        if event.widget is dialog:
            worker.close()
            if token[0] is not None:
                dialog.after_cancel(token[0])

    dialog.bind("<Destroy>", close)
    worker.request()
    token[0] = dialog.after(100, poll)
