# Estado de validación — 19 de noviembre de 2026

## Monitor 0.2 · 20 de noviembre de 2026

Verificado en Windows 11 x64 con muestras reales de RAM, CPU, disco y memoria por proceso. Pasaron 31 pruebas de lógica y la comprobación gráfica con lecturas lentas, fallos parciales, pausa, cierre y disposición en una y dos columnas. El ejecutable portátil abrió su ventana, respondió y cerró en este equipo. Su conjunto de trabajo observado con la ventana minimizada fue de 33,7 MiB en una muestra. Queda pendiente la verificación en una instalación limpia de otro equipo y en ARM64. Las anotaciones siguientes describen versiones anteriores.

Entorno: Python 3.14.3, Tkinter 8.6, Windows, ejecución sin paquetes externos.

## Alcance

- Pruebas unitarias de métricas, conversión de páginas a bytes, errores de API
  sustituida, aprobación, planes obsoletos, reversión y detención tras fallo.
- Ejecución de consola con --demo.
- Prueba de controles Tkinter en ventana oculta: inicio ficticio, vista previa,
  aprobación, rechazo sin aprobación, fallo con reversión y reinicio del laboratorio.
  El lector real se sustituyó por una función que falla si alguien lo invoca.

Estas pruebas se ejecutan como programas normales en el equipo de desarrollo,
con efectos simulados en objetos en memoria. No constituyen pruebas dentro de una VM.
No se han invocado consultas de memoria real ni acciones modificadoras del sistema.

## Pendiente

- Escalado DPI en varios monitores, navegación completa por teclado y lectores de pantalla.
- Integración de la API de lectura en una VM y comparación con contadores de Windows.
- Medición del consumo propio de la herramienta.
- Empaquetado, firma, licencia definitiva y publicación.
- Toda optimización real y su validación en una VM aislada.

No hay evidencia todavía de que esta aplicación mejore el rendimiento del sistema.

## Actualización de interfaz

Se revisaron visualmente las pantallas Resumen, Laboratorio y Actividad en Windows.
Se adoptó una identidad original azul/turquesa con tarjetas y barra lateral, inspirada
en la organización de la referencia aportada por el usuario. No se incorporaron sus
imágenes, logotipo ni código. La aplicación sigue utilizando solo la biblioteca estándar.
Las pruebas gráficas cubren navegación, tarjetas, historial y el flujo de simulación.
