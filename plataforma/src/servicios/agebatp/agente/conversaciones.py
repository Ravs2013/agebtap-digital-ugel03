"""Conversaciones guardadas en PostgreSQL. Cada consulta filtra por la persona dueña."""

import json
from collections.abc import Sequence
from datetime import datetime
from typing import Annotated, Any, Final, Literal
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb
from pydantic import Field

from agebatp.consulta import Modelo, Pagina
from agebatp.datos.postgres import Conexion, Piscina
from agebatp.errores import Conflicto, CuotaExcedida, NoEncontrado
from agebatp.personas.modelos import Persona

_ABANDONADO: Final = "3 minutes"  # más que lo que puede durar una respuesta

type EstadoTurno = Literal["en_curso", "listo", "bloqueado", "fallido"]


class FuenteCitada(Modelo):
    numero: Annotated[int, Field(description="El que aparece entre corchetes en el texto")]
    consulta: str
    sistema: str | None = None
    actualizado_en: datetime | None = None
    documentos: list[str] = Field(default_factory=list)


class Paso(Modelo):
    """Una herramienta que usó el agente."""

    numero: int
    herramienta: str
    titulo: str
    efecto: str
    argumentos: dict[str, Any]
    resultado: Literal["hecho", "rechazado", "por_aprobar"]
    motivo: str | None = None


class AccionPendiente(Modelo):
    """Un cambio que solo se hace si la persona lo aprueba con su botón. El modelo no puede aprobarlo."""

    id: UUID
    titulo: str
    herramienta: str
    detalle: Annotated[dict[str, Any], Field(description="Lo que se haría, para mostrarlo antes de aprobar")]
    vence_en: datetime


class RespuestaAgente(Modelo):
    texto: str
    fuentes: list[FuenteCitada] = Field(default_factory=list)
    pasos: list[Paso] = Field(default_factory=list)
    acciones: list[AccionPendiente] = Field(default_factory=list)
    avisos: list[str] = Field(default_factory=list)


class Turno(Modelo):
    id: UUID
    conversacion_id: UUID
    canal: str
    estado: EstadoTurno
    pregunta: str
    respuesta: RespuestaAgente | None
    util: bool | None = None
    iniciado_en: datetime
    orden: Annotated[int, Field(exclude=True)]


class ResumenConversacion(Modelo):
    id: UUID
    titulo: str
    creada_en: datetime
    actualizada_en: datetime


class Conversacion(ResumenConversacion):
    resumen: Annotated[str | None, Field(exclude=True)]
    resumido_hasta: Annotated[int, Field(exclude=True)]


_CAMPOS_TURNO: Final = "id, conversacion_id, canal, estado, pregunta, respuesta, util, iniciado_en, orden"


class Conversaciones:
    def __init__(self, piscina: Piscina, turnos_por_dia: int) -> None:
        self._piscina = piscina
        self._turnos_por_dia = turnos_por_dia

    async def abrir_turno(
        self, persona: Persona, turno: UUID, conversacion: UUID | None, pregunta: str, *, canal: str, modelo: str
    ) -> tuple[Conversacion, Turno, bool]:
        """Registra la pregunta. El último valor es falso si ese envío ya se había recibido."""
        async with self._piscina.connection() as conexion, conexion.transaction():
            # Dos pestañas de la misma persona no pueden saltarse el límite preguntando a la vez.
            await conexion.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (str(persona.id),))
            cursor = await conexion.execute(
                f"SELECT {_CAMPOS_TURNO} FROM turnos WHERE id = %s AND persona_id = %s",  # noqa: S608
                (turno, persona.id),
            )
            if previo := await cursor.fetchone():
                anterior = Turno.model_validate(previo)
                return await self._leer(conexion, persona, anterior.conversacion_id), anterior, False
            cursor = await conexion.execute(
                "SELECT count(*) AS total FROM turnos WHERE persona_id = %s AND fecha_lima(iniciado_en) = hoy_lima()",
                (persona.id,),
            )
            if ((await cursor.fetchone()) or {"total": 0})["total"] >= self._turnos_por_dia:
                raise CuotaExcedida(f"Llegaste al límite de {self._turnos_por_dia} preguntas por día.")
            if conversacion is None:
                cursor = await conexion.execute(
                    "INSERT INTO conversaciones (persona_id, titulo) VALUES (%s, %s) RETURNING *",
                    (persona.id, _titular(pregunta)),
                )
                abierta = Conversacion.model_validate(await cursor.fetchone())
            else:
                abierta = await self._leer(conexion, persona, conversacion)
                await conexion.execute(
                    "UPDATE turnos SET estado = 'fallido', terminado_en = now() WHERE conversacion_id = %s "  # noqa: S608
                    f"AND estado = 'en_curso' AND iniciado_en < now() - interval '{_ABANDONADO}'",
                    (abierta.id,),
                )
            try:
                cursor = await conexion.execute(
                    "INSERT INTO turnos (id, conversacion_id, persona_id, canal, pregunta, modelo) "  # noqa: S608
                    f"VALUES (%s, %s, %s, %s, %s, %s) RETURNING {_CAMPOS_TURNO}",
                    (turno, abierta.id, persona.id, canal, pregunta, modelo),
                )
            except psycopg.errors.UniqueViolation as error:
                raise Conflicto("Todavía estoy respondiendo la pregunta anterior de esta conversación.") from error
            nuevo = Turno.model_validate(await cursor.fetchone())
            await conexion.execute("UPDATE conversaciones SET actualizada_en = now() WHERE id = %s", (abierta.id,))
        return abierta, nuevo, True

    async def en_curso(self, persona: Persona, canal: str, horas: int) -> UUID | None:
        """La conversación que se sigue en un canal donde la persona no elige cuál."""
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "SELECT c.id FROM conversaciones c WHERE c.persona_id = %s "
                "AND c.actualizada_en > now() - make_interval(hours => %s) "
                "AND EXISTS (SELECT 1 FROM turnos t WHERE t.conversacion_id = c.id AND t.canal = %s) "
                "ORDER BY c.actualizada_en DESC LIMIT 1",
                (persona.id, horas, canal),
            )
            fila = await cursor.fetchone()
        return fila["id"] if fila else None

    async def cerrar_turno(
        self,
        turno: UUID,
        estado: EstadoTurno,
        respuesta: RespuestaAgente,
        *,
        tokens_entrada: int = 0,
        tokens_salida: int = 0,
    ) -> None:
        async with self._piscina.connection() as conexion:
            await conexion.execute(
                "UPDATE turnos SET estado = %s, respuesta = %s, tokens_entrada = %s, tokens_salida = %s, "
                "terminado_en = now() WHERE id = %s AND estado = 'en_curso'",
                (estado, _json(respuesta), tokens_entrada, tokens_salida, turno),
            )

    async def anotar_decision(
        self, persona: Persona, conversacion: UUID, decision: UUID, pregunta: str, respuesta: RespuestaAgente
    ) -> None:
        """Deja en la conversación lo que la persona aprobó, para que el agente lo sepa después."""
        async with self._piscina.connection() as conexion:
            await conexion.execute(
                "INSERT INTO turnos (id, conversacion_id, persona_id, canal, estado, pregunta, respuesta, modelo, "
                "terminado_en) SELECT %s, c.id, c.persona_id, 'web', 'listo', %s, %s, 'ninguno', now() "
                "FROM conversaciones c WHERE c.id = %s AND c.persona_id = %s ON CONFLICT DO NOTHING",
                (decision, pregunta, _json(respuesta), conversacion, persona.id),
            )

    async def por_recordar(self, conversacion: Conversacion, antes_de: int) -> list[Turno]:
        """Turnos terminados que todavía no entraron en el resumen, del más antiguo al más reciente."""
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                f"SELECT {_CAMPOS_TURNO} FROM turnos "  # noqa: S608
                "WHERE conversacion_id = %s AND estado = 'listo' AND orden > %s AND orden < %s ORDER BY orden",
                (conversacion.id, conversacion.resumido_hasta, antes_de),
            )
            return [Turno.model_validate(f) for f in await cursor.fetchall()]

    async def guardar_resumen(self, conversacion: UUID, resumen: str, hasta: int) -> None:
        async with self._piscina.connection() as conexion:
            await conexion.execute(
                "UPDATE conversaciones SET resumen = %s, resumido_hasta = %s WHERE id = %s AND resumido_hasta < %s",
                (resumen, hasta, conversacion, hasta),
            )

    async def listar(self, persona: Persona, desde: int, limite: int) -> Pagina[ResumenConversacion]:
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "SELECT id, titulo, creada_en, actualizada_en, count(*) OVER () AS total FROM conversaciones "
                "WHERE persona_id = %s ORDER BY actualizada_en DESC LIMIT %s OFFSET %s",
                (persona.id, limite, desde),
            )
            filas = await cursor.fetchall()
        elementos = [ResumenConversacion.model_validate(f) for f in filas]
        return Pagina[ResumenConversacion].crear(elementos, filas[0]["total"] if filas else 0, desde)

    async def turnos(self, persona: Persona, conversacion: UUID, limite: int = 100) -> Sequence[Turno]:
        async with self._piscina.connection() as conexion:
            await self._leer(conexion, persona, conversacion)
            cursor = await conexion.execute(
                f"SELECT * FROM (SELECT {_CAMPOS_TURNO} FROM turnos WHERE conversacion_id = %s "  # noqa: S608
                "ORDER BY orden DESC LIMIT %s) t ORDER BY orden",
                (conversacion, limite),
            )
            return [Turno.model_validate(f) for f in await cursor.fetchall()]

    async def eliminar(self, persona: Persona, conversacion: UUID) -> None:
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "DELETE FROM conversaciones WHERE id = %s AND persona_id = %s", (conversacion, persona.id)
            )
        if not cursor.rowcount:
            raise NoEncontrado("No existe esa conversación.")

    async def valorar(self, persona: Persona, turno: UUID, *, util: bool, comentario: str | None) -> None:
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "UPDATE turnos SET util = %s, comentario = %s WHERE id = %s AND persona_id = %s",
                (util, comentario, turno, persona.id),
            )
        if not cursor.rowcount:
            raise NoEncontrado("No existe esa respuesta.")

    async def tokens(self, conversacion: UUID) -> int:
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "SELECT COALESCE(sum(tokens_entrada + tokens_salida), 0)::integer AS total FROM turnos "
                "WHERE conversacion_id = %s",
                (conversacion,),
            )
            return int((await cursor.fetchone() or {"total": 0})["total"])

    @staticmethod
    async def _leer(conexion: Any, persona: Persona, conversacion: UUID) -> Conversacion:
        cursor = await conexion.execute(
            "SELECT * FROM conversaciones WHERE id = %s AND persona_id = %s", (conversacion, persona.id)
        )
        fila = await cursor.fetchone()
        if fila is None:
            raise NoEncontrado("No existe esa conversación.")
        return Conversacion.model_validate(fila)


def _titular(pregunta: str) -> str:
    texto = " ".join(pregunta.split())
    return texto if len(texto) <= 80 else f"{texto[:79].rsplit(' ', 1)[0]}…"


def _json(respuesta: RespuestaAgente) -> Jsonb:
    return Jsonb(json.loads(respuesta.model_dump_json()))


async def borrar_conversaciones_antiguas(conexion: Conexion) -> int:
    """Borra las conversaciones sin uso en seis meses. Lo que se cambió desde ellas sigue en la auditoría."""
    cursor = await conexion.execute("DELETE FROM conversaciones WHERE actualizada_en < now() - interval '180 days'")
    return cursor.rowcount
