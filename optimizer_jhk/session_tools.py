import json
import os
import re
import subprocess
import time

import psutil

from .maintenance import system_dir
from .premium_services import product_data, query_hardware

HIGH = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
GUID = re.compile(r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", re.I)


def power(*args):
    result = subprocess.run([str(system_dir() / "powercfg.exe"), *args], capture_output=True,
                            timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise OSError("Windows rechazó el cambio de plan de energía.")
    return GUID.findall(result.stdout.decode("ascii", "ignore").lower())


SAVE = "a1841308-3541-4fab-bc81-f71556f20b4a"


def energy(restore=False, saver=False):
    desired = SAVE if saver else HIGH
    label = "Ahorro de energía" if saver else "Alto rendimiento"
    saved = product_data() / "previous-plan.txt"
    current, = power("/getactivescheme")
    if restore:
        if not saved.exists():
            return "No hay un plan anterior guardado por JHK."
        target = saved.read_text().strip()
        if not GUID.fullmatch(target):
            raise ValueError("La copia del plan no es válida.")
        if current not in (HIGH, SAVE, target):
            raise ValueError("Otro programa cambió el plan. Se conservó el plan actual.")
    else:
        if current == desired:
            return f"{label} ya está activo."
        if desired not in power("/list"):
            return f"Este equipo no ofrece el plan {label}."
        if saved.exists():
            raise ValueError("Hay un plan anterior guardado. Usa Restaurar plan antes de iniciar otra sesión.")
        with saved.open("x") as out:
            out.write(current)
        target = desired
    if current != target:
        try:
            power("/setactive", target)
        except (OSError, subprocess.TimeoutExpired):
            if not restore and power("/getactivescheme") == [current]:
                saved.unlink(missing_ok=True)
            raise
    if power("/getactivescheme") != [target]:
        raise RuntimeError("Windows no confirmó el plan.")
    if restore:
        saved.unlink()
    return "Plan anterior restaurado." if restore else f"{label} activo. Pulsa Restaurar plan al terminar."


def io_sample():
    rows = {}
    for p in psutil.process_iter(["create_time", "name", "io_counters"], ad_value=None):
        info = p.info
        io = info["io_counters"]
        if io and info["create_time"]:
            rows[(p.pid, info["create_time"])] = (info["name"], io.read_bytes + io.write_bytes)
    return rows


def pressure():
    first = io_sample()
    start = time.monotonic()
    script = r"""
    $m=Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory -ErrorAction SilentlyContinue
    $d=Get-CimInstance Win32_PerfFormattedData_PerfDisk_PhysicalDisk -ErrorAction SilentlyContinue | Where-Object Name -eq '_Total'
    [pscustomobject]@{reads=$m.PageReadsPersec;available=$m.AvailableMBytes;queue=$d.AvgDiskQueueLength} | ConvertTo-Json -Compress
    """
    sample = query_hardware(script)
    time.sleep(max(0, 1 - (time.monotonic() - start)))
    last = io_sample()
    elapsed = time.monotonic() - start
    rates = sorted(((size-first[key][1], name or "Sin nombre", key[0]) for key,(name,size) in last.items()
                    if key in first and size > first[key][1]), reverse=True)
    def value(key):
        v = sample.get(key)
        return "sin lectura" if v is None else str(v)
    return (f"RAM disponible: {value('available')} MiB · Lecturas por fallos de página/s: {value('reads')}\n"
            f"Cola media de disco: {value('queue')}\n"
            "Actividad de E/S por proceso (puede incluir red y dispositivos):\n" +
            ("\n".join(f"{name} · PID {pid} · {diff/elapsed/2**20:.2f} MiB/s" for diff,name,pid in rates[:5])
             or "Sin actividad medible.") +
            "\nRepite durante la lentitud. Para ver la actividad física por unidad, abre Actividad de disco.")


def disk_activity():
    script = r"""
    $items=@(Get-CimInstance Win32_PerfFormattedData_PerfDisk_PhysicalDisk -ErrorAction Stop |
        Where-Object Name -ne '_Total' | Select-Object Name,DiskReadBytesPersec,DiskWriteBytesPersec,CurrentDiskQueueLength)
    @{drives=$items} | ConvertTo-Json -Depth 3 -Compress
    """
    first = psutil.disk_io_counters(perdisk=True)
    drives = query_hardware(script)["drives"]
    last = psutil.disk_io_counters(perdisk=True)
    latency = []
    for dev, now in last.items():
        prev = first.get(dev)
        if prev:
            operations = now.read_count + now.write_count - prev.read_count - prev.write_count
            duration = now.read_time + now.write_time - prev.read_time - prev.write_time
            if operations > 0 and duration >= 0:
                latency.append(f"{dev} · tiempo medio por operación {duration/operations:.1f} ms")
    activity = "\n".join(f"{d['Name']} · lectura {d['DiskReadBytesPersec']/2**20:.1f} MiB/s · "
                     f"escritura {d['DiskWriteBytesPersec']/2**20:.1f} MiB/s · cola {d['CurrentDiskQueueLength']}"
                     for d in drives) or "Sin lecturas de discos físicos."
    return "\n".join([activity, *latency])


def save_profile(entries):
    paths = set()
    from .premium_services import ProcessManagerService
    for key, name in entries:
        _, path = ProcessManagerService.checked_process(key)
        paths.add(os.path.normcase(str(path)))
    if not paths:
        raise ValueError("Añade primero las aplicaciones al grupo.")
    dest = product_data() / "gaming.json"
    import tempfile
    with tempfile.NamedTemporaryFile("w", dir=dest.parent, delete=False, encoding="utf-8") as out:
        json.dump(sorted(paths), out)
    os.replace(out.name, dest)
    return f"Perfil guardado con {len(paths)} ejecutables."


def profile_instances():
    path = product_data() / "gaming.json"
    if not path.exists():
        return {}
    targets = set(json.loads(path.read_text(encoding="utf-8")))
    owner = psutil.Process().username().casefold()
    return {(p.pid,p.info["create_time"]):p.info["name"] for p in psutil.process_iter(
        ["exe","create_time","name","username"],ad_value=None) if (p.info["username"] or "").casefold() == owner and p.info["create_time"] and p.info["exe"]
        and os.path.normcase(os.path.realpath(p.info["exe"])) in targets}


def transfers(job_id=None, resume=False):
    script = "$ErrorActionPreference='Stop'\n"
    if job_id:
        from uuid import UUID
        identifier = str(UUID(job_id))
        command = "Resume-BitsTransfer -Asynchronous" if resume else "Suspend-BitsTransfer"
        script += f"$j=Get-BitsTransfer -JobId '{identifier}'\n$j | {command} | Out-Null\n"
        script += f"$s=(Get-BitsTransfer -JobId '{identifier}').JobState\n"
        script += ("if($s -eq 'Suspended'){throw 'Sigue en pausa'}\n" if resume else
                   "if($s -ne 'Suspended'){throw 'No se confirmó la pausa'}\n")
    script += r"""
    $rows=@(Get-BitsTransfer | ForEach-Object {
        @{id=$_.JobId.ToString();name=$_.DisplayName;state=$_.JobState.ToString()}
    })
    @{transfers=$rows} | ConvertTo-Json -Depth 3 -Compress
    """
    return query_hardware(script)
