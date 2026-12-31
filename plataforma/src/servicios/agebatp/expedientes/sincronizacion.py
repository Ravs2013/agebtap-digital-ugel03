"""Copia de las semanas de E-SINAD desde Firestore a PostgreSQL. Repetirla da el mismo resultado."""

import logging
from dataclasses import asdict, dataclass
from typing import Literal

from google.cloud import firestore

from agebatp.datos.firestore import SEMANAS_ESINAD
from agebatp.datos.postgres import Conexion
from agebatp.expedientes.esinad import Semana, leer_semana
from agebatp.tiempo import es_semana

_registro = logging.getLogger(__name__)
_CANDADO = 7_203_002

type Origen = Literal["web", "portal"]

_SIN_ENTREGA = """
    (%(origen)s = 'portal' OR NOT EXISTS (
        SELECT FROM entregas_esinad e
        WHERE e.estado = 'cargada' AND %(fecha_derivacion)s::date BETWEEN e.desde AND e.hasta))
"""


class OrigenVacio(RuntimeError):
    """Firestore no devolvió semanas. Borrar todo por eso sería peor que no sincronizar."""


@dataclass
class Resultado:
    revisadas: int = 0
    actualizadas: int = 0
    retiradas: int = 0
    movimientos: int = 0
    rechazados: int = 0


async def guardar_expedientes(conexion: Conexion, semana: Semana) -> None:
    async with conexion.cursor() as cursor:
        await cursor.executemany(
            """
            INSERT INTO expedientes (numero, asunto, remitente, fecha_ingreso, texto_busqueda)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (numero) DO UPDATE SET
                asunto = COALESCE(EXCLUDED.asunto, expedientes.asunto),
                remitente = COALESCE(expedientes.remitente, EXCLUDED.remitente),
                fecha_ingreso = LEAST(expedientes.fecha_ingreso, EXCLUDED.fecha_ingreso),
                texto_busqueda = CASE WHEN EXCLUDED.asunto IS NULL THEN expedientes.texto_busqueda
                                      ELSE EXCLUDED.texto_busqueda END,
                actualizado_en = now()
            """,
            [(e.numero, e.asunto, e.remitente, e.fecha_ingreso, e.texto_busqueda) for e in semana.expedientes.values()],
        )


async def insertar(conexion: Conexion, semana: Semana, origen: Origen) -> None:
    """Agrega lo que falta de una semana. De la web se omiten los días que ya entregó el portal."""
    comun = {"semana": semana.id, "origen": origen}
    async with conexion.cursor() as cursor:
        await cursor.executemany(
            f"""
            INSERT INTO movimientos (semana, clave, numero, especialista_id, especialista, etapa, tipo_documento,
                                     fecha_ingreso, fecha_derivacion, destino, oficina_remitente, origen)
            SELECT %(semana)s, %(clave)s, %(numero)s, %(especialista_id)s, %(especialista)s, %(etapa)s,
                   %(tipo_documento)s, %(fecha_ingreso)s, %(fecha_derivacion)s, %(destino)s, %(oficina_remitente)s,
                   %(origen)s
            WHERE {_SIN_ENTREGA}
            ON CONFLICT (semana, clave) DO NOTHING
            """,
            [asdict(m) | comun for m in semana.movimientos.values()],
        )
        await cursor.executemany(
            f"""
            INSERT INTO documentos_emitidos (semana, documento, categoria, numero, especialista_id, especialista,
                                             asunto, fecha_derivacion, destino, origen)
            SELECT %(semana)s, %(documento)s, %(categoria)s, %(numero)s, %(especialista_id)s, %(especialista)s,
                   %(asunto)s, %(fecha_derivacion)s, %(destino)s, %(origen)s
            WHERE {_SIN_ENTREGA}
            ON CONFLICT (semana, documento) DO NOTHING
            """,
            [asdict(d) | comun for d in semana.documentos.values()],
        )


async def _retirar_web(conexion: Conexion, semanas: list[str]) -> None:
    await conexion.execute("DELETE FROM movimientos WHERE origen = 'web' AND semana = ANY(%s)", (semanas,))
    await conexion.execute("DELETE FROM documentos_emitidos WHERE origen = 'web' AND semana = ANY(%s)", (semanas,))


async def _guardar(conexion: Conexion, semana: Semana) -> None:
    async with conexion.transaction():
        await guardar_expedientes(conexion, semana)
        await _retirar_web(conexion, [semana.id])
        await conexion.execute(
            """
            INSERT INTO semanas_esinad (semana, huella, movimientos, documentos, rechazados)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (semana) DO UPDATE SET
                huella = EXCLUDED.huella, movimientos = EXCLUDED.movimientos, documentos = EXCLUDED.documentos,
                rechazados = EXCLUDED.rechazados, sincronizado_en = now()
            """,
            (semana.id, semana.huella, len(semana.movimientos), len(semana.documentos), semana.rechazados),
        )
        await insertar(conexion, semana, "web")


async def tomar_turno(conexion: Conexion) -> bool:
    """Evita que dos cargas escriban a la vez. El turno se libera al cerrar la conexión."""
    cursor = await conexion.execute("SELECT pg_try_advisory_lock(%s) AS libre", (_CANDADO,))
    fila = await cursor.fetchone()
    libre = bool(fila and fila["libre"])
    if not libre:
        _registro.warning("Otra sincronización sigue en curso")
    return libre


async def sincronizar(cliente: firestore.AsyncClient, conexion: Conexion) -> Resultado:
    resultado = Resultado()
    if not await tomar_turno(conexion):
        return resultado

    # Las semanas sin huella solo las conoce el portal.
    cursor = await conexion.execute("SELECT semana, huella FROM semanas_esinad WHERE huella <> ''")
    guardadas = {f["semana"]: f["huella"] for f in await cursor.fetchall()}
    vistas: set[str] = set()
    async for documento in cliente.collection(SEMANAS_ESINAD).stream():
        datos = documento.to_dict() or {}
        identificador = str(datos.get("semana") or documento.id)
        if not es_semana(identificador):
            _registro.warning("Semana con nombre inválido", extra={"semana": identificador})
            resultado.rechazados += 1
            continue
        vistas.add(identificador)
        resultado.revisadas += 1
        semana = leer_semana(identificador, datos)
        if guardadas.get(identificador) == semana.huella:
            continue
        await _guardar(conexion, semana)
        resultado.actualizadas += 1
        resultado.movimientos += len(semana.movimientos)
        resultado.rechazados += semana.rechazados
        if semana.rechazados:
            _registro.warning(
                "Registros de E-SINAD sin datos suficientes",
                extra={"semana": identificador, "rechazados": semana.rechazados},
            )

    if not vistas:
        if guardadas:
            raise OrigenVacio("Firestore no devolvió ninguna semana y la base sí tiene. No se borró nada.")
        return resultado
    async with conexion.transaction():
        retiradas = sorted(guardadas.keys() - vistas)
        await _retirar_web(conexion, retiradas)
        await conexion.execute("UPDATE semanas_esinad SET huella = '' WHERE semana = ANY(%s)", (retiradas,))
        await conexion.execute(
            """
            DELETE FROM semanas_esinad s
            WHERE s.huella = ''
              AND NOT EXISTS (SELECT FROM movimientos m WHERE m.semana = s.semana)
              AND NOT EXISTS (SELECT FROM documentos_emitidos d WHERE d.semana = s.semana)
            """
        )
        resultado.retiradas = len(retiradas)
        await conexion.execute(
            """
            DELETE FROM expedientes e
            WHERE NOT EXISTS (SELECT FROM movimientos m WHERE m.numero = e.numero)
              AND NOT EXISTS (SELECT FROM documentos_emitidos d WHERE d.numero = e.numero)
              AND NOT EXISTS (SELECT FROM seguimientos s WHERE s.numero = e.numero)
            """
        )
        await conexion.execute(
            "INSERT INTO sincronizaciones (origen, terminada_en) VALUES ('esinad', now()) "
            "ON CONFLICT (origen) DO UPDATE SET terminada_en = EXCLUDED.terminada_en"
        )
    return resultado
