import csv
import itertools
import queue
import time
import tkinter as tk
from collections import deque
from tkinter import filedialog, messagebox, ttk

from .sampling import SingleFlight
from . import action_help
from .appearance import TOKENS
from .design import FONT_SIZES, SPACE, font_spec
from .widgets import ACCENT, BG, BLUE, BORDER, CARD, MUTED, SIDE, TEXT, ScrollPage, card, fluent_select, label, tile

GIB = 2**30


def hint(widget, provider):
    popup = None
    def clear(*_):
        nonlocal popup
        if popup:
            popup.destroy()
            popup = None
    def show(event):
        nonlocal popup
        contents = provider(event)
        if not contents:
            clear()
            return
        if popup is None:
            popup = tk.Toplevel(widget)
            popup.overrideredirect(True)
            popup.note = tk.Label(popup, bg=CARD, fg=TEXT, padx=8, pady=5)
            popup.note.pack()
        popup.note.configure(text=contents)
        popup.geometry(f"+{event.x_root+12}+{event.y_root+18}")
    widget.bind("<Motion>",show,add="+")
    widget.bind("<Leave>",clear,add="+")
    widget.bind("<Unmap>",clear,add="+")


class Premium:
    def __init__(self, root, tabs, dashboard, processes):
        self.root, self.tabs = root, tabs
        self.dashboard,self.processes=dashboard,processes
        self.background = tk.BooleanVar(value=False)
        self.path_job = None
        self.path_key = self.requested_key = None
        self.path_value = ("","")
        self.details_at = 0
        for event in ("<Map>", "<Unmap>"):
            root.bind(event, self.visibility_changed, add="+")
        self.ready=False
        self.enabled={str(processes.frame)}
        self.jobs = []
        self.timer = None
        self.deadline = {}
        self.stages=queue.SimpleQueue()
        self.history = deque(maxlen=901)
        self.rows, self.flags = [], {}
        self.sort = ("ram", True)
        tabs.bind("<<NotebookTabChanged>>",self.changed,add="+")

    def visibility_changed(self, event):
        if event.widget is self.root and self.ready:
            self.wake()

    def enable(self,page):
        self.enabled.add(str(page.frame))
        self.changed()

    def button(self,parent,title,fn,locked=False):
        b=ttk.Button(parent,text=title,command=fn)
        b.pack(side="left",padx=2,pady=3)
        advice=getattr(parent,"advice",None)
        if advice:
            aliases={"CSV":"Exportar CSV","Pausar":"Pausar transferencia","Reanudar":"Reanudar transferencia",
                     "Restaurar":"Restaurar plan","Reducir prioridad CPU":"Prioridad de CPU","Prioridad normal":"Prioridad de CPU",
                     "Cerrar grupo (0)":"Cerrar grupo","Guardar perfil de juego":"Guardar perfil","Salud del disco":"Discos y fiabilidad"}
            topic=aliases.get(title,title)
            advice.bind(b,topic if topic in action_help.GUIDE else parent.default_topic)
        return b

    def changed(self,*_):
        active=self.tabs.select()
        if active not in self.enabled:
            if self.ready:
                self.wake()
            return
        if not self.ready:
            try:
                from .premium_services import AlertService, SystemMonitorService, ProcessManagerService, hardware, read_sensors

            except ImportError:
                if not getattr(self,"dependency_note",False):
                    self.dependency_note=True
                    for page in (self.dashboard,self.processes):
                        label(page.body,"Abre el portátil o inicia monitor.pyw con el Python de .venv.")
                return
            self.monitor=SystemMonitorService()
            self.manager=ProcessManagerService()
            self.alerts=AlertService()
            self.monitor_job=SingleFlight(self.monitor.sample)
            self.proc_job=SingleFlight(self.manager.sample)
            self.hw_job=SingleFlight(hardware)
            self.sensor_job = SingleFlight(read_sensors)
            self.jobs=[self.monitor_job,self.proc_job,self.hw_job,self.sensor_job]
            self.action=None
            self.window=60
            self.sensors=tk.BooleanVar()
            self.hw={}
            self.last_hw=0
            self.group = {}
            self.game_state = getattr(self.root,"_game_state",None)
            if self.game_state is None:
                self.game_state = self.root._game_state = {"priorities": {}, "power": False}
            self.game_priorities = self.game_state["priorities"]
            self.notice = tk.StringVar()
            self.ready=True
        if active==str(self.dashboard.frame) and not hasattr(self,"plot_frame"):
            self.build_dashboard()
            self.build_plots()
        if active == str(self.processes.frame) and not hasattr(self,"table"):
            self.build_processes()
        if active == str(self.session_page.frame) and not hasattr(self,"session_result"):
            self.build_session(self.session_page.body)
        if active == str(self.hardware_page.frame) and not hasattr(self,"gauge"):
            self.build_hardware()
        if active == str(self.game_page.frame) and not hasattr(self,"game_preview"):
            self.build_game()
        if hasattr(self,"game_preview_refresh"):
            self.game_preview_refresh()
        self.wake()

    def wake(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.tick()

    def build_dashboard(self):
        body=self.dashboard.body
        ttk.Checkbutton(body,text="Registrar rendimiento al minimizar",variable=self.background,command=self.wake).pack(anchor="w")
        label(body,"Actividad del sistema",size=FONT_SIZES["title"],bold=True)
        limits=tk.Frame(body,bg=BG)
        limits.pack(fill="x")
        limits.default_topic="Historial"
        limits.advice=action_help.Advice(body,"Historial")
        for seconds,title in ((60,"1 min"),(300,"5 min"),(900,"15 min")):
            self.button(limits,title,lambda s=seconds:setattr(self,"window",s),seconds==900)
        self.button(limits,"CSV",self.export,True)
        self.plot_frame=tk.Frame(body,bg=BG)
        self.plot_frame.pack(fill="x", pady=(10,0))

    def build_hardware(self):
        main,inner=card(self.hardware_page.body,"Equipo","Hardware y sensores")
        self.performance_panel = main
        main.pack(fill="x",pady=5)
        row=tk.Frame(inner,bg=CARD)
        row.pack(fill="x")
        self.gauge=tk.Canvas(row,width=124,height=124,bg=CARD,highlightthickness=0,takefocus=0)
        self.gauge.pack(side="left")
        self.gauge.create_oval(10,10,114,114,outline=BORDER,width=7)
        self.ring=self.gauge.create_arc(10,10,114,114,start=90,extent=0,style="arc",outline=ACCENT,width=7)
        self.percent=self.gauge.create_text(62,55,fill=TEXT,font=font_spec("title", bold=True, mono=True, root=self.root))
        self.gauge.create_text(62,78,text="RAM",fill=MUTED,font=font_spec("caption", root=self.root))
        self.metrics=tk.StringVar(value="Leyendo Windows…")
        label(row,variable=self.metrics)
        self.device=tk.StringVar()
        label(inner,variable=self.device,color=MUTED)
        self.sensor_label=tk.Label(inner,bg=CARD,fg=MUTED,text="Sensor no disponible",justify="left",anchor="w")
        hint(self.sensor_label,lambda _:"Sensores de Windows y OpenHardwareMonitor; temperatura de disco cuando esté disponible.")
        ttk.Checkbutton(inner,text="Temperaturas y sensores",variable=self.sensors,command=self.sensor_changed).pack(anchor="w")
        self.sensor_label.pack(fill="x")
        self.sensor_rows=tk.Frame(inner,bg=CARD)
        self.sensor_rows.pack(fill="x")
        self.disk_detail=tk.StringVar()
        self.disk_note=label(inner,variable=self.disk_detail,color=MUTED)
        self.disk_note.pack_forget()
        inner.default_topic="Discos y fiabilidad"
        inner.advice=action_help.Advice(inner,"Rendimiento y sensores")
        self.button(inner,"Salud del disco",self.show_disks)
        self.button(inner,"Consultar hardware",self.read_hardware)

    def build_game(self):
        from .session_tools import energy
        body = self.game_page.body
        label(body,"Qué hace",bold=True)
        label(body,"Guarda un perfil de programas y revisa cuáles están abiertos. En Procesos puedes reducir su prioridad. Puedes cerrar el grupo o reiniciar una aplicación individual. Alto rendimiento cambia el plan de energía hasta que lo restaures.")
        label(body,"Qué cambia",bold=True)
        table = ttk.Treeview(body,columns=("action","effect","permission","undo"),show="headings",height=5)
        for col,title,width in (("action","Acción",115),("effect","Efecto",230),("permission","Permiso",85),("undo","Cómo revertir",200)):
            table.heading(col,text=title)
            table.column(col,width=width,minwidth=60)
        for values in (
            ("Guardar perfil","Reemplaza la lista guardada","Usuario","Editar y guardar de nuevo"),
            ("Bajar prioridad","Cede CPU a otros programas","Usuario","Restaurar prioridad"),
            ("Cerrar grupo","Puede perder trabajo sin guardar","Usuario","El estado cerrado se pierde"),
            ("Reiniciar aplicación","Puede perder trabajo sin guardar","Usuario","El estado anterior se pierde"),
            ("Alto rendimiento","Puede consumir más batería","Según política","Restaurar el plan anterior")):
            table.insert("","end",values=values)
        scroll=ttk.Scrollbar(body,orient="horizontal",command=table.xview)
        table.configure(xscrollcommand=scroll.set)
        table.pack(fill="x")
        scroll.pack(fill="x")
        label(body,"Controles",bold=True)
        self.game_preview = tk.StringVar()
        self.game_choice = tk.StringVar(value="Cerrar grupo")
        choices=("Cerrar grupo","Bajar prioridad del grupo","Alto rendimiento")
        picker=ttk.Combobox(body,textvariable=self.game_choice,values=choices,state="readonly")
        picker.pack(anchor="w")
        def preview(*_):
            members=", ".join(f"{name} (PID {key[0]})" for key,name in self.group.items())
            target = "Plan de este equipo" if self.game_choice.get()==choices[2] else members or "Grupo vacío"
            self.game_preview.set(f"{self.game_choice.get()} · {target}\nCambios pendientes de restaurar en esta sesión: "
                                  f"{len(self.game_priorities)} prioridades · plan de energía: "
                                  + ("modificado" if self.game_state["power"] else "sin cambio registrado"))
        self.game_preview_refresh = preview
        picker.bind("<<ComboboxSelected>>",preview)
        preview()
        label(body,variable=self.game_preview)
        def apply():
            choice=self.game_choice.get()
            entries=tuple(self.group.items())
            if self.action:
                return
            if choice==choices[0]:
                self.run_group()
            elif choice==choices[1] and entries and action_help.confirm(self.root,"Prioridad de CPU",self.game_preview.get()):
                self.start_operation(lambda:self.game_priority(entries))
            elif choice==choices[2] and action_help.confirm(self.root,"Alto rendimiento",self.game_preview.get()):
                def activate():
                    result=energy()
                    if result.startswith("Alto rendimiento activo."):
                        self.game_state["power"]=True
                    return result
                self.start_operation(activate)
        def restore():
            if not self.action and (self.game_priorities or self.game_state["power"]) and action_help.confirm(self.root,"Restaurar sesión de juego",self.game_preview.get()):
                self.start_operation(self.restore_game)
        for title,fn in (("Editar selección en Procesos",lambda:self.tabs.select(1)),("Guardar perfil",self.save_game),
                         ("Cargar y revisar perfil",self.load_game),("Aplicar",apply),("Restaurar todo",restore)):
            ttk.Button(body,text=title,command=fn).pack(anchor="w")
        label(body,variable=self.notice)

    def game_priority(self,entries):
        import psutil
        results=[]
        for key,name in entries:
            try:
                proc,_=self.manager.checked_process(key)
                if proc.nice()==psutil.NORMAL_PRIORITY_CLASS:
                    self.manager.priority(key,False)
                    self.game_priorities[key]=name
                    results.append(f"{name}: prioridad reducida.")
                else:
                    results.append(f"{name}: se conserva su prioridad.")
            except (OSError,ValueError,RuntimeError,psutil.Error) as error:
                results.append(f"{name}: {error}")
        return "\n".join(results)

    def restore_game(self):
        import psutil
        from .session_tools import energy
        results=[]
        for key,name in tuple(self.game_priorities.items()):
            try:
                proc,_=self.manager.checked_process(key)
                if proc.nice()==psutil.BELOW_NORMAL_PRIORITY_CLASS:
                    self.manager.priority(key,True)
                del self.game_priorities[key]
                results.append(f"{name}: revisión completada.")
            except psutil.NoSuchProcess:
                del self.game_priorities[key]
                results.append(f"{name}: ya terminó.")
            except (OSError,ValueError,RuntimeError,psutil.Error) as error:
                results.append(f"{name}: {error}")
        if self.game_state["power"]:
            results.append(energy(True))
            self.game_state["power"]=False
        return "\n".join(results)

    def read_hardware(self):
        self.hw_job.request()
        self.wake()

    def build_session(self, parent):
        from .session_tools import pressure, disk_activity, energy, transfers
        label(parent,"Optimizar la sesión",size=FONT_SIZES["title"],bold=True)
        self.session_result = tk.StringVar(value="Elige una consulta o revisa un cambio antes de aplicarlo.")
        label(parent,variable=self.session_result,color=ACCENT)
        grid = tk.Frame(parent,bg=BG)
        grid.pack(fill="x")
        panels = []
        def section(title, subtitle):
            outer, tile_body = tile(grid, padx=SPACE["lg"], pady=SPACE["lg"])
            panels.append(outer)
            label(tile_body,title,size=FONT_SIZES["subtitle"],bold=True)
            label(tile_body,subtitle,size=FONT_SIZES["body"],color=MUTED)
            return tile_body
        def arrange(width):
            cols = 2 if width >= parent.winfo_fpixels("490p") else 1
            if getattr(grid,"columns",None) == cols:
                return
            grid.columns = cols
            for i in range(2):
                grid.columnconfigure(i,weight=int(i<cols),uniform="session" if i<cols else "")
            for i,panel in enumerate(panels):
                panel.grid(row=i//cols,column=i%cols,sticky="nsew",padx=4,pady=4)
        def actions(panel,topic):
            row = tk.Frame(panel,bg=CARD)
            row.default_topic=topic
            row.advice=action_help.Advice(panel,row.default_topic)
            row.pack(fill="x")
            return row
        def action(panel,title,fn):
            return self.button(panel,title,fn)
        disk = section("Memoria y disco","Investiga los tirones durante una carga de trabajo.")
        row = actions(disk,"Paginación")
        action(row,"Paginación",lambda:self.session_tool(pressure,""))
        action(row,"Actividad de disco",lambda:self.session_tool(disk_activity,""))
        power = section("Energía","Cambia el plan de Windows durante la sesión.")
        row = actions(power,"Alto rendimiento")
        action(row,"Alto rendimiento",lambda:self.session_tool(energy,"Puede aumentar el consumo y la temperatura. ¿Activar alto rendimiento?","Alto rendimiento"))
        action(row,"Restaurar",lambda:self.session_tool(lambda:energy(True),"¿Restaurar el plan anterior?","Restaurar plan"))
        bits = section("Transferencias","Gestiona las descargas BITS de tu cuenta.")
        self.transfer_entries = {}
        self.transfer_box = fluent_select(bits, ("",), width=240)
        self.transfer_box.set("")
        self.transfer_box.pack(fill="x",pady=(0,SPACE["xs"]))
        row = actions(bits,"Descargas en segundo plano")
        action(row,"Consultar",lambda:self.session_tool(transfers,""))
        action(row,"Pausar",lambda:self.change_transfer(False))
        action(row,"Reanudar",lambda:self.change_transfer(True))
        daily = section("Tareas diarias","Elige qué tarea mover a otra hora.")
        self.daily_entries = {}
        self.daily_name = tk.StringVar()
        self.daily_time = tk.StringVar(value="19:00")
        self.daily_box = fluent_select(daily, ("",), variable=self.daily_name, width=240)
        self.daily_box.pack(fill="x",pady=(0,SPACE["xs"]))
        row = actions(daily,"Tareas programadas")
        action(row,"Consultar",self.list_daily)
        ttk.Entry(row,textvariable=self.daily_time,width=6).pack(side="left",padx=4)
        action(row,"Cambiar hora",self.move_daily)
        startup = section("Retraso al iniciar sesión","Elige una tarea de tu cuenta y cuándo podrá arrancar.")
        self.logons = {}
        self.logon_box = ttk.Combobox(startup,state="readonly")
        self.logon_box.pack(fill="x")
        self.delay_choice = tk.StringVar(value="15")
        label(startup,"Minutos después de iniciar sesión")
        ttk.Combobox(startup,state="readonly",values=(0,5,15,30,60),textvariable=self.delay_choice).pack(fill="x")
        row = actions(startup,"Tareas programadas")
        action(row,"Consultar tareas",lambda:self.session_tool(self.logon_tasks,""))
        self.delay_apply = action(row,"Programar inicio",self.apply_delay)
        self.delay_apply.state(["disabled"])
        arrange(1)
        grid.bind("<Configure>",lambda event:arrange(event.width))

    @staticmethod
    def logon_tasks():
        from .startup_sources import tasks
        result = tasks()
        return {"logons":[row for row in result["rows"] if row.get("canDelay")],
                "partial":result.get("partial",False)}

    def apply_delay(self):
        from .startup_sources import tasks
        entry = self.logons.get(self.logon_box.get())
        if not entry:
            return
        minutes = int(self.delay_choice.get())
        def change():
            tasks(dict(path=entry["path"],signature=entry["signature"],enabled=entry["enabled"],minutes=minutes))
            result = self.logon_tasks()
            result["message"] = f"{entry['name']}: retraso aplicado de {minutes} min."
            return result
        self.session_tool(change,f"{entry['path']} · retraso actual: {entry['delay'] or '0 min'}. ¿Programar {minutes} minutos después de iniciar sesión?","Programar inicio")

    def change_transfer(self, resume):
        from .session_tools import transfers
        job = self.transfer_entries.get(self.transfer_box.get())
        if job:
            self.session_tool(lambda:transfers(job["id"],resume),
                              f"¿{'Reanudar' if resume else 'Pausar'} {job['name']}?", "Reanudar transferencia" if resume else "Pausar transferencia")

    def list_daily(self):
        from .startup_sources import tasks
        self.session_tool(lambda:tasks(daily=True), "")

    def move_daily(self):
        import re
        from .startup_sources import tasks
        entry = self.daily_entries.get(self.daily_name.get())
        hour = self.daily_time.get().strip()
        if not entry or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", hour):
            self.session_result.set("Selecciona una tarea y escribe la hora en formato HH:MM.")
            return
        def change():
            tasks(dict(path=entry["path"], signature=entry["signature"], enabled=entry["enabled"], time=hour), daily=True)
            result = tasks(daily=True)
            result["message"] = f"Hora verificada: {hour}."
            return result
        self.session_tool(change, f"{entry['path']} se ejecuta a las {entry['time']}. ¿Cambiar a las {hour}?", "Cambiar hora")

    def session_tool(self, fn, confirm, topic=None):
        if self.action or (confirm and not action_help.confirm(self.root,topic,confirm)):
            return
        self.session_result.set("Consultando Windows…")
        self.session_action = True
        self.start_operation(fn)

    def sensor_changed(self):
        self.paint_hw()
        self.wake()

    def show_disks(self):
        if not self.sensors.get():
            self.sensors.set(True)
            self.sensor_changed()
        drives=self.hw.get("drives") or []
        lines=[]
        for d in drives:
            wear=d.get("wear")
            life=f"{100-wear}/100 de vida útil estimada" if type(wear) is int and 0<=wear<=100 else "Desgaste sin lectura"
            lines.append(f"{d['name']} · {d['health']} · {life}")
        self.disk_detail.set("\n".join(lines) or "Sensor de disco no disponible.")
        self.disk_note.pack(fill="x")

    def build_plots(self):
        self.plots=[]
        self.plot_values = []
        for i,(title,color) in enumerate((("Procesador",ACCENT),("Memoria",BLUE),
                                          ("Lectura de disco",TOKENS["chart_disk_read"]),("Escritura de disco",TOKENS["chart_disk_write"]))):
            outer_tile, tile_body = tile(self.plot_frame, padx=SPACE["lg"], pady=SPACE["md"])
            outer_tile.grid(row=i//2,column=i%2,sticky="nsew",padx=SPACE["xs"],pady=SPACE["xs"])
            self.plot_frame.columnconfigure(i%2,weight=1,uniform="plot")
            label(tile_body,title,color=MUTED,bold=True)
            value = tk.StringVar(value="—")
            self.plot_values.append(value)
            label(tile_body,variable=value,size=FONT_SIZES["display"],bold=True)
            chart = tk.Canvas(tile_body,width=100,height=80,bg=CARD,highlightthickness=0,takefocus=0)
            chart.pack(fill="x")
            for y in (15,45,75):
                chart.create_line(0,y,3000,y,fill=BORDER,dash=(2,6))
            trace=chart.create_line(4,76,4,76,fill=color,width=2)
            self.plots.append((chart,trace))

    def draw_plots(self,end):
        rows=list(itertools.takewhile(lambda r:r[0]>=end-self.window, reversed(self.history)))
        rows.reverse()
        for i,(chart,trace) in enumerate(self.plots,1):
            latest = rows[-1][i] if rows else None
            self.plot_values[i-1].set("—" if latest is None else (f"{latest:.1f} %" if i<3 else f"{latest:.2f} MB/s"))
            width=max(8,chart.winfo_width()-8)
            ceiling=100 if i<3 else max(1,max((r[i] or 0 for r in rows),default=1))
            coords=[]
            for row in rows:
                if row[i] is not None:
                    coords.extend((4+width*(1+(row[0]-end)/self.window),76-50*row[i]/ceiling))
            chart.coords(trace,*(coords if len(coords)>=4 else (4,76,4,76)))

    def export(self):
        if not self.history:
            return
        path=filedialog.asksaveasfilename(parent=self.root,defaultextension=".csv",filetypes=[("CSV","*.csv")])
        if path:
            try:
                with open(path,"w",encoding="utf-8-sig",newline="") as out:
                    w=csv.writer(out)
                    w.writerow(("epoch","CPU %","RAM %","Lectura MB/s","Escritura MB/s"))
                    w.writerows(x for x in self.history if x[0]>=self.history[-1][0]-self.window)
            except OSError as e:
                messagebox.showerror("Exportación",str(e),parent=self.root)

    def paint(self,s):
        self.history.append(tuple(s[k] for k in ("t","cpu","ram","read","write")))
        if not self.root.winfo_viewable():
            return
        section = self.tabs.select()
        if section == str(self.dashboard.frame):
            self.draw_plots(s["t"])
            return
        if section != str(self.hardware_page.frame) or s["disk"] is None:
            return
        m,d=s["mem"],s["disk"]
        self.gauge.itemconfigure(self.ring,extent=-min(359.99,s["ram"]*3.6))
        self.gauge.itemconfigure(self.percent,text=f"{s['ram']:.0f}%")
        cores=" · ".join("—" if c is None else f"{c:.0f}" for c in s["cores"])
        freq=f"{s['freq'].current:.0f} MHz informados" if s["freq"] else "Frecuencia no disponible"
        self.metrics.set(f"RAM usada {(m.total_bytes-m.available_bytes)/GIB:.2f} GiB · disponible {m.available_bytes/GIB:.2f} GiB\n"
                         f"Compromiso {m.committed_bytes/GIB:.1f} / {m.commit_limit_bytes/GIB:.1f} GiB\n"
                         f"Disco de Windows {d.free/GIB:.1f} GiB libres de {d.total/GIB:.1f} GiB\n"
                         f"{freq} · {len(s['cores'])} lógicos\nUso por núcleo (%)  {cores}")


    def paint_hw(self):
        h=self.hw
        dimms=h.get("dimms") or []
        gpu=", ".join(h.get("gpu") or []) or "No disponible"
        memory=", ".join(f"{ {26:'DDR4',34:'DDR5'}.get(d.get('SMBIOSMemoryType'),'Tipo sin identificar')} {d.get('ConfiguredClockSpeed') or '—'} MT/s" for d in dimms)
        sensors=h.get("sensors") or []
        gpu_stats=[f"{x['Name']} {x['Value']:.1f}" for x in sensors if 'gpu' in x.get('Identifier','').lower() and x.get('Value') is not None and x['SensorType'] in ('Load','SmallData','Data')]
        gpu_stats.extend(f"{g['name']} · {g['load']} % · VRAM {g['used']}/{g['total']} MiB · {g['temp']} °C"
                         for g in h.get("nv",[]) if g.get("name"))
        self.device.set(f"{h.get('cpu') or 'CPU'} · Nominal informada {h.get('nominal') or '—'} MHz · Máxima WMI {h.get('base') or '—'} MHz · Boost: sin confirmar\nGPU · {gpu} · "+(", ".join(gpu_stats) or "Sensor no disponible")+"\nRAM · "+(memory or "Sin inventario")+f" · ranuras {len(dimms) if dimms else '—'}/{h.get('slots') or '—'}")
        temps=[(x["Name"],x["Value"]) for x in sensors if x.get("SensorType")=="Temperature" and isinstance(x.get("Value"),(float,int))]
        drives=h.get("drives") or []
        temps.extend((d["name"],d["temp"]) for d in drives if isinstance(d.get("temp"),(float,int)) and d["temp"]>0)
        for widget in self.sensor_rows.winfo_children():
            widget.destroy()
        self.sensor_label.configure(text="Sensor no disponible" if self.sensors.get() and not temps else "")
        if self.sensors.get():
            for name,t in temps:
                tag = "✕ [Alto]" if t>=80 else "▲ [Moderado]" if t>=60 else "✓ [Normal]"
                color = TOKENS["status_error"] if t>=80 else TOKENS["status_warn"] if t>=60 else TOKENS["status_ok"]
                tk.Label(self.sensor_rows,text=f"{tag} {name} · {t:.0f} °C",bg=CARD,
                         fg=color,font=font_spec("body", root=self.root)).pack(anchor="w")
            extra=" · ".join(f"{d['name']}: {d['health']}" +
                  (f" · vida útil restante estimada {100-d['wear']}/100" if isinstance(d.get("wear"),int) and 0<=d["wear"]<=100 else "")
                  for d in drives)
            self.sensor_label.configure(text=self.sensor_label.cget("text")+"\n"+extra)

    def build_processes(self):
        body = self.processes.body
        highlights = tk.Frame(body, bg=BG)
        highlights.pack(fill="x", pady=(2, 10))
        self.leaders = {}
        for index, (field, title, color) in enumerate((("ram", "Mayor uso de memoria", ACCENT),
                                                       ("cpu", "Mayor uso de CPU", BLUE))):
            highlights.columnconfigure(index, weight=1, uniform="leaders")
            panel = inner = tk.Frame(highlights, bg=CARD, padx=SPACE["md"], pady=SPACE["sm"])
            panel.grid(row=0, column=index, sticky="nsew", padx=(0, SPACE["xs"]) if index == 0 else (SPACE["xs"], 0))
            tk.Frame(inner, height=2, bg=color).pack(fill="x", pady=(0, SPACE["xs"]))
            label(inner, title, size=FONT_SIZES["caption"], color=MUTED)
            amount = tk.StringVar(value="—")
            name = tk.StringVar(value="Esperando lectura")
            self.leaders[field] = (amount, name)
            label(inner, variable=amount, size=FONT_SIZES["title"], bold=True)
            label(inner, variable=name, size=FONT_SIZES["caption"], color=MUTED)

        toolbar = tk.Frame(body, bg=BG)
        toolbar.pack(fill="x", pady=(0, 8))
        self.query = tk.StringVar()
        tk.Label(toolbar, text="Buscar", bg=BG, fg=MUTED).pack(side="left", padx=(0, 6))
        self.high_only = tk.BooleanVar()
        ttk.Checkbutton(toolbar, text="Alto consumo", variable=self.high_only,
                        command=self.render).pack(side="right")
        ttk.Entry(toolbar, width=8, textvariable=self.query).pack(side="left", fill="x", expand=True)
        pane = tk.Frame(body, bg=BORDER, padx=1, pady=1)
        pane.pack(fill="x")
        cols = ("name", "ram", "cpu", "pid")
        self.table = ttk.Treeview(pane, columns=cols, show="headings", height=10, selectmode="browse")
        scrollbar = ttk.Scrollbar(pane, orient="vertical", command=self.table.yview)
        scrollbar.pack(side="right", fill="y")
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.pack(fill="x", expand=True)
        for col, title, width in zip(cols, ("Programa", "RAM (MiB)", "CPU %", "PID"), (245, 96, 68, 60)):
            self.table.heading(col, text=title, anchor="w" if col in ("name","status") else "e")
            self.table.column(col, width=width, minwidth=45, anchor="w" if col in ("name","status") else "e")
            if col in ("ram","cpu"):
                self.table.heading(col, command=lambda k=col:self.sort_by(k))
        def resize(event):
            columns = cols if event.width >= self.root.winfo_fpixels("380p") else cols[:3]
            if tuple(self.table["displaycolumns"]) != columns:
                self.table.configure(displaycolumns=columns)
        self.table.bind("<Configure>", resize)
        self.table.tag_configure("stripe", background=TOKENS["card_alt"])
        self.table.tag_configure("alert", foreground=TOKENS["status_warn"])
        self.mapping = {}
        self.displayed = {}
        self.query.trace_add("write", lambda *_:self.render())
        self.tally = tk.StringVar(value="Consultando procesos…")
        count_label=label(body, variable=self.tally, color=MUTED, size=FONT_SIZES["caption"])
        count_label.pack(before=pane, fill="x")
        self.selection_note = tk.StringVar(value="Selecciona un proceso para administrarlo.")
        selected_body = tk.Frame(body,bg=CARD,highlightthickness=1,highlightbackground=BORDER,
                                 padx=SPACE["lg"],pady=SPACE["md"])
        self.selected_body = selected_body
        label(selected_body,"Proceso seleccionado",bold=True)
        label(selected_body, variable=self.selection_note, size=FONT_SIZES["body"])
        help_area = tk.Frame(selected_body, bg=CARD)
        guidance = action_help.Advice(help_area, "Procesos")
        label(selected_body, "Aplicación", bold=True)
        actions = tk.Frame(selected_body, bg=CARD)
        actions.advice, actions.default_topic=guidance,"Procesos"
        actions.pack(fill="x")
        self.proc_buttons = [self.button(actions, title, lambda r=restart:self.action_start(r))
                             for title,restart in (("Detener", False), ("Reiniciar", True))]
        label(selected_body, "Prioridad del procesador", bold=True)
        priority = tk.Frame(selected_body, bg=CARD)
        priority.advice, priority.default_topic=guidance,"Procesos y perfil de juego"
        priority.pack(fill="x")
        for title, normal in (("Reducir prioridad CPU", False), ("Prioridad normal", True)):
            self.proc_buttons.append(self.button(priority, title, lambda n=normal:self.set_priority(n)))
        label(selected_body, "Grupo de procesos", bold=True)
        group = tk.Frame(selected_body, bg=CARD)
        group.advice, group.default_topic=guidance,"Procesos y perfil de juego"
        group.pack(fill="x")
        self.proc_buttons.append(self.button(group, "Añadir al grupo", self.add_to_group))
        self.group_run = self.button(group, "Cerrar grupo (0)", self.run_group)
        self.group_run.state(["disabled"])
        self.button(group, "Vaciar selección", self.clear_group)
        for row in (actions, priority, group):
            self.layout_process_actions(row)
        help_area.pack(fill="x", pady=(8, 0))
        self.table.bind("<<TreeviewSelect>>", self.selected_process)
        self.selected_process()
        label(body, variable=self.notice, color=BLUE)
        self.alert_text = tk.StringVar()
        label(body, variable=self.alert_text, color=TOKENS["status_warn"])

    @staticmethod
    def layout_process_actions(row):
        buttons = row.winfo_children()
        for button in buttons:
            button.pack_forget()
        columns = 0

        def arrange(event):
            nonlocal columns
            minimum = max(button.winfo_reqwidth() for button in buttons) + 8
            count = max(1, min(len(buttons), event.width // minimum))
            if count == columns:
                return
            for index in range(max(count, columns)):
                row.columnconfigure(index, weight=int(index < count),
                                    uniform="action" if index < count else "")
            columns = count
            for index, button in enumerate(buttons):
                button.grid(row=index // count, column=index % count,
                            sticky="ew", padx=3, pady=3)
        row.bind("<Configure>", arrange, add="+")
        # Give the empty row an initial height so Tk can lay it out.
        row.configure(height=max(button.winfo_reqheight() for button in buttons))

    def selected_process(self, *_):
        selection = self.table.selection()
        row = self.mapping.get(selection[0]) if selection else None
        if bool(row) != bool(self.selected_body.winfo_manager()):
            if row:
                self.selected_body.pack(fill="x", pady=(SPACE["md"], SPACE["xs"]))
            else:
                self.selected_body.pack_forget()
        for button in self.proc_buttons:
            if bool(row) == button.instate(["disabled"]):
                button.state(["!disabled"] if row else ["disabled"])
        key = row["key"] if row else None
        if key and self.path_job is None and self.tabs.select() == str(self.processes.frame) and (self.path_key != key or time.monotonic()-self.details_at >= 5):
            self.requested_key = key
            self.path_job = SingleFlight(lambda: self.manager.details(key))
            self.path_job.request()
        note = "Selecciona un proceso para administrarlo."
        if row:
            note = f"{row['name']}  ·  PID {key[0]}"
            if self.path_key == key:
                path,status = self.path_value
                state = {"running":"Activo","stopped":"Suspendido","sleeping":"En espera"}.get(status,status or "Estado sin acceso")
                note += f"  ·  {state}\n{path or 'Ruta sin acceso'}"
            else:
                note += "  ·  Consultando detalles…"
        if self.selection_note.get() != note:
            self.selection_note.set(note)

    def sort_by(self, key):
        if key not in ("ram", "cpu"):
            return
        current, descending = self.sort
        self.sort = (key, not descending if key == current else True)
        if len(self.rows) > 250:
            self.render()
            self.table.yview_moveto(0)
            return
        ordered = self.ordered_ids()
        self.table.set_children("", *ordered)
        self.table.yview_moveto(0)
        self.update_tally()

    def ordered_ids(self):
        key, descending = self.sort
        unknown = float("-inf") if descending else float("inf")
        def value(iid):
            reading = self.mapping[iid][key]
            return unknown if reading is None else reading
        return sorted(self.mapping, key=value, reverse=descending)

    def update_tally(self):
        key, descending = self.sort
        metric = "memoria" if key == "ram" else "CPU"
        direction = "mayor a menor" if descending else "menor a mayor"
        self.tally.set(f"{len(self.mapping)} de {len(self.rows)} procesos · {metric} de {direction}")

    def render(self):
        previous=self.mapping
        self.mapping={}
        alerts=[]
        query=self.query.get().strip().casefold()
        high=self.high_only.get()
        rows = self.rows
        if len(rows) > 250:
            key, descending = self.sort
            missing = float("-inf") if descending else float("inf")
            rows = sorted(rows,key=lambda row: row[key] if row[key] is not None else missing,reverse=descending)
        for r in rows:
            flag=self.flags.get(r["key"])
            if flag:
                alerts.append(f"▲ {self.sample_clock} · {r['name']} · {flag}")
            if query not in r["name"].casefold() or (high and (r['ram'] or 0)<=100*2**20 and (r['cpu'] or 0)<=10):
                continue
            if len(self.mapping) >= 250:
                break
            iid=str(r["key"])
            self.mapping[iid]=r
            values=(r["name"], "—" if r["ram"] is None else f"{r['ram']/2**20:.1f}",
                    "—" if r["cpu"] is None else f"{r['cpu']:.1f}", r["key"][0])
            tags = (("stripe",) if r["key"][0] // 4 % 2 == 0 else ()) + (("alert",) if flag else ())
            appearance=(values,tags)
            if iid not in previous:
                self.table.insert("","end",iid=iid,values=values,tags=tags)
            elif self.displayed.get(iid)!=appearance:
                self.table.item(iid,values=values,tags=tags)
            self.displayed[iid]=appearance
        for iid in previous.keys()-self.mapping.keys():
            self.table.delete(iid)
            self.displayed.pop(iid,None)
        ordered = self.ordered_ids()
        if tuple(ordered)!=self.table.get_children():
            self.table.set_children("",*ordered)
        self.update_tally()
        self.selected_process()
        self.alert_text.set("\n".join(alerts))

    def save_game(self):
        from .session_tools import save_profile
        if self.action or not self.group:
            return
        entries = tuple(self.group.items())
        if action_help.confirm(self.root,"Guardar perfil", "¿Guardar esta selección como tu perfil de juego?"):
            self.start_operation(lambda:save_profile(entries))

    def load_game(self):
        if self.action:
            return
        from .session_tools import profile_instances
        self.start_operation(profile_instances)

    def selected_row(self):
        ids = self.table.selection()
        return self.mapping.get(ids[0]) if ids else None

    def start_operation(self, fn):
        self.target = None
        if not getattr(self, "session_action", False):
            self.notice.set("Aplicando cambio…")
        self.action = SingleFlight(fn, finish_on_exit=True)
        self.action.request()
        self.wake()

    def set_priority(self, normal):
        row = self.selected_row()
        if self.action or not row:
            return
        name = row["name"]
        effect = "competirá con prioridad normal" if normal else "cederá CPU cuando otras aplicaciones la necesiten"
        if action_help.confirm(self.root,"Prioridad de CPU", f"{name} {effect}. ¿Aplicar a esta instancia?"):
            self.start_operation(lambda:self.manager.priority(row["key"], normal))

    def add_to_group(self):
        row = self.selected_row()
        if row and not self.action:
            self.group[row["key"]] = row["name"]
            self.group_run.configure(text=f"Cerrar grupo ({len(self.group)})")
            self.group_run.state(["!disabled"])
            self.notice.set("Seleccionados: " + ", ".join(self.group.values()))

    def clear_group(self):
        self.group.clear()
        if hasattr(self,"group_run"):
            self.group_run.configure(text="Cerrar grupo (0)")
            self.group_run.state(["disabled"])

    def run_group(self):
        if self.action or not self.group:
            return
        entries = tuple(self.group.items())
        names = "\n".join(f"{name} (PID {key[0]})" for key, name in entries)
        if action_help.confirm(self.root,"Cerrar grupo", f"{names}\n\nSe puede perder trabajo sin guardar. ¿Cerrar estos procesos?"):
            self.clear_group()
            self.start_operation(lambda:self.manager.close_group(entries))

    def action_start(self,restart,force=False,target=None):
        if self.action:
            return
        selected=self.table.selection()
        r=target or (self.mapping.get(selected[0]) if selected else None)
        if not r:
            self.notice.set("Selecciona una aplicación.")
            return
        verb="Reintentar el cierre" if force else "Reiniciar" if restart else "Detener"
        if not action_help.confirm(self.root,"Reiniciar" if restart else "Detener",f"{verb} {r['name']} (PID {r['key'][0]})? Se puede perder trabajo sin guardar."
            +(" Se abrirá una instancia nueva sin sus argumentos originales." if restart else "")):
            return
        self.target=(restart,force,r)
        self.notice.set("Deteniendo…")
        self.action=SingleFlight(lambda:self.manager.act(r["key"],restart,force,self.stages.put),finish_on_exit=True)
        self.action.request()
        self.wake()

    def tick(self):
        self.timer=None
        active=self.tabs.select()
        now=time.monotonic()
        visible = bool(self.root.winfo_viewable())
        recording = self.background.get()
        hardware_visible = visible and active == str(self.hardware_page.frame)
        self.monitor.details = hardware_visible
        if self.path_job:
            reply = self.path_job.take()
            if reply:
                self.path_key, self.path_value = self.requested_key, reply[0] or ("","")
                self.details_at = now
                self.path_job.close()
                self.path_job = None
                self.selected_process()
        deadlines = []
        for job,page,period,show in ((self.monitor_job,self.dashboard,1,self.paint),(self.hw_job,self.dashboard,float("inf"),self.hardware_result),
                                     (self.sensor_job,self.dashboard,30,self.hardware_result),
                                     (self.proc_job,self.processes,2,self.process_result)):
            reply=job.take()
            live = visible and active == str(self.dashboard.frame)
            eligible = ((job is self.proc_job and visible and active == str(self.processes.frame))
                        or (job is self.monitor_job and (live or recording or hardware_visible))
                        or (job is self.sensor_job and hardware_visible and self.sensors.get()))
            if reply and (eligible or job is self.hw_job and hardware_visible):
                data,error=reply
                if not error:
                    show(data)
                elif job is self.proc_job:
                    self.notice.set("No se pudieron consultar los procesos.")
                elif hardware_visible:
                    self.device.set("Lectura no disponible.")
            if eligible:
                if now >= self.deadline.get(job, 0) and job.request():
                    self.deadline[job] = now + period
                if not job.busy and self.deadline.get(job, float("inf")) != float("inf"):
                    deadlines.append(self.deadline[job])
        if self.action:
            while not self.stages.empty():
                self.notice.set(self.stages.get())
            reply=self.action.take()
            if reply:
                data,error=reply
                self.action.close()
                self.action=None
                if getattr(self, 'session_action', False):
                    self.session_action = False
                    if not error and isinstance(data,dict) and "logons" in data:
                        self.logons = {entry["path"]:entry for entry in data["logons"]}
                        self.logon_box.configure(values=tuple(self.logons))
                        self.logon_box.set(next(iter(self.logons),""))
                        self.delay_apply.state(["!disabled"] if self.logons else ["disabled"])
                        data = data.get("message",f"{len(self.logons)} tareas compatibles con retraso.") + (" Lectura parcial." if data.get("partial") else "")
                    if not error and isinstance(data,dict) and "transfers" in data:
                        self.transfer_entries = {f"{j['name']} · {j['state']} · {j['id']}":j for j in data["transfers"]}
                        self.transfer_box.configure(values=tuple(self.transfer_entries))
                        self.transfer_box.set(next(iter(self.transfer_entries),""))
                        data = f"{len(self.transfer_entries)} transferencias BITS de tu cuenta."
                    if not error and isinstance(data,dict):
                        self.daily_entries = {f"{r['time']} · {r['path']}":r for r in data['rows']}
                        self.daily_box.configure(values=tuple(self.daily_entries))
                        self.daily_name.set(next(iter(self.daily_entries),""))
                        data = data.get("message", f"{len(self.daily_entries)} tareas diarias compatibles.") + (" Lectura parcial." if data.get("partial") else "")
                    self.session_result.set(error or data)
                    self.wake()
                    return
                if not error and isinstance(data, dict):
                    self.clear_group()
                    self.group.update(data)
                    if data and hasattr(self,"group_run"):
                        self.group_run.state(["!disabled"])
                        self.group_run.configure(text=f"Cerrar grupo ({len(data)})")
                    data = "Perfil: " + (", ".join(self.group.values()) or "sin coincidencias activas.")
                if hasattr(self,"game_preview_refresh"):
                    self.game_preview_refresh()
                self.notice.set(error or data)
                if self.target and error and error.startswith("TimeoutExpired:"):
                    restart, force, row = self.target
                    if not force:
                        self.action_start(restart, True, row)
        if self.path_job or self.action or any(job.busy for job in self.jobs):
            deadlines.append(time.monotonic() + .1)
        if deadlines:
            delay = max(1, round((min(deadlines) - time.monotonic()) * 1000))
            self.timer = self.root.after(delay, self.tick)

    def process_result(self,data):
        self.rows=data
        for field, (amount, name) in self.leaders.items():
            peak = max((r for r in data if r["key"][0] != 0 and r[field] is not None),
                       key=lambda r:r[field], default=None)
            if peak is None or (field == "cpu" and peak[field] == 0):
                amount.set("—" if peak is None else "0.0 %")
                name.set("Sin lectura" if peak is None else "Sin actividad medida")
            else:
                amount.set(f"{peak[field]/2**20:.0f} MiB" if field == "ram" else f"{peak[field]:.1f} %")
                name.set(peak["name"])
        self.sample_clock=time.strftime("%H:%M:%S")
        self.flags=self.alerts.update(time.monotonic(),data)
        self.render()

    def hardware_result(self,data):
        self.hw.update(data)
        if self.tabs.select() != str(self.hardware_page.frame) or not hasattr(self,"gauge"):
            return
        self.paint_hw()
        if self.disk_note.winfo_manager() and self.sensors.get():
            self.show_disks()

    def close(self):
        self.ready = False
        if self.timer is not None:
            self.root.after_cancel(self.timer)
        if self.path_job:
            self.path_job.close()
        for j in self.jobs:
            j.close()

