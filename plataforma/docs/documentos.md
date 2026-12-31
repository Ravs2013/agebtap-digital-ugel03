# Documentos

`buscar_documentos` responde preguntas con el contenido de normas, guías, oficios, actas, expedientes e informes, y cita el documento, la
sección y la página.

## Cargar

Los archivos se dejan en el depósito `PROYECTO-agebatp-documentos`, o en la carpeta `documentos` de un
[servidor propio](servidor-propio.md#6-documentos), en `entrada/<acceso>/<tipo>/`:

| Parte | Valores |
|---|---|
| `acceso` | `publico`, también para quien escribe por WhatsApp sin cuenta; `todos`, el equipo y las direcciones; `equipo`; `jefatura`, con la administración |
| `tipo` | `norma`, `guia`, `informe`, `oficio`, `acta`, `expediente`, `otro` |

Se admiten PDF, DOCX, JPG, PNG, TIFF, TXT y MD, de hasta 100 MB y 500 páginas. Un `.doc` o una hoja de cálculo se guardan antes como PDF. El nombre del
archivo es el título que verá la persona, así que conviene que sea claro: `Directiva 005-2026 Monitoreo pedagógico.pdf`.

Cada hora se procesan los nuevos. Dejar otro archivo con el mismo nombre y carpeta reemplaza al anterior. Los informes de monitoreo
finalizados entran solos y se retiran si se reabren o eliminan.

## Del archivo a la respuesta

```mermaid
flowchart LR
    archivo[Archivo] --> texto{¿La página<br/>tiene texto?}
    texto -- sí --> bloques[Títulos, párrafos<br/>y tablas]
    texto -- no --> ocr[Document AI] --> bloques
    bloques --> dni[Ocultar DNI] --> fragmentos[Fragmentos<br/>por sección] --> vectores[Vectores] --> base[(PostgreSQL)]
    pregunta[Pregunta] --> vias[Significado, palabras<br/>y códigos] --> orden[Re-ranking] --> cita[Fragmentos con cita]
    base --> vias
```

- **Extracción.** Solo las páginas escaneadas pasan por el lector óptico, porque es la parte con costo. Se conservan los títulos y las tablas,
  y se quitan los encabezados repetidos.
- **Fragmentos.** Siguen las secciones del documento, de modo que un artículo no se mezcla con otro. Una tabla larga repite su cabecera.
- **Búsqueda.** El significado encuentra sinónimos; las palabras, términos exactos; los códigos, números de norma o expediente. Las tres listas
  se unen por posición.
- **Re-ranking.** Un modelo compara la pregunta con cada fragmento y descarta los que no la responden. Si ninguno queda, la respuesta es que no
  hay evidencia.

En un servidor propio, Tesseract reemplaza a Document AI. Lee el texto de lo escaneado, pero no reconstruye sus tablas.

## Administrar

| Necesidad | Comando |
|---|---|
| Ver qué falló y por qué | `agebatp documentos estado` |
| Quitar un documento | `agebatp documentos retirar ID` |
| Cambiar de modelo de vectores | Define `AGEBATP_MODELO_VECTORES` y ejecuta `agebatp documentos reindexar` |

Un documento en `revision` se puede buscar, pero tiene páginas que no se pudieron leer.

Al cambiar de modelo, los documentos que esperan su turno se encuentran por palabras y por códigos hasta que se procesan otra vez.

## Medir

Los puntajes dependen del modelo de re-ranking: al cambiar de proveedor hay que medir de nuevo.

Escribe entre 20 y 50 preguntas reales con el documento que las responde, y algunas sin respuesta:

```yaml
- pregunta: ¿Cuántos días hay para entregar el informe de una visita?
  documento: Directiva 005-2026
  contiene: diez días hábiles
- pregunta: ¿Cuál es el horario del comedor?     # sin documento: no debería encontrar nada
```

```bash
uv run agebatp documentos evaluar casos.yaml
```

Muestra cuántas veces el resultado correcto aparece primero y entre los cinco primeros, con y sin re-ranking, y cuántas preguntas sin
respuesta devolvieron algo. Úsalo para ajustar `AGEBATP_RELEVANCIA_MINIMA`, que empieza en 0.2 y no se ha calibrado con documentos del área.

## Lo que todavía no hace

- No lee directamente Google Drive ni los adjuntos de E-SINAD; la carga automática llega con la siguiente entrega.
- No interpreta fotografías ni gráficos dentro de un documento, solo su texto y sus tablas.
