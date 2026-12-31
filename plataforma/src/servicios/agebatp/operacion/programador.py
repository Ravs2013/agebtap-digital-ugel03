"""Hace de Cloud Scheduler y de Cloud Tasks en un servidor propio: un solo proceso, sin servicios de pago.

Cada tarea corre en un proceso aparte, con el usuario de base de datos que le corresponde, y de a una: el servidor se
comparte con otros sistemas. Todas se pueden repetir sin duplicar nada, así que un reinicio no hace daño.
"""

import asyncio
import logging
import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final

from agebatp.datos.postgres import Piscina
from agebatp.monitoreo.informes.servicio import PreparadorInformes
from agebatp.tiempo import LIMA

_registro = logging.getLogger(__name__)
_CADA: Final = 20  # segundos entre revisiones
_MAXIMO: Final = 45 * 60  # segundos que puede durar una tarea
_ATRASO: Final = timedelta(minutes=30)  # lo que se recupera al iniciar, por si el servidor estuvo apagado
_LABORABLES: Final = frozenset(range(5))
_TODOS: Final = frozenset(range(7))


@dataclass(frozen=True)
class Tarea:
    orden: tuple[str, ...]
    servicio: str
    horas: frozenset[int]
    minuto: int
    dias: frozenset[int] = _TODOS

    @property
    def nombre(self) -> str:
        return " ".join(self.orden)

    def toca(self, desde: datetime, hasta: datetime) -> bool:
        """Si alguno de sus turnos cae después de `desde` y hasta `hasta`."""
        hora = hasta.replace(minute=self.minuto, second=0, microsecond=0)
        while hora > desde:
            if hora <= hasta and hora.hour in self.horas and hora.weekday() in self.dias:
                return True
            hora -= timedelta(hours=1)
        return False


# Los horarios cuidan dos cuotas gratuitas: 50 000 lecturas de Firestore al día, que se comparten con la web, y el uso
# de IA, que se renueva a las 7 p. m. Por eso los documentos se procesan justo después.
TAREAS: Final = (
    Tarea(("avisos", "revisar"), "avisos", frozenset(range(7, 20)), 5, frozenset(range(6))),
    Tarea(("sincronizar-expedientes",), "sincronizador", frozenset({6, 10, 14, 18}), 10),
    Tarea(("semantica", "verificar"), "conocimiento", frozenset({6}), 30, _LABORABLES),
    Tarea(("avisos", "vencimientos"), "avisos", frozenset({7}), 30, _LABORABLES),
    Tarea(("documentos", "procesar"), "conocimiento", frozenset({19}), 30),
    Tarea(("fichas", "archivar"), "informes", frozenset({20}), 0),
)


def variable_de_clave(servicio: str) -> str:
    return f"AGEBATP_BD_CLAVE_{servicio.upper()}"


def usuario_de(servicio: str) -> str:
    return f"servicio_{servicio}"


def entorno_de(servicio: str, entorno: Mapping[str, str]) -> dict[str, str]:
    """El entorno con el usuario de ese servicio, y sin las claves de los demás."""
    propio = {c: v for c, v in entorno.items() if not c.startswith("AGEBATP_BD_CLAVE")}
    return propio | {
        "AGEBATP_BD_USUARIO": usuario_de(servicio),
        "AGEBATP_BD_CLAVE": entorno[variable_de_clave(servicio)],
    }


async def ejecutar(tarea: Tarea, programa: Sequence[str] = (sys.executable, "-m", "agebatp.cli")) -> bool:
    proceso = await asyncio.create_subprocess_exec(*programa, *tarea.orden, env=entorno_de(tarea.servicio, os.environ))
    try:
        codigo = await asyncio.wait_for(proceso.wait(), _MAXIMO)
    except TimeoutError:
        codigo = None
    finally:
        if proceso.returncode is None:
            proceso.kill()
            await proceso.wait()
    if codigo != 0:
        _registro.error("Una tarea programada no terminó bien", extra={"tarea": tarea.nombre, "codigo": codigo})
    return codigo == 0


async def programar(tareas: Sequence[Tarea]) -> None:
    desde = datetime.now(LIMA) - _ATRASO
    while True:
        hasta = datetime.now(LIMA)
        pendientes = [t for t in tareas if t.toca(desde, hasta)]
        desde = hasta
        for tarea in pendientes:
            await ejecutar(tarea)
        await asyncio.sleep(_CADA)


async def preparar_pendientes(preparador: PreparadorInformes, piscina: Piscina) -> int:
    """Prepara los informes que esperan, del más antiguo al más reciente. También los que quedaron a la mitad."""
    async with piscina.connection() as conexion:
        cursor = await conexion.execute(
            "SELECT id FROM preparaciones_informe WHERE estado = 'recibido' "
            "OR (estado = 'en_proceso' AND actualizada_en < now() - interval '20 minutes') ORDER BY creada_en"
        )
        pendientes = [f["id"] for f in await cursor.fetchall()]
    for identificador in pendientes:
        try:
            await preparador.preparar(identificador)
        except Exception:  # sigue en `recibido` y se vuelve a intentar; el preparador cuenta los intentos
            _registro.exception("Se reintentará un informe", extra={"preparacion": str(identificador)})
    return len(pendientes)


async def atender_informes(preparador: PreparadorInformes, piscina: Piscina) -> None:
    while True:
        try:
            await preparar_pendientes(preparador, piscina)
        except Exception:
            _registro.exception("No se pudo revisar la cola de informes")
        await asyncio.sleep(_CADA)
