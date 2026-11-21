import ctypes as c
from dataclasses import dataclass
from heapq import nlargest

from .live_metrics import FileTime, ProcessMemory


class ProcessEntry(c.Structure):
    _fields_ = [
        ("size", c.c_uint32), ("usage", c.c_uint32), ("pid", c.c_uint32),
        ("heap", c.c_size_t), ("module", c.c_uint32), ("threads", c.c_uint32),
        ("parent", c.c_uint32), ("priority", c.c_int32), ("flags", c.c_uint32),
        ("name", c.c_wchar * 260),
    ]


@dataclass(frozen=True)
class ProcessRow:
    name: str
    pid: int
    working_set: int
    created: int = 0
    cpu_ticks: int = 0


def process_snapshot():
    kernel = c.WinDLL("kernel32.dll", use_last_error=True)

    def bind(name, result, *args):
        fn = getattr(kernel, name)
        fn.argtypes, fn.restype = args, result
        return fn

    handle, dword = c.c_void_p, c.c_uint32
    snapshot = bind("CreateToolhelp32Snapshot", handle, dword, dword)
    first = bind("Process32FirstW", c.c_int, handle, c.POINTER(ProcessEntry))
    next_entry = bind("Process32NextW", c.c_int, handle, c.POINTER(ProcessEntry))
    open_process = bind("OpenProcess", handle, dword, c.c_int, dword)
    close = bind("CloseHandle", c.c_int, handle)
    read = bind("K32GetProcessMemoryInfo", c.c_int, handle, c.POINTER(ProcessMemory), dword)
    times = bind("GetProcessTimes", c.c_int, handle, *([c.POINTER(FileTime)] * 4))
    listing = snapshot(2, 0)  # TH32CS_SNAPPROCESS
    if listing == handle(-1).value:
        raise c.WinError(c.get_last_error())
    rows, skipped = [], 0
    try:
        entry = ProcessEntry()
        entry.size = c.sizeof(entry)
        ok = first(listing, c.byref(entry))
        counters = ProcessMemory()
        counters.cb = c.sizeof(counters)
        while ok:
            process = open_process(0x1000, False, entry.pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if process:
                try:
                    if read(process, c.byref(counters), counters.cb):
                        created, ended, kern, user = (FileTime() for _ in range(4))
                        times(process, c.byref(created), c.byref(ended), c.byref(kern), c.byref(user))
                        rows.append(ProcessRow(entry.name, entry.pid, counters.WorkingSetSize,
                                               created.ticks, kern.ticks + user.ticks))
                    else:
                        skipped += 1
                finally:
                    close(process)
            else:
                skipped += 1
            ok = next_entry(listing, c.byref(entry))
        error = c.get_last_error()
        if error != 18:  # ERROR_NO_MORE_FILES
            raise c.WinError(error)
    finally:
        close(listing)
    return rows, skipped


def top_processes():
    rows, skipped = process_snapshot()
    return nlargest(8, rows, key=lambda row: row.working_set), skipped
