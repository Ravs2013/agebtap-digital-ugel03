"""Las fichas de los informes aprobados pasan al Drive de la jefatura. La copia temporal se borra al confirmarlo."""

import logging
from dataclasses import dataclass
from pathlib import PurePath
from typing import Any, Final, Protocol

from google.auth.exceptions import RefreshError
from google.cloud import firestore
from psycopg.types.json import Jsonb

from agebatp.datos.firestore import INFORMES
from agebatp.datos.postgres import Conexion
from agebatp.documentos.drive import Drive, carpeta_de_mes
from agebatp.tiempo import LIMA, leer_fecha

_registro = logging.getLogger(__name__)
_CANDADO: Final = 7_203_005
_TIPOS: Final = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


class Temporal(Protocol):
    async def leer(self, ruta: str) -> bytes: ...
    async def borrar(self, ruta: str) -> None: ...


@dataclass
class Archivadas:
    informes: int = 0
    con_error: int = 0


def _carpetas(raiz: str, pedido: dict[str, Any]) -> list[str]:
    """Raíz / año / programa / mes / institución, con los datos que aprobó la persona."""
    revisado = pedido["revisado"]
    dia = leer_fecha(revisado.get("fecha")) or pedido["creada_en"].astimezone(LIMA).date()
    partes = (revisado.get("institucionNombre"), revisado.get("codigoModular"))
    institucion = " - ".join(p for p in partes if p) or "Sin institución"
    return [raiz, str(dia.year), pedido["programa"], carpeta_de_mes(dia), institucion]


async def archivar_fichas(
    conexion: Conexion, cliente: firestore.AsyncClient, temporal: Temporal, drive: Drive, raiz: str
) -> Archivadas:
    """Si algo falla, la ficha sigue en el depósito y la próxima ejecución lo vuelve a intentar.

    La conexión debe confirmar cada orden por separado: lo que ya está en Drive no se deshace.
    """
    resultado = Archivadas()
    cursor = await conexion.execute("SELECT pg_try_advisory_lock(%s) AS libre", (_CANDADO,))
    if not (await cursor.fetchone() or {}).get("libre"):
        return resultado  # otra ejecución lo está haciendo
    try:
        cursor = await conexion.execute(
            "SELECT id, informe_id, programa, archivos, lecturas, revisado, fichas_en_drive, creada_en "
            "FROM preparaciones_informe WHERE revisado IS NOT NULL AND lecturas IS NOT NULL "
            "AND fichas_borradas_en IS NULL ORDER BY creada_en"
        )
        for pedido in await cursor.fetchall():
            try:
                informe = (await cliente.collection(INFORMES).document(pedido["informe_id"]).get()).to_dict() or {}
                if informe.get("estado") != "finalizado" or not informe.get("aprobadoPor"):
                    continue
                await _archivar(conexion, temporal, drive, raiz, pedido)
                resultado.informes += 1
            except RefreshError:
                raise  # sin autorización fallarían todas
            except Exception:
                _registro.exception("No se pudieron archivar unas fichas", extra={"preparacion": str(pedido["id"])})
                resultado.con_error += 1
    finally:
        await conexion.execute("SELECT pg_advisory_unlock(%s)", (_CANDADO,))
    return resultado


async def _archivar(conexion: Conexion, temporal: Temporal, drive: Drive, raiz: str, pedido: dict[str, Any]) -> None:
    if pedido["fichas_en_drive"] is None:  # si no, ya se confirmaron todas y solo faltaba borrar
        copias = await _copiar(temporal, drive, raiz, pedido)
        await conexion.execute(
            "UPDATE preparaciones_informe SET fichas_en_drive = %s WHERE id = %s", (Jsonb(copias), pedido["id"])
        )
    for archivo in pedido["archivos"]:
        await temporal.borrar(archivo["ruta"])
    await conexion.execute("UPDATE preparaciones_informe SET fichas_borradas_en = now() WHERE id = %s", (pedido["id"],))


async def _copiar(temporal: Temporal, drive: Drive, raiz: str, pedido: dict[str, Any]) -> list[dict[str, str]]:
    carpetas = _carpetas(raiz, pedido)
    copias = []
    for i, (archivo, lectura) in enumerate(zip(pedido["archivos"], pedido["lecturas"], strict=True), 1):
        ruta = archivo["ruta"]
        extension = PurePath(ruta).suffix
        docente = lectura["datos"].get("docente") or PurePath(archivo["nombre"]).stem
        copia = await drive.guardar(
            carpetas,
            f"{i:02d} - {docente[:100]}{extension}",
            await temporal.leer(ruta),
            _TIPOS[extension],
            clave=f"ficha/{pedido['id']}/{i:02d}",
        )
        copias.append({"archivo": archivo["nombre"], **copia.model_dump()})
    return copias
