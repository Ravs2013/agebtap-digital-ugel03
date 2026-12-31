"""Bandeja de avisos de cada persona y sus preferencias."""

from collections.abc import Sequence
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Final, Self
from uuid import UUID

from pydantic import Field, model_validator

from agebatp.consulta import Modelo, Pagina
from agebatp.datos.postgres import Conexion, Piscina
from agebatp.personas.modelos import Persona

type Telefono = Annotated[str, Field(pattern=r"^\d{9,15}$", description="Con código de país y solo números")]


class TipoAviso(StrEnum):
    ACTIVIDAD = "actividad"
    VENCIMIENTOS = "vencimientos"
    RECLAMO = "reclamo"
    INFORME = "informe"


class NuevoAviso(Modelo):
    """`clave` identifica el hecho. Repetirla no crea otro aviso."""

    persona_id: UUID
    clave: str
    tipo: TipoAviso
    titulo: str
    cuerpo: str
    enlace: str | None = None


class Aviso(Modelo):
    id: UUID
    tipo: TipoAviso
    titulo: str
    cuerpo: str
    enlace: Annotated[str | None, Field(description="Ruta dentro de la web")]
    creado_en: datetime
    leido_en: datetime | None


class BandejaAvisos(Modelo):
    sin_leer: int
    avisos: Pagina[Aviso]


class Preferencias(Modelo):
    correo: bool = True
    whatsapp: bool = False
    telefono: Telefono | None = None

    @model_validator(mode="after")
    def _con_numero(self) -> Self:
        if self.whatsapp and not self.telefono:
            raise ValueError("Para recibir avisos por WhatsApp indica tu número.")
        return self


_CREAR: Final = """
    WITH nuevo AS (
        INSERT INTO avisos (persona_id, clave, tipo, titulo, cuerpo, enlace)
        SELECT p.id, %(clave)s, %(tipo)s, %(titulo)s, %(cuerpo)s, %(enlace)s
        FROM personas p WHERE p.id = %(persona_id)s AND p.activo
        ON CONFLICT (persona_id, clave) DO NOTHING
        RETURNING id, persona_id
    )
    INSERT INTO envios (aviso_id, canal)
    SELECT n.id, c.canal
    FROM nuevo n
    LEFT JOIN preferencias_avisos p ON p.persona_id = n.persona_id
    CROSS JOIN LATERAL (VALUES ('correo', COALESCE(p.correo, true)), ('whatsapp', COALESCE(p.whatsapp, false)))
        AS c (canal, activo)
    WHERE c.activo
"""


async def crear_avisos(conexion: Conexion, avisos: Sequence[NuevoAviso]) -> None:
    """Guarda los avisos y sus envíos juntos, dentro de la transacción de quien los origina."""
    for aviso in avisos:
        await conexion.execute(_CREAR, aviso.model_dump(mode="json"))


class Bandeja:
    def __init__(self, piscina: Piscina) -> None:
        self._piscina = piscina

    async def leer(self, persona: Persona, *, solo_sin_leer: bool, desde: int, limite: int) -> BandejaAvisos:
        parametros = {"persona": persona.id, "sin_leer": solo_sin_leer, "desde": desde, "limite": limite}
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "SELECT count(*) AS total, count(*) FILTER (WHERE leido_en IS NULL) AS sin_leer "
                "FROM avisos WHERE persona_id = %(persona)s",
                parametros,
            )
            cuenta = await cursor.fetchone() or {"total": 0, "sin_leer": 0}
            cursor = await conexion.execute(
                "SELECT id, tipo, titulo, cuerpo, enlace, creado_en, leido_en FROM avisos "
                "WHERE persona_id = %(persona)s AND (NOT %(sin_leer)s OR leido_en IS NULL) "
                "ORDER BY creado_en DESC, id LIMIT %(limite)s OFFSET %(desde)s",
                parametros,
            )
            avisos = [Aviso.model_validate(f) for f in await cursor.fetchall()]
        total = cuenta["sin_leer"] if solo_sin_leer else cuenta["total"]
        return BandejaAvisos(sin_leer=cuenta["sin_leer"], avisos=Pagina[Aviso].crear(avisos, total, desde))

    async def marcar_leidos(self, persona: Persona, avisos: Sequence[UUID] | None) -> int:
        """Sin una lista, marca todos."""
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "UPDATE avisos SET leido_en = now() WHERE persona_id = %s AND leido_en IS NULL "
                "AND (%s::uuid[] IS NULL OR id = ANY(%s::uuid[]))",
                (persona.id, avisos, avisos),
            )
            return cursor.rowcount

    async def preferencias(self, persona: Persona) -> Preferencias:
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "SELECT correo, whatsapp, telefono FROM preferencias_avisos WHERE persona_id = %s", (persona.id,)
            )
            fila = await cursor.fetchone()
        return Preferencias.model_validate(fila) if fila else Preferencias()

    async def guardar_preferencias(self, persona: Persona, preferencias: Preferencias) -> Preferencias:
        async with self._piscina.connection() as conexion:
            await conexion.execute(
                "INSERT INTO preferencias_avisos (persona_id, correo, whatsapp, telefono) VALUES (%s, %s, %s, %s) "
                "ON CONFLICT (persona_id) DO UPDATE SET correo = EXCLUDED.correo, whatsapp = EXCLUDED.whatsapp, "
                "telefono = EXCLUDED.telefono, actualizado_en = now()",
                (persona.id, preferencias.correo, preferencias.whatsapp, preferencias.telefono),
            )
        return preferencias
