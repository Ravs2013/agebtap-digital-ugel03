"""Conexiones a PostgreSQL."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import google.auth
from google.auth.transport.requests import Request
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool

from agebatp.configuracion import Configuracion

type Conexion = AsyncConnection[DictRow]
type Piscina = AsyncConnectionPool[Conexion]

_PERMISO_INICIO = "https://www.googleapis.com/auth/sqlservice.login"


class ParametrosConexion:
    """Parámetros de conexión. Sin contraseña configurada, usa la identidad de Google del servicio.

    La piscina los pide para cada conexión nueva, así que un token vencido se renueva solo.
    """

    def __init__(self, configuracion: Configuracion) -> None:
        self._configuracion = configuracion
        self._credenciales: Any = None

    def _token(self) -> str:
        if self._credenciales is None:
            self._credenciales, _ = google.auth.default(scopes=[_PERMISO_INICIO])
        if not self._credenciales.valid:
            self._credenciales.refresh(Request())
        return str(self._credenciales.token)

    async def __call__(self) -> dict[str, Any]:
        c = self._configuracion
        clave = c.bd_clave.get_secret_value() if c.bd_clave else await asyncio.to_thread(self._token)
        return {
            "host": c.bd_servidor,
            "port": c.bd_puerto,
            "dbname": c.bd_nombre,
            "user": c.bd_usuario,
            "password": clave,
            "connect_timeout": 10,
            "row_factory": dict_row,
            "options": "-c statement_timeout=15000 -c timezone=UTC",
        }


@asynccontextmanager
async def abrir_piscina(configuracion: Configuracion) -> AsyncIterator[Piscina]:
    piscina: Piscina = AsyncConnectionPool(
        kwargs=ParametrosConexion(configuracion),
        min_size=1,
        max_size=configuracion.bd_conexiones,
        timeout=10,
        max_lifetime=1_800,
        check=AsyncConnectionPool.check_connection,
        open=False,
    )
    async with piscina:
        yield piscina


@asynccontextmanager
async def abrir_conexion(configuracion: Configuracion) -> AsyncIterator[Conexion]:
    """Conexión única para tareas y migraciones."""
    parametros = await ParametrosConexion(configuracion)()
    parametros["options"] = "-c timezone=UTC"
    async with await AsyncConnection.connect(**parametros) as conexion:
        yield conexion
