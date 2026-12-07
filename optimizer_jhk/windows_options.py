"""Opciones de la cuenta actual y consultas del sistema."""
import base64
import json
import os
import subprocess
import sys
import winreg
from pathlib import Path
from .maintenance import system_dir
from .premium_services import product_data, query_hardware

EFFECTS = (
    (r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize","EnableTransparency",winreg.REG_DWORD,0),
    (r"Control Panel\Desktop\WindowMetrics","MinAnimate",winreg.REG_SZ,"0"),
)


def effects(restore=False):
    saved=product_data()/"visual-effects.json"
    def read(key,name):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key) as k:
                value,kind=winreg.QueryValueEx(k,name)
                return [value,kind]
        except FileNotFoundError:
            return None
    if not restore:
        current=[read(key,name) for key,name,_,_ in EFFECTS]
        if any(v is not None and v[1]!=spec[2] for v,spec in zip(current,EFFECTS)):
            raise ValueError("Tipo de registro inesperado.")
        with saved.open("x",encoding="utf-8") as out:
            json.dump(current,out)
    else:
        if not saved.exists():
            return "Sin copia de efectos anterior."
        current=json.loads(saved.read_text(encoding="utf-8"))
        if len(current)!=len(EFFECTS):
            raise ValueError("Copia incompleta.")
    for i,(key,name,kind,target) in enumerate(EFFECTS):
        desired=current[i] if restore else [target,kind]
        actual=read(key,name)
        if actual==desired:
            continue
        if actual!=( [target,kind] if restore else current[i]):
            raise ValueError("Otra aplicación cambió los efectos. Se conservó la copia anterior.")
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,key,0,winreg.KEY_SET_VALUE) as k:
            if desired is None:
                winreg.DeleteValue(k,name)
            else:
                winreg.SetValueEx(k,name,0,desired[1],desired[0])
        if read(key,name)!=desired:
            raise OSError("Windows no confirmó el cambio.")
    if restore:
        saved.unlink()
    return "Efectos restaurados." if restore else "Efectos reducidos. Algunos cambios se aplican al volver a iniciar sesión."


def installed():
    rows=set()
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_32KEY,winreg.KEY_WOW64_64KEY):
            try:
                key=winreg.OpenKey(hive,r"Software\Microsoft\Windows\CurrentVersion\Uninstall",0,winreg.KEY_READ|view)
            except OSError:
                continue
            with key:
                for i in range(winreg.QueryInfoKey(key)[0]):
                    try:
                        with winreg.OpenKey(key,winreg.EnumKey(key,i)) as app:
                            title=winreg.QueryValueEx(app,"DisplayName")[0]
                            try:
                                size=winreg.QueryValueEx(app,"EstimatedSize")[0]
                            except OSError:
                                size=None
                            rows.add((size if type(size)==int else -1,str(title)))
                    except OSError:
                        continue
    return "\n".join(f"{size/1024:.1f} MiB · {name}" if size>=0 else f"Tamaño sin informar · {name}"
                     for size,name in sorted(rows,key=lambda r:(-r[0],r[1].lower()))) or "Sin registros accesibles."


def uninstall_settings():
    os.startfile("ms-settings:appsfeatures")
    return "Selecciona la aplicación en Configuración de Windows."


def disks():
    data=query_hardware(r"""
    $rows=@(Get-PhysicalDisk -ErrorAction Stop | ForEach-Object {
      $stats=$_ | Get-StorageReliabilityCounter -ErrorAction SilentlyContinue
      @{name=$_.FriendlyName;type=[string]$_.MediaType;health=[string]$_.HealthStatus;temperature=$stats.Temperature;wear=$stats.Wear}
    })
    $smart=@(Get-CimInstance -Namespace root/wmi -ClassName MSStorageDriver_FailurePredictStatus -ErrorAction SilentlyContinue |
        ForEach-Object {@{device=$_.InstanceName;predicted=[bool]$_.PredictFailure}})
    @{rows=$rows;smart=$smart} | ConvertTo-Json -Depth 3 -Compress
    """)
    inventory = "\n\n".join(f"{r['name']} · {r['type']} · {r['health']}\nTemperatura: {r.get('temperature') if r.get('temperature') is not None else 'sin lectura'} · Desgaste: {r.get('wear') if r.get('wear') is not None else 'sin lectura'}"
            + ("\nSi hay fragmentación, revisa Optimizar unidades en Windows." if r["type"]=="HDD" else "") for r in data["rows"]) or "Sin dispositivos accesibles."
    alerts = [f"{r['device']} · {'fallo previsto' if r['predicted'] else 'sin predicción de fallo'}" for r in data.get("smart",[])]
    return inventory + "\n\nSMART · " + ("\n".join(alerts) if alerts else "Predicción sin lectura del controlador.")


def weekly(remove=False):
    exe=sys.executable
    args=["--weekly-review"] if getattr(sys,"frozen",False) else [str(Path(__file__).resolve().parents[1]/"monitor.pyw"),"--weekly-review"]
    env=os.environ.copy()
    env["JHK_WEEKLY"]=json.dumps(dict(exe=exe,args=subprocess.list2cmdline(args),remove=remove))
    script=r"""
    $ErrorActionPreference='Stop'
    $r=$env:JHK_WEEKLY|ConvertFrom-Json
    $sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    $s=New-Object -ComObject Schedule.Service
    $s.Connect()
    $folder=$s.GetFolder('\')
    $name="optimizer.JHK.Weekly.$sid"
    $task=$null
    try {$task=$folder.GetTask($name)} catch {if ($_.Exception.HResult -ne -2147024894){throw}}
    if($task){
        $d=$task.Definition
        if($d.RegistrationInfo.Description -ne 'optimizer.JHK weekly preview' -or $d.Actions.Count -ne 1 -or $d.Actions.Item(1).Path -ne $r.exe -or $d.Actions.Item(1).Arguments -ne $r.args){throw 'Tarea distinta'}
        if($r.remove){$folder.DeleteTask($name,0)}
    } elseif(!$r.remove) {
        $d=$s.NewTask(0)
        $d.RegistrationInfo.Description='optimizer.JHK weekly preview'
        $d.Principal.UserId=$sid
        $d.Principal.LogonType=3
        $d.Principal.RunLevel=0
        $d.Settings.StartWhenAvailable=$true
        $d.Settings.DisallowStartIfOnBatteries=$false
        $t=$d.Triggers.Create(3)
        $t.StartBoundary=(Get-Date).Date.AddHours(18).ToString('yyyy-MM-ddTHH:mm:ss')
        $t.DaysOfWeek=1
        $t.WeeksInterval=1
        $a=$d.Actions.Create(0)
        $a.Path=$r.exe
        $a.Arguments=$r.args
        $null=$folder.RegisterTaskDefinition($name,$d,2,$sid,$null,3)
    }
    """
    proc=subprocess.run([str(system_dir()/"WindowsPowerShell/v1.0/powershell.exe"),"-NoProfile","-NonInteractive","-Command",script],
                        env=env,capture_output=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
    if proc.returncode:
        raise OSError("Windows rechazó la operación. Una tarea existente de otra instalación se conserva.")
    return "Programación cancelada." if remove else "Domingos a las 18:00, con tu sesión abierta. JHK pedirá autorización."


def network_status():
    """Read-only summary of network adapters and IP addresses via psutil."""
    import socket
    import psutil
    stats = psutil.net_if_stats()
    addrs = psutil.net_if_addrs()
    lines = []
    for name in sorted(stats):
        st = stats[name]
        state = "Activo" if st.isup else "Inactivo"
        speed = f"{st.speed} Mbps" if st.speed else "velocidad n/d"
        ips = [
            a.address
            for a in addrs.get(name, ())
            if a.family in (socket.AF_INET, socket.AF_INET6) and not a.address.startswith("fe80:")
        ]
        addr_text = ", ".join(ips[:3]) if ips else "sin IP asignada"
        lines.append(f"{name} · {state} · {speed} · MTU {st.mtu} · {addr_text}")
    return "\n".join(lines) or "No se detectaron adaptadores de red."
