"""Lo que cada persona pidió recordar. Solo ella lo ve, y puede borrarlo cuando quiera."""

from datetime import datetime
from typing import Annotated, Final
from uuid import UUID

from pydantic import Field

from agebatp.consulta import Modelo
from agebatp.datos.postgres import Piscina
from agebatp.errores import Conflicto, NoEncontrado
from agebatp.herramientas.catalogo import Catalogo
from agebatp.herramientas.sesion import Sesion
from agebatp.personas.modelos import Persona
from agebatp.privacidad import ocultar_dni_sueltos

MAXIMO_RECUERDOS: Final = 50  # todos entran en cada conversación, así que no hace falta buscarlos


class Recuerdo(Modelo):
    id: UUID
    texto: str
    creado_en: datetime


class Memoria:
    def __init__(self, piscina: Piscina) -> None:
        self._piscina = piscina

    async def listar(self, persona: Persona) -> list[Recuerdo]:
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "SELECT id, texto, creado_en FROM recuerdos WHERE persona_id = %s ORDER BY creado_en", (persona.id,)
            )
            return [Recuerdo.model_validate(f) for f in await cursor.fetchall()]

    async def guardar(self, persona: Persona, texto: str) -> Recuerdo:
        limpio = ocultar_dni_sueltos(" ".join(texto.split()))
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "INSERT INTO recuerdos (persona_id, texto) "
                "SELECT %(persona)s, %(texto)s WHERE "
                "(SELECT count(*) FROM recuerdos WHERE persona_id = %(persona)s) < %(maximo)s "
                "ON CONFLICT (persona_id, texto) DO UPDATE SET texto = EXCLUDED.texto "
                "RETURNING id, texto, creado_en",
                {"persona": persona.id, "texto": limpio, "maximo": MAXIMO_RECUERDOS},
            )
            fila = await cursor.fetchone()
        if fila is None:
            raise Conflicto(f"Ya hay {MAXIMO_RECUERDOS} recuerdos. Borra alguno para guardar otro.")
        return Recuerdo.model_validate(fila)

    async def olvidar(self, persona: Persona, identificador: UUID) -> None:
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "DELETE FROM recuerdos WHERE id = %s AND persona_id = %s", (identificador, persona.id)
            )
        if not cursor.rowcount:
            raise NoEncontrado("No existe ese recuerdo.")

    async def olvidar_todo(self, persona: Persona) -> int:
        async with self._piscina.connection() as conexion:
            return (await conexion.execute("DELETE FROM recuerdos WHERE persona_id = %s", (persona.id,))).rowcount


# Herramientas que solo tienen sentido dentro de una conversación, así que no se publican por MCP.
CATALOGO_PERSONAL = Catalogo()


@CATALOGO_PERSONAL.herramienta("Guardar en la memoria", efecto="cambio")
async def guardar_recuerdo(
    sesion: Sesion,
    texto: Annotated[str, Field(min_length=3, max_length=300, description="Una sola idea, escrita en tercera persona")],
) -> Recuerdo:
    """Recuerda algo de la persona para próximas conversaciones: cómo prefiere las respuestas, de qué se encarga.

    Úsala solo si la persona lo pide o cuenta algo suyo que será útil siempre. No guardes datos del área, cifras, plazos
    ni datos de otras personas: eso se consulta en su sistema. Lo que se guarda aquí no cambia ninguna definición.
    """
    recuerdo = await Memoria(sesion.servicios.piscina).guardar(sesion.persona, texto)
    sesion.anotar("recuerdo", str(recuerdo.id))
    return recuerdo


class RecuerdoOlvidado(Modelo):
    id: UUID


@CATALOGO_PERSONAL.herramienta("Borrar de la memoria", efecto="cambio")
async def olvidar_recuerdo(sesion: Sesion, recuerdo_id: UUID) -> RecuerdoOlvidado:
    """Borra un recuerdo cuando la persona pide olvidarlo o dice que ya no es cierto."""
    await Memoria(sesion.servicios.piscina).olvidar(sesion.persona, recuerdo_id)
    sesion.anotar("recuerdo", str(recuerdo_id), accion="olvidar")
    return RecuerdoOlvidado(id=recuerdo_id)
