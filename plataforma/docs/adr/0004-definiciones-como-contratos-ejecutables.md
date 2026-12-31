# 0004. Las definiciones son contratos que se ejecutan

**Estado:** aceptada

## Contexto

Una misma pregunta podía tener varias respuestas: la web, E-SINAD y cada persona contaban distinto. Con modelos de IA el problema crece,
porque cada conversación puede inventar una regla razonable y diferente.

## Decisión

Cada concepto tiene un contrato en el repositorio, con su significado, su fuente y su regla en SQL. El servidor lo convierte en una sola
consulta de solo lectura. El modelo elige qué concepto pedir, pero no puede cambiar cómo se calcula.

Los contratos se publican en PostgreSQL con cada despliegue y los aprueba la jefatura o la administración. Una versión decidida no
cambia, y guarda quién la decidió y cuándo.

Los datos de Firestore se leen en el momento, con las funciones que ya usan las demás herramientas, y entran a la consulta como tablas.

## Alternativas

- **Que el modelo escriba el SQL**: flexible, pero dos preguntas iguales pueden dar cifras distintas y nadie aprobó ninguna.
- **Una herramienta de capa semántica, como dbt o Cube**: resuelve el cálculo, no la aprobación, y no lee Firestore. Agrega un servicio que
  mantener para menos de veinte conceptos.
- **Copiar Firestore a PostgreSQL**: consultas más rápidas, a cambio de cifras atrasadas respecto de la web.
- **Un diccionario en un documento**: no garantiza que la cifra siga la definición.

## Consecuencias

- Agregar un concepto es agregar un archivo, sin tocar el servidor.
- Un cambio en las tablas que rompe una regla se descubre al desplegar, no al preguntar.
- La administración puede publicar y aprobar la misma definición. Se acepta para no depender de una sola persona.
- Quien escribe una regla necesita saber SQL. El borrador automático ayuda, pero no reemplaza la revisión.
- Un indicador de Firestore lee la colección completa. Si crece mucho, habrá que copiarla.
