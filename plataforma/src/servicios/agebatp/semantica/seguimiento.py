"""Verificación diaria de los conceptos y medición de cuánto se usan."""

import logging
from datetime import date, datetime

from google.cloud import firestore
from psycopg.types.json import Jsonb

from agebatp.consulta import Modelo
from agebatp.datos.postgres import Conexion
from agebatp.semantica.calculo import Lecturas, Pedido, calcular
from agebatp.semantica.catalogo import Catalogo
from agebatp.semantica.servicio import nombres_del_equipo

_registro = logging.getLogger(__name__)


async def verificar(conexion: Conexion, cliente: firestore.AsyncClient) -> list[str]:
    """Calcula cada concepto con los datos de hoy y guarda el resultado. Devuelve los que ya no se pueden calcular."""
    catalogo = await Catalogo.leer(conexion)
    lecturas = Lecturas(cliente, await nombres_del_equipo(conexion))
    await conexion.commit()
    rotos: list[str] = []
    for version in catalogo.calculables:
        identificador = version.contrato.id
        resultado, error = None, None
        try:
            resultado = await calcular(conexion, version.contrato, catalogo.contratos, Pedido(), lecturas)
        except Exception as excepcion:
            # Una regla rota no debe impedir que se revisen las demás.
            error = type(excepcion).__name__
            rotos.append(identificador)
            _registro.exception("Concepto que no se puede calcular", extra={"concepto": identificador})
        fallas = [v.model_dump() for v in resultado.validaciones if v.incumplen] if resultado else []
        async with conexion.transaction():
            await conexion.execute(
                "INSERT INTO verificaciones (concepto, version, correcta, valor, evaluados, validaciones, error) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (
                    identificador,
                    version.version,
                    error is None,
                    resultado.valor if resultado else None,
                    resultado.evaluados if resultado else None,
                    Jsonb(fallas),
                    error,
                ),
            )
    return rotos


class UsoMensual(Modelo):
    mes: date
    consultas_de_indicadores: int
    con_definicion_oficial: int
    conceptos_no_encontrados: int
    busquedas_en_documentos: int
    busquedas_sin_evidencia: int


class Medicion(Modelo):
    """Lo que hay que mirar para saber si la capa semántica sirve."""

    conceptos: int
    oficiales: int
    por_decidir: list[str]
    ultima_verificacion: datetime | None
    no_calculables: list[str]
    con_datos_por_corregir: list[str]
    uso: list[UsoMensual]


async def medir(conexion: Conexion) -> Medicion:
    catalogo = await Catalogo.leer(conexion)
    cursor = await conexion.execute(
        "SELECT DISTINCT ON (concepto) concepto, ocurrida_en, correcta, validaciones "
        "FROM verificaciones ORDER BY concepto, ocurrida_en DESC, id DESC"
    )
    ultimas = [f for f in await cursor.fetchall() if f["concepto"] in catalogo.vigentes]
    cursor = await conexion.execute("SELECT * FROM uso_semantico ORDER BY mes DESC LIMIT 12")
    return Medicion(
        conceptos=len(catalogo.vigentes),
        oficiales=sum(catalogo.oficial(v) for v in catalogo.vigentes.values()),
        por_decidir=[i for i, c in catalogo.conceptos.items() if c.pendiente],
        ultima_verificacion=max((f["ocurrida_en"] for f in ultimas), default=None),
        no_calculables=[f["concepto"] for f in ultimas if not f["correcta"]],
        con_datos_por_corregir=[f["concepto"] for f in ultimas if f["validaciones"]],
        uso=[UsoMensual.model_validate(f) for f in await cursor.fetchall()],
    )
