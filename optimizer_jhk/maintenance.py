import csv
import ctypes
import io
import shutil
import winreg
from threading import Event
import os
import subprocess
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

from .sampling import SingleFlight
from .cleanup import scan, clean, locations, CATEGORIES
from . import action_help
from .appearance import TOKENS
from .design import FONT_SIZES, SPACE, font_spec
from .widgets import ACCENT, BORDER, CARD, MUTED, SIDE, TEXT, card, fluent_select, label, set_textbox_content, themed_textbox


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


GROUPS = {
    "Almacenamiento": ("Limpiar temporales antiguos", "Espacio y temporales", "Papelera"),
    "Sistema": ("Windows Update", "Modo Juego", "Planes de energía", "Procesos"),
    "Inicio y servicios": ("Programas de inicio", "Carpeta Inicio", "Tareas programadas", "Servicios"),
    "Integridad": tuple(REPAIR),
}


def read_tool(name, cancel):
    if name == "Espacio y temporales":
        drive = system_dir().anchor
        disk = shutil.disk_usage(drive)
        folder = Path(os.environ['TEMP'])
        count = total = skipped = 0
        with os.scandir(folder) as entries:
            for item in entries:
                if cancel.is_set():
                    break
                try:
                    if item.is_file(follow_symlinks=False):
                        total += item.stat(follow_symlinks=False).st_size
                        count += 1
                except OSError:
                    skipped += 1
        return (f"{drive} · {disk.free/2**30:.1f} GiB libres de {disk.total/2**30:.1f} GiB"
                f"\n\nTemporales del usuario · {count} archivos en el nivel superior, {total/2**20:.1f} MiB."
                f"\nArchivos sin acceso · {skipped}")
    if name == "Papelera":
        class BinInfo(ctypes.Structure):
            _pack_ = 1
            _fields_ = [("size", ctypes.c_uint32), ("bytes", ctypes.c_int64), ("items", ctypes.c_int64)]
        info = BinInfo()
        info.size = ctypes.sizeof(info)
        code = ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info))
        if code < 0:
            raise OSError("Windows no pudo consultar la papelera.")
        return f"{info.items} elementos en la papelera · {info.bytes/2**20:.1f} MiB"
    if name == "Windows Update":
        from .intelligence import windows_status
        data = windows_status(cancel)
        count = data.get("updates")
        restart = data.get("restart")
        return (f"Actualizaciones asignadas pendientes (catálogo local) · {count if type(count) is int else 'Sin lectura'}"
                f"\nReinicio pendiente · { {True:'Sí', False:'No'}.get(restart, 'Sin lectura')}")
    if name == "Modo Juego":
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\GameBar") as key:
                enabled = winreg.QueryValueEx(key, "AutoGameModeEnabled")[0]
        except FileNotFoundError:
            return "Windows utiliza la configuración predeterminada para esta cuenta."
        return "Modo Juego · " + {0: "Desactivado", 1: "Activado"}.get(enabled, "Valor desconocido")
    if name == "Carpeta Inicio":
        path = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 7, None, 0, path) != 0:
            raise OSError("Carpeta Inicio no disponible.")
        return "\n".join(sorted(p.name for p in Path(path.value).iterdir()
                                 if p.name.lower() != "desktop.ini")) or "La carpeta Inicio está vacía."
    if name == "Servicios":
        import psutil
        lines = []
        for service in psutil.win_service_iter():
            if cancel.is_set():
                break
            try:
                lines.append(f"{service.display_name()} · {service.status()}")
            except psutil.Error:
                continue
        return "\n".join(sorted(lines)) or "Sin servicios legibles."
    commands = {"Planes de energía": ("powercfg.exe", "/list"),
                "Tareas programadas": ("schtasks.exe", "/query", "/fo", "csv", "/nh")}
    program, *args = commands[name]
    result = subprocess.run([str(system_dir()/program), *args], capture_output=True,
                            timeout=15, creationflags=subprocess.CREATE_NO_WINDOW, check=True)
    data = result.stdout.decode("oem", "replace").strip()
    if name == "Tareas programadas":
        return "\n".join(" · ".join(row) for row in csv.reader(io.StringIO(data)) if row) or "Sin tareas visibles."
    return data or "Windows no devolvió datos."


def build_maintenance(parent, navigate):
    panel, inner = card(parent, "Herramientas", "Selecciona una tarea")
    panel.pack(fill="x", pady=(0, 8))
    group = tk.StringVar(value=next(iter(GROUPS)))
    task = tk.StringVar(value=GROUPS[group.get()][0])
    fields = tk.Frame(inner,bg=inner["bg"])
    fields.pack(fill="x",pady=(0,8))
    for col, (title, variable, values) in enumerate((("Área",group,tuple(GROUPS)),("Tarea",task,GROUPS[group.get()]))):
        fields.columnconfigure(col, weight=1+col, uniform="form")
        field = tk.Frame(fields, bg=inner["bg"])
        field.grid(row=0,column=col,sticky="ew",padx=(0,SPACE["sm"]) if not col else 0)
        label(field,title,color=MUTED,size=FONT_SIZES["caption"])
        box = fluent_select(field, values, variable=variable, command=(lambda _v: choose(None)) if col == 0 else (lambda _v: changed()), width=180 if col == 0 else 280)
        box.pack(fill="x")
        if col == 0:
            category = box
    advice = action_help.Advice(inner,"Vista previa")
    import customtkinter as ctk
    options = tk.Frame(inner, bg=inner["bg"])
    selected = {name: tk.BooleanVar(value=i == 0) for i, name in enumerate(CATEGORIES)}
    category_descriptions = {
        "Temporales (.tmp, 7 días)": "Archivos temporales antiguos en la carpeta Temp del usuario.",
        "Registros temporales (.log, 30 días)": "Registros de actividad antiguos en la carpeta Temp del usuario.",
        "Volcados de errores (.dmp, 30 días)": "Volcados de memoria antiguos en CrashDumps del usuario.",
    }
    check_widgets = []
    for name, variable in selected.items():
        row = tk.Frame(options, bg=inner["bg"])
        row.pack(fill="x", pady=(SPACE["xs"], SPACE["xs"]))
        cb = ctk.CTkCheckBox(
            row,
            text=name,
            variable=variable,
            command=lambda: changed(),
            fg_color=ACCENT,
            hover_color=TOKENS["accent_hover"],
            checkmark_color=TOKENS["accent_fg"],
            border_color=TOKENS["border_strong"],
            text_color=TEXT,
            text_color_disabled=TOKENS["text_disabled"],
            bg_color=inner["bg"],
            font=font_spec("body", bold=True, root=parent),
        )
        cb.pack(anchor="w")
        check_widgets.append(cb)
        desc = category_descriptions.get(name, "")
        if desc:
            tk.Label(row, text=desc, bg=inner["bg"], fg=MUTED, font=font_spec("caption", root=parent), anchor="w", justify="left").pack(anchor="w", padx=(28, 0), pady=(2, 0))
    options.pack(fill="x", pady=(SPACE["xs"], SPACE["sm"]))
    actions = tk.Frame(inner, bg=inner["bg"])
    actions.pack(fill="x")
    answer, content = card(parent, "Resultado", "")
    answer.pack(fill="x")
    state = tk.StringVar(value="Elige una tarea para ver su resultado aquí.")
    label(content, variable=state, color=MUTED)
    progress = ttk.Progressbar(content, mode="indeterminate")
    empty_msg = "Sin resultados todavía. Elige una tarea arriba y pulsa Consultar para ver la vista previa o el diagnóstico."
    output_wrap, output = themed_textbox(content, height=6, empty_text=empty_msg)
    output_wrap.pack(fill="both", expand=True)
    job = token = None
    repairing = False
    plan = None
    cancel = Event()

    def show(text):
        lines = (text or "").splitlines()
        output.configure(height=max(6, min(18, len(lines) + 1)) if lines else 6)
        set_textbox_content(output, text)

    from .preview import PreviewPages
    pages = PreviewPages(content,show)

    def changed(*_):
        pages.reset(())
        nonlocal plan
        plan = None
        confirm.configure(text="Confirmar")
        discard.pack_forget()
        confirm.pack_forget()
        action.pack(side="left")
        name = task.get()
        advice.show("Vista previa" if name=="Limpiar temporales antiguos" else name)
        options.pack_forget()
        if name == "Limpiar temporales antiguos":
            options.pack(fill="x", before=actions)
        state.set("Selecciona Consultar para obtener una lectura." if name not in REPAIR else
                  "SFC y DISM requieren abrir JHK como administrador.")
        action.configure(text="Revisar operación" if name in REPAIR else
                         "Ver procesos" if name == "Procesos" else
                         "Ver inicio" if name == "Programas de inicio" else "Consultar")
        show("")

    def choose(_event):
        box.configure(values=GROUPS[group.get()])
        task.set(GROUPS[group.get()][0])
        changed()

    def poll():
        nonlocal job, token, repairing, plan
        token = None
        result = job.take()
        if result is None:
            token = parent.after(180, poll)
            return
        data, error = result
        progress.stop()
        progress.pack_forget()
        job.close()
        job = None
        repairing = False
        for selector in (box, category):
            selector.configure(state="normal")
        action.state(["!disabled"])
        for check in check_widgets:
            check.configure(state="normal")
        state.set(task.get() + (" · consulta fallida" if error else " · finalizado"))
        if not error and isinstance(data, dict):
            plan = {name: result for name, result in data.items() if isinstance(result, tuple) and result[1]}
            lines = []
            for name, result in data.items():
                if isinstance(result, str):
                    lines.append(f"{name} · {result}")
                    continue
                folder, items = result
                size = sum(item.identity[2] for item in items)
                lines.append(f"{name} · {len(items)} archivos · {size/2**20:.2f} MiB")

            state.set("Revisa la lista antes de confirmar la eliminación definitiva.")
            pages.reset(plan.values(),"\n".join(lines))
            if plan:
                advice.show("Limpiar temporales antiguos")
                action.pack_forget()
                count = sum(len(items) for _,items in plan.values())
                confirm.configure(text=f"Eliminar {count} " + ("archivo" if count==1 else "archivos"))
                confirm.pack(side="left")
                discard.pack(side="left", padx=6)
        else:
            show(error or data)

    def run():
        nonlocal job, repairing, token, plan
        if job:
            return
        name = task.get()
        pages.reset(())
        approved = plan
        plan = None
        repairing = name in REPAIR or bool(approved)
        cancel.clear()
        categories = [key for key, var in selected.items() if var.get()]
        if name == "Limpiar temporales antiguos" and not categories:
            state.set("Selecciona al menos una categoría.")
            return
        def work():
            if name == "Limpiar temporales antiguos":
                if approved is None:
                    result = {}
                    for category, folder in locations().items():
                        if category not in categories:
                            continue
                        try:
                            result[category] = (folder, scan(folder, category))
                        except FileNotFoundError:
                            result[category] = (folder, [])
                        except OSError as exc:
                            result[category] = f"Sin lectura: {exc}"
                    return result
                lines = []
                for category, (folder, items) in approved.items():
                    count, size, skipped, reasons = clean(folder, items, category)
                    lines.append(f"{category} · Eliminados: {count} · Tamaño lógico: {size/2**20:.2f} MiB · Omitidos: {skipped} {reasons}")
                return "\n".join(lines)
            return run_repair(name) if name in REPAIR else read_tool(name, cancel)
        job = SingleFlight(work)
        job.request()
        discard.pack_forget()
        confirm.pack_forget()
        action.pack(side="left")
        action.state(["disabled"])
        for check in check_widgets:
            check.configure(state="disabled")
        for selector in (box, category):
            selector.configure(state="disabled")
        state.set(f"{name} · en curso")
        progress.pack(fill="x", before=output, pady=(0, SPACE["xs"]))
        progress.start(90)
        show("Windows está procesando la solicitud.")
        token = parent.after(150, poll)

    def select():
        name = task.get()
        if name in ("Procesos", "Programas de inicio"):
            navigate("Procesos" if name == "Procesos" else "Inicio")
        elif name in REPAIR:
            action.pack_forget()
            state.set("Confirma para ejecutar este comando en tu equipo.")
            show(" ".join(REPAIR[name]))
            confirm.pack(side="left")
            discard.pack(side="left", padx=6)
        else:
            run()

    action = ttk.Button(actions, text="Consultar", command=select, style="Accent.TButton")
    action.pack(side="left")
    decision = tk.Frame(content, bg=content["bg"])
    decision.pack(fill="x", pady=(8,0))
    def review_action():
        name = task.get()
        target = " ".join(REPAIR[name]) if name in REPAIR else f"{sum(len(items) for _,items in (plan or {}).values())} archivos seleccionados"
        if action_help.confirm(parent,name,target):
            run()

    confirm = ttk.Button(decision, text="Confirmar", command=review_action, style="Accent.TButton")
    discard = ttk.Button(decision, text="Cancelar", command=changed)
    def can_close():
        if repairing:
            navigate("Mantenimiento")
            state.set("Espera a que Windows termine la operación antes de cerrar JHK.")
            return False
        cancel.set()
        if token is not None:
            parent.after_cancel(token)
        if job:
            job.close()
        return True
    def open_cleanup():
        navigate("Mantenimiento")
        if not job:
            group.set("Almacenamiento")
            choose(None)
            run()
    def open_tool(name):
        if name in ("Procesos", "Programas de inicio"):
            navigate("Procesos" if name == "Procesos" else "Inicio")
            return
        if name == "Limpiar temporales antiguos":
            open_cleanup()
            return
        navigate("Mantenimiento")
        if not job:
            group.set(next(key for key, names in GROUPS.items() if name in names))
            choose(None)
            task.set(name)
            changed()
            if name not in REPAIR:
                run()
    return can_close, open_cleanup, open_tool
