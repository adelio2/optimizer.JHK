# optimizer.JHK

Aplicación de diagnóstico y mantenimiento local para Windows x64. La versión portátil se abre directamente y lleva Python incluido.

## Descargar para Windows

1. Abre [Descargas oficiales en GitHub Releases](https://github.com/adelio2/optimizer.JHK/releases).
2. Elige la versión que quieras probar y despliega **Assets** (archivos de la versión).
3. Descarga el archivo que termina en **-portable.exe** y ábrelo en tu PC. El nombre incluye la versión publicada.

Si la página está vacía o la versión solo ofrece código fuente, el ejecutable de esa versión está pendiente de publicación. **Code → Download ZIP** descarga los archivos del proyecto.

La versión de desarrollo RC14 separa las gráficas, los procesos y el perfil de juego. **Equipo y discos** ofrece consultas manuales de hardware y acceso al análisis. **Volver** recupera la ruta anterior.

## Qué puedes hacer con JHK

- **Mi equipo** reúne el espacio recuperable y las posibles aplicaciones de inicio manual. La revisión, la vista previa y el resultado aparecen en la misma tarjeta.
- **Rendimiento** muestra las métricas y gráficas en vivo. En **Procesos**, la tabla permite ordenar por RAM o CPU, buscar un programa y revisar sus datos antes de detenerlo o reiniciarlo.
- **Inicio** reúne el registro Run del usuario, las carpetas Inicio personal y común, y las tareas de inicio de sesión. Cada fila identifica su origen. JHK permite mover y restaurar archivos de Inicio y cambiar el estado de tareas compatibles de la cuenta. Las columnas indican si la entrada está activada al iniciar sesión y si se detecta en ejecución. El filtro de solo lectura incluye las tareas protegidas y los bloqueos detectados de Windows.
- **Revisar mi equipo**, en Equipo, abre una vista previa con categorías independientes. Revisa archivos .tmp de más de siete días, .log de más de treinta días en Temp y volcados .dmp de más de treinta días en CrashDumps del usuario. El borrado requiere confirmación. El resultado indica el tamaño lógico eliminado por categoría.
- **Limpieza** también permite consultar el sistema y ejecutar SFC o DISM con confirmación.

En ventanas estrechas, el botón **Menú** abre las mismas secciones. Análisis muestra las fuentes que respondieron, las lecturas pendientes y un acceso a la herramienta correspondiente a cada comprobación. Informe presenta las lecturas por secciones y permite copiarlas al portapapeles.

En **Sesión y energía** puedes comparar paginación y actividad del disco, pausar transferencias BITS de tu cuenta, cambiar y restaurar el plan de energía y reprogramar tareas diarias compatibles. En **Procesos** puedes ajustar la prioridad y seleccionar programas. **Modo juego** permite guardar la selección, revisar instancias, aplicar cambios y restaurar los cambios de energía y prioridad registrados durante la sesión. Cargar el perfil permite revisar qué instancias cerrar. En **Inicio** puedes modificar el retraso de tareas personales con un único disparador de inicio de sesión.

![Rendimiento en Windows](docs/rendimiento-rc6.png)

## Permisos y descarga

Usa una cuenta normal para limpiar archivos propios y administrar procesos de tu sesión. Inicio modifica entradas Run de tu cuenta y puede mover accesos directos; las carpetas compartidas dependen de sus permisos. SFC y DISM requieren administrador. El cierre de procesos puede perder trabajo sin guardar.

El portátil RC13 carece de firma Authenticode. SmartScreen o el antivirus pueden advertir al ejecutarlo. Comprueba su procedencia y compara el resultado de Get-FileHash en PowerShell con SHA256SUMS.txt de la misma release. Ante una discrepancia descarta la descarga.

[Historial de cambios](CHANGELOG.md) · [Contribuir](CONTRIBUTING.md)

## RC9: mantenimiento adicional

En **Mi equipo**, Optimizar todo prepara una vista previa de las categorías de temporales. RAM y disco muestran disponibilidad; Inicio refleja coincidencias entre entradas Run y aplicaciones abiertas. El selector Tema guarda la apariencia para el siguiente arranque.

En **Herramientas**, cada limpieza se prepara por separado. Miniaturas excluye bases bloqueadas; Papelera procesa únicamente pares de archivos ordinarios de tu SID en la unidad del perfil. Chrome y Edge requieren cerrar todos sus procesos y solo se consulta Cache_Data de perfiles Default o Profile. Windows Update requiere administrador y servicios wuauserv, BITS, TrustedInstaller y DoSvc detenidos; JHK no los detiene. Se conservan descargas de los últimos siete días. Los archivos y directorios redirigidos se excluyen.

La búsqueda de archivos grandes devuelve hasta 100 rutas y la de duplicados compara SHA-256 por grupos de tamaño; ambas son de lectura. Aplicaciones muestra tamaños estimados que los programas registran; Windows administra la desinstalación y puede pedir elevación. Discos consulta tipo y contadores de fiabilidad disponibles. La sugerencia de revisar fragmentación se limita a HDD.

Efectos visuales modifica dos valores HKCU (MinAnimate y EnableTransparency), con copia local y restauración. El plan de ahorro depende de que Windows lo ofrezca. Para cambiar entre perfiles de JHK restaura primero el anterior. La revisión semanal crea una tarea interactiva de usuario para el domingo a las 18:00 y requiere que la instalación permanezca en la misma ruta. Cada aviso permite cancelar y cada borrado requiere aprobación explícita.

CustomTkinter 5.2.2 proporciona la ventana, navegación y controles adaptativos. darkdetect 0.8.0 es una dependencia de CustomTkinter. Conservamos los Canvas para gráficas y los controles ttk para tablas, selección y accesibilidad. packaging se utiliza también por CustomTkinter.

## Cómo interpretar los avisos y atajos

`✓ Seguro` indica consultas y ajustes de bajo impacto. `▲ Precaución` pide revisar archivos, programas o preferencias afectados. `✕ Solo expertos` identifica reparaciones y limpieza de las descargas de Windows Update. Estas acciones requieren reconocer sus consecuencias antes de continuar. La etiqueta describe la acción, no certifica a la persona ni concede permisos de administrador.

Atajos de teclado: `Ctrl+1..7` o `Alt+1..7` para cambiar entre secciones (`1` Equipo, `2` Procesos, `3` Inicio, `4` Mantenimiento, `5` Análisis, `6` Informe, `7` Rendimiento), `F1` para abrir la Guía y `Esc` para cerrar diálogos.

## Compilación

En PowerShell, desde la raíz y con Python 3.14 x64, prepara las herramientas de la RC10:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
$icono = (Resolve-Path optimizer_jhk/jhk.ico).Path
.\.venv\Scripts\python.exe -m PyInstaller --collect-data customtkinter --onefile --windowed --noupx --icon $icono --add-data "$icono;optimizer_jhk" --exclude-module matplotlib --exclude-module numpy --exclude-module resvg_py --name optimizer.JHK-1.0.0-rc14-portable --distpath dist/portable --workpath build/onefile-1.0.0-rc14 --specpath build monitor.pyw
```

[Pruebas y límites conocidos](docs/VALIDATION.md) · [Arquitectura y datos locales](docs/ARCHITECTURE.md) · [Sistema de diseño y contraste](docs/DESIGN_SYSTEM.md)

### Preparar la release local

Ejecuta `./tools/release.ps1` desde PowerShell después de instalar las dependencias de compilación. El directorio `dist/release-1.0.0-rc14` contiene el portátil, el código fuente, la licencia y las sumas SHA-256. Al enviar la etiqueta `v1.0.0-rc14` sobre el commit validado, el flujo de Windows verifica la versión, ejecuta las pruebas y prepara un borrador de GitHub Release.

## Licencia y publicación

El código propio de optimizer.JHK se distribuye bajo la GNU General Public License, versión 3 (GPL-3.0-only). Consulta el [texto completo de la licencia](LICENSE). Las dependencias conservan sus respectivas licencias.

## Referencias técnicas

- https://docs.python.org/3/library/tkinter.html
- https://learn.microsoft.com/en-us/windows/win32/api/psapi/nf-psapi-getperformanceinfo
- https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-performance_information
