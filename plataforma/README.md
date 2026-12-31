# AGEBATP Digital

Plataforma del área de Educación Básica Alternativa y Técnico-Productiva de la UGEL 03, en Lima. Reúne en un solo lugar las actividades,
los expedientes, el directorio de CEBA y CETPRO, el monitoreo y los documentos. Un agente responde, hace cambios y prepara informes en la web, y
los mismos datos están al alcance de Claude, ChatGPT o cualquier cliente MCP, siempre con los permisos de cada persona.

Esta carpeta es el código de la versión 2.0: la base de la plataforma, el inicio de sesión, el servidor MCP, la capa semántica, la búsqueda en
documentos, el agente y las automatizaciones. Lo que incluye está en [CHANGELOG](CHANGELOG.md).

> **Estado.** Programada y probada con los modelos de IA simulados. Todavía no está desplegada. Los textos, nombres y números de las pruebas
> son datos de ejemplo. Se puede instalar en un [servidor propio](docs/servidor-propio.md), sin servicios de pago, o en Google Cloud, cuya
> infraestructura y guías se conservan en el repositorio privado.

## Qué hace

- **Responde con los datos del área**: "¿qué actividades tengo atrasadas?", "¿en qué quedó el expediente MPT2026-EXT-0012345?", "¿cuántos
  informes emitimos en marzo?". Cada respuesta dice de dónde sale el dato y de cuándo es.
- **Da la misma cifra a todas las personas**: "expediente vencido" o "cobertura de monitoreo" tienen una sola definición, con su regla, su
  fuente, su versión y quién la aprobó. La IA no calcula por su cuenta: pide el indicador.
- **Encuentra la respuesta dentro de los documentos**: normas, guías, oficios, actas e informes, también los escaneados. Cada fragmento
  llega con su documento, sección y página, y si no hay evidencia lo dice.
- **Trabaja por su cuenta, dentro de límites**: el agente encadena las consultas que hagan falta y hace los cambios reversibles. Lo que elimina, o
  lo que un documento pudo inducir, espera un botón que solo la persona puede pulsar.
- **No muestra cifras sin respaldo**: cada número de una respuesta del agente se compara con los datos consultados antes de mostrarla.
- **Prepara los informes de monitoreo**: lee las fichas, también en foto, calcula los resultados, redacta el borrador y señala qué revisar. La
  persona lo corrige, lo aprueba y descarga el Word. Las fichas quedan ordenadas en el Drive de la jefatura.
- **También por WhatsApp**: quien verifica su identidad conversa con el mismo agente, con su memoria y sus permisos. El público consulta solo los
  documentos públicos.
- **Avisa a tiempo**: cambios de actividades, plazos del día y reclamos, en la web, por correo y por WhatsApp, sin repetir ninguno.
- **Muestra a cada persona lo que le corresponde**: la dirección de un CEBA ve solo su institución; el personal, el trabajo del área; la
  jefatura, además, la auditoría.
- **Hace cambios que se pueden deshacer**: crea y reprograma actividades, también en serie, avisa si los
  horarios se cruzan, registra avances, asigna expedientes y actualiza el directorio. Eliminar pide la aprobación de la persona y deja una copia en la papelera.
- **Deja constancia**: quién consultó o cambió algo, desde qué cliente, cuándo y con qué valores.
- **Protege los datos personales**: el DNI completo, las firmas y los enlaces a archivos nunca llegan al modelo de IA.
- **Atiende a muchas personas a la vez**: cualquier instancia responde cualquier petición, así que Cloud Run agrega o quita instancias
  según la demanda.

## Arquitectura

Este es el despliegue en Google Cloud. En un [servidor propio](docs/servidor-propio.md) los componentes son los mismos, y cambian los servicios que
los rodean.

```mermaid
flowchart LR
    personas([Equipo del área<br/>y direcciones])
    clientes{{Claude, ChatGPT<br/>y otros clientes MCP}}
    sync[E-SINAD Sync]
    web([Web actual])
    wa[Agente de WhatsApp]
    publico([Ciudadanía])

    subgraph run [Cloud Run]
        identidad[Inicio de sesión<br/>Keycloak y segundo factor]
        mcp[Servidor MCP<br/>varias instancias]
        api[API y agente<br/>varias instancias]
        inf[Informes de<br/>monitoreo]
        avi[Avisos y<br/>vencimientos]
        sinc[Carga de E-SINAD<br/>cada 30 minutos]
        docs[Carga de documentos<br/>cada hora]
        verif[Verificación de<br/>definiciones, diaria]
        migra[Migraciones<br/>en cada despliegue]
    end

    subgraph datos [Datos]
        pg[(PostgreSQL + pgvector<br/>personas, expedientes,<br/>definiciones, documentos<br/>y auditoría)]
        fs[(Firestore<br/>actividades, directorio<br/>y monitoreo)]
        gcs[(Cloud Storage<br/>archivos originales<br/>e informes)]
    end

    subgraph ia [Modelos de Google]
        gem[Gemini<br/>razonamiento y redacción]
        armor[Model Armor<br/>revisión de textos]
        ocr[Document AI<br/>OCR y tablas]
        vec[Gemini<br/>embeddings]
        rank[Ranking API<br/>re-ranking]
    end

    personas --> clientes
    clientes -- OAuth 2.1 --> identidad
    clientes -- token de 5 minutos --> mcp
    mcp --> pg & fs
    identidad --> pg
    sync -- exportaciones --> gcs
    sync --> fs
    sinc -- lee --> fs & gcs
    sinc --> pg
    migra --> pg
    docs --> gcs & ocr & vec & pg
    docs -- lee --> fs
    verif --> pg
    verif -- lee --> fs
    mcp --> vec & rank
    personas --> web
    web --> fs
    web -- token de Firebase --> api
    personas & publico --> wa
    wa -- identidad de Google --> api
    api --> pg & fs & gem & armor & vec & rank
    api -- Cloud Tasks --> inf
    inf --> gcs & ocr & gem & fs & pg
    avi -- lee --> fs
    avi --> pg
    avi --> canales([Correo y WhatsApp])
```

Las decisiones que dan forma al sistema:

- **El modelo de IA no es una frontera de seguridad.** El servidor decide en cada llamada quién es la persona y qué puede hacer; el modelo
  no puede cambiarlo ([0002](docs/adr/0002-acceso-con-keycloak-y-roles-en-postgresql.md)).
- **Pocas herramientas, bien definidas.** Son 31, y cada rol ve solo las suyas
  ([0003](docs/adr/0003-mcp-sin-estado-con-catalogo-pequeno.md)).
- **Las definiciones son contratos, no instrucciones para el modelo.** Cada una es un archivo revisado que se convierte en una consulta;
  si la base cambia y la regla deja de funcionar, el despliegue se detiene
  ([0004](docs/adr/0004-definiciones-como-contratos-ejecutables.md)).
- **Tres formas de buscar y un ordenamiento final.** Por significado, por palabras y por número exacto, porque una resolución no se encuentra
  por parecido ([0005](docs/adr/0005-busqueda-hibrida-en-postgresql.md)).
- **El agente usa las herramientas del MCP.** Un permiso, una definición o una corrección vale para los dos a la vez
  ([0006](docs/adr/0006-agente-propio-con-las-herramientas-del-mcp.md)).
- **Autonomía en lo reversible, aprobación en lo riesgoso.** Un documento puede engañar a un modelo, pero no pulsar el botón
  ([0007](docs/adr/0007-la-persona-aprueba-lo-riesgoso.md)).
- **En un informe, el código pone los datos y el modelo interpreta.** Promedios, normas y nombres no los escribe la IA
  ([0009](docs/adr/0009-informes-con-cifras-del-codigo.md)).
- **Las fichas pasan al Drive de la jefatura después de aprobar**, y la copia temporal se borra solo cuando Drive confirma que está completa
  ([0010](docs/adr/0010-fichas-en-el-drive-de-la-jefatura.md)).
- **El histórico de E-SINAD llega como archivos que nadie modifica.** Son el respaldo digital, y con ellos se puede rehacer la base
  ([0011](docs/adr/0011-historico-completo-de-esinad.md)).
- **El proveedor es configuración.** Las mismas reglas funcionan en Google Cloud o en un servidor propio, sin servicios de pago
  ([0013](docs/adr/0013-servidor-propio-sin-servicios-de-pago.md)).
- **PostgreSQL para lo que se cruza y se audita, Firestore para lo que la web ya usa.** La web actual sigue funcionando mientras se migra
  ([0001](docs/adr/0001-postgresql-y-firestore.md)).
- **Una identidad por servicio, con el permiso mínimo.** Aunque el servidor MCP tuviera un error, la base no le permite cambiar roles ni
  borrar la auditoría ([seguridad](docs/seguridad.md)).

El detalle está en [arquitectura](docs/arquitectura.md).

## Tecnologías

| Área | Herramientas |
|---|---|
| Servicios | Python 3.12, SDK oficial de MCP 2, FastAPI, Pydantic, psycopg 3, uv |
| Identidad | Keycloak 26, OAuth 2.1 con PKCE, registro dinámico de clientes, Firebase Authentication |
| Datos | PostgreSQL 16 con pgvector en Cloud SQL, Firestore, Cloud Storage |
| Inteligencia artificial | Gemini 3.8 Flash, Gemini Embedding 2, Document AI Layout Parser, Ranking API, Model Armor |
| Plataforma | Cloud Run, Cloud Tasks, Cloud Scheduler, Secret Manager, Artifact Registry, Cloud Monitoring, Terraform |
| Servidor propio | Docker Compose, Easypanel, Cloudflare Workers AI (Gemma 4, BGE-M3, BGE Reranker), Tesseract |
| Entrega | GitHub Actions con federación de identidades, Docker, Dependabot |
| Calidad | pytest, mypy estricto, Ruff, pip-audit |

## Empezar

Necesitas Docker y [uv](https://docs.astral.sh/uv/).

```bash
cp .env.example .env
docker compose up --detach --build     # PostgreSQL, Firestore y Keycloak locales
cd src/servicios
uv run --env-file ../../.env agebatp base migrar
uv run --env-file ../../.env agebatp mcp     # o agebatp api, para la web
```

El servidor queda en `http://127.0.0.1:8080/mcp`. Para entrar, crea una persona de prueba con la guía de
[desarrollo](docs/desarrollo.md).

## Estructura

```text
src/servicios/agebatp/
  personas/        quién tiene acceso, con qué rol y qué permite cada rol
  actividades/     planificador
  expedientes/     copia de E-SINAD y seguimiento del área
  instituciones/   directorio de CEBA y CETPRO
  monitoreo/       fichas, producción semanal y preparación de informes
  reclamos/        plazos, responsables y respuestas
  avisos/          qué se avisa, a quién y por qué canal
  semantica/       definiciones del área: contratos, cálculo, aprobación y verificación
  documentos/      extracción del texto, fragmentos, vectores y búsqueda
  operacion/       auditoría, cuotas, confirmaciones y papelera
  datos/           PostgreSQL, Firestore y migraciones
  herramientas/    catálogo que usan el MCP y el agente; llama a los módulos anteriores
  agente/          conversación, memoria, controles y evaluación
  mcp/             servidor para clientes de IA
  api/             servidor para la web
src/identidad/     Keycloak con el dominio de AGEBATP
docs/              guías y decisiones
```

## Calidad

Cada cambio pasa por formato, análisis estático, tipos estrictos, búsqueda de vulnerabilidades en las dependencias y pruebas contra
PostgreSQL, Firestore y Keycloak reales, no simulados. Solo los modelos de IA se reemplazan por equivalentes predecibles. Las pruebas comprueban, entre otras cosas, que:

- un token falso, vencido, de otro servicio o con el correo sin verificar no entra;
- cuarenta sesiones simultáneas de roles distintos, repartidas entre dos instancias, nunca se mezclan;
- seis aprobaciones simultáneas de una eliminación la ejecutan una sola vez;
- seis avances simultáneos sobre la misma actividad quedan todos registrados;
- un indicador da el mismo valor que la herramienta que lista sus registros, sin importar quién pregunte;
- una definición aprobada no puede cambiar sin una versión nueva, y no es oficial si depende de otra sin aprobar;
- un documento reservado no aparece para quien no puede leerlo, ni buscando dentro de él;
- la búsqueda sigue respondiendo, y lo avisa, si un modelo de Google no contesta;
- una cifra que no está en los datos consultados no llega a la persona;
- un cambio pedido después de leer un documento espera su aprobación, y nadie más puede darla;
- por WhatsApp no se puede cambiar nada, y quien no tiene cuenta solo encuentra documentos públicos;
- una IA recibe los plazos de un reclamo, nunca los datos de quien reclama;
- nadie ve conversaciones, recuerdos, avisos o informes de otra persona;
- un envío interrumpido no se repite, y volver a un estado anterior sí se avisa;
- un informe se retoma si el servicio se cae a la mitad, sin pisar lo que la persona corrigió;
- un cliente nuevo se registra, inicia sesión y usa el MCP de principio a fin.

## Documentación

| Guía | Para qué |
|---|---|
| [Arquitectura](docs/arquitectura.md) | Componentes, datos y recorrido de una llamada |
| [Capa semántica](docs/capa-semantica.md) | Definiciones, cómo se aprueban, cómo se agregan y cómo saber si sirven |
| [Documentos](docs/documentos.md) | Cómo se cargan, se leen, se buscan y se mide la búsqueda |
| [Agente](docs/agente.md) | Cómo trabaja, qué no puede decidir, su memoria y su evaluación |
| [Automatizaciones](docs/automatizaciones.md) | Avisos, vencimientos, reclamos, personal e informes de monitoreo |
| [API](docs/api.md) | Rutas que usa la web y cómo conversar con el agente |
| [Herramientas](docs/herramientas.md) | Las 31 herramientas y quién puede usar cada una |
| [Seguridad](docs/seguridad.md) | Roles, controles y datos personales |
| [Servidor propio](docs/servidor-propio.md) | Instalar sin servicios de pago, límites gratuitos, copias y horarios |
| [Desarrollo](docs/desarrollo.md) | Trabajar y probar en tu equipo |
| [Decisiones](docs/adr) | Por qué el sistema es así |

## Próximas entregas

- **Web nueva** sobre esta API, con el agente, los avisos y la preparación de informes.
