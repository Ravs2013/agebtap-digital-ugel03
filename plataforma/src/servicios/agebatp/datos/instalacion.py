"""Usuarios y bases de un PostgreSQL propio. En Cloud SQL esto lo hace Terraform."""

from collections.abc import Mapping
from typing import Final

from psycopg import sql

from agebatp.datos.migrador import ROLES_DE_SERVICIO, conceder
from agebatp.datos.postgres import Conexion
from agebatp.operacion.programador import usuario_de

SERVICIOS: Final = tuple(rol.removeprefix("agebatp_") for rol in ROLES_DE_SERVICIO)
IDENTIDAD: Final = "identidad"


async def _usuario(conexion: Conexion, nombre: str, clave: str) -> None:
    """Lo crea, o le pone la clave actual: cambiarla en el entorno y volver a instalar basta para renovarla."""
    cursor = await conexion.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (nombre,))
    accion = "ALTER" if await cursor.fetchone() else "CREATE"
    await conexion.execute(
        sql.SQL("{} ROLE {} LOGIN PASSWORD {}").format(sql.SQL(accion), sql.Identifier(nombre), sql.Literal(clave))
    )


async def crear_base_de_identidad(conexion: Conexion, clave: str) -> None:
    """La base de Keycloak. La conexión debe confirmar cada orden por separado."""
    await _usuario(conexion, IDENTIDAD, clave)
    cursor = await conexion.execute("SELECT 1 FROM pg_database WHERE datname = %s", (IDENTIDAD,))
    if not await cursor.fetchone():
        await conexion.execute(sql.SQL("CREATE DATABASE {0} OWNER {0}").format(sql.Identifier(IDENTIDAD)))
    await conexion.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(IDENTIDAD)))


async def crear_usuarios(conexion: Conexion, claves: Mapping[str, str]) -> None:
    """Un usuario por servicio, con su rol. Va después de las migraciones, que crean los roles."""
    base = sql.Identifier(conexion.info.dbname)
    await conexion.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(base))
    for servicio in SERVICIOS:
        usuario = usuario_de(servicio)
        await _usuario(conexion, usuario, claves[servicio])
        await conexion.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(base, sql.Identifier(usuario)))
        await conceder(conexion, f"agebatp_{servicio}", usuario)
