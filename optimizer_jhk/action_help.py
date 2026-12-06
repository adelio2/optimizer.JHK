"""Ficha de decisión dentro de la ventana principal."""
import tkinter as tk
from tkinter import ttk
from .widgets import CARD, BORDER, TEXT, MUTED, ACCENT

GUIDE = {
    "Limpiar temporales antiguos": ("Elimina definitivamente los archivos de las categorías seleccionadas.", "Libera espacio en disco. Los registros y volcados antiguos pueden servir para investigar errores.", "Para recuperar un archivo eliminado necesitas una copia previa."),
    "Inicio manual": ("Desactiva esta entrada de inicio.", "En las próximas sesiones tendrás que abrir la aplicación manualmente. El proceso actual sigue funcionando.", "Selecciona Reactivar inicio para recuperar la entrada."),
    "Reactivar inicio": ("Restaura la entrada seleccionada.", "Podrá abrirse automáticamente al iniciar sesión y consumir recursos.", "Puedes desactivarla otra vez desde Inicio."),
    "Programar inicio": ("Cambia el retraso de una tarea de inicio de sesión.", "La función que ofrece esa tarea estará disponible más tarde.", "Puedes volver a configurar el retraso anterior si está entre los valores admitidos."),
    "Detener": ("Termina la instancia seleccionada de tu sesión.", "Se puede perder trabajo sin guardar. Windows puede liberar parte de la memoria.", "Puedes abrir la aplicación nuevamente. El estado anterior se pierde."),
    "Reiniciar": ("Termina el proceso y abre otra instancia del ejecutable.", "Puede perder documentos sin guardar y argumentos de inicio.", "Guarda tu trabajo antes de continuar."),
    "Cerrar grupo": ("Termina las instancias seleccionadas para esta sesión.", "Puede liberar memoria y cerrar documentos sin guardar. Cada proceso se comprueba por separado.", "Reabre las aplicaciones que necesites. El contenido sin guardar puede perderse."),
    "Prioridad de CPU": ("Cambia la prioridad de planificación de esta instancia.", "Una prioridad reducida permite que otras aplicaciones reciban CPU antes. La tarea seleccionada puede tardar más.", "Puedes elegir Prioridad normal desde Procesos."),
    "Guardar perfil": ("Guarda localmente las rutas de los ejecutables seleccionados.", "Reemplaza tu selección de juego anterior. Cargar el perfil prepara una selección para revisar.", "Puedes guardar otro perfil."),
    "Alto rendimiento": ("Activa un plan de energía disponible en Windows.", "Puede aumentar el uso de batería, la temperatura y el ruido. El plan permanece al cerrar JHK.", "Pulsa Restaurar plan al terminar."),
    "Restaurar plan": ("Recupera el plan de energía guardado por JHK.", "Windows volverá a aplicar las reglas de consumo y rendimiento del plan anterior.", "Puedes volver a activar Alto rendimiento."),
    "Pausar transferencia": ("Pausa la transferencia BITS seleccionada.", "La descarga se retrasa. La aplicación que espera esos archivos puede quedar pendiente.", "Usa Reanudar cuando quieras continuar."),
    "Reanudar transferencia": ("Reanuda la transferencia BITS seleccionada.", "Volverá a usar red y disco mientras se transfieren datos.", "Puedes pausarla mientras siga activa."),
    "Cambiar hora": ("Modifica la hora local de una tarea diaria compatible.", "La tarea continuará programada al cerrar JHK y su resultado estará disponible en otro horario.", "Puedes introducir de nuevo la hora anterior."),
    "SFC · verificar archivos": ("Comprueba los archivos protegidos de Windows.", "Requiere administrador y puede usar disco y CPU durante varios minutos.", "Esta opción solo verifica los archivos."),
    "SFC · reparar archivos": ("Windows comprueba y repara archivos de sistema protegidos.", "Requiere administrador. Puede sustituir archivos dañados y tardar varios minutos.", "JHK no ofrece deshacer. Conserva una copia previa."),
    "DISM · analizar imagen": ("Analiza el almacén de componentes de Windows.", "Requiere administrador y puede consumir disco y CPU durante el análisis.", "Esta opción genera un diagnóstico de la imagen."),
    "DISM · reparar imagen": ("Windows intenta reparar el almacén de componentes.", "Requiere administrador y puede descargar archivos y consumir disco y red.", "JHK no ofrece deshacer. Conserva una copia previa."),
}

GUIDE.update({
    "Revisar mi equipo": ("Busca archivos candidatos a limpieza y revisa entradas de inicio.", "La revisión lee datos locales y puede usar el disco momentáneamente.", "Al terminar puedes revisar una categoría y decidir qué aplicar."),
    "Rendimiento y sensores": ("Consulta CPU, RAM, actividad física del disco y sensores disponibles.", "El muestreo usa recursos mientras está activo. La grabación al minimizar mantiene las mediciones.", "Puedes desmarcar la grabación y los sensores."),
    "Paginación": ("Consulta lecturas por fallos de página y actividad de entrada y salida.", "Observa el equipo durante la consulta. Una muestra puede variar con la carga.", "Repite la consulta durante la lentitud para comparar."),
    "Procesos y perfil de juego": ("Muestra las aplicaciones activas y permite preparar una selección.", "Añadir o cargar una selección deja los procesos abiertos.", "Puedes vaciar la selección antes de usar Cerrar grupo."),
    "Salud del equipo": ("Consulta comprobaciones locales de almacenamiento, inicio e integridad.", "Algunas fuentes pueden tardar o requerir permisos. Los resultados reflejan la cobertura obtenida.", "Puedes revisar la evidencia o cancelar el análisis."),
    "Consultas de Windows": ("Consulta actualizaciones locales, papelera, servicios, tareas y planes.", "Las lecturas usan temporalmente CPU o disco. Consultar la papelera muestra su contenido agregado.", "Puedes salir de la vista tras revisar el resultado."),
    "Exportar CSV": ("Guarda el intervalo seleccionado del historial en un archivo.", "El archivo contiene marcas de tiempo y lecturas de rendimiento.", "Elige la ubicación y elimina la copia cuando dejes de necesitarla."),
    "Copiar informe": ("Copia información del equipo al portapapeles.", "Puede incluir hardware, recursos y datos de procesos. Al pegarlo compartirás esos datos.", "Puedes sustituir el contenido del portapapeles. Las copias ya compartidas permanecen."),
})

def show_guide(parent):
    return _panel(parent, "Revisar mi equipo", "", True)

def confirm(parent, key, target):
    return _panel(parent, key, target, False)

def _panel(parent, key, target, browsing):
    root = parent.winfo_toplevel()
    frame = tk.Frame(root, bg=CARD, highlightbackground=ACCENT, highlightthickness=1, padx=18, pady=14)
    frame.place(relx=.5,rely=.5,anchor="center",width=min(510,max(280,root.winfo_width()-28)))
    frame.lift()
    width = min(460,max(230,root.winfo_width()-80))
    def line(text, color=TEXT, bold=False):
        tk.Label(frame,text=text,bg=CARD,fg=color,anchor="w",justify="left",wraplength=width,
                 font=("Segoe UI",10,"bold" if bold else "normal")).pack(fill="x",pady=2)
    title=tk.StringVar(value=key)
    if browsing:
        picker=ttk.Combobox(frame,textvariable=title,values=tuple(sorted(GUIDE)),state="readonly")
        picker.pack(fill="x",pady=(0,8))
    else:
        line(key,ACCENT,True)
    content=tk.Frame(frame,bg=CARD)
    content.pack(fill="both",expand=True)
    scroll=ttk.Scrollbar(content)
    scroll.pack(side="right",fill="y")
    box=tk.Text(content,height=12,width=25,wrap="word",bg=CARD,fg=TEXT,relief="flat",
                font=("Segoe UI",10),yscrollcommand=scroll.set,padx=4,pady=4)
    scroll.configure(command=box.yview)
    box.pack(fill="both",expand=True)
    box.tag_configure("heading",foreground=ACCENT,font=("Segoe UI",10,"bold"),spacing1=6)
    def render(*_):
        box.configure(state="normal")
        box.delete("1.0","end")
        if target:
            box.insert("end",target+"\\n")
        for heading,value in zip(("Qué hace","Qué puede pasar","Después"),GUIDE[title.get()]):
            box.insert("end",heading+"\\n","heading")
            box.insert("end",value+"\\n")
        box.configure(state="disabled")
        box.yview_moveto(0)
    render()
    if browsing:
        picker.bind("<<ComboboxSelected>>",render)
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
        ttk.Button(bar,text="Continuar",command=lambda:finish(True)).pack(side="right",padx=6)
    previous=root.focus_get()
    cancel.focus_set()
    frame.grab_set()
    for child in (frame, cancel, *bar.winfo_children(),box):
        child.bind("<Escape>",lambda _:finish())
    root.wait_window(frame)
    if previous and root.tk.call("winfo","exists",str(previous)):
        previous.focus_set()
    return accepted
