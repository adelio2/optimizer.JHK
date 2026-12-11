"""Ficha de decisión dentro de la ventana principal."""
import tkinter as tk
from tkinter import ttk

GUIDE = {
    "Cerrar ventana": ("Pide a la aplicación que cierre la ventana seleccionada.", "Guarda tus documentos; la aplicación decide si muestra un aviso o conserva procesos abiertos.", "Puedes volver a abrir la aplicación, pero el trabajo sin guardar podría perderse."),
    "Restaurar sesión de juego": ("Revisa las prioridades y el plan cambiados desde Modo juego.", "Las aplicaciones cerradas y sus documentos no se recuperan.", "Puedes preparar otro perfil."),
    "Limpiar temporales antiguos": ("Elimina definitivamente los archivos de las categorías seleccionadas.", "Libera espacio en disco. Los registros y volcados antiguos pueden servir para investigar errores.", "Para recuperar un archivo eliminado necesitas una copia previa."),
    "Inicio manual": ("Desactiva esta entrada de inicio.", "En las próximas sesiones tendrás que abrir la aplicación manualmente. El proceso actual sigue funcionando.", "Selecciona Reactivar inicio para recuperar la entrada."),
    "Reactivar inicio": ("Restaura la entrada seleccionada.", "Podrá abrirse automáticamente al iniciar sesión y consumir recursos.", "Puedes desactivarla otra vez desde Inicio."),
    "Programar inicio": ("Cambia el retraso de una tarea de inicio de sesión.", "La función que ofrece esa tarea estará disponible más tarde.", "Puedes volver a configurar el retraso anterior si está entre los valores admitidos."),
    "Detener": ("Cierra de inmediato el programa seleccionado.", "Se puede perder trabajo sin guardar. Windows puede liberar parte de la memoria.", "Puedes abrir la aplicación nuevamente. El estado anterior se pierde."),
    "Reiniciar": ("Termina el proceso y abre otra instancia del ejecutable.", "Puede perder documentos sin guardar y argumentos de inicio.", "Guarda tu trabajo antes de continuar."),
    "Cerrar grupo": ("Termina las instancias seleccionadas para esta sesión.", "Puede liberar memoria y cerrar documentos sin guardar. Cada proceso se comprueba por separado.", "Reabre las aplicaciones que necesites. El contenido sin guardar puede perderse."),
    "Prioridad de CPU": ("Cambia cuánto turno de procesador recibe este programa cuando varios necesitan usarlo.", "Una prioridad reducida permite que otras aplicaciones reciban CPU antes. La tarea seleccionada puede tardar más.", "Puedes elegir Prioridad normal desde Procesos."),
    "Guardar perfil": ("Guarda localmente las rutas de los ejecutables seleccionados.", "Reemplaza tu selección de juego anterior. Cargar el perfil prepara una selección para revisar.", "Puedes guardar otro perfil."),
    "Alto rendimiento": ("Activa un plan de energía disponible en Windows.", "Puede aumentar el uso de batería, la temperatura y el ruido. El plan permanece al cerrar JHK.", "Pulsa Restaurar plan al terminar."),
    "Restaurar plan": ("Recupera el plan de energía guardado por JHK.", "Windows volverá a aplicar las reglas de consumo y rendimiento del plan anterior.", "Puedes volver a activar Alto rendimiento."),
    "Pausar transferencia": ("Deja en pausa la descarga en segundo plano seleccionada.", "La descarga se retrasa. La aplicación que espera esos archivos puede quedar pendiente.", "Usa Reanudar cuando quieras continuar."),
    "Reanudar transferencia": ("Reanuda la transferencia BITS seleccionada.", "Volverá a usar red y disco mientras se transfieren datos.", "Puedes pausarla mientras siga activa."),
    "Cambiar hora": ("Modifica la hora local de una tarea diaria compatible.", "La tarea continuará programada al cerrar JHK y su resultado estará disponible en otro horario.", "Puedes introducir de nuevo la hora anterior."),
    "SFC · verificar archivos": ("Comprueba los archivos protegidos de Windows.", "Requiere administrador y puede usar disco y CPU durante varios minutos.", "Esta opción solo verifica los archivos."),
    "SFC · reparar archivos": ("Windows comprueba y repara archivos de sistema protegidos.", "Requiere administrador. Puede sustituir archivos dañados y tardar varios minutos.", "JHK no ofrece deshacer. Conserva una copia previa."),
    "DISM · analizar imagen": ("Analiza el almacén de componentes de Windows.", "Requiere administrador y puede consumir disco y CPU durante el análisis.", "Esta opción genera un diagnóstico de la imagen."),
    "DISM · reparar imagen": ("Windows intenta reparar el almacén de componentes.", "Requiere administrador y puede descargar archivos y consumir disco y red.", "JHK no ofrece deshacer. Conserva una copia previa."),
    "Estado de red y adaptadores": ("Consulta el estado, velocidad de enlace, MTU y direcciones IP de los adaptadores de red.", "Solo lee información de red mediante psutil; no modifica conexiones ni DNS.", "Puedes revisar los adaptadores activos sin afectar tu sesión."),
}

GUIDE.update({
    "Caché de miniaturas": ("Elimina bases de miniaturas desbloqueadas del usuario.", "Explorer vuelve a generar las vistas previas.", "La eliminación es definitiva."),
    "Papelera de la cuenta": ("Elimina archivos individuales seleccionados de tu papelera en el volumen del perfil.", "Se comprueba también el metadato asociado; las carpetas recicladas se conservan.", "Para recuperar archivos eliminados necesitas una copia."),
    "Caché de Edge": ("Borra copias temporales de páginas web guardadas por el navegador.", "Cierra Edge antes de continuar. Algunas páginas tardarán más en cargar.", "El navegador volverá a descargar su caché."),
    "Caché de Chrome": ("Borra copias temporales de páginas web guardadas por el navegador.", "Cierra Chrome antes de continuar. Algunas páginas tardarán más en cargar.", "El navegador volverá a descargar su caché."),
    "Caché de Windows Update": ("Requiere administrador. Elimina descargas de más de siete días.", "Windows podría volver a descargarlas. Solo procede con los servicios de actualización inactivos.", "La eliminación es definitiva."),
    "Abrir desinstalador de Windows": ("Abre Aplicaciones instaladas en Configuración.", "Windows gestiona permisos y confirmación al desinstalar.", "Reinstalar puede requerir una descarga y una licencia."),
    "Reducir efectos visuales": ("Quita transparencias y reduce la animación al minimizar ventanas en tu cuenta de Windows.", "Algunas aplicaciones cambian al volver a iniciar sesión.", "JHK guarda el valor y tipo anteriores para restaurarlos."),
    "Restaurar efectos visuales": ("Recupera las preferencias guardadas de la cuenta.", "Puede requerir cerrar sesión.", "Se conservan cambios ajenos y se informa del conflicto."),
    "Plan de ahorro": ("Selecciona el plan de ahorro si está instalado.", "Puede reducir velocidad y consumo.", "Pulsa Restaurar plan."),
    "Programar revisión semanal": ("Programa una vista previa los domingos a las 18:00 en tu cuenta.", "JHK mostrará un aviso; cada eliminación requiere tu confirmación.", "Puedes cancelar el aviso o eliminar la programación."),
    "Cancelar revisión semanal": ("Elimina la tarea semanal de esta instalación de JHK.", "Dejarás de recibir el aviso.", "Puedes programarla de nuevo."),
    "Tema": ("Guarda el tema local.", "Se aplica al próximo inicio.", "Puedes volver a elegir el otro tema."),
    "Revisar mi equipo": ("Busca archivos candidatos a limpieza y revisa entradas de inicio.", "La revisión lee datos locales y puede usar el disco momentáneamente.", "Al terminar puedes revisar una categoría y decidir qué aplicar."),
    "Rendimiento y sensores": ("Consulta CPU, RAM, actividad física del disco y sensores disponibles.", "El muestreo usa recursos mientras está activo. La grabación al minimizar mantiene las mediciones.", "Puedes desmarcar la grabación y los sensores."),
    "Paginación": ("Muestra si Windows está leyendo datos del disco para volver a usarlos en la memoria.", "Observa el equipo durante la consulta. Una muestra puede variar con la carga.", "Repite la consulta durante la lentitud para comparar."),
    "Procesos y perfil de juego": ("Muestra las aplicaciones activas y permite preparar una selección.", "Añadir o cargar una selección deja los procesos abiertos.", "Puedes vaciar la selección antes de usar Cerrar grupo."),
    "Salud del equipo": ("Consulta comprobaciones locales de almacenamiento, inicio e integridad.", "Algunas fuentes pueden tardar o requerir permisos. Los resultados reflejan la cobertura obtenida.", "Puedes revisar la evidencia o cancelar el análisis."),
    "Consultas de Windows": ("Consulta actualizaciones locales, papelera, servicios, tareas y planes.", "Las lecturas usan temporalmente CPU o disco. Consultar la papelera muestra su contenido agregado.", "Puedes salir de la vista tras revisar el resultado."),
    "Exportar CSV": ("Guarda el intervalo seleccionado del historial en un archivo.", "El archivo contiene marcas de tiempo y lecturas de rendimiento.", "Elige la ubicación y elimina la copia cuando dejes de necesitarla."),
    "Copiar informe": ("Copia información del equipo al portapapeles.", "Puede incluir hardware, recursos y datos de procesos. Al pegarlo compartirás esos datos.", "Puedes sustituir el contenido del portapapeles. Las copias ya compartidas permanecen."),
})

GUIDE.update({
    "Archivos grandes": ("Muestra los archivos que ocupan más espacio en la carpeta que elijas.", "Solo lee nombres y tamaños. La búsqueda puede tardar.", "Puedes cancelar la consulta."),
    "Duplicados": ("Busca archivos con el mismo contenido aunque tengan nombres distintos.", "Lee los archivos y usa espacio temporal para compararlos. Conserva todas las copias.", "Puedes cancelar y elegir una carpeta más pequeña."),
    "Aplicaciones por tamaño": ("Ordena los programas instalados por el espacio que declaran ocupar.", "Solo muestra una lista. Algunos programas no indican su tamaño.", "Para quitar un programa debes abrir por separado el desinstalador."),
    "Discos y fiabilidad": ("Muestra qué discos tienes y si alguno comunica señales de fallo.", "Solo consulta el estado que proporciona cada disco.", "Si aparece una alerta, guarda una copia de tus archivos importantes."),
    "Vista previa": ("Cuenta y enumera los archivos que podrías eliminar.", "En este paso todos los archivos siguen donde estaban.", "Después puedes revisar el borrado o cancelar."),
    "Espacio y temporales": ("Muestra el espacio disponible y cuánto ocupan los archivos temporales.", "Solo consulta el disco.", "Puedes cerrar el resultado."),
    "Papelera": ("Cuenta los elementos en la papelera y muestra cuánto ocupan.", "Los archivos siguen en la papelera.", "Vaciarla es una acción separada."),
    "Windows Update": ("Comprueba si Windows tiene actualizaciones registradas o un reinicio pendiente.", "Solo consulta la información local.", "La instalación se decide en Windows."),
    "Modo Juego": ("Consulta si está activado el modo de juego de Windows.", "Deja la configuración como está.", "Puedes cerrar la consulta."),
    "Planes de energía": ("Muestra los planes de energía disponibles.", "El plan actual sigue activo.", "Para cambiarlo utiliza Energía."),
    "Procesos": ("Muestra qué programas están abiertos y qué recursos usan.", "Abrir la lista mantiene tus programas en ejecución.", "Cerrar un programa requiere elegirlo y confirmar."),
    "Programas de inicio": ("Muestra qué programas están configurados para abrirse al entrar en Windows.", "Consultar la lista conserva el inicio actual.", "Puedes seleccionar una entrada para ver sus opciones."),
    "Carpeta Inicio": ("Muestra los elementos de la carpeta que Windows abre al entrar en tu cuenta.", "Solo consulta esa ubicación.", "Puedes cerrar el resultado."),
    "Tareas programadas": ("Consulta trabajos que Windows tiene programados.", "La consulta conserva sus horarios.", "Cambiar una hora requiere una acción separada."),
    "Servicios": ("Muestra los servicios de Windows y su estado.", "La consulta deja los servicios funcionando como estaban.", "Puedes cerrar el resultado."),
})
GUIDE.update({
    "Actividad de disco": ("Muestra cuántos datos se leen y escriben en el disco.", "Sirve para investigar una espera al abrir programas.", "Puedes repetir la medición."),
    "Historial": ("Elige cuántos minutos ver en las gráficas.", "Solo cambia el tramo de tiempo visible.", "Puedes elegir otro intervalo."),
    "Descargas en segundo plano": ("Busca descargas de tu cuenta que siguen funcionando mientras usas otras aplicaciones.", "La consulta mantiene las descargas en su estado actual.", "Puedes elegir una descarga para revisar sus opciones."),
})
SAFE = {"Actividad de disco","Historial","Descargas en segundo plano","Archivos grandes","Duplicados","Aplicaciones por tamaño","Discos y fiabilidad","Vista previa",
        "Espacio y temporales","Papelera","Windows Update","Modo Juego","Planes de energía","Procesos",
        "Programas de inicio","Carpeta Inicio","Tareas programadas","Servicios","Tema","Revisar mi equipo",
        "Rendimiento y sensores","Paginación","Procesos y perfil de juego","Salud del equipo","Consultas de Windows","Estado de red y adaptadores"}
EXPERT = {"Caché de Windows Update","SFC · reparar archivos","DISM · reparar imagen"}
def risk(key):
    if key not in GUIDE:
        raise KeyError(key)
    return "Seguro" if key in SAFE else "Solo expertos" if key in EXPERT else "Precaución"

from .appearance import TOKENS
from .design import SPACE, font_spec
from .widgets import ACCENT, CARD, TEXT, fluent_select

COLORS = {
    "Seguro": (TOKENS["badge_safe_bg"], TOKENS["badge_safe_fg"]),
    "Precaución": (TOKENS["badge_caution_bg"], TOKENS["badge_caution_fg"]),
    "Solo expertos": (TOKENS["badge_expert_bg"], TOKENS["badge_expert_fg"]),
}

RISK_ICONS = {"Seguro": "✓", "Precaución": "▲", "Solo expertos": "✕"}


class Advice:
    def __init__(self,parent,key):
        from .widgets import label
        self.badge=tk.Label(parent,font=font_spec("caption", bold=True, root=parent),padx=SPACE["sm"],pady=SPACE["xs"])
        self.badge.pack(anchor="w",pady=(SPACE["xs"],2))
        self.note=label(parent,"")
        self.show(key)

    def show(self,key):
        level=risk(key)
        bg,fg=COLORS[level]
        self.badge.configure(text=f"{RISK_ICONS[level]} {level}",bg=bg,fg=fg)
        self.note.configure(text=" ".join(GUIDE[key][:2]))

    def bind(self,widget,key):
        if isinstance(widget,ttk.Button):
            level=risk(key)
            bg,fg=COLORS[level]
            name={"Seguro":"Safe","Precaución":"Caution","Solo expertos":"Expert"}[level]+".TButton"
            style=ttk.Style(widget)
            style.configure(name,foreground=fg,background=bg,borderwidth=1,bordercolor=fg,
                            focusthickness=2,focuscolor=TOKENS["focus_ring"])
            style.map(name,foreground=[("disabled",TOKENS["btn_sec_disabled_fg"]),("!disabled",fg)],
                      background=[("disabled",TOKENS["btn_sec_disabled_bg"]),("pressed",bg),("active",bg),("!disabled",bg)],
                      bordercolor=[("focus",TOKENS["focus_ring"]),("!focus",fg)])
            widget.configure(style=name)
        for event in ("<Enter>","<FocusIn>"):
            widget.bind(event,lambda _,k=key:self.show(k),add="+")

def show_guide(parent):
    return _panel(parent, "Revisar mi equipo", "", True)

def confirm(parent, key, target):
    return _panel(parent, key, target, False)

def _panel(parent, key, target, browsing):
    root = parent.winfo_toplevel()
    frame = tk.Frame(root, bg=CARD, highlightbackground=ACCENT, highlightthickness=1, padx=SPACE["xl"], pady=SPACE["lg"])
    frame.place(relx=.5,rely=.5,anchor="center",width=min(510,max(280,root.winfo_width()-28)))
    frame.lift()
    width = min(460,max(230,root.winfo_width()-80))
    def line(text, color=TEXT, bold=False):
        tk.Label(frame,text=text,bg=CARD,fg=color,anchor="w",justify="left",wraplength=width,
                 font=font_spec("body", bold=bold, root=root)).pack(fill="x",pady=2)
    title=tk.StringVar(value=key)
    if browsing:
        line("✓ Seguro     ▲ Precaución     ✕ Solo expertos")
        line("Atajos: Ctrl+1..7 o Alt+1..7 (secciones) · F1 (Guía) · Esc (Cerrar)")
        picker=fluent_select(frame,tuple(sorted(GUIDE)),variable=title,command=lambda _v:render(),width=320)
        picker.pack(fill="x",pady=(0,8))
    else:
        line(key,ACCENT,True)
    badge=tk.Label(frame,font=font_spec("body", bold=True, root=root),padx=SPACE["sm"],pady=SPACE["xs"])
    badge.pack(anchor="w",pady=SPACE["xs"])
    content=tk.Frame(frame,bg=CARD)
    content.pack(fill="both",expand=True)
    scroll=ttk.Scrollbar(content)
    scroll.pack(side="right",fill="y")
    box=tk.Text(content,height=12,width=25,wrap="word",bg=CARD,fg=TEXT,relief="flat",
                font=font_spec("body", root=root),yscrollcommand=scroll.set,padx=SPACE["xs"],pady=SPACE["xs"])
    scroll.configure(command=box.yview)
    box.pack(fill="both",expand=True)
    box.tag_configure("heading",foreground=ACCENT,font=font_spec("body", bold=True, root=root),spacing1=SPACE["xs"])
    def render(*_):
        level=risk(title.get())
        bg,fg=COLORS[level]
        badge.configure(text=f"{RISK_ICONS[level]} {level}",bg=bg,fg=fg)
        box.configure(state="normal")
        box.delete("1.0","end")
        if target:
            box.insert("end",target+"\n")
        for heading,value in zip(("Qué hace","Qué puede pasar","Después"),GUIDE[title.get()]):
            box.insert("end",heading+"\n","heading")
            box.insert("end",value+"\n")
        box.configure(state="disabled")
        box.yview_moveto(0)
    render()
    bar=tk.Frame(frame,bg=CARD)
    bar.pack(fill="x",pady=(10,0))
    accepted=False
    def finish(ok=False):
        nonlocal accepted
        accepted=ok
        frame.destroy()
    cancel=ttk.Button(bar,text="Cerrar" if browsing else "Cancelar",command=finish)
    cancel.pack(side="right")
    if not browsing:
        btn_style = "Danger.TButton" if risk(key)=="Solo expertos" else "Accent.TButton"
        proceed=ttk.Button(bar,text="Continuar",style=btn_style,command=lambda:finish(True))
        proceed.pack(side="right",padx=6)
        if risk(key)=="Solo expertos":
            proceed.state(["disabled"])
            aware=tk.BooleanVar(frame,value=False)
            ttk.Checkbutton(frame,text="Conozco esta herramienta y entiendo sus consecuencias",
                            variable=aware,command=lambda:proceed.state(["!disabled"] if aware.get() else ["disabled"])).pack(anchor="w")
    previous=root.focus_get()
    cancel.focus_set()
    frame.grab_set()
    for child in (frame, cancel, *bar.winfo_children(),box):
        child.bind("<Escape>",lambda _:finish())
    root.wait_window(frame)
    if previous and root.tk.call("winfo","exists",str(previous)):
        previous.focus_set()
    return accepted
