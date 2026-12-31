"""Migraciones de PostgreSQL: archivos SQL numerados que se aplican una vez y en orden."""

import hashlib
from importlib.resources import files

from psycopg import sql

from agebatp.datos.postgres import Conexion

_CANDADO = 7_203_001
ROLES_DE_SERVICIO = (
    "agebatp_mcp",
    "agebatp_api",
    "agebatp_sincronizador",
    "agebatp_conocimiento",
    "agebatp_avisos",
    "agebatp_informes",
)


class MigracionAlterada(RuntimeError):
    """Un archivo ya aplicado cambió. Las migraciones se corrigen con otra nueva."""


def _archivos() -> list[tuple[str, str]]:
    carpeta = files("agebatp.datos") / "migraciones"
    rutas = sorted((r for r in carpeta.iterdir() if r.name.endswith(".sql")), key=lambda r: r.name)
    return [(ruta.name, ruta.read_text(encoding="utf-8")) for ruta in rutas]


async def migrar(conexion: Conexion) -> list[str]:
    """Aplica lo pendiente en una sola transacción y devuelve los nombres aplicados."""
    aplicadas: list[str] = []
    async with conexion.transaction():
        await conexion.execute("SELECT pg_advisory_xact_lock(%s)", (_CANDADO,))
        await conexion.execute(
            "CREATE TABLE IF NOT EXISTS migraciones "
            "(nombre text PRIMARY KEY, huella text NOT NULL, aplicada_en timestamptz NOT NULL DEFAULT now())"
        )
        cursor = await conexion.execute("SELECT nombre, huella FROM migraciones")
        previas = {fila["nombre"]: fila["huella"] for fila in await cursor.fetchall()}
        for nombre, contenido in _archivos():
            huella = hashlib.sha256(contenido.encode()).hexdigest()
            if nombre in previas:
                if previas[nombre] != huella:
                    raise MigracionAlterada(f"{nombre} cambió después de aplicarse")
                continue
            # El texto sale del propio paquete, no de una entrada externa.
            await conexion.execute(sql.SQL(contenido))
            await conexion.execute("INSERT INTO migraciones (nombre, huella) VALUES (%s, %s)", (nombre, huella))
            aplicadas.append(nombre)
    return aplicadas


async def conceder(conexion: Conexion, rol: str, usuario: str) -> None:
    """Une la identidad de un servicio con su rol de base de datos."""
    if rol not in ROLES_DE_SERVICIO:
        raise ValueError(f"Rol desconocido: {rol}")
    async with conexion.transaction():
        await conexion.execute(sql.SQL("GRANT {} TO {}").format(sql.Identifier(rol), sql.Identifier(usuario)))
