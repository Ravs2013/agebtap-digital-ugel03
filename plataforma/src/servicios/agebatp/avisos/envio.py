"""Saca los avisos pendientes por sus canales, sin repetir ninguno."""

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from agebatp.avisos.canales import Canal, Mensaje, NoEntregado
from agebatp.datos.postgres import Conexion

_registro = logging.getLogger(__name__)
_INTENTOS: Final = 5
_LOTE: Final = 200

# Un envío que quedó a medias pudo haber llegado. Se deja anotado y no se repite.
_ORDENAR: Final = (
    "UPDATE envios SET estado = 'incierto', error = 'La tarea se interrumpió durante el envío', terminado_en = now() "
    "WHERE estado = 'enviando' AND iniciado_en < now() - interval '15 minutes'",
    "UPDATE envios e SET estado = 'fallido', error = 'Pasó un día sin poder enviarse', terminado_en = now() "
    "FROM avisos a WHERE a.id = e.aviso_id AND e.estado = 'pendiente' AND a.creado_en < now() - interval '1 day'",
)
_TOMAR: Final = """
    WITH elegido AS (
        SELECT e.id FROM envios e
        WHERE e.estado = 'pendiente' AND e.proximo_en <= now() AND e.canal = ANY(%s)
        ORDER BY e.id LIMIT 1 FOR UPDATE SKIP LOCKED
    )
    UPDATE envios e SET estado = 'enviando', iniciado_en = now(), intentos = e.intentos + 1
    FROM elegido, avisos a JOIN personas p ON p.id = a.persona_id
         LEFT JOIN preferencias_avisos f ON f.persona_id = p.id
    WHERE e.id = elegido.id AND a.id = e.aviso_id
    RETURNING e.id, e.canal, e.intentos, a.titulo, a.cuerpo, a.enlace, p.nombre, p.correo, p.activo, f.telefono
"""


@dataclass
class ResultadoEnvio:
    enviados: int = 0
    por_reintentar: int = 0
    fallidos: int = 0


async def despachar(conexion: Conexion, canales: Mapping[str, Canal], url_web: str) -> ResultadoEnvio:
    """Necesita una conexión con autocommit: cada envío se anota como iniciado antes de salir."""
    resultado = ResultadoEnvio()
    for sentencia in _ORDENAR:
        await conexion.execute(sentencia)
    if not canales:
        return resultado
    for _ in range(_LOTE):
        cursor = await conexion.execute(_TOMAR, (list(canales),))
        fila = await cursor.fetchone()
        if fila is None:
            break
        await _enviar(conexion, canales[fila["canal"]], fila, url_web, resultado)
    return resultado


async def _enviar(
    conexion: Conexion, canal: Canal, fila: Mapping[str, Any], url_web: str, resultado: ResultadoEnvio
) -> None:
    enlace = f"{url_web.rstrip('/')}{fila['enlace']}" if fila["enlace"] else None
    estado, error, espera = "enviado", None, 0
    try:
        if not fila["activo"]:
            raise NoEntregado("La persona ya no tiene acceso", definitivo=True)
        await canal.enviar(
            Mensaje(fila["nombre"], fila["correo"], fila["telefono"], fila["titulo"], fila["cuerpo"], enlace)
        )
        resultado.enviados += 1
    except NoEntregado as falla:
        error = str(falla)
        if falla.definitivo or fila["intentos"] >= _INTENTOS:
            estado = "fallido"
            resultado.fallidos += 1
        else:
            estado, espera = "pendiente", 5 * 2 ** fila["intentos"]
            resultado.por_reintentar += 1
    except Exception as falla:
        _registro.exception("No se sabe si un aviso llegó", extra={"envio_id": fila["id"], "canal": fila["canal"]})
        estado, error = "incierto", type(falla).__name__
        resultado.fallidos += 1
    await conexion.execute(
        "UPDATE envios SET estado = %(estado)s, error = %(error)s, "
        "proximo_en = now() + make_interval(mins => %(espera)s), "
        "terminado_en = CASE WHEN %(estado)s = 'pendiente' THEN NULL ELSE now() END WHERE id = %(id)s",
        {"estado": estado, "error": error, "espera": espera, "id": fila["id"]},
    )
