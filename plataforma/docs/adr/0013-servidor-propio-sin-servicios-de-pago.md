# 0013. Un servidor propio, sin servicios de pago

**Estado:** propuesta

## Contexto

En Google Cloud la plataforma costaría entre US$51 y US$111 al mes, casi todo fijo. Ese costo lo asume una persona. Ya existe un servidor
pagado con otros sistemas, y la web cabe en el plan gratuito de Firebase.

## Decisión

- Todos los servicios corren con Docker Compose en ese servidor, con límites de memoria y de procesador para no afectar a los demás.
- Los modelos se usan por el plan gratuito de Workers AI, que falla al agotarse en lugar de cobrar y no entrena con el contenido.
- Un proceso reemplaza a Cloud Scheduler y Cloud Tasks. La cola de informes es la tabla que ya guardaba su estado.
- El proveedor se elige por configuración. Las reglas, las herramientas y los permisos no saben cuál está activo.
- Sin Model Armor, ningún texto se da por revisado: todo cambio que proponga el agente espera la aprobación de la persona.

## Alternativas

- **Plan gratuito de Gemini**: mejor modelo, pero Google puede usar y revisar el contenido, y las fichas tienen datos personales.
- **Modelo local en el servidor**: sin límites de uso, pero necesita más memoria de la que se puede quitar a los demás sistemas.
- **Groq gratuito**: su límite de unos 8 000 tokens por minuto es menor que una sola consulta del agente.
- **Neon gratuito**: 1 GB, y suspende la base tras cinco minutos sin uso.
- **Oracle Always Free**: 12 GB de memoria, pero puede retirar las máquinas con poco uso.
- **Gemini de pago**: buena opción si el cupo queda corto. Exige facturación activa.

## Consecuencias

- Hay un solo servidor: su caída detiene la 2.0, y sus actualizaciones y copias externas son responsabilidad del área.
- El cupo de IA alcanza para un equipo pequeño, no para abrir el agente a toda la jurisdicción.
- La calidad de las respuestas se tiene que medir antes de abrirlo. Las evaluaciones existentes sirven para los dos proveedores.
- Los vectores de un proveedor no sirven para el otro. Cambiar exige reindexar todos los documentos.
