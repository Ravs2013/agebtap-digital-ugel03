# 0005. Búsqueda híbrida en PostgreSQL, con re-ranking de Google

**Estado:** aceptada

## Contexto

El área pregunta sobre normas, guías, oficios e informes. Muchos están escaneados. Las preguntas mezclan ideas ("¿qué plazo tengo?") con
números exactos ("RM 145-2026"), y no todas las personas pueden ver todos los documentos.

## Decisión

- El texto y los vectores se guardan en el mismo PostgreSQL, con pgvector.
- Los PDF con texto se leen en el propio servicio; las páginas escaneadas, con Document AI Layout Parser, que conserva títulos y tablas.
- Los vectores se calculan con `gemini-embedding-2`, reducidos a 1536 dimensiones: el índice de pgvector admite hasta 2000.
- Se busca por significado, por palabras en español y por códigos. Las listas se unen por posición y la Ranking API de Google las ordena.
- El acceso se filtra dentro de cada búsqueda.

## Alternativas

- **Un servicio administrado de búsqueda**: menos código, pero otro lugar donde repetir los permisos y copiar los datos.
- **Una base de vectores aparte**: necesaria con millones de fragmentos. Aquí se esperan miles.
- **Solo vectores**: confunde números de norma parecidos.
- **Enviar todo a un modelo multimodal**: lee bien, pero puede reescribir el texto, y una cita debe ser literal.

## Consecuencias

- Si falla un modelo de Google, la búsqueda sigue con lo que queda y lo avisa.
- Cambiar de modelo de vectores exige procesar los documentos otra vez.
- El umbral de relevancia debe ajustarse con preguntas reales del área.

## Referencias

- [Gemini Embedding 2](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/gemini/embedding-2)
- [Layout Parser](https://docs.cloud.google.com/document-ai/docs/layout-parse-chunk)
- [Ranking API](https://docs.cloud.google.com/generative-ai-app-builder/docs/ranking)
- [Extensiones de Cloud SQL](https://docs.cloud.google.com/sql/docs/postgres/extensions)
