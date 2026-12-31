"""Compara las actividades y los reclamos con su último estado conocido, y avisa lo que cambió.

Funciona igual si el cambio se hizo en la web, por MCP o con el agente, y se puede repetir sin duplicar avisos: el
estado nuevo y sus avisos se guardan en la misma transacción.
"""

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Final
from uuid import UUID

from google.cloud import firestore
from psycopg.types.json import Jsonb

from agebatp.actividades.modelos import Estado, leer_resumen
from agebatp.avisos.bandeja import NuevoAviso, TipoAviso, crear_avisos
from agebatp.datos.firestore import ACTIVIDADES, Documento
from agebatp.datos.postgres import Conexion
from agebatp.tiempo import hoy_lima

_registro = logging.getLogger(__name__)
_CANDADO: Final = 7_203_002


@dataclass(frozen=True)
class Vigilado:
    clave: str
    valor: dict[str, Any]


type Comparar = Callable[[Vigilado, dict[str, Any] | None, int], list[NuevoAviso]]


async def comparar_estados(conexion: Conexion, fuente: str, actuales: list[Vigilado], comparar: Comparar) -> int:
    """Guarda los estados nuevos y crea sus avisos. Devuelve cuántos avisos salieron."""
    async with conexion.transaction():
        await conexion.execute("SELECT pg_advisory_xact_lock(%s)", (_CANDADO,))
        cursor = await conexion.execute(
            "INSERT INTO vigilancias (fuente) VALUES (%s) ON CONFLICT DO NOTHING RETURNING fuente", (fuente,)
        )
        primera_vez = await cursor.fetchone() is not None
        cursor = await conexion.execute(
            "SELECT clave, valor, version FROM estados_vigilados WHERE fuente = %s", (fuente,)
        )
        previos = {f["clave"]: f for f in await cursor.fetchall()}
        avisos: list[NuevoAviso] = []
        for vigilado in actuales:
            previo = previos.get(vigilado.clave)
            if previo and previo["valor"] == vigilado.valor:
                continue
            version = previo["version"] + 1 if previo else 1
            await conexion.execute(
                "INSERT INTO estados_vigilados (fuente, clave, valor) VALUES (%s, %s, %s) "
                "ON CONFLICT (fuente, clave) DO UPDATE SET valor = EXCLUDED.valor, "
                "version = estados_vigilados.version + 1, actualizado_en = now()",
                (fuente, vigilado.clave, Jsonb(vigilado.valor)),
            )
            if not primera_vez:
                avisos += comparar(vigilado, previo["valor"] if previo else None, version)
        await crear_avisos(conexion, avisos)
    return len(avisos)


@dataclass(frozen=True)
class Integrante:
    id: UUID
    uid_firebase: str | None


async def equipo_por_numero(conexion: Conexion) -> dict[int, Integrante]:
    cursor = await conexion.execute(
        "SELECT id, uid_firebase, especialista_id FROM personas WHERE activo AND especialista_id IS NOT NULL"
    )
    return {f["especialista_id"]: Integrante(f["id"], f["uid_firebase"]) for f in await cursor.fetchall()}


async def vigilar_actividades(conexion: Conexion, cliente: firestore.AsyncClient) -> int:
    equipo = await equipo_por_numero(conexion)
    hoy = hoy_lima()
    documentos: dict[str, Documento] = {}
    actuales = []
    existentes: set[str] = set()
    async for documento in cliente.collection(ACTIVIDADES).stream():
        existentes.add(documento.id)
        datos = documento.to_dict() or {}
        actividad = leer_resumen(documento.id, datos, {}, hoy)
        fin = actividad.fecha_fin or actividad.fecha_inicio
        if fin is None or fin < hoy:
            continue
        documentos[documento.id] = datos
        actuales.append(
            Vigilado(
                documento.id,
                {
                    "titulo": actividad.titulo,
                    "inicio": actividad.fecha_inicio.isoformat() if actividad.fecha_inicio else None,
                    "fin": fin.isoformat(),
                    "horario": actividad.horario,
                    "lugar": actividad.lugar,
                    "cancelada": actividad.estado is Estado.CANCELADO,
                    "asignados": sorted(a.especialista_id for a in actividad.asignados),
                },
            )
        )

    if existentes:  # una lectura vacía es una falla, no que se borró todo
        cursor = await conexion.execute(
            "SELECT clave, valor FROM estados_vigilados WHERE fuente = 'actividades' AND NOT clave = ANY(%s) "
            "AND valor ->> 'fin' >= %s AND NOT (valor ->> 'cancelada')::boolean",
            (list(existentes), hoy.isoformat()),
        )
        for eliminada in await cursor.fetchall():
            documentos[eliminada["clave"]] = {}
            actuales.append(Vigilado(eliminada["clave"], {**eliminada["valor"], "cancelada": True}))

    def comparar(vigilado: Vigilado, previo: dict[str, Any] | None, version: int) -> list[NuevoAviso]:
        return avisos_de_actividad(vigilado, previo, version, documentos[vigilado.clave], equipo)

    return await comparar_estados(conexion, "actividades", actuales, comparar)


def _cuando(valor: Mapping[str, Any]) -> str:
    def corta(fecha: str) -> str:
        return "/".join(reversed(fecha.split("-")))

    inicio, fin = valor["inicio"] or valor["fin"], valor["fin"]
    dias = corta(inicio) if inicio == fin else f"Del {corta(inicio)} al {corta(fin)}"
    return ", ".join(p for p in (dias, valor["horario"], valor["lugar"]) if p)


def avisos_de_actividad(
    vigilado: Vigilado,
    previo: Mapping[str, Any] | None,
    version: int,
    documento: Mapping[str, Any],
    equipo: Mapping[int, Integrante],
) -> list[NuevoAviso]:
    """A quién le interesa el cambio. Quien creó la actividad no recibe aviso de su propia creación."""
    valor = vigilado.valor
    antes = set(previo["asignados"]) if previo else set()
    ahora = set(valor["asignados"])
    autores = {str(documento.get("creadoPorPersona") or ""), str(documento.get("creadoPor") or "")} - {""}
    mensajes: dict[int, str] = {}
    if valor["cancelada"]:
        if previo and not previo["cancelada"]:
            mensajes = dict.fromkeys(antes | ahora, "Se canceló una actividad")
    else:
        movida = previo is not None and any(previo[c] != valor[c] for c in ("inicio", "fin", "horario", "lugar"))
        mensajes |= dict.fromkeys(ahora & antes, "Cambió una actividad") if movida else {}
        mensajes |= dict.fromkeys(ahora - antes, "Tienes una actividad nueva")
        mensajes |= dict.fromkeys(antes - ahora, "Ya no estás en una actividad")
    avisos = []
    for numero, titulo in sorted(mensajes.items()):
        integrante = equipo.get(numero)
        if integrante is None or (previo is None and {str(integrante.id), integrante.uid_firebase} & autores):
            continue
        avisos.append(
            NuevoAviso(
                persona_id=integrante.id,
                clave=f"actividad/{vigilado.clave}/{version}",
                tipo=TipoAviso.ACTIVIDAD,
                titulo=f"{titulo}: {valor['titulo']}",
                cuerpo=f"{_cuando(valor)}.",
                enlace=f"/?actividad={vigilado.clave}",
            )
        )
    return avisos
