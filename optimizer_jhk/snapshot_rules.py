"""Reglas observacionales y diferencias entre muestras locales."""
from dataclasses import dataclass

GIB = 1024**3


@dataclass(frozen=True)
class Thresholds:
    available_pct: float = 10
    pages_second: float = 50
    free_pct: float = 15
    hot_c: float = 90
    clock_ratio: float = .70
    thermal_samples: int = 3
    thermal_seconds: float = 15
    busy_pct: float = 25
    boot_delay_ms: int = 5000
    browser_pct: float = 30
    hiber_gib: float = 1
    warmup_seconds: int = 300


LIMITS = Thresholds()


@dataclass(frozen=True)
class Finding:
    cause: str
    evidence: str
    confidence: str
    action: str
    owner: str


def diagnose(s, limits=LIMITS):
    """Orden por impacto probable: presión observada antes que capacidad o mantenimiento."""
    findings = []
    def add(cause,evidence,confidence,action,owner):
        findings.append(Finding(cause,evidence,confidence,action,owner))
    total,available,pages = (s.get(k) for k in ("total","available","pages"))
    if total and available is not None and pages is not None:
        pct = 100*available/total
        if pct < limits.available_pct and pages >= limits.pages_second:
            add("Presión de memoria",f"{pct:.1f} % disponible y {pages:.1f} páginas/s","Alta",
                "Revisa los procesos con mayor RAM antes de cerrar aplicaciones.","JHK · Procesos")
    base,load = s.get("base"),s.get("cpu")
    samples = s.get("samples") or []
    if base and load is not None and load >= limits.busy_pct and len(samples)>=limits.thermal_samples:
        if samples[-1]["seconds"]-samples[0]["seconds"] >= limits.thermal_seconds and all(
            x.get("temp") is not None and x["temp"]>=limits.hot_c and x.get("clock") is not None
            and 0<x["clock"]<base*limits.clock_ratio for x in samples):
            add("Posible limitación térmica",f"{len(samples)} lecturas: mínimo {min(x['temp'] for x in samples):.0f} °C, "
                f"máximo {max(x['clock'] for x in samples):.0f} MHz frente a {base:.0f} MHz de base, CPU {load:.0f} %.",
                "Media","Revisa la refrigeración bajo la misma carga.","Externa")
    if s.get("free") is not None and s["free"]<limits.free_pct:
        add("Poco espacio libre",f"{s['free']:.1f} % libre en Windows","Alta",
            "Revisa la vista previa de archivos recuperables.","JHK · Limpieza")
    apps = [e for e in s.get("events") or [] if e.get("id")==101 and e.get("delay_ms",0)>0]
    delay = sum(e["delay_ms"] for e in apps)
    if delay >= limits.boot_delay_ms:
        add("Carga de aplicaciones al arrancar",f"{delay/1000:.1f} s de degradaciones registradas: "+
            ", ".join(f"{e.get('name') or 'Sin nombre'} ({e['delay_ms']} ms)" for e in apps),
            "Media","Revisa si las aplicaciones registradas tienen una entrada de inicio opcional.","JHK · Inicio")
    if total and s.get("browsers") is not None and 100*s["browsers"]/total>=limits.browser_pct:
        add("Memoria concentrada en navegadores",f"RSS sumado visible: {100*s['browsers']/total:.1f} % de la RAM.",
            "Media","Revisa las pestañas y extensiones que necesitas.","Externa · navegador")
    if s.get("media")=="HDD":
        add("Disco mecánico del sistema","Windows identifica el disco de la partición del sistema como HDD.",
            "Media","Si la lentitud coincide con actividad de disco, valora sustituirlo por SSD.","Externa")
    if s.get("restart") is True:
        add("Reinicio pendiente","Windows Update indica que requiere reiniciar.","Alta",
            "Guarda el trabajo y elige un momento para reiniciar.","Externa · Windows")
    if s.get("hiber") is not None and s["hiber"]>=limits.hiber_gib*GIB:
        add("Espacio reservado para hibernación",f"hiberfil.sys ocupa {s['hiber']/GIB:.2f} GiB.",
            "Alta","Revisa si necesitas hibernación; esta reserva por sí sola no demuestra lentitud.","Externa")
    return findings


# key, etiqueta, divisor de presentación, unidad
METRICS = (
    ("total","RAM utilizable",GIB,"GiB"),("available","RAM disponible",GIB,"GiB"),
    ("committed","Memoria comprometida",GIB,"GiB"),("pagefile","Archivo de paginación usado",1,"MiB"),
    ("pages","Paginación",1,"pág/s"),("browsers","Navegadores (RSS)",GIB,"GiB"),
    ("free","Espacio libre",1,"%"),("active","Disco activo",1,"%"),("queue","Cola de disco",1,"solicitudes"),
    ("cpu","Uso medio de CPU",1,"%"),("mhz","Frecuencia CPU",1,"MHz"),("base","Frecuencia base",1,"MHz"),
    ("temperature","Temperatura CPU",1,"°C"),("boot","Último arranque",1000,"s"),
    ("hiber","Hibernación",GIB,"GiB"),("uptime","Tiempo desde el arranque",60,"min"))


def compare(before,after,limits=LIMITS):
    warnings=[]
    for key in ("total","uptime","cpu"):
        if any(s.get(key) is None for s in (before,after)):
            warnings.append(f"Condición desconocida: {dict(total='RAM total',uptime='tiempo desde el arranque',cpu='CPU')[key]}.")
    if before.get("total") != after.get("total"):
        warnings.append("RAM total distinta o desconocida.")
    if any(s.get("uptime") is not None and s["uptime"]<limits.warmup_seconds for s in (before,after)):
        warnings.append("Una muestra se inició antes de cinco minutos desde el arranque.")
    if any(s.get("cpu") is not None and s["cpu"]>=limits.busy_pct for s in (before,after)):
        warnings.append("CPU alta durante la medición.")
    if before.get("date","") >= after.get("date",""):
        warnings.append("Comprueba el orden cronológico de Antes y Después.")
    if before.get("clock_source") and after.get("clock_source") and before["clock_source"] != after["clock_source"]:
        warnings.append("La frecuencia de CPU procede de fuentes distintas.")
    rows=[]
    for key,title,scale,unit in METRICS:
        a,b=(s[key]/scale if s.get(key) is not None else None for s in (before,after))
        diff=b-a if a is not None and b is not None else None
        relative=100*diff/a if diff is not None and a else None
        rows.append((title,unit,a,b,diff,relative))
    return warnings,rows

