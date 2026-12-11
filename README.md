# optimizer.JHK

Aplicación de diagnóstico y mantenimiento local para Windows x64, pensada para equipos con poca RAM. La versión portátil se abre directamente y lleva Python incluido.

![Mi equipo](docs/captura-mi-equipo.png)
![Limpieza](docs/captura-limpieza.png)

## Descargar para Windows

1. Abre [Descargas oficiales en GitHub Releases](https://github.com/adelio2/optimizer.JHK/releases).
2. Elige la versión que quieras probar y despliega **Assets**.
3. Descarga el archivo que termina en **-portable.exe** y ábrelo.

Si la versión solo ofrece código fuente, su ejecutable está pendiente de publicación. **Code > Download ZIP** descarga los archivos del proyecto.

El portátil no tiene firma Authenticode. SmartScreen o el antivirus pueden advertir al ejecutarlo. Compara el resultado de `Get-FileHash` en PowerShell con `SHA256SUMS.txt` de la misma release. Si no coinciden, descarta la descarga.

## Qué puedes hacer

| Sección | Función |
|---|---|
| Mi equipo | Revisa el espacio recuperable y las posibles aplicaciones de inicio manual. Muestra RAM, disco e inicio con icono y texto. |
| Limpieza | Elimina temporales `.tmp` de más de 7 días y `.log` de más de 30 días en Temp, y volcados `.dmp` de más de 30 días en CrashDumps. Permite consultar el sistema y ejecutar SFC o DISM con confirmación. |
| Inicio | Muestra el registro Run del usuario, las carpetas Inicio y las tareas de inicio de sesión. Permite mover y restaurar accesos directos y cambiar el estado de tareas compatibles de tu cuenta. |
| Rendimiento | Métricas y gráficas en vivo de CPU, RAM, paginación y disco. |
| Procesos | Tabla ordenable por RAM o CPU, búsqueda, prioridad y cierre o reinicio de procesos de tu sesión. |
| Modo juego | Guarda un perfil de programas, revisa qué instancias se cerrarían, aplica los cambios y restaura la prioridad y el plan de energía registrados durante la sesión. |
| Sesión y energía | Plan de energía, transferencias BITS de tu cuenta y tareas diarias compatibles. |
| Equipo y discos | Hardware, sensores, discos y su fiabilidad, y análisis del equipo. |
| Herramientas | Miniaturas, Papelera, caché de Chrome y Edge, caché de Windows Update, archivos grandes, duplicados, aplicaciones instaladas, efectos visuales, plan de ahorro y revisión semanal. |
| Comparar | Guarda mediciones Antes y Después, muestra causas probables con evidencia y permite copiar o exportar la comparación. |
| Informe | Resumen por secciones que se puede copiar al portapapeles. |

Antes de borrar, cerrar procesos, cambiar el inicio o ejecutar una reparación aparece una ficha que explica qué hace la acción, qué repercusiones puede tener y cómo revertirla. Puedes elegir **Continuar** o **Cancelar**. El botón **Guía** permite leer las fichas sin ejecutar nada.

## Seguridad de la limpieza

- Cada categoría solo actúa en su carpeta autorizada. Se rechazan carpetas redirigidas, enlaces simbólicos y uniones.
- La vista previa es de solo lectura. Antes de borrar, JHK comprueba que cada archivo siga siendo el mismo que viste.
- Los archivos modificados, en uso o con enlaces adicionales se conservan, y el resultado agrupa los omitidos por causa.
- El borrado es definitivo y requiere confirmación.

## Permisos

Usa una cuenta normal para limpiar tus archivos y administrar procesos de tu sesión. SFC, DISM y la limpieza de la caché de Windows Update requieren abrir JHK como administrador. El cierre de procesos puede perder trabajo sin guardar.

## Avisos y atajos

- `✓ Seguro`: consultas y ajustes de bajo impacto.
- `▲ Precaución`: revisa antes los archivos, programas o preferencias afectados.
- `✕ Solo expertos`: reparaciones y limpieza de las descargas de Windows Update. Exigen reconocer las consecuencias.

Atajos: `Ctrl+1..7` o `Alt+1..7` cambian de sección, `F1` abre la Guía y `Esc` cierra los diálogos. En ventanas estrechas, el botón **Menú** abre las mismas secciones.

## Compilar desde el código

Con Python 3.14 x64, en PowerShell y desde la raíz del proyecto:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests
./tools/release.ps1
```

`release.ps1` deja en `dist/release-<versión>` el portátil, el código fuente, la licencia y las sumas SHA-256. Al enviar la etiqueta `v<versión>`, el flujo de Windows ejecuta las pruebas y prepara un borrador de GitHub Release con las notas de esa versión.

## Más información

[Historial de cambios](CHANGELOG.md) · [Contribuir](CONTRIBUTING.md) · [Seguridad](SECURITY.md) · [Pruebas y límites conocidos](docs/VALIDATION.md) · [Arquitectura y datos locales](docs/ARCHITECTURE.md) · [Sistema de diseño](docs/DESIGN_SYSTEM.md)

## Licencia

El código propio de optimizer.JHK se distribuye bajo la GNU General Public License, versión 3 (GPL-3.0-only). Consulta el [texto completo](LICENSE). Las dependencias conservan sus licencias.

[Mediciones, umbrales y límites de Comparar](docs/DIAGNOSTICO.md)

En **Comparar**, mide Antes. Si hay presión de memoria, elige una ventana de tu cuenta y revisa su cierre. JHK solicita el cierre normal y comprueba si la ventana desaparece. Para poco espacio o retrasos documentados del inicio, abre la herramienta correspondiente. Mide Después en las mismas condiciones.

Desde **Comparar → Abrir plan para poca RAM**, revisa el inicio por retraso documentado y los navegadores por ruta de instalación. Los cambios del plan quedan asociados a la fecha de Antes.
