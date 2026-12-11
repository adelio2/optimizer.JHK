# Diagnóstico y comparación

Abre Comparar y mide Antes con el equipo en reposo. Haz el cambio por separado y mide Después con las mismas aplicaciones, alimentación y carga. Se presenta la última captura de cada etiqueta. Cada JSON permanece en %LOCALAPPDATA%/optimizerJHK/snapshots con fecha UTC. Contiene nombres de procesos y aplicaciones de inicio. El CSV se guarda solo en el destino elegido.

La CPU se mide por diferencias de tiempo del sistema durante 30 segundos. La captura intenta cuatro lecturas espaciadas de paginación, ocupación y cola del volumen de Windows. Los sensores opcionales proceden de LibreHardwareMonitor u OpenHardwareMonitor. La frecuencia base solo se acepta si el modelo de CPU declara explícitamente GHz nominales. La frecuencia actual procede del sensor o, si falta, del valor comunicado por Windows. La regla térmica exige el sensor. Las consultas de inicio, hardware y eventos pueden prolongar la captura. Un valor ausente se guarda como null y se presenta como N/D.

Los umbrales editables están en Thresholds, en optimizer_jhk/snapshot_rules.py. Son criterios de investigación, no límites del fabricante.

| Indicio | Umbral y motivo |
|---|---|
| Presión de memoria | RAM disponible <10 % y ≥50 páginas/s. Exige escasez junto con movimiento de páginas; la paginación incluye archivos mapeados. |
| Disco mecánico | HDD identificado en la unidad del sistema. La latencia mecánica puede afectar el acceso aleatorio. |
| Disco casi lleno | <15 % libre. Reduce el margen para temporales y actualizaciones. |
| Posible límite térmico | ≥3 muestras durante ≥15 s, todas ≥90 °C y <70 % de la frecuencia base, CPU media ≥25 %. Reduce los avisos por ahorro de energía o un pico breve. |
| Carga de arranque | ≥5 s sumados de degradación en eventos 101 vinculados al último evento 100. Las actividades pueden solaparse; no equivale a segundos recuperables. Otros eventos 102–110 se conservan como evidencia sin atribuirlos a aplicaciones. |
| Navegadores | RSS visible sumado ≥30 % de RAM. Señala concentración, aunque las páginas compartidas pueden contarse varias veces. |
| Hibernación | Archivo ≥1 GiB. Explica una reserva de almacenamiento, sin inferir un problema de velocidad. |
| Reinicio | Windows Update declara reinicio pendiente. Es una condición de mantenimiento comprobable. |

La comparación muestra cambios en unidades originales y en porcentaje relativo al valor Antes. Para porcentajes, el cambio absoluto son puntos porcentuales. Si Antes vale cero se omite la diferencia relativa. Se advierte si la RAM utilizable cambia, si alguna muestra comenzó antes de 300 s desde el arranque o si la CPU media alcanzó el 25 %. Datos básicos ausentes también impiden calificar las condiciones como comparables. CPU alta en reposo aparente puede ser trabajo en segundo plano. Una diferencia entre dos capturas no prueba que el cambio la causara.

