"""Cuotas por persona y confirmaciones de un solo uso, compartidas por todas las instancias."""

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

from agebatp.consulta import Modelo
from agebatp.datos.postgres import Conexion, Piscina
from agebatp.errores import Conflicto, CuotaExcedida
from agebatp.personas.modelos import Persona

VIGENCIA_CONFIRMACION = timedelta(minutes=10)


class Confirmacion(Modelo):
    id: UUID
    accion: str
    datos: dict[str, Any]
    vence_en: datetime


class Controles:
    def __init__(self, piscina: Piscina, cuota_por_minuto: int) -> None:
        self._piscina = piscina
        self._cuota = cuota_por_minuto

    async def contar_consulta(self, persona: Persona) -> None:
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                """
                INSERT INTO cuotas (persona_id, minuto, cantidad) VALUES (%s, date_trunc('minute', now()), 1)
                ON CONFLICT (persona_id, minuto) DO UPDATE SET cantidad = cuotas.cantidad + 1
                RETURNING cantidad
                """,
                (persona.id,),
            )
            fila = await cursor.fetchone()
        if fila and fila["cantidad"] > self._cuota:
            raise CuotaExcedida(f"Superaste {self._cuota} consultas por minuto. Espera un minuto y vuelve a intentar.")

    async def pedir_confirmacion(self, persona: Persona, accion: str, datos: dict[str, Any]) -> Confirmacion:
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "INSERT INTO confirmaciones (persona_id, accion, datos, vence_en) VALUES (%s, %s, %s, now() + %s) "
                "RETURNING id, accion, datos, vence_en",
                (persona.id, accion, Jsonb(datos), VIGENCIA_CONFIRMACION),
            )
            return Confirmacion.model_validate(await cursor.fetchone())

    async def usar_confirmacion(self, persona: Persona, identificador: UUID) -> Confirmacion:
        """Consume la confirmación en una sola sentencia: dos llamadas simultáneas no pueden usarla dos veces."""
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "UPDATE confirmaciones SET usada_en = now() "
                "WHERE id = %s AND persona_id = %s AND usada_en IS NULL AND vence_en > now() "
                "RETURNING id, accion, datos, vence_en",
                (identificador, persona.id),
            )
            fila = await cursor.fetchone()
        if fila is None:
            raise Conflicto("La confirmación no existe, ya se usó o venció. Prepara la acción otra vez.")
        return Confirmacion.model_validate(fila)


async def limpiar_controles(conexion: Conexion) -> None:
    await conexion.execute("DELETE FROM cuotas WHERE minuto < now() - interval '1 hour'")
    await conexion.execute("DELETE FROM confirmaciones WHERE vence_en < now() - interval '7 days'")
