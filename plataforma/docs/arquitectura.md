# Arquitectura

## Componentes

| Componente | Qué hace | Identidad y permisos |
|---|---|---|
| `agebatp-mcp` | Atiende a los clientes de IA | Lee y escribe Firestore, y usa los modelos de Google para buscar. En PostgreSQL, rol `agebatp_mcp` |
| `agebatp-api` | Atiende a la web y al agente de WhatsApp: agente, avisos, informes, personal y reclamos | Igual que el MCP, y además Model Armor, cuentas de Firebase y el depósito de informes. Rol `agebatp_api` |
| `agebatp-informes` | Lee las fichas y prepara el borrador. Solo lo llama su cola de Cloud Tasks | Depósito de informes, escribe Firestore, Gemini y Document AI. Rol `agebatp_informes` |
| `agebatp-avisos` | Avisa lo que cambió y envía correos y mensajes, cada cinco minutos | Solo lee Firestore. Claves de correo y WhatsApp. Rol `agebatp_avisos` |
| `agebatp-vencimientos` | Prepara el resumen diario de plazos | La misma identidad que `agebatp-avisos` |
| `agebatp-evaluacion` | Mide al agente. Se ejecuta a mano | La misma identidad que `agebatp-api`, sin escribir |
| `agebatp-fichas` | Pasa las fichas de los informes aprobados al Drive de la jefatura | La misma identidad que `agebatp-informes`, con el permiso de esa cuenta de Drive |
| `agebatp-identidad` | Keycloak: guarda las cuentas, registra clientes y firma tokens | Solo su propia base de datos y sus secretos |
| `agebatp-sincronizador` | Carga en PostgreSQL las entregas de E-SINAD Sync y las semanas de Firestore | Solo lee Firestore y el depósito de entregas. En PostgreSQL, rol `agebatp_sincronizador` |
| `agebatp-documentos` | Lee los documentos nuevos y los deja listos para buscar | Depósito, Document AI, Gemini y lectura de Firestore. En PostgreSQL, rol `agebatp_conocimiento` |
| `agebatp-verificador` | Calcula cada día todas las definiciones | La misma identidad que `agebatp-documentos` |
| `agebatp-migraciones` | Actualiza el esquema y publica las definiciones en cada despliegue | Dueña del esquema |

El servidor y las tareas comparten una imagen y un paquete de Python, porque comparten las reglas. Se despliegan como
servicios distintos, con identidades distintas.

En un [servidor propio](servidor-propio.md), `trabajador` ejecuta las tareas programadas y prepara los informes; cada tarea conserva su rol de
PostgreSQL. Las identidades de Google se reducen a una sola cuenta de servicio.

## Módulos

Cada módulo de `agebatp/` contiene sus modelos, sus consultas y sus reglas. `mcp/` y `api/` son solo entradas: validan quién llama y
traducen la petición. El MCP y el [agente](agente.md) comparten el catálogo de `herramientas/`, con los mismos permisos y las mismas definiciones.

## Recorrido de una llamada

1. El cliente pide el MCP sin token. El servidor responde 401 e indica dónde iniciar sesión.
2. El cliente se registra en Keycloak, la persona entra con su clave y su segundo factor, y autoriza el acceso.
3. Keycloak firma un token de cinco minutos, válido solo para este servidor.
4. El servidor comprueba firma, emisor, destinatario, vigencia y correo verificado.
5. Busca a la persona en PostgreSQL. La primera vez la enlaza por correo; después, por el identificador de la cuenta.
6. Cuenta la consulta en su cuota, revisa su permiso y, si es un cambio, lo anota como iniciado.
7. Ejecuta la herramienta y registra el resultado en la auditoría.

El servidor no guarda nada entre llamadas. Las confirmaciones y las cuotas están en PostgreSQL, así que una petición puede llegar a
cualquier instancia.

## Datos

| Dato | Dónde se escribe | Motivo |
|---|---|---|
| Personas, roles, auditoría, confirmaciones, cuotas | PostgreSQL | Necesitan restricciones, transacciones y permisos por columna |
| Expedientes, movimientos, documentos | PostgreSQL, cargados desde las entregas de E-SINAD Sync y Firestore | Se cruzan y se buscan por varios campos |
| Seguimiento de expedientes | PostgreSQL | Es del área; una carga nueva de E-SINAD no lo borra |
| Definiciones, aprobaciones y verificaciones | PostgreSQL, publicadas desde el repositorio | Se versionan, y la base impide cambiar lo aprobado desde el MCP |
| Texto y vectores de los documentos | PostgreSQL | El acceso, las palabras y el significado se filtran en una sola consulta |
| Conversaciones, recuerdos, avisos, envíos y plazos de reclamos | PostgreSQL | Pertenecen a una persona o necesitan no repetirse |
| Exportaciones de E-SINAD desde 2023 | Cloud Storage | Son el respaldo digital: nadie las modifica y con ellas se reconstruye el histórico |
| Fichas recibidas e informes en Word | Cloud Storage | Son archivos, en un depósito al que solo entran dos servicios |
| Fichas de informes aprobados | Google Drive de la jefatura | Ella las consulta y las ordena sin depender del sistema |
| Lo leído de cada ficha y lo aprobado | PostgreSQL | Se conserva aunque falte el archivo o cambie el informe |
| Archivos originales | Cloud Storage | Son la fuente para volver a leerlos |
| Actividades, directorio, fichas, informes, producción semanal | Firestore | La web actual los lee y escribe |

Los servicios conservan los nombres de campo de la web actual (`title`, `date`, `progreso`) para que ambos funcionen a la vez. La traducción
está en un solo lugar: el módulo de cada dato.

### Expedientes

La web guarda de cada movimiento de E-SINAD solo la persona y una clave de texto con siete campos unidos. La copia recupera esos campos,
descarta los repetidos y registra cuántos no pudo leer. Es repetible: una semana sin cambios no se vuelve a escribir, y si Firestore no
devuelve ninguna semana, no se borra nada.

El histórico completo llega por otro camino. E-SINAD Sync, un servicio aparte, deja en un depósito privado
todas las filas que exporta del portal, por rango de fechas y desde 2023, también las de personas que ya no están en el equipo:

- Los días de una entrega se toman del portal y reemplazan lo copiado de la web para esos días.
- Si una entrega trae muchas menos filas que las guardadas, solo se agrega lo nuevo y se avisa. Una exportación cortada no borra nada.
- Un expediente es *histórico* si nadie del equipo lo movió desde 2026 y el área no le dio seguimiento. Se encuentra al buscar por texto o por
  fecha de ingreso, pero no cuenta en los indicadores de expedientes ni en los avisos de plazos.
- Los documentos siguen en Drive. La base guarda el enlace de cada carpeta y solo la web lo entrega; el agente sabe si existe, no cuál es.

El motivo está en la [decisión 0011](adr/0011-historico-completo-de-esinad.md).

### Definiciones y documentos

Los indicadores leen Firestore en el momento, con las mismas funciones que las demás herramientas, y lo cruzan con PostgreSQL en una sola
consulta. No hay una copia que pueda dar otra cifra. El detalle está en [capa semántica](capa-semantica.md) y [documentos](documentos.md).

## Capacidad

Estos valores son los de Google Cloud. En un servidor propio hay una instancia de cada servicio y el límite es el
[cupo diario de IA](servidor-propio.md#qué-se-puede-gastar).

Cada instancia del MCP atiende hasta 80 peticiones a la vez y abre hasta 5 conexiones a PostgreSQL. Con los valores iniciales hay entre 1 y
10 instancias. Para subir el máximo hay que aumentar también el tamaño de la base.

La API atiende hasta 40 a la vez por instancia, entre 1 y 5 instancias. Los informes se preparan de tres en tres; los demás
esperan en la cola.

Keycloak usa una sola instancia. Si se detiene, quienes ya tienen un token siguen trabajando hasta cinco minutos, y Cloud Run la reemplaza.

Un indicador de Firestore lee la colección completa en cada consulta. Con los miles de registros que tiene el área es rápido y evita copias;
si una colección pasa de unas decenas de miles, conviene copiarla a PostgreSQL como se hace con E-SINAD.
