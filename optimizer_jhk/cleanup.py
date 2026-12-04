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
    return Path(path.value) / "Temp"


def scan(folder):
    if folder.resolve(strict=True) != folder.absolute():
        raise OSError("La ubicación temporal está redirigida.")
    cutoff = time.time() - 7 * 86400
    candidates = []
    for path in folder.glob("*.tmp"):
        try:
            info = path.lstat()
        except OSError:
            continue
        if (stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_ino and
                not info.st_file_attributes & (0x400 | 0x4 | 0x1) and info.st_mtime < cutoff):
            candidates.append(Candidate(path.name, identity(info)))
    return sorted(candidates, key=lambda item: item.name.casefold())


def delete_candidate(folder, item):
    if Path(item.name).name != item.name or Path(item.name).suffix.lower() != ".tmp":
        return False
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    open_file = kernel.CreateFileW
    open_file.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                          wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    open_file.restype = wintypes.HANDLE
    handle = open_file(str(folder/item.name), 0x80010000, 0, None, 3, 0x00200000, None)
    if handle == ctypes.c_void_p(-1).value:
        return False
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY)
    except OSError:
        kernel.CloseHandle(wintypes.HANDLE(handle))
        raise
    try:
        info = os.fstat(fd)
        if identity(info) != item.identity or info.st_nlink != 1 or info.st_file_attributes & (0x400 | 0x4 | 0x1):
            return False
        actual = ctypes.create_unicode_buffer(32768)
        size = kernel.GetFinalPathNameByHandleW(wintypes.HANDLE(handle), actual, len(actual), 0)
        if not 0 < size < len(actual) or Path(actual.value.removeprefix("\\\\?\\")) != folder/item.name:
            return False
        disposition = ctypes.c_ubyte(1)
        return bool(kernel.SetFileInformationByHandle(wintypes.HANDLE(handle), 4, ctypes.byref(disposition), 1))
    finally:
        os.close(fd)


def clean(folder, candidates):
    count = size = 0
    for item in candidates:
        try:
            if delete_candidate(folder, item):
                count += 1
                size += item.identity[2]
        except OSError:
            continue
    return count, size, len(candidates) - count
