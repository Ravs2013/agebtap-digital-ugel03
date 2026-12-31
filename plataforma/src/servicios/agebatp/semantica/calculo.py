"""Convierte un contrato en una sola consulta y devuelve su valor con todo lo que hace falta para comprobarlo."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from functools import partial
from json import dumps
from typing import Annotated, Any, Final

from google.cloud import firestore
from psycopg.types.json import Jsonb
from pydantic import Field

from agebatp.consulta import Fuente, Modelo
from agebatp.datos.postgres import Conexion
from agebatp.errores import ErrorNegocio
from agebatp.privacidad import normalizar
from agebatp.semantica.contrato import Contrato, a_sql
from agebatp.semantica.fuentes import FUENTES, Contexto, Lectura, como_json, titulo_visible

SIN_DATO: Final = "Sin dato"
_MAXIMO_GRUPOS: Final = 50
_VALOR: Final = {
    "conteo": "count(*) FILTER (WHERE cumple)",
    "porcentaje": "round(100.0 * count(*) FILTER (WHERE cumple) / NULLIF(count(cumple), 0), 1)",
    "promedio": "round(avg(valor) FILTER (WHERE cumple), 2)",
    "suma": "sum(valor) FILTER (WHERE cumple)",
}
_CONTEOS: Final = """count(*)::integer AS evaluados,
       (count(*) FILTER (WHERE cumple))::integer AS cumplen,
       (count(*) FILTER (WHERE sin_dato))::integer AS sin_dato"""


class Grupo(Modelo):
    grupo: str
    valor: float | None
    evaluados: int
    cumplen: int
    sin_dato: int


class Registro(Modelo):
    id: str
    titulo: str | None


class ResultadoValidacion(Modelo):
    id: str
    descripcion: str
    incumplen: int
    ejemplos: list[str]


class Calculo(Modelo):
    valor: Annotated[float | None, Field(description="Vacío si no hay registros con los que calcularlo")]
    evaluados: Annotated[int, Field(description="Registros que entran en la definición")]
    cumplen: int
    sin_dato: Annotated[int, Field(description="Registros a los que les falta un dato para saber si cumplen")]
    sin_fecha: Annotated[int, Field(description="Registros que quedaron fuera del periodo por no tener fecha")]
    desglose: list[Grupo]
    ejemplos: Annotated[list[Registro], Field(description="Algunos de los registros que cumplen")]
    validaciones: list[ResultadoValidacion]


class FuenteConsultada(Fuente):
    ultima_copia: Annotated[datetime | None, Field(description="Última copia terminada; vacío si se lee en vivo")] = (
        None
    )
    ultima_semana: Annotated[str | None, Field(description="Última semana de E-SINAD cargada")] = None


@dataclass
class Pedido:
    inicio: date | None = None
    fin: date | None = None
    filtros: Mapping[str, str] = field(default_factory=dict)
    desglose: str | None = None
    ejemplos: int = 0


class Lecturas:
    """Lee cada colección de Firestore una sola vez por consulta."""

    def __init__(self, cliente: firestore.AsyncClient, nombres: Mapping[int, str]) -> None:
        self._contexto = Contexto(cliente, nombres)
        self._leidas: dict[str, Lectura] = {}

    async def obtener(self, nombre: str) -> Lectura:
        if nombre not in self._leidas:
            cargar = FUENTES[nombre].cargar
            self._leidas[nombre] = await cargar(self._contexto) if cargar else Lectura([], None)
        return self._leidas[nombre]


def revisar_fuentes(contrato: Contrato) -> None:
    desconocidas = [f for f in contrato.fuentes if f not in FUENTES]
    if desconocidas:
        raise ValueError(f"{contrato.id} usa fuentes que no existen: {', '.join(desconocidas)}")


def acepta_periodo(contrato: Contrato) -> bool:
    return contrato.periodo is not None or any(":inicio" in e for e in contrato.expresiones())


def _tabla(nombre: str) -> str:
    fuente = FUENTES[nombre]
    if fuente.consulta is not None:
        return f"{nombre} AS ({fuente.consulta})"
    columnas = ", ".join(f"{c} {d.tipo}" for c, d in fuente.columnas.items())
    return f"{nombre} AS (SELECT * FROM jsonb_to_recordset(%(filas_{nombre})s) AS filas ({columnas}))"


def _con(contrato: Contrato) -> str:
    return "WITH " + ",\n".join(_tabla(f) for f in contrato.fuentes)


def compilar(contrato: Contrato, catalogo: Mapping[str, Contrato], pedido: Pedido) -> str:
    """Una sola sentencia: el valor, el desglose, los ejemplos y las validaciones salen de los mismos registros."""

    def sql(texto: str) -> str:
        return a_sql(texto, contrato, catalogo)

    revisar_fuentes(contrato)
    fuente = FUENTES[contrato.fuente]
    en_periodo = f"en_periodo({sql(contrato.periodo)}, %(inicio)s::date, %(fin)s::date)" if contrato.periodo else "true"
    sin_fecha = f"({sql(contrato.periodo)}) IS NULL" if contrato.periodo else "false"
    valor = f"({sql(contrato.valor)})::numeric" if contrato.valor else "NULL::numeric"
    con_valor = f"AND ({sql(contrato.valor)}) IS NOT NULL" if contrato.valor else ""
    sin_valor = f"OR ({sql(contrato.valor)}) IS NULL" if contrato.valor else ""
    filtros = [
        f"%(filtro_{d})s = ANY({sql(contrato.dimensiones[d].expresion)})"
        if contrato.dimensiones[d].multiple
        else f"COALESCE(({sql(contrato.dimensiones[d].expresion)})::text, '{SIN_DATO}') = %(filtro_{d})s"
        for d in pedido.filtros
    ]
    validaciones = "".join(f",\n           ({sql(v.regla)}) IS FALSE AS v_{v.id}" for v in contrato.validaciones)
    grupos = "NULL::text[]"
    if pedido.desglose:
        dimension = contrato.dimensiones[pedido.desglose]
        expresion = sql(dimension.expresion)
        grupos = expresion if dimension.multiple else f"ARRAY[({expresion})::text]"
    medida = _VALOR[contrato.calculo]
    fallas = " UNION ALL ".join(
        f"SELECT '{v.id}' AS id, count(*)::integer AS incumplen, (array_agg(id ORDER BY id))[1:5] AS ejemplos "
        f"FROM base WHERE v_{v.id}"
        for v in contrato.validaciones
    )
    return f"""{_con(contrato)},
candidatos AS (
    SELECT ({fuente.identificador})::text AS id,
           ({fuente.titulo})::text AS titulo,
           ({sql(contrato.regla)}) {con_valor} AS cumple,
           ({sql(contrato.regla)}) IS NULL {sin_valor} AS sin_dato,
           {valor} AS valor,
           {grupos} AS grupos,
           {en_periodo} AS en_periodo,
           {sin_fecha} AS sin_fecha{validaciones}
    FROM {contrato.fuente}
    WHERE {" AND ".join([f"({sql(contrato.poblacion)})", *filtros])}
),
base AS MATERIALIZED (SELECT * FROM candidatos WHERE en_periodo),
desglose AS (
    SELECT COALESCE(grupo, '{SIN_DATO}') AS grupo, {medida} AS valor, {_CONTEOS}
    FROM base LEFT JOIN LATERAL unnest(grupos) AS grupo ON true
    GROUP BY 1 ORDER BY 2 DESC NULLS LAST, 1 LIMIT {_MAXIMO_GRUPOS}
),
ejemplos AS (SELECT id, titulo FROM base WHERE cumple ORDER BY id LIMIT %(ejemplos)s),
fallas AS ({fallas or "SELECT NULL::text AS id, 0 AS incumplen, NULL::text[] AS ejemplos WHERE false"})
SELECT {medida} AS valor, {_CONTEOS},
       (SELECT count(*)::integer FROM candidatos c WHERE c.sin_fecha AND NOT c.en_periodo) AS sin_fecha,
       {"(SELECT jsonb_agg(d) FROM desglose d)" if pedido.desglose else "NULL"} AS desglose,
       (SELECT jsonb_agg(e) FROM ejemplos e) AS ejemplos,
       (SELECT jsonb_agg(f) FROM fallas f) AS fallas
FROM base"""


async def _parametros(contrato: Contrato, pedido: Pedido, lecturas: Lecturas | None) -> dict[str, Any]:
    parametros: dict[str, Any] = {"inicio": pedido.inicio, "fin": pedido.fin, "ejemplos": pedido.ejemplos}
    for nombre in contrato.fuentes:
        if FUENTES[nombre].cargar is not None:
            filas = (await lecturas.obtener(nombre)).filas if lecturas else []
            parametros[f"filas_{nombre}"] = Jsonb(filas, dumps=partial(dumps, default=como_json, ensure_ascii=False))
    return parametros


async def comprobar(conexion: Conexion, contrato: Contrato, catalogo: Mapping[str, Contrato]) -> None:
    """Pide el plan de la consulta, sin ejecutarla: falla si la regla nombra un campo que ya no existe."""
    for desglose in contrato.dimensiones or [None]:
        pedido = Pedido(desglose=desglose)
        consulta = compilar(contrato, catalogo, pedido)
        await conexion.execute(f"EXPLAIN {consulta}", await _parametros(contrato, pedido, None))


async def _resolver_filtros(
    conexion: Conexion, contrato: Contrato, catalogo: Mapping[str, Contrato], pedido: Pedido, parametros: dict[str, Any]
) -> None:
    """Cambia cada filtro por el valor tal como está guardado. Un valor que no existe es un error, no un cero."""
    for nombre, buscado in pedido.filtros.items():
        dimension = contrato.dimensiones[nombre]
        expresion = a_sql(dimension.expresion, contrato, catalogo)
        elemento = f"unnest({expresion})" if dimension.multiple else f"({expresion})::text"
        cursor = await conexion.execute(
            f"{_con(contrato)} SELECT DISTINCT {elemento} AS valor FROM {contrato.fuente}", parametros
        )
        valores = sorted({fila["valor"] or SIN_DATO for fila in await cursor.fetchall()})
        clave = normalizar(buscado)
        iguales = [v for v in valores if normalizar(v) == clave]
        parecidos = iguales or [v for v in valores if clave in normalizar(v)]
        if len(parecidos) != 1:
            opciones = ", ".join((parecidos or valores)[:20]) or "ninguno"
            causa = "coincide con varios valores" if parecidos else "no existe"
            raise ErrorNegocio(f"«{buscado}» {causa} en {nombre}. Valores posibles: {opciones}.")
        parametros[f"filtro_{nombre}"] = parecidos[0]


def _revisar_pedido(contrato: Contrato, pedido: Pedido) -> None:
    pedidas = {*pedido.filtros, *([pedido.desglose] if pedido.desglose else [])}
    if desconocidas := pedidas - set(contrato.dimensiones):
        raise ErrorNegocio(
            f"«{contrato.nombre}» no se puede separar por {', '.join(sorted(desconocidas))}. "
            f"Sí por: {', '.join(contrato.dimensiones) or 'ninguna dimensión'}."
        )
    if (pedido.inicio or pedido.fin) and not acepta_periodo(contrato):
        raise ErrorNegocio(f"«{contrato.nombre}» describe la situación actual y no se puede pedir por periodo.")
    if pedido.inicio and pedido.fin and pedido.inicio > pedido.fin:
        raise ErrorNegocio("La fecha de inicio no puede ser posterior a la de fin.")


def _numero(valor: Decimal | float | None) -> float | None:
    return None if valor is None else float(valor)


async def calcular(
    conexion: Conexion, contrato: Contrato, catalogo: Mapping[str, Contrato], pedido: Pedido, lecturas: Lecturas
) -> Calculo:
    _revisar_pedido(contrato, pedido)
    parametros = await _parametros(contrato, pedido, lecturas)
    async with conexion.transaction():
        await conexion.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        await _resolver_filtros(conexion, contrato, catalogo, pedido, parametros)
        cursor = await conexion.execute(compilar(contrato, catalogo, pedido), parametros)
        fila = await cursor.fetchone()
    if fila is None:
        raise RuntimeError(f"{contrato.id} no devolvió ningún resultado")
    descripciones = {v.id: v.descripcion for v in contrato.validaciones}
    return Calculo(
        valor=_numero(fila["valor"]),
        evaluados=fila["evaluados"],
        cumplen=fila["cumplen"],
        sin_dato=fila["sin_dato"],
        sin_fecha=fila["sin_fecha"],
        desglose=[Grupo.model_validate(g) for g in fila["desglose"] or []],
        ejemplos=[Registro(id=e["id"], titulo=titulo_visible(e["titulo"])) for e in fila["ejemplos"] or []],
        validaciones=[
            ResultadoValidacion(
                id=f["id"], descripcion=descripciones[f["id"]], incumplen=f["incumplen"], ejemplos=f["ejemplos"] or []
            )
            for f in fila["fallas"] or []
        ],
    )


async def fuentes_de(conexion: Conexion, nombres: Sequence[str], lecturas: Lecturas) -> list[FuenteConsultada]:
    consultadas = []
    for nombre in nombres:
        fuente = FUENTES[nombre]
        copia = semana = None
        actualizado = (await lecturas.obtener(nombre)).actualizado_en
        if fuente.sincronizacion:
            cursor = await conexion.execute(
                "SELECT (SELECT terminada_en FROM sincronizaciones WHERE origen = %s) AS copia, "
                "(SELECT max(semana) FROM semanas_esinad) AS semana",
                (fuente.sincronizacion,),
            )
            fila = await cursor.fetchone() or {}
            copia, semana = fila.get("copia"), fila.get("semana")
            actualizado = copia
        consultadas.append(
            FuenteConsultada(
                sistema=fuente.sistema,
                origen=fuente.origen,
                actualizado_en=actualizado,
                ultima_copia=copia,
                ultima_semana=semana,
            )
        )
    return consultadas
