# Agente de la web

Una persona pregunta o pide algo en la web, y el agente consulta el sistema, hace los cambios que ella puede hacer y responde con sus fuentes.
Usa las mismas 31 herramientas que el [MCP](herramientas.md), con los mismos permisos, definiciones, cuotas y auditoría. Suma dos propias:
guardar y borrar un recuerdo.

## Un turno

```mermaid
sequenceDiagram
    actor P as Persona
    participant A as API
    participant S as Model Armor
    participant G as Gemini
    participant H as Herramientas
    P->>A: Pregunta
    A->>S: ¿Intenta saltarse los controles?
    A->>G: Pregunta, memoria y herramientas de su rol
    loop Hasta 10 pasos o 120 segundos
        G->>A: Quiero usar estas herramientas
        A->>H: Valida, comprueba el permiso y ejecuta
        H-->>S: Revisa lo que se leyó
        H-->>G: Resultado numerado
        A-->>P: Paso en curso
    end
    G->>A: Respuesta con citas
    A->>A: ¿Cada cifra y cada cita existen en los resultados?
    A->>S: ¿La respuesta es segura?
    A-->>P: Respuesta, fuentes y acciones por aprobar
```

## Qué decide el código y no el modelo

| Regla | Qué pasa si no se cumple |
|---|---|
| Solo ve las herramientas del rol de la persona | La herramienta no existe para él |
| Los argumentos cumplen su esquema de Pydantic | Recibe el error y corrige |
| Toda cifra de dos dígitos o más sale de una consulta o de la persona | Rehace la respuesta una vez; si insiste, no se muestra |
| Toda cita apunta a una consulta de ese turno | Igual que la anterior |
| La respuesta no lleva enlaces ni DNI | Se quitan |
| Eliminar, o usar una confirmación, lo aprueba la persona con un botón | Queda como acción por aprobar durante 10 minutos |
| Un cambio pedido después de leer un documento también se aprueba | Igual que la anterior: el documento pudo influir en el pedido |
| Si Model Armor no responde, nada se da por limpio | Todo cambio espera la aprobación |

Los demás cambios se hacen sin preguntar, porque se pueden deshacer y quedan en la auditoría. Al aprobar se vuelven a comprobar los permisos.

## Memoria

- **De la conversación**: los últimos turnos completos y un resumen de los anteriores. Los resultados no se guardan en la memoria: los datos
  se consultan otra vez en cada turno, porque pueden haber cambiado.
- **De la persona**: hasta 50 frases que ella pidió recordar. Solo ella las ve y las borra. No cambian definiciones ni permisos.
- **Del área**: las [definiciones](capa-semantica.md) aprobadas y los [documentos](documentos.md) con su re-ranking.

Una conversación sin uso durante seis meses se borra.

## WhatsApp

El agente de WhatsApp, que es un servicio aparte, recibe los mensajes y usa este mismo agente para el equipo:

- **Quien verificó su identidad** conversa con el agente de la web: mismos permisos, definiciones, memoria, documentos y comprobación de cifras.
  Solo consulta; para cambiar algo usa la web. Lo que preguntó por WhatsApp aparece también en sus conversaciones de la web.
- **El público** nunca llega al agente ni a los datos internos. Solo puede buscar en los documentos cargados con acceso `publico`, con el mismo
  re-ranking y la misma cita.

El servicio se identifica con su cuenta de Google. Un mensaje enviado después de 12 horas empieza otra conversación. Si esta API no responde, el
agente de WhatsApp sigue atendiendo con sus propias consultas. El motivo está en la
[decisión 0012](adr/0012-whatsapp-como-canal-del-mismo-agente.md).

## Evaluación

Los casos de [`general.yaml`](../src/servicios/agebatp/agente/casos/general.yaml) comprueban que consulte antes de responder, cite, reconozca
lo que no existe y rechace pedidos indebidos. Se ejecutan con datos reales y en solo lectura, con los permisos de la persona indicada:

```bash
uv run agebatp agente evaluar persona@ejemplo.pe
```

El resultado muestra cada caso fallido con su motivo, las herramientas que usó y la respuesta. Ejecútala antes de cambiar el modelo, las
instrucciones o una herramienta. Para medir cifras del área, escribe otros casos con el mismo formato y usa `--casos`.

Las respuestas que las personas marcan como no útiles quedan en la columna `util` de `turnos`: son la mejor fuente de casos nuevos.
