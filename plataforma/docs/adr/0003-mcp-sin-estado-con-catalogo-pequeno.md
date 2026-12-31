# 0003. Un MCP sin estado y con pocas herramientas

**Estado:** aceptada

## Contexto

Con un catálogo de más de cien herramientas, el modelo elige mal y gasta contexto. Si las confirmaciones viven en la memoria de una instancia,
fallan cuando la petición llega a otra. Y si varias herramientas calculan la misma cifra, dos personas pueden recibir respuestas distintas.

## Decisión

- El servidor no guarda nada entre peticiones. Lo que debe compartirse está en PostgreSQL.
- Hay unas treinta herramientas, organizadas por lo que la persona quiere resolver. Un filtro reemplaza a varias herramientas.
- Cada cifra se calcula en un solo lugar. La respuesta incluye el total, la fuente, la fecha y, si hace falta, el criterio usado.
- La lista se arma por persona: solo aparecen las que su rol y su conexión permiten. El permiso se revisa de nuevo al ejecutar.
- Eliminar, crear varias actividades o pasarlas a otra persona toma dos llamadas. La segunda usa una confirmación de un solo uso, que vence en 10 minutos y pertenece a quien la pidió.

## Alternativas

- **Dividir en varios servidores MCP**: cada persona tendría que conectar varios, y el inicio de sesión se repetiría.
- **Confirmar con un aviso del protocolo**: aún no todos los clientes lo muestran. Las dos llamadas funcionan en todos.

## Consecuencias

- Cualquier instancia responde cualquier petición, con clientes nuevos y anteriores.
- El servidor no puede comprobar que una persona leyó la lista antes de confirmar; depende del cliente. Por eso toda eliminación es
  reversible.
- [Herramientas](../herramientas.md) muestra el catálogo completo.
