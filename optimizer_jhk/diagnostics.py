"""Read-only memory sources. Importing this module never probes Windows."""

import ctypes
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone


GIB = 1024 ** 3


@dataclass(frozen=True)
class MemorySnapshot:
    total_bytes: int
    available_bytes: int
    committed_bytes: int
    commit_limit_bytes: int
    source: str
    sampled_at: str

    def __post_init__(self):
        if self.total_bytes <= 0 or self.commit_limit_bytes <= 0:
            raise ValueError("Los totales de memoria deben ser positivos.")
        if not 0 <= self.available_bytes <= self.total_bytes:
            raise ValueError("La memoria disponible está fuera de rango.")
        if not 0 <= self.committed_bytes <= self.commit_limit_bytes:
            raise ValueError("La memoria comprometida está fuera de rango.")

    @property
    def used_percent(self):
        return 100 * (1 - self.available_bytes / self.total_bytes)

    def to_dict(self):
        return asdict(self)


def assess(snapshot):
    """Screening heuristics, not a diagnosis of slowness or a memory leak."""
    messages = []
    if snapshot.available_bytes / snapshot.total_bytes < 0.15:
        messages.append("Poca RAM disponible en esta muestra. Revisa las aplicaciones abiertas y observa si hay lentitud sostenida.")
    if snapshot.committed_bytes / snapshot.commit_limit_bytes >= 0.9:
        messages.append("Memoria comprometida cerca del límite. Conviene investigar el consumo antes de abrir más aplicaciones.")
    if not messages:
        messages.append("Esta muestra no supera nuestros umbrales de revisión de memoria.")
    messages.append("Una muestra aislada no demuestra una fuga ni un problema de rendimiento. La memoria disponible incluye memoria reutilizable.")
    return messages


def demo_snapshot():
    return MemorySnapshot(8 * GIB, GIB, 9 * GIB, 16 * GIB,
                          "SIMULACIÓN · datos ficticios", "Escenario fijo de laboratorio")


class PerformanceInformation(ctypes.Structure):
    # DWORD has 32 bits; SIZE_T follows the Python process pointer size.
    _fields_ = [("cb", ctypes.c_uint32)] + [
        (name, ctypes.c_size_t) for name in (
            "CommitTotal", "CommitLimit", "CommitPeak", "PhysicalTotal",
            "PhysicalAvailable", "SystemCache", "KernelTotal", "KernelPaged",
            "KernelNonpaged", "PageSize")
    ] + [(name, ctypes.c_uint32) for name in ("HandleCount", "ProcessCount", "ThreadCount")]


def snapshot_from_info(info):
    if info.PageSize <= 0:
        raise ValueError("Windows devolvió un tamaño de página inválido.")
    return MemorySnapshot(
        info.PhysicalTotal * info.PageSize,
        info.PhysicalAvailable * info.PageSize,
        info.CommitTotal * info.PageSize,
        info.CommitLimit * info.PageSize,
        "WINDOWS · lectura real, sin modificaciones",
        datetime.now(timezone.utc).isoformat(),
    )


def read_windows_memory():
    if sys.platform != "win32":
        raise OSError("El diagnóstico real solo está disponible en Windows.")
    api = ctypes.WinDLL("psapi.dll", use_last_error=True)
    function = api.GetPerformanceInfo
    function.argtypes = [ctypes.POINTER(PerformanceInformation), ctypes.c_uint32]
    function.restype = ctypes.c_int
    info = PerformanceInformation()
    info.cb = ctypes.sizeof(info)
    if not function(ctypes.byref(info), info.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return snapshot_from_info(info)
