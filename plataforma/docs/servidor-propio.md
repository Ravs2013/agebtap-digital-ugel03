# Servidor propio, sin servicios de pago

Esta es la forma de poner en marcha la versión 2.0 con costo fijo adicional de US$0: corre en un servidor que ya se paga, usa el plan gratuito de
Firebase para la web y el de Cloudflare Workers AI para los modelos. La alternativa en Google Cloud sigue disponible con el mismo código.

> **Estado.** Probado con contenedores y PostgreSQL reales, y con los modelos simulados. Falta probarlo con una cuenta real de Cloudflare, con el
> Firestore del área y dentro de Easypanel. Los límites de cada plan se revisaron el 31 de diciembre de 2026; confírmalos antes de instalar.

## Qué reemplaza a qué

| En Google Cloud | En el servidor propio | Qué cambia |
|---|---|---|
| Cloud Run | Docker Compose en Easypanel | Una instancia por servicio. Si el servidor se cae, la 2.0 también |
| Cloud SQL | PostgreSQL 16 con pgvector | Las copias quedan en el mismo servidor: hay que [descargarlas](#copias-de-seguridad) |
| Cloud Storage | Un volumen del servidor | Usa el disco del servidor |
| Cloud Scheduler y Cloud Tasks | El servicio `trabajador` | Las tareas corren de a una |
| Gemini | Gemma 4 26B en Workers AI | Modelo más sencillo y con cupo diario |
| Gemini Embedding | BGE-M3 | Los vectores no se mezclan: cambiar de modelo exige reindexar |
| Ranking API | BGE Reranker Base | Sus puntajes son otros: hay que calibrar el mínimo |
| Document AI | Tesseract | Lee texto, pero no reconstruye tablas escaneadas |
| Model Armor | Nada | Todo cambio que proponga el agente espera la aprobación de la persona |

El servidor MCP, la búsqueda con re-ranking, la capa semántica, los permisos, la aprobación humana y la comprobación de cifras son los mismos.

## Qué se puede gastar

| Servicio | Límite gratuito | Al llegar al límite |
|---|---|---|
| [Workers AI](https://developers.cloudflare.com/workers-ai/platform/pricing/) | 10 000 neuronas al día. Se renueva a las 7 p. m. de Lima | Falla y no cobra, si la cuenta sigue en el plan Workers Free |
| [Firestore](https://firebase.google.com/pricing) | 50 000 lecturas, 20 000 escrituras y 20 000 eliminaciones al día; 1 GiB | En el plan Spark se detiene y no cobra |
| [Hosting](https://firebase.google.com/pricing) | 10 GB guardados y 360 MB de descarga al día | En el plan Spark se detiene y no cobra |
| [Authentication](https://firebase.google.com/pricing) | 50 000 personas activas al mes | El área está muy por debajo |

**Cuánto alcanza el cupo de IA.** Es una estimación, no una medición: una pregunta al agente usaría unas 300 neuronas, así que alcanzaría para
25 a 30 preguntas al día entre todo el equipo. Un informe con diez fichas usaría unas 1 000. Leer muchos documentos el mismo día también
gasta. Al agotarse, el agente y los informes avisan y esperan a la renovación; la búsqueda sigue por palabras y por números, y la web no se
entera. `PREGUNTAS_POR_PERSONA` evita que una sola persona consuma todo.

**Las lecturas de Firestore se comparten con la web.** Si la 2.0 las agotara, la web también se detendría hasta la medianoche de California
(la madrugada en Lima). Por eso los avisos se revisan cada hora y no cada cinco minutos, y los expedientes se sincronizan cuatro
veces al día. Durante la primera semana mira el consumo cada día en Firebase, en Firestore, pestaña de uso. Si pasa de 35 000, detén
`trabajador` y revisa antes de seguir.

### Cómo evitar un cobro inesperado

- **Una alerta de presupuesto no detiene el gasto: solo envía un correo.** Lo que impide un cobro es no tener facturación activa.
- Deja el proyecto de Firebase en Spark y Cloudflare en Workers Free. No agregues Workers Paid: desde ese momento lo que pase del cupo se cobra.
- Los [topes por servicio de Firebase](https://firebase.google.com/docs/projects/billing/spend-caps) están en versión preliminar, tardan
  minutos en actuar y no cubren todos los servicios. No son una garantía.

### Qué parte de la web necesita facturación

| Funciona en Spark | Necesita el plan Blaze |
|---|---|
| Hosting, inicio de sesión y Firestore | Cloud Functions, como la que sube evidencias de actividades |
| | Cloud Storage de Firebase y Secret Manager |
| | Copias, restauración a un momento anterior y borrado automático (TTL) de Firestore |

Las funciones de la web que llaman a Gemini desde el navegador dependen de otra clave y de su propia facturación. No forman parte de esta guía.

### Por qué no el plan gratuito de Gemini

Google puede usar lo que se envía por ese plan para mejorar sus productos, con revisión humana, y
[pide no enviar datos personales](https://ai.google.dev/gemini-api/terms). Las fichas tienen nombres, DNI y firmas. Cloudflare declara que
[no entrena modelos con el contenido](https://developers.cloudflare.com/workers-ai/platform/data-usage/) que procesa Workers AI. Aun así, el contenido
sale del país: la institución debe estar de acuerdo antes de cargar documentos o fichas reales.

Si más adelante el cupo queda corto, el API de Gemini de pago no usa el contenido para entrenar y admite
[saldo prepagado](https://aistudio.google.com/docs/billing) desde US$5. Exige una cuenta de facturación activa, así que conviene un
proyecto separado del de la web.

## 1. Revisar el servidor

Mira el panel principal de Easypanel en un día normal de trabajo:

| Recurso | Libre como mínimo | Motivo |
|---|---|---|
| Memoria | 3.5 GB | 2.4 GB es el máximo que pueden tomar todos los servicios juntos, y queda 1 GB de reserva para los demás sistemas |
| Disco | 15 GB | Imágenes, base, documentos y copias |
| Procesador | 2 núcleos, con carga promedio menor que su número | Tesseract y Keycloak lo usan por momentos |

Si no alcanza, no instales: primero amplía el servidor o usa otro. Si la memoria usada viene subiendo desde hace días, averigua antes qué sistema
la consume, porque ese margen se seguirá reduciendo. Haz también una copia de los sistemas que ya corren allí.

### Cuánto usa

Medido con los contenedores encendidos, sin documentos y sin Tesseract instalado en la imagen:

| Servicio | En reposo | Límite |
|---|---|---|
| `identidad` | 380 a 440 MB; 475 MB tras 300 ingresos seguidos | 640 MB |
| `trabajador` | 136 MB. Al leer una página escaneada, unos 400 MB más | 640 MB |
| `mcp` y `api` | 140 MB cada uno | 320 MB cada uno |
| `base` | 40 a 75 MB; crece con los documentos | 384 MB |
| `respaldo` | 1 MB | 96 MB |
| **Total** | **Cerca de 0.9 GB** | **2.4 GB** |

Construir las imágenes tomó unos 560 MB más durante cerca de un minuto, sin contar la instalación de Tesseract. Hazlo fuera del horario de atención.

### Cómo se protege a los demás sistemas

- Un servicio que llega a su límite de memoria se reinicia solo. No toma la de los demás.
- Si el servidor entero se queda sin memoria, Linux cierra primero los servicios de la 2.0 (`oom_score_adj`).
- Si falta procesador, los demás sistemas tienen prioridad (`cpu_shares`).

### Cuándo detener la 2.0

Durante la primera semana mira el panel cada día. Pulsa **Stop** en el servicio Compose si ocurre cualquiera de estas cosas:

- la memoria del servidor pasa de 85 % por más de diez minutos;
- la carga promedio supera el número de núcleos por más de diez minutos;
- queda menos de 10 GB de disco;
- otro sistema del servidor responde lento o se reinicia.

**Stop** detiene solo los contenedores de la 2.0 y conserva sus datos. El modo de mantenimiento de Easypanel no libera memoria: solo cambia la página.

## 2. Cloudflare

1. Crea una cuenta gratuita. No hace falta un dominio ni una tarjeta. Déjala en **Workers Free**.
2. En Workers AI, elige usar la API REST y crea un token con permiso únicamente de **Workers AI**.
3. Guarda el identificador de la cuenta (`CLOUDFLARE_CUENTA`) y el token (`CLOUDFLARE_CLAVE`).

## 3. Cuenta de servicio de Google

La 2.0 necesita entrar al Firestore de la web. En la consola de Google Cloud, en el proyecto de Firebase, crea una cuenta de servicio con estos roles:

- **Cloud Datastore User**, para leer y escribir Firestore;
- **Firebase Authentication Admin**, para dar de alta y de baja a personal;
- **Service Usage Consumer**, para usar esas API en nombre del proyecto.

Crea una clave JSON y conviértela a una sola línea para `CUENTA_GOOGLE`:

```bash
jq -c . clave.json
```

Esa clave abre los datos de la web. No la envíes por chat ni la subas al repositorio, y borra el archivo después de pegarla.

## 4. Easypanel

La instalación se hace por completo desde el panel, sin SSH.

1. Crea un proyecto aparte, por ejemplo `agebatp`, para no mezclarlo con lo que ya corre.
2. Agrega un servicio de tipo **Compose** con origen Git: este repositorio, la rama `main`, la carpeta `plataforma` como ruta de construcción y el
   archivo `docker-compose.vps.yml`.
3. En **Environment** pega [`.env.vps.example`](../.env.vps.example) completo y llena cada valor. Genera cada clave con
   `openssl rand -hex 24` y guárdalas en un gestor de contraseñas: sin `BD_CLAVE` no se puede administrar la base. Si Easypanel ofrece
   crear el archivo `.env`, actívalo.
4. En **Domains** crea tres direcciones con HTTPS, todas al puerto 8080:

   | Dirección | Servicio | Variable |
   |---|---|---|
   | `https://identidad.tu-dominio` | `identidad` | `URL_IDENTIDAD` |
   | `https://mcp.tu-dominio` | `mcp` | `URL_MCP`, con `/mcp` al final |
   | `https://api.tu-dominio` | `api` | La usará la web nueva |

   No crees un dominio para `base`, `trabajador` ni `respaldo`.
5. Despliega. `instalar` crea los usuarios y las tablas y termina con código 0. Que figure detenido es correcto. `identidad` tarda cerca de un
   minuto la primera vez.

Define las direcciones antes del primer despliegue: Keycloak guarda `URL_MCP` al crear su dominio, y cambiarla después exige corregirla en la consola.

Para comprobar, abre la primera dirección en el navegador. La segunda orden puede correr en cualquier computadora:

```bash
curl -s https://identidad.tu-dominio/realms/agebatp/.well-known/openid-configuration   # responde un JSON
curl -s -o /dev/null -w '%{http_code}\n' https://mcp.tu-dominio/mcp                     # 401: pide iniciar sesión
```

## 5. Accesos

Las órdenes de esta guía se ejecutan en la terminal (**Shell**) del servicio `trabajador`, desde el panel. La documentación de Easypanel la describe
para servicios de tipo App; si en Compose no aparece, entra por SSH y usa `docker exec -it NOMBRE sh`. `como` elige con qué usuario de la base trabajan;
`postgres` pide la clave `BD_CLAVE` sin mostrarla.

```bash
agebatp personas exportar /datos/personas.csv                      # propuesta con los perfiles de la web, todos inactivos
cat /datos/personas.csv                                             # cópiala, revisa cada rol y activa a quien corresponda
cat > /datos/personas.csv                                           # pega la lista revisada y termina con Ctrl+D
agebatp como postgres personas aplicar /datos/personas.csv
agebatp personas cuentas /datos/personas.csv /datos/cuentas.json /datos/claves.csv
```

Entra a `URL_IDENTIDAD` con `admin` y `IDENTIDAD_CLAVE_ADMIN`, crea tu propia cuenta de administración con segundo factor y elimina la inicial.
En el dominio `agebatp`, importa las cuentas: copia el contenido de `cat /datos/cuentas.json` a un archivo en tu equipo. Entrega cada clave temporal por un medio privado y borra los tres archivos, también
de tu equipo: tienen datos personales y claves.

## 6. Documentos

Cargar archivos y descargar copias son los únicos pasos que necesitan SSH, porque el panel no pasa archivos a un volumen. Desde una carpeta del
servidor ordenada como `acceso/tipo/archivo.pdf` (los valores están en [documentos](documentos.md#cargar)):

```bash
docker ps --filter name=trabajador --format '{{.Names}}'
tar -C mis-documentos -c . | docker exec -i NOMBRE sh -c 'mkdir -p /datos/documentos/entrada && tar -x -C /datos/documentos/entrada'
```

Se procesan a las 7:30 p. m., recién renovado el cupo. Si hay muchos, se reparten en varios días. Para ver el avance:

```bash
agebatp como conocimiento documentos estado
```

## 7. Medir antes de abrirlo al equipo

Este modelo es más pequeño que Gemini, y su calidad con datos del área todavía no se conoce. Mídelo primero:

```bash
agebatp agente evaluar correo@ejemplo.pe                                 # en la terminal de `api`
agebatp como conocimiento documentos evaluar /datos/casos.yaml           # en la de `trabajador`
```

Las dos gastan cupo del día. Con la segunda ajusta `RELEVANCIA_MINIMA`; su valor inicial, 0.05, es provisional. Empieza con dos o tres personas.

## Horario

| Tarea | Hora de Lima |
|---|---|
| Cambios de actividades y reclamos | Cada hora, de 7:05 a. m. a 7:05 p. m., de lunes a sábado |
| Expedientes | 6:10 a. m., 10:10 a. m., 2:10 p. m. y 6:10 p. m. |
| Verificación de definiciones | 6:30 a. m., de lunes a viernes |
| Resumen de plazos | 7:30 a. m., de lunes a viernes |
| Documentos | 7:30 p. m. |
| Fichas al Drive de la jefatura | 8:00 p. m., si `CARPETA_DRIVE` tiene valor |

Los informes de monitoreo se preparan apenas llegan, de a uno. Una tarea que falla queda en los registros de `trabajador`.

Para enviar las fichas a Drive, además de `CARPETA_DRIVE`, ejecuta una vez `agebatp fichas autorizar-drive CORREO`. Los avisos salen en la web, y también
por correo si llenas `CORREO_*`.

## Copias de seguridad

`respaldo` guarda cada día una copia de las dos bases y conserva 14 días. **Están en el mismo servidor: si se pierde el servidor, se
pierden también.** Descarga una cada semana y guárdala cifrada, porque contiene datos personales:

```bash
docker cp NOMBRE_DE_RESPALDO:/respaldos ./respaldos
docker exec NOMBRE_DE_TRABAJADOR tar -c -C /datos . > archivos.tar      # documentos, fichas e informes, que no están en las bases
```

Sin facturación, Firestore no tiene copias automáticas: sus datos dependen de las exportaciones que haga el área.

Para comprobar que una copia sirve, restáurala en una base nueva, sin tocar la que está en uso, desde la terminal de `respaldo`:

```bash
createdb restaurada
pg_restore --exit-on-error --dbname=restaurada /respaldos/agebatp-AAAA-MM-DD.dump
```

## Detener o volver atrás

Pulsa **Stop** solo en el servicio Compose del proyecto `agebatp`. Los demás sistemas del servidor y la web no dependen de él. Los volúmenes conservan los
datos; eliminar el servicio con sus volúmenes los borra.

## Lo que queda fuera

- **Histórico de E-SINAD desde 2023.** Necesita que E-SINAD Sync deje sus entregas en la carpeta `esinad` del volumen, y hoy solo sabe dejarlas en
  Cloud Storage. Mientras tanto se cargan las semanas que la web ya tiene en Firestore.
- **WhatsApp con el mismo agente.** Se identifica con una cuenta de Google Cloud. En esta forma de instalación el canal queda cerrado, y el agente
  de WhatsApp actual sigue funcionando como hasta ahora.
- **Proponer definiciones con IA.** `semantica proponer` necesita Gemini. Las definiciones se siguen escribiendo y aprobando igual.
