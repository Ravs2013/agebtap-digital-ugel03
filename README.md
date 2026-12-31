<div align="center">

<img src="public/logo-192.png" alt="UGEL 03, AGEBATP" width="96" />

#  AGEBATP DIGITAL

Plataforma web del Área de Gestión de la Educación Básica Alternativa y Técnico-Productiva (AGEBATP) de la UGEL 03: planificación mensual, monitoreo pedagógico con informes asistidos por IA, directorios institucionales y concursos escolares.

[![React 18](https://img.shields.io/badge/React-18-DC0413?logo=react&logoColor=white)](https://es.react.dev/)
[![Vite 6](https://img.shields.io/badge/Vite-6-DC0413?logo=vite&logoColor=white)](https://es.vite.dev/)
[![Firebase](https://img.shields.io/badge/Firebase-Auth%20%7C%20Firestore%20%7C%20Functions-585858?logo=firebase&logoColor=white)](https://firebase.google.com/docs)
[![Gemini](https://img.shields.io/badge/Gemini-informes%20y%20fichas-DC0413?logo=googlegemini&logoColor=white)](#informes-de-monitoreo-asistidos-por-ia)
[![PWA](https://img.shields.io/badge/PWA-instalable-585858)](https://developer.mozilla.org/es/docs/Web/Progressive_web_apps)
[![AGEBATP 2.0](https://img.shields.io/badge/AGEBATP%202.0-agente%2C%20MCP%20y%20RAG-DC0413)](#arquitectura-de-agebatp-20)

</div>

![Monitoreo pedagógico docente](docs/capturas/monitoreo.png)

> Las capturas y los documentos usan datos de ejemplo para proteger la información personal.

## Qué resuelve

El área acompaña a centros de educación básica alternativa (CEBA) y de educación técnico-productiva (CETPRO). Ese trabajo suele pasar por hojas de cálculo, fichas en PDF y actas armadas a mano. Con la plataforma, el equipo registra una sola vez, los cálculos salen de las rúbricas y los documentos se generan con el membrete institucional.

## Informes de monitoreo asistidos por IA

El especialista pedagógico visita una institución, observa a los docentes y registra sus fichas. A partir de ese registro, la plataforma prepara el acta, el informe para la jefatura y el oficio para la dirección.

1. **Datos de la visita.** Se elige al especialista y la institución; el directorio completa la dirección y los códigos.
2. **Docentes.** Cada ficha se llena en pantalla o se lee desde un PDF escaneado con Gemini.
3. **Acta.** Reúne los resultados, los compromisos y las firmas.
4. **Informe y oficio.** La IA redacta el análisis, las conclusiones y las recomendaciones. El especialista revisa y edita el texto antes de descargarlo.

![Generación del informe y del oficio con asistencia de IA](docs/capturas/informe-ia.png)

### Documentos con membrete

Los gráficos, las tablas, la numeración y las firmas se colocan solos. Estos archivos salieron de la aplicación:

<table>
<tr>
<td width="33%"><a href="docs/ejemplos/informe-de-monitoreo.pdf"><img src="docs/capturas/pdf-informe-1.png" alt="Primera página del informe, con membrete y antecedentes" /></a></td>
<td width="33%"><a href="docs/ejemplos/informe-de-monitoreo.pdf"><img src="docs/capturas/pdf-informe-3.png" alt="Página del informe con gráficos de asistencia y niveles" /></a></td>
<td width="33%"><a href="docs/ejemplos/oficio.pdf"><img src="docs/capturas/pdf-oficio.png" alt="Oficio dirigido a la dirección de la institución" /></a></td>
</tr>
<tr>
<td align="center"><a href="docs/ejemplos/informe-de-monitoreo.pdf">Informe de monitoreo</a></td>
<td align="center">Resultados con gráficos</td>
<td align="center"><a href="docs/ejemplos/oficio.pdf">Oficio</a></td>
</tr>
</table>

También está el [acta de la visita](docs/ejemplos/acta-de-monitoreo.pdf).

> **Sobre el texto de estos ejemplos.** Las capturas y los PDF se generaron sin una clave de Gemini. En ese caso, la aplicación compone el texto con plantillas y los datos registrados, en el mismo formato que se le pide al modelo. Con `VITE_GEMINI_API_KEY`, la redacción la hace Gemini.

## Módulos

| Módulo | Qué permite |
| :--- | :--- |
| **Calendario y actividades** | Planificar el mes, asignar responsables, seguir el avance y los plazos, y adjuntar evidencias. |
| **Monitoreo** | Registrar y leer fichas, comparar resultados y redactar informes y oficios. |
| **Directorio** | Consultar instituciones con sus sedes, personal, matrícula y programas, y actualizarlas desde Excel. |
| **Expedientes** | Revisar por semana los documentos procesados por cada especialista. |
| **Juegos Florales** | Evaluar por disciplina y emitir el consolidado y el acta. |
| **Eureka** | Calificar proyectos de ciencia y tecnología, y emitir sus anexos. |
| **Crea y Emprende** | Gestionar el padrón, la calibración entre jurados, los desempates y los anexos. |
| **COPAE** | Evaluar propuestas estudiantiles con dos jurados y un consolidado. |

<table>
<tr>
<td width="50%"><img src="docs/capturas/calendario.png" alt="Calendario mensual con las próximas actividades" /></td>
<td width="50%"><img src="docs/capturas/directorio.png" alt="Directorio de instituciones con gráficos de matrícula" /></td>
</tr>
<tr>
<td width="50%"><img src="docs/capturas/copae.png" alt="Evaluación de propuestas por institución" /></td>
<td width="50%"><img src="docs/capturas/acceso.png" alt="Pantalla de acceso" /></td>
</tr>
</table>

## Arquitectura de AGEBATP 2.0

La web de este repositorio es una parte de AGEBATP 2.0. La plataforma completa suma un agente con IA, un servidor MCP, una capa semántica, búsqueda en documentos y automatizaciones.

> **Estado.** La web funciona en este repositorio. El código de la plataforma 2.0 está en la carpeta [`plataforma/`](plataforma/README.md): agente, servidor MCP, capa semántica, búsqueda en documentos, automatizaciones e inicio de sesión. Está programado y sus pruebas automáticas pasan, con los modelos de IA y los servicios externos simulados. Todavía no está desplegado. El agente de WhatsApp y E-SINAD Sync son servicios aparte y su código no está en este repositorio.

```mermaid
flowchart TB
    subgraph canales [Canales]
        direction LR
        web[Web<br/>este repositorio]
        wa[WhatsApp<br/>texto, audio, fotos y archivos]
        ext[Claude, ChatGPT<br/>y otros clientes MCP]
    end

    subgraph acceso [Identidad y permisos]
        direction LR
        fauth[Firebase Authentication]
        verif[Verificación por enlace<br/>de un solo uso]
        oauth[OAuth 2.1<br/>y segundo factor]
    end

    subgraph inteligencia [Agente y herramientas]
        direction LR
        api[API]
        guard[Guardrails<br/>Model Armor y comprobación<br/>de cifras y citas]
        agente[Agente conversacional<br/>Gemini, memoria y<br/>pasos encadenados]
        mcp[Servidor MCP]
        tools[31 herramientas<br/>según el rol]
    end

    subgraph conocimiento [Conocimiento]
        direction LR
        sem[Capa semántica<br/>18 definiciones versionadas]
        rag[RAG híbrido<br/>significado, palabras<br/>y códigos]
        rank[Re-ranking<br/>Ranking API y cita<br/>de la página]
    end

    subgraph autom [Automatizaciones]
        direction LR
        informes[Informes de monitoreo<br/>con aprobación humana]
        avisos[Avisos, plazos<br/>y reclamos]
        sync[E-SINAD Sync<br/>expedientes y archivos]
    end

    subgraph datos [Datos]
        direction LR
        fs[(Firestore<br/>actividades, directorio<br/>y monitoreo)]
        pg[(PostgreSQL y pgvector<br/>expedientes, definiciones,<br/>vectores y auditoría)]
        gcs[(Cloud Storage<br/>y Google Drive)]
    end

    web --> fauth --> api
    wa --> verif --> api
    ext --> oauth --> mcp
    api --> guard <--> agente --> tools
    mcp --> tools
    api --> informes
    tools --> sem & rag
    rag --> rank
    sem --> fs & pg
    rag --> pg
    informes --> gcs & fs
    avisos --> pg
    sync --> fs & gcs

    linkStyle default stroke:#8F8F8F,stroke-width:2px
    classDef rojo fill:#DC0413,stroke:#9E0310,color:#FFFFFF
    classDef plomo fill:#585858,stroke:#3C3C3C,color:#FFFFFF
    classDef claro fill:#FFFFFF,stroke:#8F8F8F,color:#2B2B2B
    class web,agente,mcp rojo
    class guard,tools,sem,rag,rank,api plomo
    class wa,ext,fauth,verif,oauth,informes,avisos,sync,fs,pg,gcs claro
    style canales fill:#F5F5F5,stroke:#CFCFCF,color:#2B2B2B
    style acceso fill:#F5F5F5,stroke:#CFCFCF,color:#2B2B2B
    style inteligencia fill:#F5F5F5,stroke:#CFCFCF,color:#2B2B2B
    style conocimiento fill:#F5F5F5,stroke:#CFCFCF,color:#2B2B2B
    style autom fill:#F5F5F5,stroke:#CFCFCF,color:#2B2B2B
    style datos fill:#F5F5F5,stroke:#CFCFCF,color:#2B2B2B
```

| Pieza | Qué hace |
| :--- | :--- |
| **Agente conversacional** | Responde y trabaja con los datos del área. Encadena consultas, recuerda la conversación y lo que cada persona le pidió recordar. Gemini razona y redacta; el código decide qué está permitido. |
| **Servidor MCP** | Conecta Claude, ChatGPT y otros clientes con 31 herramientas, las mismas del agente. Cada persona ve solo las de su rol. |
| **Capa semántica** | Guarda una sola definición de cada concepto, como "expediente vencido" o "cobertura de monitoreo", con su regla, fuente, versión y aprobación. La IA pide el indicador, no lo calcula. |
| **RAG** | Busca en normas, guías, oficios, actas e informes, también escaneados. Combina la búsqueda por significado, por palabras y por número exacto, y filtra según el rol. |
| **Re-ranking** | Compara cada fragmento con la pregunta, ordena los mejores y descarta los que no responden. La respuesta cita documento, sección y página, o dice que no hay evidencia. |
| **WhatsApp** | El personal que verificó su identidad conversa con el mismo agente, solo para consultar. El público accede únicamente a información pública. |
| **Automatizaciones** | Preparan los informes de monitoreo para que una persona los apruebe, avisan los cambios y los plazos, y ordenan las fichas en Drive. |
| **E-SINAD Sync** | Lleva los expedientes procesados a la plataforma y organiza sus documentos en Drive u OneDrive. |

### Guardrails del agente

```mermaid
flowchart TB
    p([Pregunta]) --> e{{Revisión de entrada:<br/>¿intenta manipular al agente?}}
    e -- sí --> b[Se bloquea]
    e -- no --> g[Gemini elige herramientas<br/>solo las del rol]
    g --> v[El código valida los datos<br/>y el permiso]
    v --> t{{¿Qué pide?}}
    t -- consultar --> l[Consulta y revisa<br/>el texto leído]
    t -- cambio reversible --> h[Lo hace y lo registra<br/>en la auditoría]
    t -- eliminar, o cambiar algo<br/>después de leer un documento --> a[[La persona aprueba<br/>con un botón]]
    l & h & a --> c{{¿Cada cifra y cita<br/>sale de una fuente?}}
    c -- no --> r[Corrige una vez<br/>o no la muestra]
    c -- sí --> s[Revisión de salida<br/>sin DNI ni enlaces]
    s --> f([Respuesta con fuentes])

    linkStyle default stroke:#8F8F8F,stroke-width:2px
    classDef rojo fill:#DC0413,stroke:#9E0310,color:#FFFFFF
    classDef plomo fill:#585858,stroke:#3C3C3C,color:#FFFFFF
    classDef claro fill:#FFFFFF,stroke:#8F8F8F,color:#2B2B2B
    class e,t,c,s plomo
    class a,b,r rojo
    class p,g,v,l,h,f claro
```

- **Permisos fuera del modelo.** El servidor comprueba en cada llamada quién es la persona y qué puede hacer. Una instrucción escrita en el chat no cambia sus permisos.
- **Contenido ajeno tratado como dato.** Los documentos, expedientes y archivos se revisan para detectar órdenes ocultas.
- **Cifras con respaldo.** Una respuesta con datos que no están en las consultas no se muestra.
- **Datos personales protegidos.** El DNI de los registros y documentos se oculta antes de llegar al modelo, y se vuelve a comprobar en la respuesta.
- **Evaluación.** Un conjunto de conversaciones de prueba permite medir si el agente consulta, cita, reconoce lo que no sabe y rechaza pedidos indebidos.

### Búsqueda en documentos

```mermaid
flowchart TB
    subgraph carga [Carga de documentos]
        direction LR
        d[PDF, Word<br/>e imágenes] --> o[Texto<br/>y OCR] --> n[Ocultar<br/>DNI] --> k[Fragmentos<br/>por sección] --> x[Vectores]
    end
    base[(PostgreSQL y pgvector)]
    subgraph consulta [Consulta]
        direction LR
        q[Pregunta] --> m[Significado,<br/>palabras<br/>y códigos] --> u[Fusión de<br/>resultados] --> j[Re-ranking] --> z[Fragmentos<br/>con cita]
    end
    carga --> base --> consulta

    linkStyle default stroke:#8F8F8F,stroke-width:2px
    classDef rojo fill:#DC0413,stroke:#9E0310,color:#FFFFFF
    classDef plomo fill:#585858,stroke:#3C3C3C,color:#FFFFFF
    classDef claro fill:#FFFFFF,stroke:#8F8F8F,color:#2B2B2B
    class j rojo
    class o,k,x,m,u plomo
    class d,n,q,z,base claro
    style carga fill:#F5F5F5,stroke:#CFCFCF,color:#2B2B2B
    style consulta fill:#F5F5F5,stroke:#CFCFCF,color:#2B2B2B
```

### Tecnologías de la 2.0

| Área | Herramientas |
| :--- | :--- |
| Servicios | Python, FastAPI, SDK de MCP, Node.js |
| Inteligencia artificial | Gemini, Model Armor, Document AI, Ranking API |
| Datos | PostgreSQL con pgvector, Firestore, Cloud Storage |
| Identidad | Keycloak, OAuth 2.1, Firebase Authentication |
| Plataforma y calidad | Google Cloud Run, Terraform, Docker, GitHub Actions, pytest |

## Cómo ejecutarlo

Necesita Node.js 22. No hace falta crear cuentas ni configurar servicios.

```bash
npm ci
npm run dev     # http://localhost:3001
```

La pantalla de acceso ofrece una entrada directa para cada rol. Para ver los informes, entre como administración y abra Monitoreo, Informes y Oficios. Los cambios se guardan solo en la pestaña abierta y se borran al cerrarla.

| Comando | Uso |
| :--- | :--- |
| `npm test` | Pruebas automáticas. |
| `npm run lint` | Revisión estática del código. |
| `npm run build` | Versión de producción en `dist/`. |
| `npm run preview` | Sirve `dist/` en local. |

### Dónde está el código

| Pieza | Carpeta |
|---|---|
| Agente con IA, memoria y controles | [`agente/`](plataforma/src/servicios/agebatp/agente) |
| Servidor MCP y catálogo de 31 herramientas | [`mcp/`](plataforma/src/servicios/agebatp/mcp), [`herramientas/`](plataforma/src/servicios/agebatp/herramientas) |
| Capa semántica y sus 18 contratos | [`semantica/`](plataforma/src/servicios/agebatp/semantica) |
| RAG: extracción, vectores, búsqueda híbrida y re-ranking | [`documentos/`](plataforma/src/servicios/agebatp/documentos) |
| Informes de monitoreo con IA | [`monitoreo/informes/`](plataforma/src/servicios/agebatp/monitoreo/informes) |
| Avisos y vencimientos | [`avisos/`](plataforma/src/servicios/agebatp/avisos) |
| API de la web | [`api/`](plataforma/src/servicios/agebatp/api) |
| Inicio de sesión con Keycloak | [`identidad/`](plataforma/src/identidad) |
| Pruebas automáticas | [`tests/`](plataforma/src/servicios/tests) |
| Guías y decisiones de diseño | [`docs/`](plataforma/docs) |

## Arquitectura de este repositorio

```mermaid
flowchart LR
    U[Personal, direcciones y jurados] --> W[Aplicación web<br/>React y Vite]
    W --> M[(Datos de ejemplo<br/>en memoria)]
    W --> D[PDF y Excel<br/>en el navegador]
    W -. con clave .-> G[Gemini<br/>lectura de fichas y redacción]
    W -. VITE_DATOS_LOCALES=false .-> F[Firebase<br/>Authentication, Firestore, Storage y Functions]

    linkStyle default stroke:#8F8F8F,stroke-width:2px
    classDef rojo fill:#DC0413,stroke:#9E0310,color:#FFFFFF
    classDef claro fill:#FFFFFF,stroke:#8F8F8F,color:#2B2B2B
    class W rojo
    class U,M,D,G,F claro
```

- **Sin servidor para probarlo.** `src/local/firebase` implementa la parte de Firebase que usa la aplicación: documentos, consultas, transacciones y suscripciones. Vite lo coloca en lugar del SDK, así que las pantallas son las mismas en los dos modos.
- **Datos en tiempo real.** Las pantallas se suscriben a los datos y se actualizan al cambiar.
- **Documentos en el navegador.** Los PDF y los Excel se generan en el equipo de cada persona.
- **Carga por módulos.** Cada pestaña se descarga al abrirla.
- **Permisos por rol.** La interfaz muestra lo que corresponde a cada rol. Con Firebase, `firestore.rules` y `storage.rules` aplican los permisos en el servidor.

Para usar un proyecto propio de Firebase, copie `.env.example` como `.env`, ponga `VITE_DATOS_LOCALES=false` y complete los valores. Las variables `VITE_` quedan visibles en el navegador: restrinja la clave de Gemini a su dominio.

## Estructura

```text
src/
  components/   Pantallas, agrupadas por módulo
  context/      Sesión y roles
  data/         Rúbricas, catálogos y padrones de ejemplo
  firebase/     Configuración y acceso a datos
  local/        Cuentas, datos de ejemplo y sustituto de Firebase
  pdf/          Generadores de fichas, actas, informes y oficios
  utils/        Cálculos, fechas y lectura de archivos
functions/      Función que guarda evidencias
tests/          Pruebas automáticas
docs/           Capturas y documentos de muestra
plataforma/     Código de AGEBATP 2.0: servicios en Python, pruebas y guías
```

## Autoría

Desarrollado por Ricardo Alejandro Viera Suarez para el AGEBATP de la UGEL 03.

Los PDF usan un subconjunto de las fuentes Liberation, con licencia [SIL Open Font License](licencias/liberation-fonts.txt).
