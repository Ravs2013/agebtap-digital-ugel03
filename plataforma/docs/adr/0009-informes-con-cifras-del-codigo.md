# 0009. En los informes, el código pone los datos y el modelo interpreta

**Estado:** aceptada

## Contexto

Los especialistas redactan a mano informes que resumen fichas de monitoreo, muchas escaneadas. Un informe oficial con un nivel o una norma
inventada perjudica a un docente y a la institución.

## Decisión

- Gemini lee la ficha, y otra extracción independiente del mismo archivo la contrasta. Las diferencias se muestran, no se corrigen solas.
- Promedios, niveles, fechas, nombres y normas los pone el código. La base legal está en archivos revisados, uno por año.
- El modelo redacta solo la interpretación, sin nombres ni DNI, y se rechaza si agrega cifras o normas.
- El resultado es un borrador en la web. La persona lo corrige y lo aprueba.
- Se prepara en un servicio aparte, detrás de una cola que limita cuántos se hacen a la vez.

## Alternativas

- **Pedir el informe completo al modelo**: más simple, y es como funcionaba. No hay forma de comprobar lo que escribe.
- **Solo Document AI**: lee bien el texto, pero no siempre reconoce qué casilla está marcada.

## Consecuencias

- Si no se lee un nivel, el docente queda sin promedio y el informe no se puede aprobar hasta completarlo.
- Cada año hay que agregar el archivo con la base legal.
