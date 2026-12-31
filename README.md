<div align="center">

<img src="public/logo-192.png" alt="UGEL 03, AGEBATP" width="96" />

# Planificador AGEBATP

Plataforma web del Área de Gestión de la Educación Básica Alternativa y Técnico-Productiva (AGEBATP) de la UGEL 03: planificación mensual, monitoreo pedagógico con informes asistidos por IA, directorios institucionales y concursos escolares.

[![React 18](https://img.shields.io/badge/React-18-DC0413?logo=react&logoColor=white)](https://es.react.dev/)
[![Vite 6](https://img.shields.io/badge/Vite-6-DC0413?logo=vite&logoColor=white)](https://es.vite.dev/)
[![Firebase](https://img.shields.io/badge/Firebase-Auth%20%7C%20Firestore%20%7C%20Functions-585858?logo=firebase&logoColor=white)](https://firebase.google.com/docs)
[![Gemini](https://img.shields.io/badge/Gemini-informes%20y%20fichas-DC0413?logo=googlegemini&logoColor=white)](#informes-de-monitoreo-asistidos-por-ia)
[![PWA](https://img.shields.io/badge/PWA-instalable-585858)](https://developer.mozilla.org/es/docs/Web/Progressive_web_apps)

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

## Arquitectura

```mermaid
flowchart LR
    U[Personal, direcciones y jurados] --> W[Aplicación web<br/>React y Vite]
    W --> M[(Datos de ejemplo<br/>en memoria)]
    W --> D[PDF y Excel<br/>en el navegador]
    W -. con clave .-> G[Gemini<br/>lectura de fichas y redacción]
    W -. VITE_DATOS_LOCALES=false .-> F[Firebase<br/>Authentication, Firestore, Storage y Functions]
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
```

## Autoría

Desarrollado por Ricardo Alejandro Viera Suarez para el AGEBATP de la UGEL 03.

Los PDF usan un subconjunto de las fuentes Liberation, con licencia [SIL Open Font License](licencias/liberation-fonts.txt).
