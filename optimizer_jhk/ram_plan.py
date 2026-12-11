"""Datos del plan de usuario; no escribe preferencias de Windows."""
from collections import Counter
from datetime import datetime, timezone
import json
import ntpath
import os
from pathlib import Path
import re
import winreg

import psutil

from .background import registered_path
from .snapshots import directory


INSTALLATIONS = {
    "Chrome": ("Google/Chrome/Application/chrome.exe",),
    "Edge": ("Microsoft/Edge/Application/msedge.exe",),
    "Firefox": ("Mozilla Firefox/firefox.exe",),
    "Brave": ("BraveSoftware/Brave-Browser/Application/brave.exe",),
    "Opera": ("Opera/opera.exe","Opera GX/opera.exe","Programs/Opera/opera.exe","Programs/Opera GX/opera.exe"),
}


def browser_usage(total):
    roots=[Path(os.environ[k]) for k in ("ProgramFiles","ProgramFiles(x86)","LOCALAPPDATA") if os.environ.get(k)]
    known={root/path:name for name,paths in INSTALLATIONS.items() for path in paths for root in roots}
    result={name:{"count":0,"rss":0} for name in INSTALLATIONS}
    for proc in psutil.process_iter(["name","exe","memory_info"],ad_value=None):
        info=proc.info
        if not info["exe"] or not info["memory_info"]:
            continue
        path=Path(info["exe"])
        name=known.get(path)
        if not name and path.name.lower()=="opera.exe" and re.fullmatch(r"[0-9]+(?:\.[0-9]+){2,3}",path.parent.name):
            name=known.get(path.parent.parent/path.name)
        if name and path.name.casefold()==(info["name"] or "").casefold():
            result[name]["count"]+=1
            result[name]["rss"]+=info["memory_info"].rss
    for values in result.values():
        values["pct"]=100*values["rss"]/total if total else None
    return result


def ranked(entries,events):
    paths=[registered_path(e.command) if e.source=="Registro" else "" for e in entries]
    counts=Counter(paths)
    totals=Counter()
    for event in events or ():
        if event.get("id")==101 and event.get("path"):
            totals[ntpath.normcase(ntpath.normpath(event["path"]))]+=event["delay_ms"]
    rows=[(e,totals[p] if p and counts[p]==1 and p in totals else None) for e,p in zip(entries,paths)]
    return sorted(rows,key=lambda row:(row[1] is None,-(row[1] or 0),row[0].name.casefold()))


def journal(before, text=None):
    folder=directory()
    stamp=datetime.fromisoformat(before).strftime("%Y%m%dT%H%M%S%f")
    path=folder/f"plan-{stamp}.jsonl"
    if text:
        folder.mkdir(parents=True,exist_ok=True)
        with path.open("a",encoding="utf8") as f:
            f.write(json.dumps([datetime.now(timezone.utc).isoformat(),text])+"\n")
    if not path.exists():
        return []
    return [json.loads(line)[1] for line in path.read_text("utf8").splitlines() if line]


def policy(branch,name):
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,branch) as key:
            value,_ = winreg.QueryValueEx(key,name)
            return value
    except FileNotFoundError:
        return None
    except OSError:
        return "sin acceso"


def restrictions():
    background=policy(r"SOFTWARE\Policies\Microsoft\Windows\AppPrivacy","LetAppsRunInBackground")
    games=policy(r"SOFTWARE\Policies\Microsoft\Windows\GameDVR","AllowGameDVR")
    messages=[]
    if background in (1,2):
        messages.append("Segundo plano: la organización impone la configuración.")
    if games==0:
        messages.append("Captura de juegos: deshabilitada por directiva.")
    if "sin acceso" in (background,games):
        messages.append("No se pudieron leer todas las directivas.")
    return messages
