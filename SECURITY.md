# Política de seguridad

## Versiones con soporte

Solo se corrigen fallos en la versión más reciente publicada en [Releases](https://github.com/adelio2/optimizer.JHK/releases).

## Cómo reportar una vulnerabilidad

Usa **Security > Report a vulnerability** en la página del repositorio para enviar el aviso de forma privada. No publiques detalles de la vulnerabilidad en un issue abierto.

Incluye la versión de optimizer.JHK, la versión de Windows, los pasos para reproducir el problema y su efecto (por ejemplo, un archivo borrado fuera de la carpeta autorizada).

## Qué se considera un fallo de seguridad

- Borrar o modificar archivos fuera de las carpetas autorizadas de cada categoría.
- Seguir enlaces simbólicos o uniones durante la limpieza.
- Ejecutar acciones con privilegios de administrador sin aviso.
- Ejecutar comandos a partir de datos no confiables.

## Descargas

El portátil no tiene firma Authenticode. Compara siempre el resultado de `Get-FileHash` con `SHA256SUMS.txt` de la misma release.
