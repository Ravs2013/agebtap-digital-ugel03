# 0010. Las fichas originales se guardan en el Drive de la jefatura

**Estado:** aceptada

## Contexto

El área necesita los originales para responder pedidos de información de años anteriores, y la jefatura quiere consultarlos y ordenarlos por su
cuenta. Tienen nombres, DNI y firmas.

## Decisión

- La cuenta de la jefatura autoriza al sistema con `drive.file`, que solo da acceso a lo que el sistema crea.
- Las fichas pasan a Drive después de aprobar el informe, cuando la institución y la fecha ya fueron revisadas.
- Lo hace una tarea programada, no la petición de la persona. Si Drive falla, la aprobación no se detiene y la ficha sigue en el depósito.
- La copia temporal se borra solo si la suma de verificación de Drive coincide con la del original.
- Cada archivo y carpeta lleva una marca en `appProperties`. Con ella se evita repetir, aunque alguien cambie los nombres.

## Alternativas

- **Cuenta de servicio**: no tiene espacio propio en Drive. Sirve con unidades compartidas, que exigen Google Workspace.
- **Dejar todo en Cloud Storage**: más simple y más barato, pero la jefatura no podría abrirlo sin el sistema.
- **Carpetas compartidas por enlace**: cualquiera con el enlace vería datos personales.

## Consecuencias

- El archivo depende de una cuenta. Si cambia la jefatura, hay que autorizar otra y transferir lo anterior.
- El espacio de esa cuenta se puede llenar. La tarea falla, avisa y no borra nada.
