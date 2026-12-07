import ctypes
import json
import logging
import os
import sqlite3
import subprocess
import time
from collections import deque
from datetime import date
from logging.handlers import RotatingFileHandler
from pathlib import Path

import psutil

from .diagnostics import read_windows_memory
from .maintenance import system_dir


def product_data():
    folder = Path(os.environ["APPDATA"]) / "optimizerJHK"
    folder.mkdir(exist_ok=True)
    return folder


def record(event, pid=0):
    log = logging.getLogger("optimizer.operations")
    try:
        if not log.handlers:
            handler = RotatingFileHandler(product_data() / "operations.log", maxBytes=262144,
                                          backupCount=2, encoding="utf-8")
            handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
            log.addHandler(handler)
            log.setLevel(logging.INFO)
        log.info("%s pid=%d", event, pid)
    except OSError:
        pass


class Plan:
    def __init__(self, path=None):
        self.db = sqlite3.connect(path or product_data() / "plan.db")
        self.db.execute("CREATE TABLE IF NOT EXISTS counters (key TEXT PRIMARY KEY, value INTEGER NOT NULL)")

    def get(self, key):
        row = self.db.execute("SELECT value FROM counters WHERE key=?", (key,)).fetchone()
        return row[0] if row else 0

    @property
    def pro(self):
        return time.time() < self.get("trial_end")

    def trial(self):
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO counters VALUES ('trial_end', ?)", (int(time.time())+604800,))
        return self.pro

    def used(self):
        return self.get(date.today().strftime("%Y-%m"))

    def count(self):
        with self.db:
            self.db.execute("INSERT INTO counters VALUES (?,1) ON CONFLICT(key) DO UPDATE SET value=value+1",
                            (date.today().strftime("%Y-%m"),))


class CachedService:
    def __init__(self):
        self.last = None
        self.when = 0

    def sample(self):
        now = time.monotonic()
        if self.last is None or now-self.when >= .5:
            self.last = self.read(now)
            self.when = now
        return self.last


class SystemMonitorService(CachedService):
    def __init__(self):
        super().__init__()
        self.details = False
        self.cores = []
        self.io = None

    def read(self, now):
        cores = psutil.cpu_times(percpu=True)
        loads = []
        for i,c in enumerate(cores):
            value = None
            if i < len(self.cores):
                p = self.cores[i]
                total = c.user+c.system+c.idle-p.user-p.system-p.idle
                if total > 0:
                    value = min(100,max(0,100*(1-(c.idle-p.idle)/total)))
            loads.append(value)
        self.cores = cores
        io = psutil.disk_io_counters()
        speed = [None,None]
        if io and self.io and now-self.when < 4:
            for i,field in enumerate(("read_bytes","write_bytes")):
                diff = getattr(io,field)-getattr(self.io,field)
                if diff >= 0:
                    speed[i] = diff/(now-self.when)/1e6
        self.io = io
        details = self.details
        disk = psutil.disk_usage(system_dir().anchor) if details else None
        mem = read_windows_memory()
        valid = [v for v in loads if v is not None]
        try:
            frequency = psutil.cpu_freq() if details else None
        except (OSError, NotImplementedError):
            frequency = None
        return dict(t=time.time(), cpu=sum(valid)/len(valid) if valid else None, cores=loads,
                    ram=mem.used_percent, mem=mem, disk=disk, read=speed[0], write=speed[1], freq=frequency)


class ProcessManagerService(CachedService):
    def __init__(self):
        super().__init__()
        self.times = {}

    def read(self, now):
        rows, times = [], {}
        attrs = ["pid","name","memory_info","cpu_times","create_time"]
        for p in psutil.process_iter(attrs, ad_value=None):
            info = p.info
            key = (p.pid, info["create_time"])
            cpu = None
            if info["cpu_times"] and key[1]:
                ticks = info["cpu_times"].user+info["cpu_times"].system
                if p.pid != 0 and key in self.times and now-self.when < 6:
                    cpu = max(0,100*(ticks-self.times[key])/((now-self.when)*(os.cpu_count() or 1)))
                times[key] = ticks
            rows.append(dict(key=key, name=info["name"] or "Sin acceso", cpu=cpu,
                             ram=info["memory_info"].rss if info["memory_info"] else None))
        self.times = times
        return rows

    @staticmethod
    def details(key):
        try:
            process = psutil.Process(key[0])
            if not key[1] or process.create_time() != key[1]:
                return "", ""
            info = process.as_dict(attrs=["exe", "status"], ad_value="")
            if process.is_running():
                return info["exe"], info["status"]
        except (psutil.Error, OSError):
            pass
        return "", ""

    @staticmethod
    def checked_process(key):
        p = psutil.Process(key[0])
        me = psutil.Process()
        if p.pid in (0,4,me.pid,me.ppid()) or not key[1] or p.create_time()!=key[1] or p.username()!=me.username():
            raise ValueError("Solo puedes administrar aplicaciones de tu sesión con identidad comprobada.")
        def session_id(pid):
            session = ctypes.c_ulong()
            if not ctypes.windll.kernel32.ProcessIdToSessionId(pid, ctypes.byref(session)):
                raise OSError("Windows no permitió verificar la sesión.")
            return session.value
        if session_id(p.pid) != session_id(me.pid):
            raise ValueError("El proceso pertenece a otra sesión de Windows.")
        path = Path(p.exe()).resolve(strict=True)
        if path.is_relative_to(system_dir().parent) or ctypes.windll.shell32.IsUserAnAdmin():
            raise ValueError("Esta acción requiere una sesión normal y una aplicación de usuario.")
        return p, path

    @classmethod
    def priority(cls, key, normal):
        proc, _ = cls.checked_process(key)
        target = psutil.NORMAL_PRIORITY_CLASS if normal else psutil.BELOW_NORMAL_PRIORITY_CLASS
        if proc.nice() not in (psutil.NORMAL_PRIORITY_CLASS, psutil.BELOW_NORMAL_PRIORITY_CLASS):
            raise ValueError("Esta aplicación utiliza una prioridad especial.")
        proc.nice(target)
        if proc.nice() != target:
            raise RuntimeError("Windows no confirmó la prioridad.")
        return "Prioridad normal verificada." if normal else "Prioridad reducida verificada."

    @classmethod
    def close_group(cls, entries):
        before = psutil.virtual_memory().available
        results = []
        for key, name in entries:
            try:
                cls.act(key)
                results.append(f"{name} ({key[0]}): detenido")
            except (psutil.Error, OSError, ValueError, RuntimeError) as error:
                results.append(f"{name} ({key[0]}): {error}")
        after = psutil.virtual_memory().available
        results.append(f"RAM disponible del equipo: {before/2**20:.0f} → {after/2**20:.0f} MiB")
        return "\n".join(results)

    @classmethod
    def act(cls, key, restart=False, force=False, progress=None):
        p, path = cls.checked_process(key)
        record("restart_requested" if restart else "stop_requested",p.pid)
        (p.kill if force else p.terminate)()
        p.wait(timeout=2)
        if p.is_running():
            raise RuntimeError("El proceso sigue activo.")
        if restart:
            if progress:
                progress("Iniciando…")
            child = subprocess.Popen([str(path)], cwd=str(path.parent))
            time.sleep(.6)
            if child.poll() is not None:
                raise RuntimeError("El original se cerró. No se pudo verificar la nueva instancia.")
            record("restart_verified",child.pid)
            return f"Activo · PID {child.pid}"
        record("stop_verified",p.pid)
        return "Proceso detenido y verificado."


class AlertService:
    def __init__(self):
        self.samples = deque(maxlen=34)

    def update(self, now, rows):
        if self.samples and now-self.samples[-1][0]>5:
            self.samples.clear()
        current = {r["key"]:r["ram"] for r in rows if r["key"][1] and r["ram"] is not None}
        self.samples.append((now,current))
        flags = {}
        for seconds in (30,60):
            past = next((s for t,s in reversed(self.samples) if seconds <= now-t <= seconds+4),{})
            for key, size in current.items():
                old = past.get(key)
                if old and ((seconds==60 and size>old*1.5) or (seconds==30 and size-old>200*2**20)):
                    flags[key] = f"+{(size-old)/2**20:.1f} MiB en ≈{seconds} s"
        return flags


def hardware():
    script = r"""
    [Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
    $ErrorActionPreference='SilentlyContinue'
    $cpu=Get-CimInstance Win32_Processor | Select-Object -First 1
    $dimms=@(Get-CimInstance Win32_PhysicalMemory | Select-Object ConfiguredClockSpeed,SMBIOSMemoryType)
    $slots=(Get-CimInstance Win32_PhysicalMemoryArray | Measure-Object MemoryDevices -Sum).Sum
    $nominal=(Get-ItemProperty 'HKLM:\HARDWARE\DESCRIPTION\System\CentralProcessor\0').'~MHz'
    [pscustomobject]@{cpu=$cpu.Name;base=$cpu.MaxClockSpeed;nominal=$nominal;dimms=$dimms;slots=$slots;
      gpu=@(Get-CimInstance Win32_VideoController | ForEach-Object Name)} | ConvertTo-Json -Depth 4 -Compress
    """
    return query_hardware(script)


def read_sensors():
    script = r"""
    [Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
    $ErrorActionPreference='SilentlyContinue'
    $sensors=@(foreach($ns in 'root/LibreHardwareMonitor','root/OpenHardwareMonitor'){
        Get-CimInstance -Namespace $ns -Class Sensor | Where-Object SensorType -in 'Temperature','Load','SmallData','Data','Clock' |
            Select-Object Name,Value,SensorType,Identifier
    })
    $drives=@(Get-PhysicalDisk | ForEach-Object {
        $c=$_ | Get-StorageReliabilityCounter
        [pscustomobject]@{name=$_.FriendlyName;health=[string]$_.HealthStatus;temp=$c.Temperature;wear=$c.Wear}
    })
    $nv=Join-Path ([Environment]::SystemDirectory) 'nvidia-smi.exe'
    $nvdata=@(if(Test-Path -LiteralPath $nv){
        & $nv '--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,clocks.current.graphics' '--format=csv,noheader,nounits' |
            ConvertFrom-Csv -Header name,load,used,total,temp,clock
    })
    [pscustomobject]@{drives=$drives;sensors=$sensors;nv=$nvdata} | ConvertTo-Json -Depth 4 -Compress
    """
    return query_hardware(script)


def query_hardware(script):
    exe=system_dir() / "WindowsPowerShell/v1.0/powershell.exe"
    script = "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)\n" + script
    try:
        r = subprocess.run([str(exe), "-NoProfile", "-NonInteractive", "-Command", script],
                           capture_output=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired as exc:
        raise OSError("Windows tardó demasiado en responder.") from exc
    if r.returncode:
        raise OSError("Windows no pudo completar la consulta u operación. Actualiza y comprueba el estado.")
    return json.loads(r.stdout.decode("utf-8-sig"))
