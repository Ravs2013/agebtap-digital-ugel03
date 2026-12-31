# Capa semántica

Si dos personas preguntan cuántos expedientes están vencidos, deben recibir la misma cifra. Para eso cada concepto del área tiene una sola
definición oficial, y ninguna persona ni modelo de IA calcula por su cuenta.

## Cómo funciona

1. Cada concepto es un **contrato**: un archivo en
   [`semantica/contratos/`](../src/servicios/agebatp/semantica/contratos) que dice qué significa, de dónde sale y con qué regla se calcula.
2. Al desplegar, los contratos se **publican** en PostgreSQL como propuestos, y la base comprueba que cada regla se puede calcular. Si un
   campo ya no existe, el despliegue se detiene.
3. La jefatura o la administración los **aprueba**. Solo entonces la cifra es oficial.
4. `consultar_indicador` convierte el contrato en una consulta y devuelve el valor con su definición, versión, fuente, fecha de los datos,
   ejemplos y avisos.
5. Cada día se **verifican** todos con los datos reales y se guarda el resultado.

```mermaid
flowchart LR
    contrato[Contrato en el repositorio] -- despliegue --> propuesto[Propuesto]
    propuesto -- se aprueba --> oficial[Oficial]
    propuesto -- se rechaza --> rechazado[Rechazado]
    rechazado -- versión nueva --> propuesto
    oficial -- versión nueva --> propuesto
    oficial & propuesto --> indicador[consultar_indicador]
    fuentes[(E-SINAD, Firestore<br/>y seguimiento)] --> indicador
```

Mientras una versión nueva espera decisión, sigue vigente la aprobada. Si un concepto depende de otro, es oficial solo cuando ambos lo son.

## Qué contiene un contrato

```yaml
id: expediente_vencido
version: 1
nombre: Expediente vencido
definicion: Expediente sin atender cuyo plazo ya pasó. El plazo es de 30 días hábiles...
base_legal: Texto Único Ordenado de la Ley 27444, artículo 39...
por_decidir: Confirmar si algún tipo de expediente tiene un plazo distinto...
fuente: expedientes
calculo: conteo                                                      # o porcentaje, promedio, suma
poblacion: NOT {{expediente_atendido}}                               # qué se evalúa; reutiliza otro concepto
regla: sumar_dias_habiles(fecha_ingreso, :plazo) < hoy_lima()        # qué lo cumple
parametros: {plazo: 30}
periodo: fecha_ingreso
dimensiones:
  especialista: {expresion: especialista}
validaciones:                                                        # condiciones para confiar en la cifra
  - {id: fecha_registrada, descripcion: El expediente tiene fecha de ingreso, regla: fecha_ingreso IS NOT NULL}
```

`conflicto` anota las versiones distintas que existían, y `por_decidir`, lo que debe confirmar quien aprueba. Las tablas y columnas que puede
usar un contrato, con el campo físico que alimenta cada una, están en
[`fuentes.py`](../src/servicios/agebatp/semantica/fuentes.py).

Una regla responde sí, no o **sin dato**. Un registro sin fecha no se cuenta como al día: se informa aparte. Lo mismo ocurre con un filtro
que no existe, que devuelve un error con los valores posibles y nunca un cero.

## Definiciones incluidas

| Área | Conceptos |
|---|---|
| Planificación | `actividad_completada`, `actividad_atrasada`, `cumplimiento_de_actividades` |
| Trámite documentario | `expediente_atendido`, `expediente_vencido`, `expediente_por_vencer` |
| Producción | `movimiento_procesado`, `documento_emitido` |
| Monitoreo | `informe_de_monitoreo`, `cobertura_de_monitoreo`, `desempeno_docente`, `docente_en_nivel_critico`, `ficha_firmada` |
| Directorio | `institucion_con_datos_completos`, `estudiante_matriculado`, `programa_formativo`, `sede_periferica` |
| Libro de Reclamaciones | `reclamo_vencido` |

Los plazos siguen el artículo 39 del TUO de la Ley 27444 y el artículo 14 del
[Decreto Supremo 007-2020-PCM](https://lpderecho.pe/disposiciones-gestion-reclamos-entidades-administracion-publica-d-s-7-2020/). Los
feriados están en la tabla `dias_inhabiles` y se agregan cada año con una migración.

## Aprobar

La jefatura o la administración lo hace desde su cliente de IA: "muéstrame la definición de expediente vencido para aprobarla".
`revisar_concepto` presenta la definición, la regla, lo que falta decidir, la cifra de hoy, la que daba la versión anterior y los conceptos
que dependen de ella. La decisión se registra en un segundo paso, con nombre y fecha.

Conviene empezar por los conceptos de los que dependen otros: `actividad_completada` y `expediente_atendido`. Rechazar exige un comentario con
lo que hay que cambiar.

## Agregar o cambiar una definición

1. Escribe el contrato, o pide un borrador:

   ```bash
   uv run agebatp semantica proponer "expediente observado" borrador.yaml
   ```

   El borrador se redacta con Gemini a partir de las columnas disponibles y se prueba contra la base antes de escribirse. Recibe solo nombres
   de columnas y valores de listas cerradas, como estados o distritos; nunca nombres de personas.
2. Revísalo, muévelo a `semantica/contratos/` con el nombre de su `id` y abre un pull request.
3. Para cambiar uno que ya se decidió, aumenta `version`. Uno que sigue propuesto se puede corregir sin hacerlo.

Al borrar el archivo, el concepto se retira. Su historia se conserva.

## Cómo saber si sirve

`agebatp semantica medir` responde estas preguntas. Revísalas cada mes; a los tres meses deberían cumplirse las metas.

| Pregunta | Medida | Meta a tres meses |
|---|---|---|
| ¿Hay definiciones oficiales? | `oficiales` sobre `conceptos` | Todas las que se usan |
| ¿Se usan? | `consultas_de_indicadores` por mes | Crece o se mantiene |
| ¿Lo que se responde es oficial? | `con_definicion_oficial` sobre las consultas | 90 % o más |
| ¿Falta alguna? | `conceptos_no_encontrados` | Baja cada mes |
| ¿Las reglas siguen vivas? | `no_calculables` | Vacía |
| ¿Los datos mejoran? | `con_datos_por_corregir` | Se reduce |

Las metas son una propuesta inicial. La prueba final no está en el sistema: pide la misma cifra a tres personas y comprueba que coincida.
