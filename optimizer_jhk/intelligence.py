"""Local evidence, explicit scoring rules and a bounded process history."""
import json
import logging
import shutil
import subprocess
import time
from collections import Counter, deque
from dataclasses import dataclass
from datetime import datetime

from .diagnostics import GIB, read_windows_memory
from .maintenance import system_dir
from .processes import process_snapshot
from .startup import list_startup


log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Finding:
    problem: str
    evidence: str
    severity: str
    solution: str
    benefit: str
    risk: str
    reversal: str
    tool: str = "Procesos"


@dataclass(frozen=True)
class Check:
    area: str
    weight: int
    earned: int | None
    evidence: str


@dataclass(frozen=True)
class Analysis:
    checks: tuple
    findings: tuple
    timestamp: str

    @property
    def coverage(self):
        return sum(c.weight for c in self.checks if c.earned is not None)

    @property
    def score(self):
        if self.coverage < 50:
            return None
        return round(100 * sum(c.earned or 0 for c in self.checks) / self.coverage)


SCRIPT = """
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
try { @{restart=(New-Object -ComObject Microsoft.Update.SystemInfo).RebootRequired} | ConvertTo-Json -Compress } catch {}
try {
    @{integrity=(Repair-WindowsImage -Online -CheckHealth -NoRestart -ErrorAction Stop).ImageHealthState.ToString()} | ConvertTo-Json -Compress
} catch {}
try {
    $s=(New-Object -ComObject Microsoft.Update.Session).CreateUpdateSearcher()
    $s.Online=$false
    $r=$s.Search("IsInstalled=0 and IsHidden=0 and Type='Software' and IsAssigned=1")
    if ($r.ResultCode -eq 2) { @{updates=$r.Updates.Count} | ConvertTo-Json -Compress }
} catch {}

"""


def windows_status(cancel):
    exe = system_dir() / "WindowsPowerShell/v1.0/powershell.exe"
    end = time.monotonic() + 25
    with subprocess.Popen([str(exe), "-NoProfile", "-NonInteractive", "-Command", SCRIPT],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        try:
            while not cancel.is_set() and time.monotonic() < end:
                try:
                    data, _ = proc.communicate(timeout=0.2)
                except subprocess.TimeoutExpired:
                    continue
                break
            else:
                proc.kill()
                data, _ = proc.communicate()
            status = {}
            for line in (data or b"").decode("utf-8-sig", "replace").splitlines():
                try:
                    part = json.loads(line)
                except ValueError:
                    continue
                if isinstance(part, dict):
                    status.update(part)
            return status
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()



def evaluate(disk, startup, status, memory, rows, history, now):
    checks, findings = [], []
    def check(area, weight, earned, evidence):
        checks.append(Check(area, weight, earned, evidence))

    unknown = "Sin lectura válida"
    points, evidence = None, unknown
    if disk and disk.total > 0 and 0 <= disk.free <= disk.total:
        free, fraction = disk.free/GIB, disk.free/disk.total
        points = 0 if free < 2 and fraction < .03 else 15 if free < 10 and fraction < .10 else 30
        evidence = f"Volumen de Windows · {free:.2f} GiB libres ({fraction:.1%})"
        if points < 30:
            findings.append(Finding("Poco espacio en la unidad de Windows", evidence,
                "Alta" if points == 0 else "Media", "Revisa Almacenamiento y selecciona los elementos prescindibles.",
                "Más espacio para aplicaciones y actualizaciones.", "Eliminar archivos personales puede causar pérdida de datos.",
                "Depende de la papelera o de una copia de seguridad.", "Limpiar temporales antiguos"))
    check("Espacio", 30, points, evidence)
    state = status.get("integrity")
    states = {"Healthy": (30, "DISM CheckHealth · sin marca de corrupción"),
              "Repairable": (10, "DISM CheckHealth · corrupción reparable"),
              "NonRepairable": (0, "DISM CheckHealth · corrupción no reparable por DISM")}
    points, evidence = states.get(state, (None, "CheckHealth sin resultado; puede requerir permisos"))
    check("Imagen de Windows", 30, points, evidence)
    if state in ("Repairable", "NonRepairable"):
        findings.append(Finding("Windows marcó la imagen como dañada", evidence, "Alta",
            "Guarda una copia y revisa la imagen con soporte o DISM según su estado.",
            "Recuperar la integridad de componentes.", "La reparación puede tardar o requerir un medio de instalación.",
            "Recuperación mediante copia o imagen previa.", "DISM · analizar imagen"))
    count = status.get("updates")
    valid = type(count) is int and count >= 0
    evidence = f"{count} actualizaciones asignadas en el catálogo local" if valid else unknown
    check("Actualizaciones (caché)", 20, (20 if count == 0 else 10) if valid else None, evidence)
    if valid and count:
        findings.append(Finding("Actualizaciones registradas como pendientes", evidence, "Revisión",
            "Abre Windows Update y confirma su vigencia.", "Aplicar correcciones disponibles.",
            "La instalación puede exigir reiniciar.", "La posibilidad de desinstalar depende del paquete.", "Windows Update"))
    pending = status.get("restart")
    check("Mantenimiento", 10, (5 if pending else 10) if type(pending) is bool else None,
          ("Windows Update requiere reiniciar" if pending else "Windows Update no solicita reinicio")
          if type(pending) is bool else unknown)
    if pending is True:
        findings.append(Finding("Reinicio pendiente", "Windows Update SystemInfo · RebootRequired", "Revisión",
            "Guarda el trabajo y programa el reinicio.", "Completar operaciones pendientes.",
            "Se cerrarán aplicaciones abiertas.", "El reinicio no se puede deshacer.", "Windows Update"))
    points, evidence = None, unknown
    if startup is not None:
        commands = [e.command for e in startup if e.enabled and isinstance(e.command, str)]
        empty = sum(not cmd.strip() for cmd in commands)
        points = 5 if empty else 10
        evidence = f"Run del usuario · {len(commands)} comandos de texto activos · {empty} vacíos"
        repeats = sum(n-1 for n in Counter(cmd.strip() for cmd in commands if cmd.strip()).values() if n > 1)
        if empty or repeats:
            findings.append(Finding("Entradas de inicio para revisar", evidence + f" · {repeats} repeticiones exactas",
                "Informativa", "Compara las entradas de inicio y desactiva solo las que reconozcas.",
                "Evitar intentos de inicio redundantes.", "Una aplicación podría dejar de iniciarse.",
                "Restaurar la entrada desde Aplicaciones de inicio.", "Programas de inicio"))
    check("Inicio (Run)", 10, points, evidence)

    sample = {(r.pid, r.created): r.working_set for r in rows if r.created}
    history.append((now, sample))
    for row in sorted(rows, key=lambda r: r.working_set, reverse=True)[:8]:
        key = row.pid, row.created
        sizes = [s.get(key) for _, s in history]
        growth = (len(sizes) == 3 and now-history[0][0] >= 60 and None not in sizes and
                  sizes[0] < sizes[1] < sizes[2] and sizes[2]-sizes[0] >= 256*2**20)
        pressure = memory and memory.available_bytes/memory.total_bytes < .10 and row.working_set/memory.total_bytes >= .20
        if growth or pressure:
            why = (f"+{(sizes[-1]-sizes[0])/2**20:.0f} MiB en tres lecturas durante {now-history[0][0]:.0f} s"
                   if growth else f"{row.working_set/2**20:.0f} MiB residentes; {memory.available_bytes/GIB:.2f} GiB disponibles")
            findings.append(Finding(f"Revisar memoria de {row.name}", f"PID {row.pid} · {why}", "Informativa",
                "Compara el consumo con la actividad de esa aplicación.", "Identificar cargas que explican la presión de memoria.",
                "Una carga legítima puede usar esa memoria.", "La observación no cambia el proceso."))
    return Analysis(tuple(checks), tuple(findings), datetime.now().astimezone().isoformat(timespec="seconds"))


class Analyzer:
    def __init__(self):
        self.history = deque(maxlen=3)

    def collect(self, cancel, progress=lambda _stage: None):
        def read(tag, fn, fallback=None):
            try:
                return fn()
            except (OSError, ValueError, RuntimeError) as exc:
                log.warning("%s %s", tag, type(exc).__name__)
                return fallback

        progress("Leyendo almacenamiento, inicio y memoria")
        disk = read("disk", lambda: shutil.disk_usage(system_dir().anchor))
        startup = read("startup", list_startup)
        memory = read("memory", read_windows_memory)
        rows = read("processes", lambda: process_snapshot()[0], [])
        measured = time.monotonic()
        progress("Consultando integridad y actualizaciones locales")
        status = read("windows", lambda: windows_status(cancel), {})
        result = evaluate(disk, startup, status, memory, rows, self.history, measured)
        log.info("completed coverage=%d findings=%d", result.coverage, len(result.findings))
        return result
