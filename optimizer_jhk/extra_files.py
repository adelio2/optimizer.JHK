"""Inventarios locales y limpieza de archivos previamente identificados."""
import csv
import ctypes
import hashlib
import os
import stat
import subprocess
import time
import heapq
import sqlite3
from contextlib import closing
from pathlib import Path

import psutil

from . import cleanup
from .maintenance import system_dir

THUMBS = "Caché de miniaturas"
BIN = "Papelera de la cuenta"
EDGE = "Caché de Edge"
CHROME = "Caché de Chrome"
UPDATE = "Caché de Windows Update"
CACHES = (THUMBS, BIN, EDGE, CHROME, UPDATE)
BROWSERS = {EDGE:("Microsoft/Edge","msedge.exe"), CHROME:("Google/Chrome","chrome.exe")}


def root_for(kind):
    local = cleanup.temp_folder().parent
    if kind == THUMBS:
        return local/"Microsoft/Windows/Explorer"
    if kind == UPDATE:
        return system_dir().parent/"SoftwareDistribution/Download"
    if kind == BIN:
        result = subprocess.run([str(system_dir()/"whoami.exe"),"/user","/fo","csv","/nh"],
                                capture_output=True,timeout=8,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        sid = next(csv.reader(result.stdout.decode("oem").splitlines()))[1]
        import re
        if not re.fullmatch(r"S-\d+(?:-\d+)+",sid):
            raise ValueError("No se pudo identificar la cuenta.")
        return Path(local.anchor)/"$Recycle.Bin"/sid
    return local/BROWSERS[kind][0]/"User Data"


def check_available(kind):
    if kind in BROWSERS:
        exe = BROWSERS[kind][1]
        for p in psutil.process_iter(["name"],ad_value=None):
            if (p.info["name"] or "").lower() == exe:
                raise ValueError("Cierra el navegador, incluidos sus procesos de fondo.")
    if kind == UPDATE:
        if not ctypes.windll.shell32.IsUserAnAdmin():
            raise PermissionError("Windows Update requiere administrador.")
        for name in ("wuauserv","bits","TrustedInstaller","DoSvc"):
            if psutil.win_service_get(name).status() != "stopped":
                raise ValueError("Hay servicios de actualización activos. Inténtalo en otro momento.")


def permitted(kind, relative):
    parts = relative.parts
    if not parts or relative.is_absolute() or ".." in parts or any(":" in part for part in parts):
        return False
    if kind == THUMBS:
        return len(parts)==1 and relative.match("thumbcache_*.db")
    if kind == BIN:
        return len(parts)==1 and relative.name.startswith("$R")
    if kind in BROWSERS:
        return (len(parts)>=4 and (parts[0]=="Default" or parts[0].startswith("Profile "))
                and parts[1:3]==("Cache","Cache_Data"))
    return kind == UPDATE


def safe_root(folder):
    if not folder.is_absolute() or folder.resolve(strict=True) != folder:
        raise PermissionError("La carpeta está redirigida o no es absoluta.")


def walk(folder, cancel):
    safe_root(folder)
    stack=[folder]
    while stack and not cancel.is_set():
        current=stack.pop()
        if current.resolve() != current:
            continue
        try:
            with os.scandir(current) as entries:
                for e in entries:
                    if cancel.is_set():
                        return
                    try:
                        info=e.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if info.st_file_attributes & 0x400:
                        continue
                    if stat.S_ISDIR(info.st_mode):
                        stack.append(Path(e.path))
                    elif stat.S_ISREG(info.st_mode):
                        try:
                            full_info=os.lstat(e.path)
                        except OSError:
                            continue
                        if stat.S_ISREG(full_info.st_mode) and not full_info.st_file_attributes & 0x400:
                            yield Path(e.path),full_info
        except (PermissionError,FileNotFoundError):
            continue


def candidate(path, info):
    if info.st_nlink==1 and info.st_ino and not info.st_file_attributes & 0x405:
        return cleanup.Candidate(path.name,cleanup.identity(info))


def inventory(kind,cancel):
    check_available(kind)
    root=root_for(kind)
    if not root.exists():
        return []
    safe_root(root)
    if kind in BROWSERS:
        dirs=[p/"Cache/Cache_Data" for p in root.iterdir() if p.name=="Default" or p.name.startswith("Profile ")]
    else:
        dirs=[root]
    rows=[]
    for folder in dirs:
        if not folder.exists():
            continue
        if kind in (BIN,THUMBS):
            stream=((p,p.lstat()) for p in folder.iterdir())
        else:
            stream=walk(folder,cancel)
        for path,info in stream:
            if cancel.is_set():
                return []
            if not stat.S_ISREG(info.st_mode) or not permitted(kind,path.relative_to(root)):
                continue
            item=candidate(path,info)
            if not item or (kind==UPDATE and time.time()-info.st_mtime < 7*86400):
                continue
            meta=None
            if kind==BIN:
                partner=path.with_name("$I"+path.name[2:])
                try:
                    data=partner.lstat()
                    meta=candidate(partner,data) if stat.S_ISREG(data.st_mode) else None
                except OSError:
                    continue
                if not meta:
                    continue
            rows.append((path,item,meta))
    return rows


def apply_cache(kind, rows, cancel):
    check_available(kind)
    root=root_for(kind)
    safe_root(root)
    removed=total=skipped=0
    for index,(path,item,meta) in enumerate(rows):
        if cancel.is_set():
            skipped+=len(rows)-index
            break
        try:
            rel=path.relative_to(root)
            if not permitted(kind,rel) or path.name!=item.name:
                raise PermissionError("Archivo fuera de categoría")
            safe_root(path.parent)
            if kind in BROWSERS or kind==UPDATE:
                check_available(kind)
            if kind==BIN:
                partner=path.with_name("$I"+path.name[2:])
                if not meta or meta.name!=partner.name or cleanup.identity(partner.lstat())!=meta.identity:
                    raise PermissionError("Metadatos cambiados")
            if cleanup._delete_verified(path.parent,item):
                skipped+=1
                continue
            removed+=1
            total+=item.identity[2]
            if kind==BIN and cleanup._delete_verified(path.parent,meta):
                skipped+=1
        except (OSError,ValueError):
            skipped+=1
    return f"{removed} archivos eliminados · {total/2**20:.1f} MiB · {skipped} omitidos o pendientes"


def _stable_digest(path, size, modified, cancel):
    try:
        if path.resolve(strict=True) != path:
            return None
        with path.open("rb") as handle:
            before = os.fstat(handle.fileno())
            if before.st_size != size or before.st_mtime_ns != modified or before.st_nlink != 1:
                return None
            digest = hashlib.sha256()
            for block in iter(lambda: handle.read(262144), b""):
                if cancel.is_set():
                    return None
                digest.update(block)
            after = os.fstat(handle.fileno())
            if cleanup.identity(before) == cleanup.identity(after) == cleanup.identity(path.lstat()):
                return digest.digest()
    except OSError:
        pass
    return None


def _duplicates(folder, cancel):
    with closing(sqlite3.connect("")) as db:
        db.execute("PRAGMA cache_size=-1024")
        db.execute("PRAGMA temp_store=FILE")
        db.execute("CREATE TABLE files(size INTEGER, path TEXT, modified INTEGER)")
        db.executemany("INSERT INTO files VALUES(?,?,?)",
                       ((i.st_size,str(p),i.st_mtime_ns) for p,i in walk(folder,cancel)
                        if i.st_size and i.st_nlink == 1))
        if cancel.is_set():
            return "Búsqueda cancelada."
        db.set_progress_handler(lambda: int(cancel.is_set()), 2000)
        db.execute("CREATE INDEX by_size ON files(size)")
        db.execute("CREATE TABLE matches(size INTEGER, digest BLOB, path TEXT)")
        candidates = db.execute("SELECT path,size,modified FROM files WHERE size IN "
                                "(SELECT size FROM files GROUP BY size HAVING count(*)>1)")
        for path,size,modified in candidates:
            if cancel.is_set():
                return "Búsqueda cancelada."
            digest = _stable_digest(Path(path),size,modified,cancel)
            if digest is not None:
                db.execute("INSERT INTO matches VALUES(?,?,?)",(size,digest,path))
        db.execute("CREATE INDEX by_digest ON matches(size,digest)")
        groups = db.execute("SELECT size,digest,count(*) AS n FROM matches GROUP BY size,digest "
                            "HAVING n>1 ORDER BY size*(n-1) DESC LIMIT 101")
        output = []
        for size,digest,count in groups:
            if len(output)==100:
                output.append("Hay más grupos. Acota la carpeta para revisarlos.")
                break
            rows = db.execute("SELECT path FROM matches WHERE size=? AND digest=? ORDER BY path LIMIT 20",
                              (size,digest))
            names = [row[0] for row in rows]
            if count>len(names):
                names.append(f"… y {count-len(names)} rutas adicionales.")
            output.append(f"{count} archivos · {size/2**20:.1f} MiB cada uno\\n"+"\\n".join(names))
        return "\\n\\n".join(output) or "Sin duplicados detectados."


def inspect_files(folder, cancel, duplicates):
    if duplicates:
        try:
            return _duplicates(folder,cancel)
        except sqlite3.OperationalError:
            if cancel.is_set():
                return "Búsqueda cancelada."
            raise
    largest = heapq.nlargest(100, ((info.st_size,str(path)) for path,info in walk(folder,cancel)))
    return "\\n".join(f"{size/2**20:.1f} MiB · {path}" for size,path in largest) or "Sin archivos."
