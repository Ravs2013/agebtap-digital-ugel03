# Automatizaciones

Son código de esta plataforma, con pruebas, permisos y auditoría.

| Automatización | Dónde está |
|---|---|
| Aviso de actividad nueva o modificada | `agebatp-avisos`, cada cinco minutos |
| Alta de personal | `POST /v1/personal`: la persona elige su contraseña con un enlace de Firebase |
| Baja de personal | `DELETE /v1/personal/{id}`: cierra sus sesiones y conserva sus registros |
| Aviso de reclamación | `agebatp-avisos`, con vencimiento y responsable |
| Informes de monitoreo | `POST /v1/informes/preparaciones` |
| Archivo de las fichas en Drive | `agebatp-fichas`, cada hora |
| Resumen diario de plazos | `agebatp-vencimientos`, cada día hábil |

En un servidor propio las ejecuta `trabajador`, con [otro horario](servidor-propio.md#horario).

## Avisos

`agebatp-avisos` compara las actividades y los reclamos con el último estado que conoce y avisa lo que cambió. Funciona igual si el cambio vino
de la web, del MCP o del agente. La primera revisión solo anota lo que existe: no avisa de lo antiguo.

| Cambio | Quién recibe el aviso |
|---|---|
| Actividad nueva, o persona agregada | Quien fue asignado, salvo que la haya creado |
| Fecha, horario o lugar distinto | Las personas asignadas |
| Actividad cancelada o eliminada, o persona retirada | Las personas afectadas |
| Reclamo nuevo | La administración, para que asigne a una persona responsable |
| Reclamo asignado | La persona responsable |
| Informe listo o fallido | Quien envió las fichas |

Todo aviso aparece en la web. Además sale por correo, salvo que la persona lo apague, y por WhatsApp, solo si ella lo activa con su número.

Un mismo hecho no produce dos avisos. Si se corta la conexión en medio de un envío y no se sabe si llegó, queda como `incierto` y no se
repite. Un rechazo temporal se reintenta hasta cinco veces.

## Vencimientos

Cada día hábil, cada persona recibe un solo resumen: expedientes vencidos y por vencer, actividades atrasadas o que terminan hoy, y reclamos a
su cargo. La jefatura recibe además el total del área. Las reglas son las [definiciones oficiales](capa-semantica.md): el aviso y el tablero
siempre coinciden.

## Reclamos

El plazo se cuenta en días hábiles desde el registro, según la definición `reclamo_vencido`. Los datos de quien reclama se quedan en Firestore:
no salen en los avisos ni llegan al modelo. Los ven, en la web, la administración, la jefatura y la persona responsable; asigna la administración. Cerrar un reclamo registra la respuesta que ya
se comunicó; el sistema no le escribe a quien reclamó.

## Informes de monitoreo

1. La persona envía hasta 15 fichas, en PDF o foto, de una misma institución.
2. Gemini lee cada ficha. Aparte, el texto del archivo se extrae con pypdf o Document AI y se compara con lo que leyó Gemini.
3. El código calcula promedios y niveles, y agrega la base legal aprobada para ese año.
4. Gemini redacta el análisis, las conclusiones y las recomendaciones, sin conocer nombres ni DNI. Se rechaza un texto con normas o cifras que
   no estén en las fichas.
5. El borrador aparece en la web con la lista de lo que hay que comparar con las fichas originales.
6. La persona lo corrige y lo aprueba. El Word sale con ese texto exacto.

Ningún informe se finaliza sin la aprobación de una persona. El Word tiene el espacio para firmar y no afirma que esté firmado.

### Fichas en Drive

Cada hora, `agebatp-fichas` pasa al Drive de la jefatura los PDF y las fotos de los informes aprobados. Crea las carpetas que falten:

```text
Fichas de monitoreo AGEBATP / 2026 / EBA / 05 - Mayo / CEBA Uno - 0123456 / 01 - Rosa Paz.pdf
```

- La copia temporal se borra solo cuando Drive confirma que tiene cada archivo completo, por su suma de verificación. Si algo falla, sigue en el
  depósito y se vuelve a intentar.
- Repetir una subida no la duplica. La jefatura puede mover o renombrar carpetas: el sistema las reconoce por una marca interna.
- El sistema solo ve lo que él creó en ese Drive. No comparte nada: la jefatura decide con quién.
- Las fichas de un informe sin aprobar se quedan en el depósito.
- Los datos leídos y lo aprobado quedan además en PostgreSQL, sin fecha de borrado.

La base legal de cada año está en `agebatp/monitoreo/informes/textos/`. Hoy existe la de 2026. Para otro año, agrega su archivo; mientras falte,
el informe sale sin antecedentes y lo advierte.

## WhatsApp

Meta exige una plantilla aprobada para escribir primero. Créala en WhatsApp Manager con estos datos:

| Campo | Valor |
|---|---|
| Nombre | `aviso_agebatp` |
| Categoría | Utilidad |
| Idioma | Español |
| Cuerpo | `Aviso de AGEBATP: {{1}}. {{2}} Puedes apagar estos avisos en la web.` |
