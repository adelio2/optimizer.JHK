# optimizer.JHK

Aplicación de diagnóstico y mantenimiento local para Windows x64. Abre el ejecutable portátil de la versión 1.0.0-rc8.

- **Mi equipo** reúne el espacio recuperable y las posibles aplicaciones de inicio manual. La revisión, la vista previa y el resultado aparecen en la misma tarjeta.
- **Rendimiento** reúne las métricas y el acceso a Análisis y Procesos. La tabla permite ordenar por RAM o CPU, buscar un programa y revisar sus datos antes de detenerlo o reiniciarlo.
- **Inicio** reúne el registro Run del usuario, las carpetas Inicio personal y común, y las tareas de inicio de sesión. Cada fila identifica su origen. JHK permite mover y restaurar archivos de Inicio y cambiar el estado de tareas compatibles de la cuenta. Las columnas indican si la entrada está activada al iniciar sesión y si se detecta en ejecución. El filtro de solo lectura incluye las tareas protegidas y los bloqueos detectados de Windows.
- **Revisar mi equipo**, en Equipo, abre una vista previa con categorías independientes. Revisa archivos .tmp de más de siete días, .log de más de treinta días en Temp y volcados .dmp de más de treinta días en CrashDumps del usuario. El borrado requiere confirmación. El resultado indica el tamaño lógico eliminado por categoría.
- **Limpieza** también permite consultar el sistema y ejecutar SFC o DISM con confirmación.

En ventanas estrechas, el botón **Menú** abre las mismas secciones. Análisis muestra las fuentes que respondieron, las lecturas pendientes y un acceso a la herramienta correspondiente a cada comprobación. Informe presenta las lecturas por secciones y permite copiarlas al portapapeles.

En **Rendimiento → Optimizar la sesión** puedes comparar paginación y actividad del disco, pausar transferencias BITS de tu cuenta, cambiar y restaurar el plan de energía y reprogramar tareas diarias compatibles. En **Procesos** puedes ajustar la prioridad o guardar una selección de ejecutables como perfil de juego. Cargar el perfil permite revisar qué instancias cerrar. En **Inicio** puedes modificar el retraso de tareas personales con un único disparador de inicio de sesión.

![Rendimiento en Windows](docs/rendimiento-rc6.png)

## Permisos y descarga

Usa una cuenta normal para limpiar archivos propios y administrar procesos de tu sesión. Inicio modifica entradas Run de tu cuenta y puede mover accesos directos; las carpetas compartidas dependen de sus permisos. SFC y DISM requieren administrador. El cierre de procesos puede perder trabajo sin guardar.

El portátil RC8 carece de firma Authenticode. SmartScreen o el antivirus pueden advertir al ejecutarlo. Comprueba su procedencia y compara el resultado de Get-FileHash en PowerShell con SHA256SUMS.txt de la misma release. Ante una discrepancia descarta la descarga.

[Historial de cambios](CHANGELOG.md) · [Contribuir](CONTRIBUTING.md)

## Desarrollo

Desde Visual Studio Code, abre la carpeta del proyecto. En la terminal de PowerShell:

```powershell
.\.venv\Scripts\python.exe -B monitor.pyw
```

En un entorno nuevo crea el entorno virtual con `py -m venv .venv` e instala las dependencias de `requirements.txt`. Ejecuta las pruebas con `python -B -m unittest discover -s tests` y `python -B tests/ui_smoke.py` usando ese entorno.

## Compilación

En PowerShell, desde la raíz y con Python 3.14 x64, prepara las herramientas de la RC8:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
$icono = (Resolve-Path optimizer_jhk/jhk.ico).Path
.\.venv\Scripts\python.exe -m PyInstaller --onefile --windowed --noupx --icon $icono --add-data "$icono;optimizer_jhk" --exclude-module matplotlib --exclude-module numpy --exclude-module resvg_py --name optimizer.JHK-1.0.0-rc8-portable --distpath dist/portable --workpath build/onefile-1.0.0-rc8 --specpath build monitor.pyw
```

[Pruebas y límites conocidos](docs/VALIDATION.md) · [Arquitectura y datos locales](docs/ARCHITECTURE.md)

### Preparar la release local

Ejecuta `./tools/release.ps1` desde PowerShell después de instalar las dependencias de compilación. El directorio `dist/release-1.0.0-rc8` contiene el portátil, el código fuente, la licencia y las sumas SHA-256. Al enviar la etiqueta `v1.0.0-rc8` sobre el commit validado, el flujo de Windows verifica la versión, ejecuta las pruebas y prepara un borrador de GitHub Release.

## Licencia y publicación

El código propio de optimizer.JHK se distribuye bajo la GNU General Public License, versión 3 (GPL-3.0-only). Consulta el [texto completo de la licencia](LICENSE). Las dependencias conservan sus respectivas licencias.

## Referencias técnicas

- https://docs.python.org/3/library/tkinter.html
- https://learn.microsoft.com/en-us/windows/win32/api/psapi/nf-psapi-getperformanceinfo
- https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-performance_information
