"""Cliente de Firestore y nombres de las colecciones que comparte con la web actual."""

import asyncio
import random
from collections.abc import Awaitable, Callable
from typing import Any, Final

from google.api_core.exceptions import Aborted
from google.cloud import firestore

from agebatp.configuracion import Configuracion
from agebatp.errores import Conflicto

ACTIVIDADES: Final = "actividades"
EVIDENCIAS: Final = "evidencias"
INFORMES: Final = "informesMonitoreo"
PRODUCCION: Final = "monitoreoSemanal"
SEMANAS_ESINAD: Final = "esinadSemanas"
USUARIOS: Final = "usuarios"
PAPELERA: Final = "papelera"
RECLAMOS: Final = "reclamaciones"
CONCURSOS: Final = {  # prefijo de sus colecciones
    "juegos_florales": "jf",
    "eureka": "eureka",
    "crea_y_emprende": "cye",
    "copae": "copae",
}
INSTITUCIONES: Final = {"CEBA": "directorioCeba", "CETPRO": "directorioCetpro"}
FICHAS: Final = {
    ("docente", "EBA"): "monitoreoDocenteEba",
    ("docente", "ETP"): "monitoreoDocenteEtp",
    ("directivo", "EBA"): "monitoreoDirectorEba",
    ("directivo", "ETP"): "monitoreoDirectorEtp",
}

type Documento = dict[str, Any]


def crear_cliente(configuracion: Configuracion) -> firestore.AsyncClient:
    return firestore.AsyncClient(project=configuracion.proyecto, database=configuracion.base_firestore)


def id_valido(identificador: str) -> bool:
    """Firestore interpreta la barra como una ruta; un id con barra podría apuntar a otra colección."""
    return bool(identificador) and "/" not in identificador and identificador not in {".", ".."}


async def en_transaccion[T](
    cliente: firestore.AsyncClient, operacion: Callable[[firestore.AsyncTransaction], Awaitable[T]], intentos: int = 6
) -> T:
    """Ejecuta la operación completa o nada.

    Cuando varias personas cambian lo mismo, Firestore cancela a unas para que avancen otras. El reintento del
    SDK es inmediato y vuelve a chocar; aquí cada una espera un tiempo distinto.
    """
    for intento in range(intentos):
        try:
            resultado: T = await firestore.async_transactional(operacion)(cliente.transaction(max_attempts=1))
            return resultado
        except (Aborted, ValueError) as error:
            if not isinstance(error, Aborted) and not isinstance(error.__cause__, Aborted):
                raise
            await asyncio.sleep(random.uniform(0.05, 0.2 * 2**intento))  # noqa: S311
    raise Conflicto("Otras personas están cambiando lo mismo en este momento. No se guardó nada; vuelve a intentar.")
