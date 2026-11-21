# optimizer.JHK

Monitor local de recursos de solo lectura. La versión portátil 0.2 incluye Python y Tk para Windows x64. Extrae la carpeta completa del ZIP y abre `optimizer.JHK.exe` junto a su carpeta `_internal`.

El panel muestra RAM ocupada, disponible y comprometida, tiempo de CPU ocupado, espacio libre en la unidad del programa y RAM del monitor. La CPU aparece a partir de dos lecturas. La actualización automática es optativa y espera tres segundos después de cada consulta. **Consultar procesos** obtiene los ocho procesos accesibles con mayor memoria residente en ese instante. El contador de omitidos incluye procesos cerrados durante la lectura y procesos protegidos. La memoria residente puede incluir páginas compartidas.

## Desarrollo

Con Python 3.11 o posterior y Tkinter, abre la carpeta del proyecto en Visual Studio Code. Ejecuta `python -B start.py` para abrir el panel o `python -B start.py --read-only` para obtener una muestra en JSON.

Las pruebas de lógica se ejecutan con `python -B -m unittest discover -s tests`. La prueba de interfaz se ejecuta con `python -B tests/ui_smoke.py`. Los datos de prueba residen en `tests/`.

## Compilación

Desde la raíz del proyecto, en un entorno de desarrollo Windows x64 con PyInstaller 6.22.3, ejecuta `python -m PyInstaller --onedir --windowed --noupx --name optimizer.JHK --specpath build monitor.pyw`. La carpeta portátil se genera en `dist/`.

## Licencia y publicación

GPL-3.0 es la propuesta previa, todavía pendiente de confirmación del titular.
Este repositorio es público, pero el proyecto aún no concede una licencia definitiva.
Antes de anunciar una distribución de código abierto se añadirá el texto completo de
la licencia elegida y se revisarán los derechos de distribución.

## Referencias técnicas

- https://docs.python.org/3/library/tkinter.html
- https://learn.microsoft.com/en-us/windows/win32/api/psapi/nf-psapi-getperformanceinfo
- https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-performance_information
