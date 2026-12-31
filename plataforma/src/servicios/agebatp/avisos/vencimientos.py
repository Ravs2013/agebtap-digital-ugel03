"""Resumen diario de plazos. Las reglas son las definiciones del área, las mismas que dan las cifras del tablero."""

import logging
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Final
from uuid import UUID

from google.cloud import firestore

from agebatp.actividades.modelos import Estado, leer_resumen
from agebatp.avisos.bandeja import NuevoAviso, TipoAviso, crear_avisos
from agebatp.avisos.vigilancia import equipo_por_numero
from agebatp.datos.firestore import ACTIVIDADES
from agebatp.datos.postgres import Conexion
from agebatp.semantica.calculo import Lecturas, Pedido, calcular
from agebatp.semantica.catalogo import Catalogo
from agebatp.semantica.servicio import nombres_del_equipo
from agebatp.tiempo import hoy_lima

_registro = logging.getLogger(__name__)
_REGISTROS_MAXIMOS: Final = 5_000
_VISIBLES: Final = 8
_AVISO_DE_RECLAMO: Final = 5  # días hábiles antes del vencimiento


@dataclass
class _Resumen:
    """Lo que una persona tiene pendiente hoy, por asunto."""

    asuntos: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))

    def redactar(self) -> str:
        partes = []
        for asunto, elementos in self.asuntos.items():
            resto = len(elementos) - _VISIBLES
            lista = "\n".join(f"- {e}" for e in elementos[:_VISIBLES]) + (f"\n- y {resto} más" if resto > 0 else "")
            partes.append(f"{asunto} ({len(elementos)}):\n{lista}")
        return "\n\n".join(partes)


async def _cumplen(conexion: Conexion, catalogo: Catalogo, concepto: str, lecturas: Lecturas) -> list[str]:
    """Id de todos los registros que cumplen una definición. Si esta no se puede calcular, los demás avisos salen."""
    if concepto not in catalogo.vigentes or not catalogo.completo(concepto):
        _registro.error("Falta una definición para avisar vencimientos", extra={"concepto": concepto})
        return []
    try:
        resultado = await calcular(
            conexion,
            catalogo.vigentes[concepto].contrato,
            catalogo.contratos,
            Pedido(ejemplos=_REGISTROS_MAXIMOS),
            lecturas,
        )
    except Exception:
        _registro.exception("No se pudo calcular una definición", extra={"concepto": concepto})
        return []
    return [r.id for r in resultado.ejemplos]


async def _expedientes(conexion: Conexion, numeros: Sequence[str], asunto: str, resumenes: dict[UUID, _Resumen]) -> int:
    """Los reparte a su responsable, o a quien lo tuvo en el último movimiento. Devuelve los que no tienen a nadie."""
    cursor = await conexion.execute(
        "SELECT e.numero, e.fecha_ingreso, COALESCE(r.id, u.id) AS persona_id FROM expedientes_actuales e "
        "LEFT JOIN personas r ON r.id = e.responsable_id AND r.activo "
        "LEFT JOIN personas u ON u.especialista_id = e.ultimo_especialista_id AND u.activo "
        "WHERE e.numero = ANY(%s) ORDER BY e.fecha_ingreso, e.numero",
        (list(numeros),),
    )
    huerfanos = 0
    for fila in await cursor.fetchall():
        if fila["persona_id"] is None:
            huerfanos += 1
        else:
            ingreso = f"{fila['fecha_ingreso']:%d/%m/%Y}"
            resumenes[fila["persona_id"]].asuntos[asunto].append(f"{fila['numero']}, ingresó el {ingreso}")
    return huerfanos


async def _actividades(
    conexion: Conexion,
    cliente: firestore.AsyncClient,
    atrasadas: Sequence[str],
    hoy: date,
    resumenes: dict[UUID, _Resumen],
) -> None:
    equipo = await equipo_por_numero(conexion)
    fuera_de_fecha = set(atrasadas)
    async for documento in cliente.collection(ACTIVIDADES).stream():
        actividad = leer_resumen(documento.id, documento.to_dict() or {}, {}, hoy)
        fin = actividad.fecha_fin or actividad.fecha_inicio
        if documento.id in fuera_de_fecha:
            asunto = "Actividades atrasadas"
        elif fin == hoy and actividad.estado in {Estado.PENDIENTE, Estado.EN_PROCESO}:
            asunto = "Actividades que terminan hoy"
        else:
            continue
        for asignado in actividad.asignados:
            if integrante := equipo.get(asignado.especialista_id):
                resumenes[integrante.id].asuntos[asunto].append(actividad.titulo)


async def _reclamos(conexion: Conexion, resumenes: dict[UUID, _Resumen]) -> None:
    """Un reclamo sin responsable le toca a la administración."""
    cursor = await conexion.execute(
        "SELECT r.codigo, r.vence_el, r.vence_el < hoy_lima() AS vencido, p.id AS persona_id "
        "FROM atenciones_reclamo r JOIN personas p ON p.activo "
        "AND (p.id = r.responsable_id OR (r.responsable_id IS NULL AND p.rol = 'admin')) "
        "WHERE r.cerrado_en IS NULL AND r.vence_el <= sumar_dias_habiles(hoy_lima(), %s) ORDER BY r.vence_el, r.codigo",
        (_AVISO_DE_RECLAMO,),
    )
    for fila in await cursor.fetchall():
        asunto = "Reclamos vencidos" if fila["vencido"] else "Reclamos por vencer"
        resumenes[fila["persona_id"]].asuntos[asunto].append(f"{fila['codigo']}, vence el {fila['vence_el']:%d/%m/%Y}")


async def avisar_vencimientos(conexion: Conexion, cliente: firestore.AsyncClient) -> int:
    """Un solo aviso por persona y día hábil. Repetir la tarea el mismo día no envía otro."""
    hoy = hoy_lima()
    cursor = await conexion.execute("SELECT es_dia_habil(%s::date) AS habil", (hoy,))
    if not (await cursor.fetchone() or {}).get("habil"):
        return 0
    catalogo = await Catalogo.leer(conexion)
    lecturas = Lecturas(cliente, await nombres_del_equipo(conexion))
    resumenes: dict[UUID, _Resumen] = defaultdict(_Resumen)
    vencidos = await _cumplen(conexion, catalogo, "expediente_vencido", lecturas)
    por_vencer = await _cumplen(conexion, catalogo, "expediente_por_vencer", lecturas)
    sin_nadie = await _expedientes(conexion, vencidos, "Expedientes vencidos", resumenes)
    sin_nadie += await _expedientes(conexion, por_vencer, "Expedientes por vencer", resumenes)
    atrasadas = await _cumplen(conexion, catalogo, "actividad_atrasada", lecturas)
    await _actividades(conexion, cliente, atrasadas, hoy, resumenes)
    await _reclamos(conexion, resumenes)
    if vencidos or por_vencer:
        cursor = await conexion.execute("SELECT id FROM personas WHERE activo AND rol = 'jefatura'")
        for fila in await cursor.fetchall():
            lista = resumenes[fila["id"]].asuntos["Plazos de toda el área"]
            lista += [f"{len(vencidos)} expedientes vencidos", f"{len(por_vencer)} expedientes por vencer"]
            if sin_nadie:
                lista.append(f"{sin_nadie} de ellos sin una persona responsable")
    async with conexion.transaction():
        await crear_avisos(
            conexion,
            [
                NuevoAviso(
                    persona_id=persona,
                    clave=f"vencimientos/{hoy.isoformat()}",
                    tipo=TipoAviso.VENCIMIENTOS,
                    titulo=f"Tus plazos del {hoy:%d/%m/%Y}",
                    cuerpo=resumen.redactar(),
                    enlace="/",
                )
                for persona, resumen in resumenes.items()
            ],
        )
    return len(resumenes)
