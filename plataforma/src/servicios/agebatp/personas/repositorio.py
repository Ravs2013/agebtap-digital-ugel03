"""Personas con acceso, guardadas en PostgreSQL."""

from agebatp.datos.postgres import Conexion, Piscina
from agebatp.personas.modelos import Persona

_CAMPOS = "id, correo, nombre, rol, activo, uid_firebase, especialista_id, institucion_tipo, institucion_id"


class RepositorioPersonas:
    def __init__(self, piscina: Piscina) -> None:
        self._piscina = piscina

    async def identificar(self, emisor: str, sujeto: str, correo: str) -> Persona | None:
        """Encuentra a la persona de una cuenta.

        La primera vez se enlaza por correo verificado. Después manda el identificador de la cuenta, de modo que
        otra cuenta que consiga el mismo correo no hereda el acceso.
        """
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                f"SELECT {_CAMPOS} FROM personas WHERE emisor = %s AND sujeto = %s",  # noqa: S608
                (emisor, sujeto),
            )
            fila = await cursor.fetchone()
            if fila is None:
                cursor = await conexion.execute(
                    "UPDATE personas SET emisor = %s, sujeto = %s, actualizado_en = now() "  # noqa: S608
                    f"WHERE correo = lower(%s) AND sujeto IS NULL AND activo RETURNING {_CAMPOS}",
                    (emisor, sujeto, correo),
                )
                fila = await cursor.fetchone()
        if fila is None or not fila["activo"]:
            return None
        return Persona.model_validate(fila)

    async def de_la_web(self, uid: str) -> Persona | None:
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                f"SELECT {_CAMPOS} FROM personas WHERE uid_firebase = %s AND activo",  # noqa: S608
                (uid,),
            )
            fila = await cursor.fetchone()
        return Persona.model_validate(fila) if fila else None

    async def listar(self, *, solo_equipo: bool = True) -> list[Persona]:
        filtro = "WHERE activo AND rol <> 'director'" if solo_equipo else ""
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(f"SELECT {_CAMPOS} FROM personas {filtro} ORDER BY nombre")  # noqa: S608
            return [Persona.model_validate(fila) for fila in await cursor.fetchall()]


async def guardar_persona(conexion: Conexion, persona: dict[str, object]) -> None:
    """Alta o cambio hecho por la administración desde la línea de comandos."""
    await conexion.execute(
        """
        INSERT INTO personas (correo, nombre, rol, activo, uid_firebase, especialista_id,
                              institucion_tipo, institucion_id)
        VALUES (lower(%(correo)s), %(nombre)s, %(rol)s, %(activo)s, %(uid_firebase)s, %(especialista_id)s,
                %(institucion_tipo)s, %(institucion_id)s)
        ON CONFLICT (correo) DO UPDATE SET
            nombre = EXCLUDED.nombre, rol = EXCLUDED.rol, activo = EXCLUDED.activo,
            uid_firebase = EXCLUDED.uid_firebase, especialista_id = EXCLUDED.especialista_id,
            institucion_tipo = EXCLUDED.institucion_tipo, institucion_id = EXCLUDED.institucion_id,
            actualizado_en = now()
        """,
        persona,
    )


async def desvincular_cuenta(conexion: Conexion, correo: str) -> bool:
    """Permite que la persona vuelva a enlazarse, por ejemplo si su cuenta se creó de nuevo."""
    cursor = await conexion.execute(
        "UPDATE personas SET emisor = NULL, sujeto = NULL, actualizado_en = now() WHERE correo = lower(%s)", (correo,)
    )
    return cursor.rowcount == 1
