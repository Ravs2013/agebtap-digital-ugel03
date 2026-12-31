# 0007. El agente es autónomo en lo reversible y la persona aprueba lo riesgoso

**Estado:** aceptada

## Contexto

Se pide un agente autónomo. También lee documentos y asuntos que escriben terceros, que pueden contener órdenes dirigidas al modelo. Ningún
filtro las detecta todas.

## Decisión

- Lo que se puede deshacer se hace sin preguntar.
- Eliminar y confirmar siempre necesita un botón que pulsa la persona. El modelo no tiene forma de pulsarlo.
- Un cambio pedido después de leer un documento también espera la aprobación, aunque el filtro no haya encontrado nada.
- Model Armor revisa la pregunta, lo leído y la respuesta. Es una ayuda, no la frontera: si no responde, los cambios esperan.
- Una cifra o una cita que no está en los resultados no se muestra.

## Alternativas

- **Preguntar antes de cada cambio**: la gente termina aprobando sin leer.
- **Confiar en las instrucciones al modelo**: no resisten un texto escrito para engañarlo.
- **Un segundo modelo que juzgue la respuesta**: cuesta otra llamada y también se equivoca. Comparar cifras es exacto y gratis.

## Consecuencias

- Algún cálculo correcto que el modelo haga por su cuenta puede retenerse. Se le pide usar indicadores, que ya lo dan calculado.
- Los números de una sola cifra no se comprueban.
