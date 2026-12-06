import ctypes
import msvcrt
import os
import stat
import time
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Candidate:
    name: str
    identity: tuple


def identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)


def temp_folder():
    path = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 28, None, 0, path):
        raise OSError("Windows no pudo localizar la carpeta temporal del usuario.")
    if not Path(path.value).is_absolute():
        raise OSError("LocalAppData no es una ruta absoluta.")
    return Path(path.value) / "Temp"


CATEGORIES = {
    "Temporales (.tmp, 7 días)": ("*.tmp", 7),
    "Registros temporales (.log, 30 días)": ("*.log", 30),
    "Volcados de errores (.dmp, 30 días)": ("*.dmp", 30),
}
DEFAULT = next(iter(CATEGORIES))


def locations():
    temp = temp_folder()
    return dict(zip(CATEGORIES, (temp, temp, temp.parent / "CrashDumps")))


def scan(folder, category=DEFAULT):
    pattern, days = CATEGORIES[category]
    if folder.resolve(strict=True) != folder.absolute():
        raise OSError("La ubicación temporal está redirigida.")
    cutoff = time.time() - days * 86400
    candidates = []
    for path in folder.glob(pattern):
        try:
            info = path.lstat()
        except OSError:
            continue
        if (stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_ino and
                not info.st_file_attributes & (0x400 | 0x4 | 0x1) and info.st_mtime < cutoff):
            candidates.append(Candidate(path.name, identity(info)))
    return sorted(candidates, key=lambda item: item.name.casefold())


def _delete_candidate(folder, item, category):
    if Path(item.name).name != item.name or not Path(item.name).match(CATEGORIES[category][0]):
        return "Nombre no válido"
    return _delete_verified(folder,item)


def _delete_verified(folder,item):
    if Path(item.name).name != item.name or ":" in item.name:
        return "Nombre no válido"
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    open_file = kernel.CreateFileW
    open_file.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                          wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    open_file.restype = wintypes.HANDLE
    handle = open_file(str(folder/item.name), 0x80010000, 0, None, 3, 0x00200000, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY)
    except OSError:
        kernel.CloseHandle(wintypes.HANDLE(handle))
        raise
    try:
        info = os.fstat(fd)
        if identity(info) != item.identity or info.st_nlink != 1 or info.st_file_attributes & (0x400 | 0x4 | 0x1):
            return "Archivo modificado o protegido"
        actual = ctypes.create_unicode_buffer(32768)
        size = kernel.GetFinalPathNameByHandleW(wintypes.HANDLE(handle), actual, len(actual), 0)
        if not 0 < size < len(actual) or Path(actual.value.removeprefix("\\\\?\\")) != folder/item.name:
            return "Ruta no verificable"
        disposition = ctypes.c_ubyte(1)
        if not kernel.SetFileInformationByHandle(wintypes.HANDLE(handle), 4, ctypes.byref(disposition), 1):
            raise ctypes.WinError(ctypes.get_last_error())
        return None
    finally:
        os.close(fd)


def clean(folder, candidates, category=DEFAULT):
    if folder != locations().get(category) or folder.resolve(strict=True) != folder or not folder.is_absolute():
        raise PermissionError("Carpeta de limpieza no autorizada o redirigida.")
    reasons = {}
    count = size = 0
    for item in candidates:
        try:
            reason = _delete_candidate(folder, item, category)
            if reason is None:
                count += 1
                size += item.identity[2]
                continue
        except OSError as exc:
            code = getattr(exc, "winerror", None)
            reason = {32:"En uso", 33:"Bloqueado", 5:"Acceso denegado", 2:"Ya no existe"}.get(code, f"Error de archivo ({code or exc.errno})")
        reasons[reason] = reasons.get(reason, 0) + 1
    return count, size, len(candidates) - count, ", ".join(f"{reason}: {n}" for reason,n in reasons.items())
