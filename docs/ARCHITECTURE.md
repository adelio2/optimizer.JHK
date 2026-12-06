# Arquitectura de optimizer.JHK RC5

RC9 utiliza CustomTkinter para la ventana y la navegación. extra_ui mantiene las tareas en SingleFlight; extra_files aplica el inventario y las comprobaciones de identidad, y windows_options encapsula registro, Programador de tareas e inventarios. Los contadores y gráficos continúan usando el muestreo de RC7 y Canvas.

monitor.pyw abre la ventana Tk. start.py abre la misma aplicación o toma una muestra de consola con --read-only. ui.py y navigation.py conectan las páginas. sampling.SingleFlight ejecuta consultas en segundo plano y entrega su resultado al hilo de la interfaz.

| Función | Módulos en optimizer_jhk |
| --- | --- |
| Revisión del equipo y limpieza confirmada | home_review, cleanup, maintenance |
| Entradas de inicio, copias y tareas compatibles | startup, startup_sources, background |
| Muestreo, procesos, perfiles y energía | diagnostics, live_metrics, processes, premium_services, premium_ui, session_tools |
| Comprobaciones e informe | intelligence, health_view, report |

Los controles de procesos comprueban identidad, cuenta y sesión antes de actuar. La limpieza comprueba los archivos frente al inventario previo. SFC y DISM usan herramientas del sistema. Las tareas y transferencias se consultan mediante las interfaces de Windows.

Los perfiles de juego, el identificador del plan de energía anterior y el registro local de operaciones se guardan en %APPDATA%\optimizerJHK. Una entrada Run desactivada por JHK se conserva en la clave de la cuenta Software\optimizer.JHK\DisabledStartup. Los archivos de inicio se mueven a una carpeta hermana para permitir su restauración. El cierre de un proceso y el borrado de temporales pueden causar pérdida de datos.
