# Validación RC9

En Windows 11 x64 pasaron 75 pruebas unitarias y la prueba de interfaz. Los casos nuevos cubren rutas y exclusiones de caché, archivos modificados y enlaces duros, papelera, navegador activo, permisos de Windows Update, búsqueda, indicación de RAM y disco, efectos HKCU, planes de energía, aplicaciones, SMART y generación de la solicitud semanal. Registro, servicios y energía se probaron con sustitutos para preservar la configuración del usuario.

El benchmark local de 30 segundos por escenario registró 50,4 MiB de RSS máximo en reposo frente a 43,7 MiB en RC8 (+15,3 %) y 50,7 frente a 44,3 MiB en Rendimiento (+14,4 %). CPU media respecto a un núcleo: 1,51 % y 1,46 % frente a 0,26 % y 0,94 %. Mediciones del proceso Python, con carga del sistema variable y cinco segundos de calentamiento. [RC8](benchmark-rc8.json) · [RC9](benchmark-rc9.json).

Pendiente: validar instalación de la tarea, ejecución a la hora prevista y operaciones elevadas en una VM con recursos controlados. La cobertura SMART depende del controlador.

# Validación de la RC6

Entorno de referencia: Windows 11 x64, Python 3.14.3 y Tkinter. La versión portátil utiliza las dependencias de requirements-build.txt.

| Comprobación | Evidencia y alcance |
| --- | --- |
| Lógica | Suite de unittest. Incluyen planes de limpieza obsoletos, restauración de inicio, fallos parciales y cambios de prioridad. Algunos casos sustituyen APIs de Windows para aislar los cambios. |
| Interfaz | tests/ui_smoke.py ejecuta Tk, comprueba el flujo de confirmación y verifica el traslado y la restauración de un archivo en una carpeta temporal. |
| Procesos | En una sesión normal se probó bajar y restaurar la prioridad de un proceso temporal propio, cargar su perfil y cerrarlo. |
| Consultas reales | En el equipo de desarrollo respondieron las consultas de inicio, plan de energía, paginación y disco. |
| Pendiente | Reprogramar una tarea diaria y pausar y reanudar una transferencia BITS en una VM con elementos de prueba. Validar el portátil en otro equipo Windows limpio. Medir el impacto comparativo sobre el rendimiento. |

## Medición local RC6

[Resultados locales](benchmark-rc6.json). Dos ventanas de 30 segundos, cinco segundos iniciales de calentamiento. Se mide el proceso Python que ejecuta Tk, incluidos los callbacks de medición. La CPU se expresa respecto de un núcleo y excluye procesos auxiliares. El retraso máximo mide la demora adicional de un callback cada 100 ms. El cambio de RAM disponible tras cerrar el proceso temporal corresponde a todo el sistema.

Repetir en una sesión normal de Windows con el entorno activado: python -B tools/benchmark.py.

## Repetir la verificación

En Windows x64 con escritorio interactivo, desde la raíz, instala las dependencias según el README y ejecuta:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests
.\.venv\Scripts\python.exe -B tests/ui_smoke.py
```

El tamaño de un grupo de pruebas y el funcionamiento del ejecutable son evidencia técnica. La adopción pública del proyecto requiere datos independientes como descargas o contribuciones.

## RC14 · Navegación

Las mediciones locales de RC13 y RC14 están en benchmark-rc14-before.json y benchmark-rc14-after.json. Se mide la apertura hasta que Tk atiende la navegación y dibuja la ventana. Una consulta asíncrona puede completar después. Son ejecuciones individuales de seis segundos por estado, con RAM residente media y CPU del proceso respecto a un núcleo. No incluyen procesos auxiliares de Windows ni el tiempo de extracción de PyInstaller. En la medición inicial las rutas puente Procesos y Análisis comparten nombre con sus pestañas internas; la última visita quedó registrada bajo esa clave.

Antes, Rendimiento construía gráficos, sesión y tabla de procesos en la primera visita y enumeraba procesos mientras se veían las gráficas. Inicio, mantenimiento, herramientas y lectura manual ya tenían controles al arrancar. La versión nueva conserva un marco por ruta y crea su contenido en la primera visita. Los trabajos nativos ya iniciados pueden terminar en segundo plano. La grabación opcional conserva las métricas al navegar. El perfil registra los cambios de prioridad durante la sesión; las aplicaciones cerradas no se recuperan.
