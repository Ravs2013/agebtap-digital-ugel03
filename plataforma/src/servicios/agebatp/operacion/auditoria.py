"""Registro de quién hizo qué. La base solo permite agregar filas."""

import json
from datetime import date, datetime
from functools import partial
from typing import Any, Literal
from uuid import UUID

from psycopg.types.json import Jsonb

from agebatp.consulta import Modelo, Pagina
from agebatp.datos.postgres import Piscina
from agebatp.personas.modelos import Persona

_a_json = partial(json.dumps, default=str, ensure_ascii=False)

type Etapa = Literal["iniciada", "completada", "rechazada", "fallida"]


class Evento(Modelo):
    ocurrido_en: datetime
    operacion_id: UUID
    persona: str
    rol: str
    canal: str
    operacion: str
    etapa: Etapa
    recurso: str | None
    detalle: dict[str, Any]
    duracion_ms: int | None


class Auditoria:
    def __init__(self, piscina: Piscina, canal: str) -> None:
        self._piscina = piscina
        self._canal = canal

    async def registrar(
        self,
        persona: Persona,
        operacion_id: UUID,
        operacion: str,
        etapa: Etapa,
        *,
        cliente: str | None = None,
        recurso: tuple[str, str] | None = None,
        detalle: dict[str, Any] | None = None,
        duracion_ms: int | None = None,
    ) -> None:
        tipo, identificador = recurso or (None, None)
        async with self._piscina.connection() as conexion:
            await conexion.execute(
                """
                INSERT INTO auditoria (operacion_id, persona_id, rol, canal, cliente, operacion, etapa,
                                       recurso_tipo, recurso_id, detalle, duracion_ms)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    operacion_id,
                    persona.id,
                    persona.rol,
                    self._canal,
                    cliente,
                    operacion,
                    etapa,
                    tipo,
                    identificador,
                    Jsonb(detalle or {}, dumps=_a_json),
                    duracion_ms,
                ),
            )

    async def consultar(
        self,
        *,
        inicio: date,
        fin: date,
        correo: str | None,
        operacion: str | None,
        solo_cambios: bool,
        desde: int,
        limite: int,
    ) -> Pagina[Evento]:
        parametros = {
            "inicio": inicio,
            "fin": fin,
            "correo": correo,
            "operacion": operacion,
            "solo_cambios": solo_cambios,
            "desde": desde,
            "limite": limite,
        }
        filtro = """
            FROM auditoria a JOIN personas p ON p.id = a.persona_id
            WHERE a.ocurrido_en >= (%(inicio)s::date)::timestamp AT TIME ZONE 'America/Lima'
              AND a.ocurrido_en < (%(fin)s::date + 1)::timestamp AT TIME ZONE 'America/Lima'
              AND (%(correo)s::text IS NULL OR p.correo = lower(%(correo)s))
              AND (%(operacion)s::text IS NULL OR a.operacion = %(operacion)s)
              AND (NOT %(solo_cambios)s OR (a.etapa = 'completada' AND a.recurso_id IS NOT NULL))
        """
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(f"SELECT count(*) AS total {filtro}", parametros)
            fila = await cursor.fetchone()
            cursor = await conexion.execute(
                "SELECT a.ocurrido_en, a.operacion_id, p.nombre AS persona, a.rol, a.canal, a.operacion, a.etapa, "
                "a.recurso_tipo || '/' || a.recurso_id AS recurso, a.detalle, a.duracion_ms "
                f"{filtro} ORDER BY a.id DESC LIMIT %(limite)s OFFSET %(desde)s",
                parametros,
            )
            eventos = [Evento.model_validate(f) for f in await cursor.fetchall()]
        return Pagina[Evento].crear(eventos, fila["total"] if fila else 0, desde)
