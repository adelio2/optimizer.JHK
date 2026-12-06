import ctypes
import json
import os
import stat
import winreg
from dataclasses import replace
from .background import registered_path
import subprocess
from pathlib import Path

from .maintenance import system_dir
from .startup import StartupEntry, list_startup, disable, restore


def startup_folder(shared):
    buf = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 24 if shared else 7, None, 0, buf):
        raise OSError("Windows no pudo localizar la carpeta Inicio.")
    return Path(buf.value)


def folders(shared):
    folder = startup_folder(shared)
    return folder, folder.parent / "optimizer.JHK - inicio desactivado"


def fingerprint(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_file_attributes & 0x400:
        raise ValueError("Solo se admiten archivos normales.")
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)


def folder_entries(shared):
    entries = []
    for enabled, folder in zip((True, False), folders(shared)):
        if not folder.exists():
            continue
        if folder.resolve() != folder.absolute():
            raise OSError("Carpeta Inicio redirigida.")
        for path in folder.iterdir():
            if path.name.casefold() == "desktop.ini":
                continue
            try:
                signature = fingerprint(path)
            except (ValueError, FileNotFoundError):
                continue
            entries.append(StartupEntry(path.name, str(path), enabled,
                           "Inicio común" if shared else "Inicio personal", signature))
    return entries


def move_entry(entry):
    active, saved = folders(entry.source == "Inicio común")
    source, destination = (active, saved) if entry.enabled else (saved, active)
    if Path(entry.name).name != entry.name or source.resolve() != source or destination.resolve() != destination:
        raise ValueError("La ubicación de inicio ha cambiado.")
    origin, target = source / entry.name, destination / entry.name
    if fingerprint(origin) != entry.signature:
        raise ValueError("El archivo cambió. Actualiza la lista.")
    destination.mkdir(exist_ok=True)
    origin.rename(target)  # On Windows rename fails if the destination already exists.
    if origin.exists() or fingerprint(target) != entry.signature:
        raise OSError("No se pudo verificar el traslado.")


TASK_SCRIPT = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$service=New-Object -ComObject Schedule.Service
$service.Connect()
$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
function asSid($id) {
    if (!$id) {return ''}
    if ($id -match '^S-1-') {return $id}
    try {return ([Security.Principal.NTAccount]$id).Translate([Security.Principal.SecurityIdentifier]).Value} catch {return ''}
}
function row($task) {
    $d=$task.Definition
    $logons=@($d.Triggers | Where-Object Type -eq 9)
    $daily=$env:JHK_TASK_SCOPE -eq 'daily'
    if ($daily) {
        if ($d.Triggers.Count -ne 1 -or $d.Triggers.Item(1).Type -ne 2) {return}
        $trigger=$d.Triggers.Item(1)
        if ($trigger.StartBoundary -notmatch '^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d$' -or $trigger.Repetition.Interval) {return}
    } elseif (!$logons.Count) {return}
    $allowed=(asSid $d.Principal.UserId) -eq $sid -and $d.Principal.RunLevel -eq 0 -and
        ($daily -or $logons.Count -eq $d.Triggers.Count) -and !$task.Path.StartsWith('\Microsoft\',[StringComparison]::OrdinalIgnoreCase)
    if ($daily -and (!$allowed -or $d.Principal.LogonType -ne 3)) {return}
    $hash=[Security.Cryptography.SHA256]::Create()
    try {$signature=[Convert]::ToBase64String($hash.ComputeHash([Text.Encoding]::UTF8.GetBytes($task.Xml)))} finally {$hash.Dispose()}
    [pscustomobject]@{name=$task.Name;time=if($daily){$trigger.StartBoundary.Substring(11,5)};path=$task.Path;enabled=[bool]$task.Enabled;allowed=$allowed;signature=$signature;delay=($logons | ForEach-Object {$_.Delay}) -join ", ";canDelay=($allowed -and $logons.Count -eq 1 -and $d.Principal.LogonType -eq 3);running=($task.State -eq 4)}
}
function walk($folder) {
    try { $tasks=$folder.GetTasks(1) } catch { $script:partial=$true;return }
    foreach($task in $tasks) { try {row $task} catch {$script:partial=$true} }
    try {$children=$folder.GetFolders(0)} catch {$script:partial=$true;return}
    foreach($child in $children) {walk $child}
}
if ($env:JHK_TASK_REQUEST) {
    $req=$env:JHK_TASK_REQUEST | ConvertFrom-Json
    $task=$service.GetFolder('\').GetTask($req.path)
    $r=row $task
    if (!$r.allowed -or $r.signature -cne $req.signature -or $r.enabled -ne $req.enabled) {throw 'Entrada cambiada o protegida'}
    if ($env:JHK_TASK_SCOPE -eq 'daily') {
        if ($req.time -notmatch '^(?:[01]\d|2[0-3]):[0-5]\d$') {throw 'Hora inválida'}
        $def=$task.Definition
        $trigger=$def.Triggers.Item(1)
        $boundary=$trigger.StartBoundary.Substring(0,11)+$req.time+':00'
        $trigger.StartBoundary=$boundary
        $folder=$service.GetFolder($task.Path.Substring(0,$task.Path.LastIndexOf('\')+1).TrimEnd('\').PadRight(1,'\'))
        $null=$folder.RegisterTaskDefinition($task.Name,$def,52,$def.Principal.UserId,$null,3)
        if ($service.GetFolder('\').GetTask($req.path).Definition.Triggers.Item(1).StartBoundary -ne $boundary) {throw 'No se pudo verificar'}
        'true';exit
    }
    if ($null -ne $req.minutes) {
        if (!$r.canDelay -or $req.minutes -notin 0,5,15,30,60) {throw 'Retraso no compatible'}
        $def=$task.Definition
        $newDelay="PT$($req.minutes)M"
        $def.Triggers.Item(1).Delay=$newDelay
        $folder=$service.GetFolder($task.Path.Substring(0,$task.Path.LastIndexOf('\')+1).TrimEnd('\').PadRight(1,'\'))
        $null=$folder.RegisterTaskDefinition($task.Name,$def,52,$def.Principal.UserId,$null,3)
        $actual=$service.GetFolder('\').GetTask($req.path).Definition.Triggers.Item(1).Delay
        if ((!$actual -and $req.minutes -eq 0) -or [Xml.XmlConvert]::ToTimeSpan($actual).TotalMinutes -eq $req.minutes) {'true';exit}
        throw 'No se pudo verificar el retraso'
    }
    $task.Enabled=!$req.enabled
    if ($service.GetFolder('\').GetTask($req.path).Enabled -eq $req.enabled) {throw 'No se pudo verificar'}
    'true'
} else {
    $script:partial=$false
    $rows=@(walk ($service.GetFolder('\')))
    @{rows=$rows;partial=$script:partial} | ConvertTo-Json -Depth 3 -Compress
}
"""


def tasks(request=None, *, daily=False):
    env = os.environ.copy()
    env["JHK_TASK_SCOPE"] = "daily" if daily else "startup"
    env["JHK_TASK_REQUEST"] = json.dumps(request) if request else ""
    exe = system_dir() / "WindowsPowerShell/v1.0/powershell.exe"
    try:
        proc = subprocess.run([str(exe), "-NoProfile", "-NonInteractive", "-Command", TASK_SCRIPT],
                              capture_output=True, env=env, timeout=25, creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired as exc:
        raise OSError("El Programador de tareas tardó demasiado. Actualiza la lista para verificar su estado.") from exc
    if proc.returncode:
        raise OSError("El Programador de tareas rechazó la consulta o el cambio. Actualiza la lista.")
    return json.loads(proc.stdout.decode("utf-8-sig"))


def list_sources():
    entries, errors = [], []
    for title, read in (("Registro", list_startup), ("Inicio personal", lambda: folder_entries(False)),
                        ("Inicio común", lambda: folder_entries(True))):
        try:
            entries.extend(read())
        except OSError as exc:
            errors.append(f"{title}: {exc}")
    try:
        result = tasks()
        entries.extend(StartupEntry(t["name"], t["path"], t["enabled"], "Tarea de inicio",
                                    t["signature"], t["allowed"], "Tarea en ejecución" if t.get("running") else "Tarea inactiva", delay=t.get("delay", ""), can_delay=t.get("canDelay", False)) for t in result["rows"])
        if result["partial"]:
            errors.append("Algunas tareas no permitieron la lectura.")
    except (ValueError, OSError) as exc:
        errors.append(str(exc))
    import psutil
    try:
        owner = psutil.Process().username().casefold()
        paths = {os.path.normcase(os.path.normpath(proc.info["exe"]))
                 for proc in psutil.process_iter(["username","exe"], ad_value=None)
                 if proc.info["exe"] and (proc.info["username"] or "").casefold() == owner}
    except (OSError, psutil.Error):
        paths = None
    for i, entry in enumerate(entries):
        path = registered_path(entry.command) if entry.source == "Registro" else ""
        running = entry.running
        if path and paths is not None:
            running = "En ejecución" if path in paths else "No detectada"
        state = ""
        if entry.source in ("Registro", "Inicio personal", "Inicio común") and entry.enabled:
            branch = "Run" if entry.source == "Registro" else "StartupFolder"
            hive = winreg.HKEY_LOCAL_MACHINE if entry.source == "Inicio común" else winreg.HKEY_CURRENT_USER
            try:
                with winreg.OpenKey(hive, rf"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\{branch}") as approved:
                    value, _ = winreg.QueryValueEx(approved, entry.name)
                    if isinstance(value, bytes) and value[:4] == bytes((3,0,0,0)):
                        state = "Bloqueado por Windows"
            except OSError:
                pass
        entries[i] = replace(entry, running=running, windows_state=state, editable=entry.editable and not state)
    return sorted(entries, key=lambda e: (e.name.casefold(), e.source)), errors


def toggle(entry):
    if not entry.editable:
        raise ValueError("Esta tarea es de solo lectura.")
    if entry.source == "Registro":
        return disable(entry.name, entry.command) if entry.enabled else restore(entry.name)
    if entry.source == "Tarea de inicio":
        return tasks(dict(path=entry.command, signature=entry.signature, enabled=entry.enabled))
    return move_entry(entry)
