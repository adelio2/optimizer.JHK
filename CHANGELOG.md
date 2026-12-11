# Cambios

## 1.0.0-rc16

Plan de usuario para presión de memoria, navegadores por ruta e inicio por impacto medido.

Limpieza de importaciones sin usar y comprobación con `pyflakes` en el flujo de Windows. Las notas de cada borrador de release usan solo la sección de su versión y las versiones `-rc` se marcan como pre-release. README reorganizado con capturas actuales. Añadidos `SECURITY.md` y plantillas de issues.

## 1.0.0-rc15

Comparación local Antes/Después, diagnóstico por evidencias, captura de 30 segundos, resumen y exportación CSV.

## 1.0.0-rc14

Rutas independientes para rendimiento, procesos, juego, sesión, hardware y herramientas. Carga de controles al abrir y muestreo según la ruta visible.

## 1.0.0-rc13

Reorganización completa del layout en todas las pantallas: contenedor único con ancho máximo de 1100 px, márgenes uniformes, barra de desplazamiento única por página con `CTkScrollbar` del tema y cabecera con botones `Informe`, `Guía` y `Tema` unificados. En **Mi equipo**: tarjeta de hardware con icono, bloques claros con indicadores explicativos, detalle de categorías colapsable y botones agrupados; en **Limpieza**: casillas `CTkCheckBox` con descripción y caja de resultados con estado vacío y altura adaptativa; en **Rendimiento**: barra única de 7 pestañas alineadas (`En vivo`, `Procesos`, `Análisis`, `Optimizar`, `Hardware`, `Lectura manual`, `Herramientas`) y selector compacto en Herramientas.

## 1.0.0-rc12

Sistema de diseño Fluent centralizado (`design.py`) con temas claro/oscuro, acento configurable, escala de 4 px, radios de esquina, tipografía `Segoe UI Variable` / `Segoe UI` (mínimo 11 pt) y contraste WCAG verificado (≥ 4,5:1 en texto y ≥ 3:1 en controles). Tarjetas redondeadas con borde sutil, jerarquía de botones (primario, secundario, peligro) con estados visibles de hover/pulsado/deshabilitado/foco, indicadores con icono y texto (semáforo, avisos y sensores), atajos de teclado (`Ctrl+1..7` / `Alt+1..7`, `F1`) visibles en la guía y escalado DPI en Windows.

## 1.0.0-rc11

Avisos en lenguaje sencillo, niveles de riesgo con texto y color y confirmación reforzada para acciones expertas.

## 1.0.0-rc10

El buscador de duplicados indexa en SQLite temporal, ordena grupos por tamaño de copias adicionales y limita a 20 las rutas visibles por grupo. La ventana reduce las comprobaciones periódicas de apariencia y escala.

## 1.0.0-rc9

Ventana CustomTkinter, temas, indicadores de disponibilidad, vista previa conjunta, cachés adicionales, búsquedas, efectos reversibles, inventarios, ahorro de energía y revisión semanal confirmada.

## 1.0.0-rc8

Guía integrada y fichas de decisión antes de modificar archivos, inicio, procesos, energía, transferencias y reparaciones.

## 1.0.0-rc7

Rendimiento consulta inventario y sensores al abrir Hardware. Las gráficas se actualizan en En vivo; Optimizar y Lectura manual dejan en pausa el muestreo continuo salvo grabación solicitada.

## 1.0.0-rc6

- Rendimiento organiza las métricas, el hardware y las herramientas por pestaña.
- El borrado comprueba la raíz correspondiente a cada categoría antes de procesar el plan. Los archivos omitidos se agrupan por motivo.
- Ambas vistas de limpieza muestran hasta 50 rutas por página. Confirmar aplica la selección completa de categorías.
- Pruebas de Windows, medición de recursos y compilación automatizada disponibles en el repositorio.
