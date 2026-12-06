# Presupuesto de recursos de optimizer.JHK 0.5

Referencia histórica de la versión 0.5. La RC5 requiere una nueva medición comparativa.

Objetivos de ingeniería en Windows x64. Se miden por separado el reposo, el refresco
de métricas y el análisis manual. El proceso de PowerShell del análisis avanzado
cuenta como coste adicional durante la consulta.

| Escenario | Objetivo |
| --- | --- |
| Interfaz en reposo, tras la primera lectura | ≤80 MiB de conjunto de trabajo del proceso de interfaz y ≤1 % de un núcleo durante 30 s |
| Refresco de métricas cada 3 s | ≤3 % de un núcleo durante 30 s |
| Historial y actividad | Máximo de 60 lecturas gráficas, 3 inventarios de procesos y 128 mensajes de diagnóstico |
| Análisis de Intelligence | Una consulta simultánea, iniciada por el usuario. Espera del proceso de consulta de Windows limitada a 25 s |

CPU se calcula con la diferencia del tiempo de proceso dividida por el tiempo
transcurrido. El conjunto de trabajo incluye memoria compartida. Comparar en
la misma máquina, versión y condiciones de carga. Las mediciones del proceso
de interfaz no son mediciones del árbol completo del ejecutable portátil.
