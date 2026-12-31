# 0002. Keycloak inicia la sesión y PostgreSQL decide el acceso

**Estado:** aceptada

## Contexto

El MCP debe responder según quién pregunta, así que cada persona entra con su propia cuenta. Los clientes de IA esperan OAuth 2.1 con
descubrimiento y registro de clientes, que Firebase Authentication no ofrece. Un servidor de autorización propio es código crítico que nadie
debería mantener solo.

## Decisión

Keycloak, en el mismo proyecto de Google Cloud, actúa como servidor de autorización. Guarda cuentas propias, creadas solo por la
administración, con clave y segundo factor obligatorio. Los correos institucionales son nombres de usuario: la cuenta no depende del buzón.
Firma tokens de cinco minutos cuyo destinatario es la dirección exacta del MCP.

El token dice quién es la persona, no qué puede hacer. El rol está en PostgreSQL y se consulta en cada llamada, con una copia de 30 segundos.

Se registran solos únicamente los clientes con direcciones de Claude, ChatGPT o del propio equipo. Claude tiene además un cliente fijo, por
si el registro se agota o se desactiva.

## Alternativas

- **Las cuentas de la web**: evitarían otra clave, pero Firebase no es un servidor OAuth. Haría falta un complemento propio de Keycloak que
  reciba las claves de la web.
- **Entra ID**: es la mejor opción si la institución puede registrar la aplicación. Se puede agregar después, sin cambiar el servidor ni los
  accesos.
- **Un servicio de identidad externo**: menos operación, pero otro proveedor y otro costo fuera de Google.
- **El rol dentro del token**: evita una consulta, pero un cambio de rol esperaría a que el token venza.
- **Identificar al cliente por su dirección web (CIMD)**: es lo que prefiere la especificación actual de MCP, pero en Keycloak aún es
  experimental. Se activará cuando sea estable, sin cambios en el servidor.

## Consecuencias

- Cada persona tiene una clave más, distinta de la de la web.
- Hay un servicio más que actualizar.
- Quitar un acceso no depende de Keycloak ni de que venza un token.
