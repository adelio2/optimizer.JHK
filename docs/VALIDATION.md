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
