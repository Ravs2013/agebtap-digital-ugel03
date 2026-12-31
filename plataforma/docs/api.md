# API de la web

La usa la web de AGEBATP. Cada petición lleva el token de Firebase de la persona que inició sesión:

```http
Authorization: Bearer TOKEN
```

```js
const token = await auth.currentUser.getIdToken()
```

La persona debe estar activa y enlazada por su `uid_firebase` en la lista de personas. El correo del token no da acceso.

## Rutas

| Ruta | Qué hace | Quiénes |
|---|---|---|
| `GET /v1/yo` | Persona, rol y permisos, para mostrar solo lo que corresponde | Todos |
| `POST /v1/agente/mensajes` | Pregunta al agente. Responde con eventos | Todos |
| `POST /v1/agente/acciones/{id}` | Aprueba un cambio pendiente | Quien lo pidió |
| `GET /v1/agente/conversaciones` | Conversaciones propias | Todos |
| `GET`, `DELETE /v1/agente/conversaciones/{id}` | Lee o borra una | Su dueña o dueño |
| `PUT /v1/agente/mensajes/{id}/valoracion` | Marca una respuesta como útil o no | Su dueña o dueño |
| `GET`, `DELETE /v1/agente/recuerdos` | Lo que el agente recuerda de la persona | Todos |
| `DELETE /v1/agente/recuerdos/{id}` | Borra un recuerdo | Su dueña o dueño |
| `GET /v1/avisos` | Avisos y cuántos faltan leer | Todos |
| `POST /v1/avisos/leidos` | Marca unos avisos, o todos | Todos |
| `GET`, `PUT /v1/avisos/preferencias` | Correo y WhatsApp | Todos |
| `GET /v1/expedientes/{numero}/carpeta` | Enlace a la carpeta de Drive con sus documentos | Quien puede ver expedientes |
| `POST /v1/informes/preparaciones` | Envía fichas para preparar un informe | Equipo |
| `GET /v1/informes/preparaciones[/{id}]` | Estado, qué revisar y cuándo pasaron las fichas a Drive | Quien lo pidió |
| `POST /v1/informes/{id}/aprobacion` | Aprueba el borrador y genera el Word | Quien lo creó, jefatura y administración |
| `GET /v1/informes/{id}/documento` | Descarga el Word | Igual que la anterior |
| `GET /v1/personal` | El equipo, con quienes están de baja | Administración |
| `POST /v1/personal` | Da de alta y envía el enlace de la contraseña | Administración |
| `POST /v1/personal/{id}/enlace` | Vuelve a enviar el enlace | Administración |
| `POST /v1/personal/{id}/enlace-directo` | Devuelve el enlace, sin enviar correo. Da acceso a la cuenta: solo se entrega a su dueña o dueño | Administración |
| `DELETE /v1/personal/{id}` | Da de baja y cierra sus sesiones | Administración |
| `GET /v1/reclamos` | Reclamos con su vencimiento | Administración y jefatura: todos. Personal: los asignados |
| `GET /v1/reclamos/{codigo}` | Detalle | Igual que la anterior |
| `PUT /v1/reclamos/{codigo}/responsable` | Asigna a una persona | Administración |
| `POST /v1/reclamos/{codigo}/respuesta` | Registra la respuesta y cierra | Administración o responsable |
| `POST /v1/whatsapp/mensajes` | Pregunta al agente en nombre de una persona verificada | Agente de WhatsApp |
| `POST /v1/whatsapp/documentos` | Busca en los documentos públicos | Agente de WhatsApp |

Las dos últimas no aceptan el token de una persona: exigen el token de identidad de Google de la cuenta en `AGEBATP_CUENTA_WHATSAPP`, con
`agebatp-whatsapp` como destinatario. Tampoco esa cuenta sirve en las demás rutas.

Con el servicio en tu equipo, `http://127.0.0.1:8080/docs` muestra cada campo. En producción esa página no existe.

## Errores

Todos traen `detail`, un texto para mostrar a la persona. Un 422 por un formulario mal llenado trae además `campos`.

| Código | Significado |
|---|---|
| 401 | La sesión venció: pide otro token |
| 403 | No tiene acceso o permiso, o el sistema está en solo lectura |
| 404 | No existe, o la persona no puede verlo |
| 411, 413 | El envío no dice su tamaño, o pesa demasiado |
| 409 | Ya se hizo, cambió mientras tanto o venció |
| 422 | Hay un dato por corregir |
| 429 | Demasiadas consultas |

## Conversar con el agente

El navegador genera el `id` del mensaje. Si la conexión se corta, el agente termina igual: envía el mismo `id` para recibir la respuesta sin
repetir los cambios. Si todavía trabaja, el turno llega con `estado` igual a `en_curso`; vuelve a pedirlo unos segundos después.

```js
const respuesta = await fetch(`${API}/v1/agente/mensajes`, {
  method: 'POST',
  headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
  body: JSON.stringify({ id: crypto.randomUUID(), conversacion_id: conversacion, texto }),
})
```

`EventSource` no permite enviar el token, así que los eventos se leen de `respuesta.body`. Llegan separados por una línea en blanco:

| Evento | Contenido |
|---|---|
| `paso` | Una herramienta que terminó: `titulo` y `resultado` |
| `respuesta` | El turno: `estado`, `conversacion_id` y `respuesta`, con `texto` en Markdown, `fuentes`, `acciones` y `avisos` |
| `error` | `mensaje` para la persona |

Las líneas que empiezan con `:` mantienen la conexión abierta y se ignoran. Muestra cada elemento de `acciones` con su `detalle` y un botón que
llame a `POST /v1/agente/acciones/{id}`.
