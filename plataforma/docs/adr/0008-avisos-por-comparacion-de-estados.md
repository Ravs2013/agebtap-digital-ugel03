# 0008. Avisos por comparación de estados, con bandeja de salida

**Estado:** aceptada

## Contexto

Las actividades cambian desde la web actual, el MCP y el agente. Un aviso repetido molesta y uno perdido hace fallar una visita.

## Decisión

- Una tarea compara cada cinco minutos las actividades y los reclamos con su último estado conocido, guardado en PostgreSQL.
- El estado nuevo, los avisos y sus envíos se guardan en la misma transacción. Cada aviso tiene una clave única por persona y hecho.
- Un envío del que no se sabe si llegó no se repite.

## Alternativas

- **Eventos de Firestore con Eventarc**: avisa en segundos, pero entrega eventos repetidos y sin orden, y exige otro servicio y otra base para
  descartarlos. Cinco minutos bastan para una agenda.
- **Avisar desde la web**: así era antes. Se pierde si la persona cierra la página, y no cubre los cambios del MCP ni del agente.

## Consecuencias

- Varios cambios dentro de cinco minutos llegan como un solo aviso.
- Cada revisión lee la colección de actividades completa. Con decenas de miles convendría filtrar por fecha.
