# 0012. WhatsApp es otro canal del mismo agente

**Estado:** aceptada

## Contexto

El agente de WhatsApp tenía sus propias consultas a Firestore, sin memoria ni búsqueda en documentos, y podía dar una cifra distinta de la web.
Por el mismo número escriben el equipo y la ciudadanía, y un número de teléfono no prueba quién escribe.

## Decisión

- El agente de WhatsApp se queda con lo propio del canal: Chatwoot, archivos y audios, límites, verificación de identidad y pausa para que
  atienda una persona.
- Quien verificó su identidad conversa con el agente de esta plataforma, con sus permisos y su memoria.
- Por WhatsApp solo se consulta. Aprobar un cambio exige ver el detalle y pulsar un botón, y eso está en la web.
- El público no llega al agente. Tiene una sola ruta, que busca en los documentos cargados como públicos.
- El servicio se identifica con un token de identidad de Google de corta duración, no con una clave compartida.

## Alternativas

- **Copiar la memoria y la búsqueda en el agente de WhatsApp**: dos lugares para cada regla, y otra vez dos cifras.
- **Atender al público con el agente completo y menos herramientas**: un error de permisos expondría datos internos a cualquiera.
- **Confiar en el número de teléfono**: se puede perder, prestar o registrar mal.

## Consecuencias

- Una definición o una corrección vale también para WhatsApp.
- Si la API no responde, el agente de WhatsApp contesta con sus propias consultas, más simples.
- Las imágenes las sigue leyendo el modelo del agente de WhatsApp; a esta plataforma llega solo texto.
