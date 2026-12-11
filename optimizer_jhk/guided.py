"""Selección de ventanas locales y cierre normal con identidad verificada."""
import ctypes
import time
from ctypes import wintypes
from dataclasses import dataclass

import psutil

from .premium_services import ProcessManagerService


@dataclass(frozen=True)
class Window:
    handle: int
    key: tuple
    name: str
    title: str
    rss: int

    def describe(self):
        return f"{self.name} · PID {self.key[0]} · {self.rss/2**20:.0f} MiB · {self.title}"


class Windows:
    def __init__(self):
        api = ctypes.WinDLL("user32", use_last_error=True)
        self.callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def bind(name, result, *args):
            fn = getattr(api, name)
            fn.restype, fn.argtypes = result, args
            return fn
        self.enumerate = bind("EnumWindows", wintypes.BOOL, self.callback, wintypes.LPARAM)
        self.visible = bind("IsWindowVisible", wintypes.BOOL, wintypes.HWND)
        self.get_pid = bind("GetWindowThreadProcessId", wintypes.DWORD, wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
        self.get_title = bind("GetWindowTextW", ctypes.c_int, wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
        self.post = bind("PostMessageW", wintypes.BOOL, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

    def identity(self, hwnd):
        pid = wintypes.DWORD()
        self.get_pid(hwnd, ctypes.byref(pid))
        return pid.value

    def list(self):
        handles = []
        def visit(hwnd, _):
            if self.visible(hwnd):
                handles.append(hwnd)
            return True
        if not self.enumerate(self.callback(visit), 0):
            raise ctypes.WinError(ctypes.get_last_error())
        result = []
        for hwnd in handles:
            title = ctypes.create_unicode_buffer(256)
            if not self.get_title(hwnd, title, len(title)):
                continue
            pid = self.identity(hwnd)
            try:
                key = (pid, psutil.Process(pid).create_time())
                proc, path = ProcessManagerService.checked_process(key)
                result.append(Window(hwnd, key, path.name, title.value, proc.memory_info().rss))
            except (psutil.Error, OSError, ValueError):
                continue
        return sorted(result,key=lambda w:w.rss,reverse=True)

    def close(self, window):
        ProcessManagerService.checked_process(window.key)
        if self.identity(window.handle) != window.key[0] or not self.visible(window.handle):
            raise ValueError("La ventana cambió. Actualiza la lista.")
        before = psutil.virtual_memory().available
        if not self.post(window.handle, 0x0010, 0, 0):
            raise ctypes.WinError(ctypes.get_last_error())
        for _ in range(20):
            time.sleep(.15)
            if self.identity(window.handle) != window.key[0]:
                after = psutil.virtual_memory().available
                return (f"Ventana cerrada. RAM disponible en el equipo: "
                        f"{before/2**20:.0f} → {after/2**20:.0f} MiB. "
                        "La aplicación puede mantener procesos en segundo plano.")
        return "Solicitud enviada. La ventana sigue abierta. Comprueba si la aplicación te pide guardar."

