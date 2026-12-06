import ntpath
import re
from collections import Counter

from .startup import list_startup


def registered_path(command):
    if not isinstance(command, str):
        return ""
    match = re.match(r'^\s*(?:"([^"]+\.exe)"|([^\s"]+\.exe))(?=\s|$)', ntpath.expandvars(command), re.I)
    if not match:
        return ""
    path = match.group(1) or match.group(2)
    return ntpath.normcase(ntpath.normpath(path)) if ntpath.isabs(path) and ntpath.splitdrive(path)[0] else ""


def review():
    import psutil
    entries = [(e, registered_path(e.command)) for e in list_startup() if e.enabled]
    targets = {path for _, path in entries if path}
    totals = Counter()
    if targets:
        owner = psutil.Process().username().casefold()
        for proc in psutil.process_iter(["exe", "memory_info", "username"], ad_value=None):
            info = proc.info
            path = ntpath.normcase(ntpath.normpath(info["exe"] or ""))
            if path in targets and (info["username"] or "").casefold() == owner and info["memory_info"]:
                totals[path] += info["memory_info"].rss
    return sorted(((e, totals[path]) for e, path in entries if path in totals),
                  key=lambda pair: pair[1], reverse=True)
