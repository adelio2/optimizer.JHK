"""On-demand, read-only Windows counters. No history or scans."""
import ctypes
import shutil
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from .diagnostics import read_windows_memory


class FileTime(ctypes.Structure):
    _fields_ = [("low", ctypes.c_uint32), ("high", ctypes.c_uint32)]

    @property
    def ticks(self):
        return (self.high << 32) | self.low


class ProcessMemory(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_uint32), ("PageFaultCount", ctypes.c_uint32)] + [
        (name, ctypes.c_size_t) for name in (
            "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
            "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage",
            "PagefileUsage", "PeakPagefileUsage")]


class WindowsCounters:
    def __init__(self):
        if sys.platform != "win32":
            raise OSError("Estas métricas necesitan Windows.")
        self.kernel = ctypes.WinDLL("kernel32.dll", use_last_error=True)
        self.psapi = ctypes.WinDLL("psapi.dll", use_last_error=True)
        self.kernel.GetSystemTimes.argtypes = [ctypes.POINTER(FileTime)] * 3
        self.kernel.GetSystemTimes.restype = ctypes.c_int
        self.kernel.GetCurrentProcess.argtypes = []
        self.kernel.GetCurrentProcess.restype = ctypes.c_void_p
        self.kernel.GetActiveProcessorGroupCount.argtypes = []
        self.kernel.GetActiveProcessorGroupCount.restype = ctypes.c_uint16
        self.psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(ProcessMemory), ctypes.c_uint32]
        self.psapi.GetProcessMemoryInfo.restype = ctypes.c_int

    def memory(self):
        return read_windows_memory()

    def cpu(self):
        if self.kernel.GetActiveProcessorGroupCount() != 1:
            raise OSError("CPU global no disponible en equipos con varios grupos de procesadores.")
        idle, kernel, user = FileTime(), FileTime(), FileTime()
        if not self.kernel.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
            raise ctypes.WinError(ctypes.get_last_error())
        return idle.ticks, kernel.ticks, user.ticks

    def own_memory(self):
        value = ProcessMemory()
        value.cb = ctypes.sizeof(value)
        # This pseudo-handle must not be closed.
        if not self.psapi.GetProcessMemoryInfo(self.kernel.GetCurrentProcess(), ctypes.byref(value), value.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        return value.WorkingSetSize

    def disk(self):
        drive = Path(__file__).resolve().anchor
        return drive, shutil.disk_usage(drive)


def cpu_percent(previous, current):
    """Kernel time includes idle; compare two cumulative samples."""
    if previous is None:
        return None
    differences = [end - start for start, end in zip(previous, current)]
    idle, kernel, user = differences
    total = kernel + user
    if any(value < 0 for value in differences) or total <= 0 or idle > total:
        return None
    return 100.0 * (total - idle) / total


@dataclass(frozen=True)
class LiveSnapshot:
    memory: object
    cpu_percent: float | None
    cpu_interval_seconds: float | None
    disk: object
    own_working_set_bytes: int | None
    errors: dict
    sampled_at: str
    elapsed_ms: float


class LiveSampler:
    def __init__(self, counters=None, clock=time.monotonic):
        self.counters = counters
        self.clock = clock
        self.previous_cpu = None
        self.previous_time = None

    def sample(self):
        started = self.clock()
        if self.counters is None:
            self.counters = WindowsCounters()
        errors = {}

        def attempt(name, callback):
            try:
                return callback()
            except Exception as error:
                errors[name] = f"{type(error).__name__}: {error}"
                return None

        memory = attempt("RAM", self.counters.memory)
        ticks = attempt("CPU", self.counters.cpu)
        now = self.clock()
        usage = None
        interval = None
        if ticks is not None:
            usage = cpu_percent(self.previous_cpu, ticks)
            if usage is not None and self.previous_time is not None:
                interval = max(0.0, now - self.previous_time)
            self.previous_cpu, self.previous_time = ticks, now
        else:
            self.previous_cpu, self.previous_time = None, None
        disk = attempt("Disco", self.counters.disk)
        own_memory = attempt("Aplicación", self.counters.own_memory)
        return LiveSnapshot(memory, usage, interval, disk, own_memory, errors,
                            datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
                            (self.clock() - started) * 1000)
