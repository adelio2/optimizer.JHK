import ctypes
import os
import subprocess
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from .sampling import SingleFlight


REPAIR = {
    "SFC · verificar archivos": ("sfc.exe", "/verifyonly"),
    "SFC · reparar archivos": ("sfc.exe", "/scannow"),
    "DISM · analizar imagen": ("dism.exe", "/Online", "/Cleanup-Image", "/ScanHealth"),
    "DISM · reparar imagen": ("dism.exe", "/Online", "/Cleanup-Image", "/RestoreHealth"),
}


def system_dir():
    buffer = ctypes.create_unicode_buffer(32768)
    if not ctypes.windll.kernel32.GetSystemDirectoryW(buffer, len(buffer)):
        raise ctypes.WinError()
    return Path(buffer.value)


def run_repair(name):
    if not ctypes.windll.shell32.IsUserAnAdmin():
        raise PermissionError("Esta herramienta requiere abrir optimizer.JHK como administrador.")
    exe, *args = REPAIR[name]
    run = subprocess.run([str(system_dir() / exe), *args], capture_output=True,
                         creationflags=subprocess.CREATE_NO_WINDOW)
    raw = run.stdout + run.stderr
    encoding = "utf-16-le" if b"\x00" in raw[:128] else "oem"
    return f"{name} · código de salida {run.returncode}\n\n" + raw.decode(encoding, "replace").strip()


def maintenance_window(root):
    existing = root.children.get("maintenance")
    if existing:
        existing.lift()
        return
    win = tk.Toplevel(root, name="maintenance")
    win.title("Mantenimiento · optimizer.JHK")
    tabs = ttk.Notebook(win)
    tabs.pack(fill="both", expand=True, padx=10, pady=10)
    panels = ttk.Frame(tabs, padding=14)
    repairs = ttk.Frame(tabs, padding=14)
    tabs.add(panels, text="Herramientas de Windows")
    tabs.add(repairs, text="Reparar Windows")
    targets = {
        "Windows Update · buscar, descargar e instalar": "ms-settings:windowsupdate",
        "Almacenamiento · analizar y limpiar temporales": "ms-settings:storagesense",
        "Modo Juego": "ms-settings:gaming-gamemode",
        "Aplicaciones de inicio": "ms-settings:startupapps",
        "Aplicaciones de la carpeta Inicio": "shell:startup",
        "Papelera · revisar contenido": "shell:RecycleBinFolder",
        "Planes de energía": "powercfg.cpl",
        "Procesos · Administrador de tareas": "Taskmgr.exe",
        "Programador de tareas": "taskschd.msc",
        "Servicios": "services.msc",
    }

    def launch(target):
        try:
            if target.startswith("shell:"):
                subprocess.Popen([str(system_dir().parent / "explorer.exe"), target])
            else:
                os.startfile(target if target.startswith("ms-settings:") else str(system_dir() / target))
        except OSError as exc:
            messagebox.showerror("Windows", str(exc), parent=win)

    for title, target in targets.items():
        ttk.Button(panels, text=title, command=lambda t=target: launch(t)).pack(fill="x", pady=2)
    selected = tk.StringVar(value=next(iter(REPAIR)))
    choices = ttk.Combobox(repairs, textvariable=selected, values=list(REPAIR), state="readonly")
    choices.pack(fill="x")
    output = ScrolledText(repairs, width=68, height=15, wrap="word")
    output.pack(fill="both", expand=True, pady=8)
    running = None

    def display(text):
        output.delete("1.0", "end")
        output.insert("1.0", text)

    def poll():
        nonlocal running
        result = running.take()
        if result is None:
            win.after(250, poll)
            return
        data, error = result
        display(error or data)
        running.close()
        running = None
        button.state(["!disabled"])
        choices.configure(state="readonly")

    def execute():
        nonlocal running
        action = selected.get()
        if running or not messagebox.askokcancel(action, "Ejecutar " + " ".join(REPAIR[action]) + " en este equipo?", parent=win):
            return
        running = SingleFlight(lambda: run_repair(action))
        running.request()
        choices.configure(state="disabled")
        button.state(["disabled"])
        display("Operación en curso. Windows puede tardar varios minutos.")
        win.after(250, poll)

    def close():
        if running:
            messagebox.showinfo("Operación en curso", "Espera el resultado de Windows para cerrar esta ventana.", parent=win)
        else:
            win.destroy()

    button = ttk.Button(repairs, text="Ejecutar", command=execute)
    button.pack(anchor="w")
    win.protocol("WM_DELETE_WINDOW", close)
