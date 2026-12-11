"""Capturas locales de solo lectura y almacenamiento atómico por etiqueta y fecha."""
import json
import os
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from uuid import uuid4

import psutil

from . import snapshot_windows
from .diagnostics import read_windows_memory
from .live_metrics import WindowsCounters, cpu_percent
from .maintenance import system_dir
from .processes import process_snapshot
from .startup_sources import list_sources


def optional(fn):
    try:
        return fn()
    except (OSError, ValueError, psutil.Error):
        return None


def capture(label):
    if label not in ("Antes", "Después"):
        raise ValueError("Etiqueta desconocida")
    root = Path(system_dir().anchor)
    meta = optional(snapshot_windows.metadata) or {}
    start = datetime.now(timezone.utc)
    uptime = optional(lambda: start.timestamp() - psutil.boot_time())
    cpu = optional(WindowsCounters)
    baseline = optional(cpu.cpu) if cpu else None
    begin = time.monotonic()
    samples = []
    # The final CPU reading has its own deadline even if a CIM source times out.
    def interval():
        time.sleep(max(0, begin + 30 - time.monotonic()))
        end = optional(cpu.cpu) if cpu else None
        return cpu_percent(baseline, end) if end else None, time.monotonic()-begin

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(interval)
        for offset in (0, 8, 16, 24):
            time.sleep(max(0, begin + offset - time.monotonic()))
            if time.monotonic()-begin >= 30:
                break
            values = optional(snapshot_windows.counters) or {}
            elapsed = time.monotonic()-begin
            if elapsed <= 30:
                samples.append(dict(seconds=round(elapsed, 2), **values))
        cpu_load, duration = future.result()
    memory = optional(read_windows_memory)
    processes = optional(process_snapshot)
    top = browsers = skipped = None
    if processes is not None:
        rows, skipped = processes
        top = [dict(name=r.name, pid=r.pid, rss=r.working_set)
               for r in sorted(rows, key=lambda r:r.working_set, reverse=True)[:10]]
    from .ram_plan import browser_usage
    breakdown = optional(lambda:browser_usage(memory.total_bytes if memory else None))
    if breakdown is not None:
        browsers=sum(item["rss"] for item in breakdown.values())
    usage = optional(lambda: shutil.disk_usage(root))
    startup = optional(list_sources)
    enabled = [e.name for e in startup[0] if e.enabled and not e.windows_state] if startup else None
    try:
        hiber = (root/"hiberfil.sys").stat().st_size
    except FileNotFoundError:
        hiber = 0
    except OSError:
        hiber = None
    def average(key):
        readings = [s[key] for s in samples if s.get(key) is not None]
        return mean(readings) if readings else None
    clock = average("clock")
    return dict(label=label, date=start.isoformat(), seconds=duration, uptime=uptime,
                total=memory.total_bytes if memory else None, available=memory.available_bytes if memory else None,
                committed=memory.committed_bytes if memory else None, pagefile=meta.get("pagefile_mib"),
                pages=average("pages"), cpu=cpu_load, mhz=clock if clock is not None else meta.get("reported_mhz"),
                clock_source="sensor" if clock is not None else "Windows", base=meta.get("base_mhz"),
                temperature=average("temp"), samples=samples, media=meta.get("media"),
                free=100*usage.free/usage.total if usage and usage.total else None,
                active=average("active"), queue=average("queue"), top=top, skipped=skipped, browsers=browsers, browser_usage=breakdown,
                startups=enabled, startup_errors=startup[1] if startup else None,
                boot=meta.get("boot_ms"), boot_date=meta.get("boot_date"), events=meta.get("boot_events"),
                hiber=hiber, restart=meta.get("restart"))


def directory():
    return Path(os.environ["LOCALAPPDATA"])/"optimizerJHK"/"snapshots"


def save(data):
    folder = directory()
    folder.mkdir(parents=True, exist_ok=True)
    name = datetime.fromisoformat(data["date"]).strftime("%Y%m%dT%H%M%S%f")
    path = folder/f"{data['label']}-{name}-{uuid4().hex}.json"
    temp = path.with_suffix(".tmp")
    try:
        temp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False), "utf8")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return path


def latest(label):
    for path in sorted(directory().glob(f"{label}-*.json"), reverse=True):
        value = optional(lambda:json.loads(path.read_text("utf8")))
        if isinstance(value,dict) and value.get("label")==label and isinstance(value.get("date"),str):
            return value
    return {}

