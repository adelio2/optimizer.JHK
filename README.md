# optimizer.JHK

Aplicación de diagnóstico y mantenimiento local para Windows x64. Abre el ejecutable portátil de la versión 0.9.0.

- **Equipo** muestra la RAM disponible y el espacio libre. Desde cada lectura se accede a procesos o mantenimiento.
- **Procesos** permite ordenar por RAM o CPU, buscar un programa y revisar sus datos antes de detenerlo o reiniciarlo.
- **Inicio** muestra el registro Run de la cuenta y permite restaurar entradas desactivadas con la aplicación.
- **Mantenimiento** permite revisar y eliminar con confirmación archivos .tmp de más de siete días de la carpeta temporal local del usuario. También muestra consultas de almacenamiento, sistema, inicio y servicios dentro de la aplicación, junto con las verificaciones o reparaciones SFC y DISM. La reparación requiere permisos de administrador y confirmación.

En ventanas estrechas, el botón **Menú** abre las mismas secciones. Análisis muestra progreso y permite cancelar. Informe presenta las lecturas por secciones y permite copiarlas al portapapeles.

## Desarrollo

Desde Visual Studio Code, abre la carpeta del proyecto. En la terminal de PowerShell:

```powershell
.\.venv\Scripts\python.exe -B monitor.pyw
```

En un entorno nuevo crea el entorno virtual con `py -m venv .venv` e instala las dependencias de `requirements.txt`. Ejecuta las pruebas con `python -B -m unittest discover -s tests` y `python -B tests/ui_smoke.py` usando ese entorno.

## Compilación

Con PyInstaller instalado en el entorno de desarrollo, ejecuta desde la raíz:

```powershell
$icono = (Resolve-Path optimizer_jhk/jhk.ico).Path
python -m PyInstaller --onefile --windowed --noupx --icon $icono --add-data "$icono;optimizer_jhk" --exclude-module matplotlib --exclude-module numpy --exclude-module resvg_py --name optimizer.JHK-0.9.0-portable --distpath dist/portable --workpath build/onefile-0.9.0 --specpath build monitor.pyw
```

## Licencia y publicación

GPL-3.0 es la propuesta previa, todavía pendiente de confirmación del titular.
Este repositorio es público, pero el proyecto aún no concede una licencia definitiva.
Antes de anunciar una distribución de código abierto se añadirá el texto completo de
la licencia elegida y se revisarán los derechos de distribución.

## Referencias técnicas

- https://docs.python.org/3/library/tkinter.html
- https://learn.microsoft.com/en-us/windows/win32/api/psapi/nf-psapi-getperformanceinfo
- https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-performance_information
