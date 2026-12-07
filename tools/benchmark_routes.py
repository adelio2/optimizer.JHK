import time,json,sys
t=time.perf_counter()
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from optimizer_jhk.ui import Application,create_root
import psutil
r=create_root()
errors=[]
r.report_callback_exception=lambda kind,value,tb:errors.append(str(value))
a=Application(r)
r.update()
out={"startup_ms":round((time.perf_counter()-t)*1000),"open_ms":{}}
p=psutil.Process()
def measure(name):
    start=time.perf_counter()
    cpu=sum(p.cpu_times()[:2])
    ram=[]
    while time.perf_counter()-start<6:
        r.update()
        ram.append(p.memory_info().rss/2**20)
        time.sleep(.025)
    out[name]={"mean_rss_MiB":round(sum(ram)/len(ram),2),"cpu_pct_one_core":round(100*(sum(p.cpu_times()[:2])-cpu)/(time.perf_counter()-start),2)}
def visit(book,i):
    start=time.perf_counter()
    name=book.tab(i,"text")
    book.select(i)
    r.update()
    out["open_ms"][name]=round((time.perf_counter()-start)*1000,1)
measure("idle")
tabs=a.workspace.tabs
for i in [6,0,1,2,3,4,5,*range(7,len(tabs.tabs()))]:
    visit(tabs,i)
    if i==6:
        measure("performance")
        if hasattr(a.performance,"book"):
            for j in range(len(a.performance.book.tabs())): visit(a.performance.book,j)
from pathlib import Path
assert not errors, errors
Path(sys.argv[1]).write_text(json.dumps(out,indent=2),"utf-8")
print(out,flush=True)
r.destroy()