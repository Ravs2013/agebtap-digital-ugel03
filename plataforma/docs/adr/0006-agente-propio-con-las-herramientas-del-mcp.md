# 0006. Un agente propio que usa las herramientas del MCP

**Estado:** aceptada

## Contexto

La web necesita un agente que consulte y cambie todo lo que la persona puede consultar y cambiar. El MCP ya tiene esas herramientas, con
permisos, cuota y auditoría.

## Decisión

- Un solo agente con las herramientas del rol de la persona, sacadas del mismo catálogo que el MCP.
- Un ciclo propio y corto sobre la llamada a funciones de Gemini. El resto del código no depende del proveedor.
- Las conversaciones y los recuerdos viven en PostgreSQL, junto a las personas, y se pueden ver y borrar.
- Los resultados de un turno no pasan al siguiente: el dato se consulta otra vez.

## Alternativas

- **Agent Development Kit y Memory Bank**: ahorran el ciclo, pero la aprobación, la comprobación de cifras y la auditoría habría que
  escribirlas igual, y la memoria quedaría fuera de la base donde están los permisos.
- **Varios agentes especializados**: con unas treinta herramientas, uno elige bien. Repartirlas agrega pasos, costo y errores al pasar el contexto.
- **Llamar al MCP por la red**: duplica la autenticación y la espera sin ganar aislamiento, porque ambos usan los mismos módulos.

## Consecuencias

- Una herramienta nueva sirve a la vez para el MCP y el agente.
- Cambiar de modelo exige ejecutar la [evaluación](../agente.md#evaluación).
- Si el área llega a necesitar procesos de horas o varios agentes, conviene revisar esta decisión.
