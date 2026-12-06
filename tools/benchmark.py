"""Medición local reproducible en Windows con escritorio interactivo."""
import json
import statistics
import subprocess
import sys
import time
import tkinter as tk
from pathlib import Path
import psutil

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from optimizer_jhk.ui import Application, create_root
from optimizer_jhk.premium_services import ProcessManagerService

root = create_root()
app = Application(root)
process = psutil.Process()
results = {}
def measure(name, seconds):
    times = []
    rss = []
    start = time.perf_counter()
    cpu = sum(process.cpu_times()[:2])
    def tick():
        now = time.perf_counter()
        times.append(now)
        rss.append(process.memory_info().rss)
        if now-start >= seconds:
            root.quit()
        else:
            root.after(100,tick)
    root.after(100,tick)
    root.mainloop()
    elapsed = times[-1]-start
    results[name] = {"seconds":round(elapsed,1),"rss_peak_MiB":round(max(rss)/2**20,1),
                     "cpu_pct_one_core":round(100*(sum(process.cpu_times()[:2])-cpu)/elapsed,2),
                     "max_callback_delay_ms":round(max(b-a for a,b in zip(times,times[1:]))*1000-100,1)}

root.after(5000,root.quit)
root.mainloop()
measure("reposo",30)
app.workspace.tabs.select(6)
measure("rendimiento",30)
app.close()
with subprocess.Popen([sys._base_executable,"-B","-c","import time; a=bytearray(b'x')*(32*2**20); print(1,flush=True); time.sleep(15)"], stdout=subprocess.PIPE) as child:
    try:
        child.stdout.readline()
        proc = psutil.Process(child.pid)
        results["proceso_de_prueba_MiB"] = round(proc.memory_info().rss/2**20,1)
        results["cierre"] = ProcessManagerService.close_group([((proc.pid,proc.create_time()),"Proceso temporal")])
    finally:
        if child.poll() is None:
            child.terminate()
print(json.dumps(results,ensure_ascii=True,indent=2))
