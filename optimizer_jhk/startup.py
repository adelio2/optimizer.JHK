import json
import ntpath
import re
import winreg
from dataclasses import dataclass

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
BACKUP = r"Software\optimizer.JHK\DisabledStartup"


@dataclass(frozen=True)
class StartupEntry:
    name: str
    command: str
    enabled: bool
    source: str = "Registro"
    signature: object = None
    editable: bool = True
    running: str = "Sin verificar"
    windows_state: str = ""
    delay: str = ""
    can_delay: bool = False


def describe_startup(entry):
    if entry.windows_state:
        return f"{entry.source} · {entry.name}\nWindows controla este bloqueo. Puedes reactivarla desde Configuración → Aplicaciones → Inicio."
    if entry.source != "Registro":
        effect = ("Mover el archivo fuera de Inicio." if entry.enabled else "Devolver el archivo a Inicio.")
        if entry.source == "Tarea de inicio":
            effect = ("Desactivar" if entry.enabled else "Reactivar") + " el disparo de la tarea."
        if entry.delay:
            effect += f" Retraso tras iniciar sesión: {entry.delay}."
        return f"{entry.source} · {entry.command}\n" + (effect if entry.editable else "Solo lectura: tarea protegida, de otra cuenta o con otros disparadores.")
    source = ("Registro de inicio de tu cuenta" if entry.enabled
              else "Copia guardada por optimizer.JHK al desactivar esta entrada")
    command = entry.command.strip() if isinstance(entry.command, str) else ""
    match = re.match(r'^(?:"([^"]+\.exe)"|([^\s"]+\.exe))(?=\s|$)', command, re.I)
    target = ntpath.expandvars(match.group(1) or match.group(2)) if match else ""
    lines = [f"Nombre registrado: {entry.name}", f"Origen: {source}"]
    if target:
        lines.append("Ejecutable indicado: " + ntpath.basename(target))
    if target and ntpath.isabs(target) and ntpath.splitdrive(target)[0]:
        lines.append("Carpeta indicada: " + ntpath.dirname(target))
    else:
        lines.append("La entrada no indica una ubicación que podamos identificar con certeza.")
    return "\n".join(lines)


def _items(path):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            count = winreg.QueryInfoKey(key)[1]
            return {name: (value, kind) for name, value, kind in
                    (winreg.EnumValue(key, index) for index in range(count))}
    except FileNotFoundError:
        return {}


def list_startup():
    active = _items(RUN)
    disabled = _items(BACKUP)
    entries = [StartupEntry(name, value, True) for name, (value, _) in active.items()]
    for name, (payload, _) in disabled.items():
        if name not in active:
            try:
                entries.append(StartupEntry(name, json.loads(payload)["value"], False))
            except (ValueError, KeyError, TypeError):
                continue
    return sorted(entries, key=lambda entry: entry.name.lower())


def disable(name, expected):
    if not name or len(name) > 16383:
        raise ValueError("Nombre de entrada inválido")
    active, disabled = _items(RUN), _items(BACKUP)
    if name not in active or active[name][0] != expected or name in disabled:
        raise RuntimeError("La entrada cambió. Actualiza la lista antes de continuar.")
    value, kind = active[name]
    if kind not in (winreg.REG_SZ, winreg.REG_EXPAND_SZ):
        raise ValueError("Tipo de entrada no compatible")
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, BACKUP, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ,
                          json.dumps({"value": value, "kind": kind}))
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as key:
            if winreg.QueryValueEx(key, name) != (value, kind):
                raise RuntimeError("La entrada cambió durante la operación")
            winreg.DeleteValue(key, name)
    except Exception:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, BACKUP, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
        raise
    if name in _items(RUN):
        raise RuntimeError("No se pudo verificar la desactivación")


def restore(name):
    active, disabled = _items(RUN), _items(BACKUP)
    if name not in disabled:
        raise RuntimeError("El estado cambió. Actualiza la lista.")
    payload = json.loads(disabled[name][0])
    value, kind = payload["value"], payload["kind"]
    if kind not in (winreg.REG_SZ, winreg.REG_EXPAND_SZ):
        raise ValueError("Tipo de entrada no compatible")
    current = active.get(name)
    if current is not None and current != (value, kind):
        raise RuntimeError("Ya existe una entrada activa diferente. No se reemplazó.")
    if current is None:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN, 0,
                                winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as key:
            try:
                existing = winreg.QueryValueEx(key, name)
            except (FileNotFoundError, KeyError):
                existing = None
            if existing is not None and existing != (value, kind):
                raise RuntimeError("La entrada cambió durante la operación. No se reemplazó.")
            if existing is None:
                winreg.SetValueEx(key, name, 0, kind, value)
    if _items(RUN).get(name) != (value, kind):
        raise RuntimeError("No se pudo verificar la restauración")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, BACKUP, 0, winreg.KEY_SET_VALUE) as key:
        winreg.DeleteValue(key, name)
