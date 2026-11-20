# optimizer.JHK

Prototipo 0.1 en Python para diagnosticar memoria y ensayar cambios ficticios.
**Todavía no aplica optimizaciones reales ni ha sido validado para modificar Windows.**

## Ejecutar

Requiere Python 3.11 o posterior con Tkinter. Desarrollo inicial: Python 3.14.3,
Tkinter 8.6, Windows. No se necesita instalar paquetes ni ejecutar como administrador.
Desde `C:\optimizer.JHK`:

```powershell
python -B start.py
```

La interfaz inicia con datos ficticios. El botón **Leer memoria real** realiza una
consulta manual a Windows; es opcional y solo lee contadores globales de memoria.
No se recopilan nombres de usuario, rutas personales ni listas de procesos.

Modo de consola con datos ficticios:

```powershell
python -B start.py --demo
```

Consulta real opcional de solo lectura:

```powershell
python -B start.py --read-only
```

Pruebas sin consultar ni modificar el sistema operativo:

```powershell
python -B -m unittest discover -s tests -v
```

Prueba explícita de controles de la interfaz, en una ventana oculta y con datos ficticios:

```powershell
python -B tests/ui_smoke.py
```

## Lo que contiene

- Interfaz oscura original, con acentos turquesa y navegación lateral.
- **Resumen:** tarjetas de memoria, observaciones y consulta manual.
- **Laboratorio:** vista previa, escenario de error y confirmación separados en tarjetas.
- **Actividad:** resultados de los ensayos de esta sesión, incluso tras reiniciar el laboratorio.
- Contenido desplazable para acceder a los controles en ventanas pequeñas (mínimo 900 × 640).

- Panel de RAM utilizable, disponible, ocupada y memoria comprometida/límite.
- Datos demostrativos claramente marcados.
- Indicadores orientativos: menos del 15 % disponible o compromiso >= 90 %.
  Son umbrales de revisión, no pruebas de lentitud, fugas ni recomendaciones de compra.
- Laboratorio en memoria: vista previa, aprobación, conflicto de estado, acceso
  denegado, fallo de verificación, reversión y reversión fallida.
- Consultas Win32 mediante ctypes, sin dependencias de terceros.

La RAM utilizable puede ser inferior a la instalada. La memoria comprometida no
es el tamaño del archivo de paginación ni la RAM física ocupada. No se suman esos
valores. Las muestras en vivo son manuales, no hay medición de tendencias todavía.

## Límites de esta versión

No contiene un ejecutor real, elevación de permisos, limpieza, edición del registro,
cierre de procesos, modificación de servicios, red, telemetría o persistencia.
La simulación no demuestra que una futura modificación real sea segura.
No mide todavía CPU, disco, procesos individuales, compresión ni fallos de página.
No incluye detección fiable de fugas, benchmarks ni mejoras de rendimiento probadas.
No instala tareas, servicios o aplicaciones de inicio. El historial visible se pierde
al cerrar la aplicación; reiniciar el laboratorio conserva el registro de la sesión.

Todos los archivos del proyecto están dentro de esta carpeta. `-B` evita generar
archivos de bytecode. Python y Windows pueden mantener registros propios ajenos al
control de la aplicación; no se promete que un proceso no produzca ningún efecto
secundario del sistema operativo.

## Organización

```text
start.py                         Entrada
optimizer_jhk/diagnostics.py      Datos y lector Win32 de solo lectura
optimizer_jhk/simulation.py       Laboratorio ficticio sin APIs de modificación
optimizer_jhk/ui.py               Interfaz Tkinter
optimizer_jhk/__main__.py         Consola y selección de modo
tests/test_core.py               Pruebas con datos y APIs falsas
docs/ARCHITECTURE.md              Decisiones y fases de validación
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
