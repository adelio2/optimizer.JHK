# Arquitectura y validación

## Monitor 0.2

Las dos entradas son `monitor.pyw` para el ejecutable gráfico y `start.py` para el código fuente. La interfaz consume `LiveSampler`, que consulta Windows a través de ctypes y conserva únicamente el intervalo anterior de CPU. `SingleFlight` limita cada tipo de consulta a una operación pendiente y entrega el resultado al hilo de Tk. La lista de procesos se consulta por separado a petición del usuario. Se cierran los identificadores de Windows después de cada lectura. Los ensayos de laboratorio están en la carpeta de pruebas. Las decisiones siguientes corresponden al prototipo anterior y al diseño futuro.

## Decisión inicial

Se adopta Python y Tkinter en lugar de C# y WPF para el primer prototipo, a petición
del usuario. Se utilizan únicamente módulos estándar: tkinter, ctypes, dataclasses,
argparse, json y unittest. SQLite, ETW, empaquetado y dependencias adicionales quedan
aplazados hasta que exista una necesidad concreta.

Python facilita iterar, pero el consumo de nuestra propia herramienta deberá medirse.
No se promete que consuma menos que una implementación equivalente en C#.

## Separación de responsabilidades

La interfaz consume snapshots y resultados; no contiene operaciones de modificación
del sistema. El lector Windows se invoca únicamente por una acción explícita o la
opción --read-only. La importación y el modo de demostración no cargan DLLs de Windows.

El laboratorio trabaja con un objeto booleano ficticio, una revisión incremental y
resultados en memoria. Rechaza planes antiguos y destinos desconocidos. Su reversión
solo demuestra la lógica; no equivale a una transacción atómica del registro o los
servicios de Windows. No hay motor privilegiado en esta versión.

## Fases de pruebas

1. Pruebas unitarias con datos ficticios, API Win32 sustituida y errores inyectados.
2. Comprobación de interfaz en modo ficticio; no se prueba ninguna acción modificadora.
3. Integración del lector real en una VM desechable, comparando contadores equivalentes
   con herramientas de Windows y registrando versión, arquitectura y permisos.
4. Solo cuando se diseñe un ejecutor real: VM dedicada, checkpoint previo, prueba por
   acción y recuperación tras cierre forzado, error parcial y reinicio.
5. Medición repetida antes/después, con carga comparable y coste de la propia app.

Una VM reduce el riesgo; no garantiza aislamiento absoluto. Para las pruebas de
modificación se usarán red deshabilitada, portapapeles y carpetas compartidas
deshabilitadas, sin credenciales personales ni discos del anfitrión conectados.
Los recursos se entregarán mediante una imagen de solo lectura cuando sea viable.
La detección de virtualización no es una frontera de seguridad y no sustituye esta
configuración. Un punto de restauración tampoco reemplaza un checkpoint o backup.

Windows Sandbox solo se contemplará para pruebas compatibles con su ciclo de vida;
los reinicios persistentes y recuperación se validarán en una VM completa.
Una VM no permite demostrar mejoras de FPS ni evaluar fielmente la GPU del portátil.
No se han creado VMs ni activado características de Windows en el equipo del usuario.

## Condiciones para añadir modificaciones reales

- Alcance de cada acción, documentación oficial y compatibilidad comprobada.
- Aprobación vinculada a un plan concreto y revalidación del estado antes de actuar.
- Lista cerrada de acciones, parámetros validados y mínimo privilegio.
- Registro persistente de recuperación antes de cada cambio.
- Resultado de reversión verificado; fallos visibles y detención ante incertidumbre.
- Pruebas de reinicio y errores parciales dentro de la VM.
- Ninguna publicación estable basada únicamente en pruebas simuladas.

## Límites de autoridad

El trabajo se limita a C:\optimizer.JHK. Instalar dependencias globales, habilitar
virtualización, publicar en GitHub o ejecutar modificaciones reales requiere una
decisión explícita adicional. No se ejecutan pruebas destructivas en el anfitrión.
