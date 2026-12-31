# Seguridad

## Roles

| Permiso | admin | jefatura | personal | director |
|---|:---:|:---:|:---:|:---:|
| Leer actividades, expedientes, monitoreo, producción y equipo | Sí | Sí | Sí | No |
| Crear y editar actividades, dar seguimiento a expedientes | Sí | Sí | Sí | No |
| Leer el directorio | Sí | Sí | Sí | Su institución |
| Editar el directorio | Sí | Sí | No | Su institución |
| Eliminar o restaurar lo de otras personas | Sí | Sí | No | No |
| Leer la auditoría | Sí | Sí | No | No |
| Consultar indicadores, definiciones y calidad de los datos | Sí | Sí | Sí | No |
| Indicadores del Libro de Reclamaciones | Sí | Sí | No | No |
| Avance y resultados de los concursos | Sí | Sí | Sí | No |
| Aprobar o rechazar definiciones | Sí | Sí | No | No |
| Preparar y aprobar informes de monitoreo propios | Sí | Sí | Sí | No |
| Aprobar informes de otras personas | Sí | Sí | No | No |
| Dar de alta y de baja a personal y jefatura | Sí | No | No | No |
| Ver todos los reclamos | Sí | Sí | No | No |
| Asignar los reclamos y responder cualquiera | Sí | No | No | No |
| Ver y responder un reclamo a su cargo | Sí | Sí | Sí | No |
| Buscar en documentos públicos y abiertos a todos | Sí | Sí | Sí | Sí |
| Buscar en documentos del equipo | Sí | Sí | Sí | No |
| Buscar en documentos de la jefatura | Sí | Sí | No | No |

La matriz está en [`permisos.py`](../src/servicios/agebatp/personas/permisos.py). Lo que no aparece allí está prohibido. Los roles
`admin` y `director` solo se otorgan desde la línea de comandos.

`admin` y `jefatura` pueden aprobar definiciones. Como `admin` también las publica, una misma persona puede hacer las dos cosas: el control es
el registro de quién decidió cada versión y cuándo, que se muestra con la definición y queda en la auditoría.

El rol se guarda en PostgreSQL y nunca se lee de Firestore. La API puede dar de alta a personal y jefatura; la base le impide crear o modificar
a quien tiene otro rol, aunque el código fallara. Ningún otro servicio puede cambiar un rol.

## Controles

| Riesgo | Control |
|---|---|
| Token falso, vencido o de otro servicio | Firma asimétrica, emisor, destinatario exacto y vigencia de cinco minutos |
| Se filtra la clave de una persona | Segundo factor obligatorio, claves de 12 caracteres o más y bloqueo por intentos repetidos |
| Otra cuenta consigue el correo de una persona | Después del primer ingreso manda el identificador de la cuenta, no el correo |
| Una aplicación desconocida se registra | Solo se aceptan direcciones de Claude, ChatGPT y del propio equipo, con PKCE y consentimiento |
| La persona solo quiere consultar | Los cambios exigen el alcance `agebatp:escribir`; sin él, las herramientas de cambio no aparecen |
| Un texto guardado intenta dar órdenes al modelo | Los permisos no dependen del modelo, y eliminar exige un segundo paso |
| Se elimina algo por error | Todo pasa a la papelera en la misma transacción. No hay borrado definitivo por MCP |
| Un error del servidor intenta cambiar roles o borrar la auditoría | La base se lo niega: el rol `agebatp_mcp` no tiene ese permiso |
| Alguien cambia una definición aprobada | La publicación se detiene; un cambio exige una versión nueva y otra aprobación |
| Un filtro intenta alterar una consulta | Las reglas salen del repositorio y lo que escribe la persona viaja como parámetro |
| Alguien busca en un documento reservado | El acceso se filtra dentro de la consulta: el fragmento no sale de la base |
| Un documento trae órdenes ocultas para el modelo | Los permisos no dependen del modelo. En la web, Model Armor lo revisa y todo cambio posterior espera la aprobación de la persona |
| El agente inventa una cifra o una fuente | Se compara con los datos consultados; si no aparece, la respuesta no se muestra |
| El agente filtra datos en un enlace | Se quitan todos los enlaces de sus respuestas |
| Alguien lee la conversación de otra persona | Cada consulta filtra por su dueña o dueño; ni la administración las ve en la web |
| Alguien se hace pasar por el agente de WhatsApp | Firma de Google, destinatario exacto y una única cuenta de servicio. Sin configurarla, el canal está cerrado |
| Alguien toma el teléfono de una persona del equipo | Sin verificarse en la página no llega a este agente; la sesión dura una hora y nunca cambia datos |
| Se intercepta una contraseña nueva | No existe: Firebase envía un enlace y la persona la elige |
| Alguien llama directo a la preparación de informes | Cloud Run solo acepta a la identidad de la cola |
| Un archivo dañino agota la memoria | Límites de tamaño, páginas y descompresión, y tres intentos como máximo, en una tarea aparte del MCP |
| Una persona o un agente consulta sin parar | Cuota por persona y por minuto, compartida entre instancias |
| Un sitio web ajeno llama al servidor | Se comprueban las cabeceras `Host` y `Origin` |
| Alguien sin cuenta satura la API con archivos | El token y el tamaño se comprueban antes de leer el contenido |
| Un error interno revela datos | El cliente recibe un mensaje genérico; el detalle queda en los registros |
| Se filtra una clave de despliegue | No hay claves: GitHub entra con un token de corta duración, solo desde `main` y el entorno `produccion` |

## Datos personales

Los modelos de IA reciben solo los datos que la persona conectada puede ver. Antes de salir, el servidor:

- reemplaza los DNI por sus tres últimos dígitos, también dentro de los textos que los nombran como DNI;
- entrega de los reclamos solo el código, el plazo y el responsable, y de los concursos, la institución y el trabajo, nunca los estudiantes;
- quita firmas, imágenes, claves, enlaces a archivos y los campos de contacto personal de fichas e informes.

En los documentos se oculta todo número de ocho cifras que esté suelto, aunque no diga "DNI", antes de guardar el texto y de calcular los
vectores. El archivo original conserva sus datos y solo lo lee la tarea de carga.

En los informes de monitoreo, Gemini lee la ficha completa, con sus nombres, para transcribirla. Al redactar recibe «Docente 1» en lugar del
nombre.

Al aprobar un informe, el PDF o la foto de cada ficha pasa al Drive de la jefatura, y la copia temporal se borra cuando Drive confirma que está
completa. En PostgreSQL quedan todo lo que se leyó y lo que la persona aprobó; la base no permite dar una ficha por borrada sin esos datos.
Nada de esto tiene fecha de borrado, porque el área responde pedidos de información de años anteriores.

Las fichas tienen nombres, DNI y firmas. En Drive nunca se comparten por enlace. El permiso es `drive.file`, que no deja ver el resto de la
cuenta, está en Secret Manager y solo lo lee `agebatp-fichas`.

Las conversaciones se guardan en PostgreSQL y se borran tras seis meses sin uso. Los textos que revisa Model Armor no se guardan en registros.

Google procesa el contenido de los documentos: Document AI lee las páginas escaneadas en la región `us`, y Gemini calcula los vectores en la
ubicación `global`, que no garantiza un país. No subas documentos cuyo contenido no pueda salir del Perú sin una decisión de la institución.

En un [servidor propio](servidor-propio.md), el contenido lo procesa Cloudflare en lugar de Google, y lo escaneado se lee en el mismo servidor. Las
fichas completas, con sus nombres, llegan a Cloudflare para transcribirlas. Cambian además tres controles: no hay Model Armor, así que todo
cambio propuesto por el agente espera aprobación; las claves están en las variables de Easypanel y no en Secret Manager; y los servicios
comparten una cuenta de Google, así que solo PostgreSQL mantiene separados sus permisos. El permiso de Drive queda en un archivo del volumen,
que también puede leer la API.

La auditoría guarda los valores anteriores y nuevos de cada cambio. Solo la leen `admin` y `jefatura`.

## Avisar de un problema

No abras un issue. Escribe a la persona dueña del repositorio y no incluyas datos personales reales.
