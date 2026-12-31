"""Fuentes que pueden usar los contratos, con el campo físico que alimenta cada columna.

Lo que vive en PostgreSQL se lee de su tabla. Lo que vive en Firestore se lee al momento de la consulta, con las mismas
funciones que usan las demás herramientas, y entra a la regla como una tabla. Así no hay una copia que dé otra cifra.
"""

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Final

from google.cloud import firestore

from agebatp.actividades.modelos import leer_resumen
from agebatp.consulta import mas_reciente
from agebatp.datos.firestore import ACTIVIDADES, FICHAS, INFORMES, INSTITUCIONES, RECLAMOS, Documento
from agebatp.instituciones.servicio import CODIGOS, leer_institucion
from agebatp.monitoreo.fichas import leer_ficha, leer_informe
from agebatp.personas.permisos import Permiso
from agebatp.privacidad import depurar
from agebatp.tiempo import hoy_lima, leer_fecha


@dataclass(frozen=True)
class Columna:
    tipo: str
    descripcion: str
    campo: str
    cerrada: bool = False  # sus valores son una lista corta sin datos personales


@dataclass(frozen=True)
class Lectura:
    filas: list[dict[str, Any]]
    actualizado_en: datetime | None


@dataclass(frozen=True)
class Contexto:
    cliente: firestore.AsyncClient
    nombres: Mapping[int, str]


type Cargar = Callable[[Contexto], Awaitable[Lectura]]


@dataclass(frozen=True)
class Tabla:
    """Una fuente con nombres de negocio. Tiene `consulta` si está en PostgreSQL, o `cargar` si está en Firestore."""

    descripcion: str
    sistema: str
    origen: str
    permiso: Permiso
    identificador: str
    titulo: str
    columnas: Mapping[str, Columna]
    consulta: str | None = None
    cargar: Cargar | None = None
    sincronizacion: str | None = None


async def _documentos(contexto: Contexto, coleccion: str) -> list[tuple[str, Documento]]:
    return [(d.id, d.to_dict() or {}) async for d in contexto.cliente.collection(coleccion).stream()]


async def _actividades(contexto: Contexto) -> Lectura:
    documentos = await _documentos(contexto, ACTIVIDADES)
    filas = []
    for identificador, datos in documentos:
        a = leer_resumen(identificador, datos, contexto.nombres, hoy_lima())
        filas.append(
            {
                "id": a.id,
                "titulo": a.titulo,
                "tipo": a.tipo,
                "estado": str(a.estado),
                "prioridad": a.prioridad,
                "avance": a.avance,
                "fecha_inicio": a.fecha_inicio,
                "fecha_fin": a.fecha_fin,
                "especialistas": [x.nombre or f"Persona {x.especialista_id}" for x in a.asignados],
            }
        )
    return Lectura(filas, mas_reciente([d for _, d in documentos], "updatedAt", "createdAt"))


async def _fichas(contexto: Contexto) -> Lectura:
    claves = list(FICHAS)
    listas = await asyncio.gather(*(_documentos(contexto, FICHAS[c]) for c in claves))
    filas = []
    for (sujeto, programa), lista in zip(claves, listas, strict=True):
        for identificador, datos in lista:
            f = leer_ficha(sujeto, programa, identificador, datos)  # type: ignore[arg-type]
            filas.append(
                {
                    "id": f.id,
                    "titulo": f"{f.monitoreado or 'Sin nombre'}, {f.institucion or 'sin institución'}",
                    "sujeto": f.sujeto,
                    "programa": f.programa,
                    "fecha": f.fecha,
                    "institucion_id": next(
                        (str(datos[c]) for c in ("institucionId", "cebaId", "cetproId") if datos.get(c)), None
                    ),
                    "institucion": f.institucion,
                    "monitor": f.monitor,
                    "promedio": f.promedio,
                    "nivel": f.nivel,
                    "firma_monitor": any(datos.get(c) for c in ("firmaMonitorDataUrl", "firmaMonitor")),
                    "firma_docente": any(datos.get(c) for c in ("firmaDocenteDataUrl", "firmaDocente")),
                }
            )
    return Lectura(filas, mas_reciente([d for lista in listas for _, d in lista], "updatedAt", "createdAt"))


async def _informes(contexto: Contexto) -> Lectura:
    documentos = await _documentos(contexto, INFORMES)
    filas = []
    for identificador, datos in documentos:
        i = leer_informe(identificador, datos)
        filas.append(
            {
                "id": i.id,
                "titulo": i.asunto or i.institucion or "Sin asunto",
                "clase": i.clase,
                "programa": i.programa,
                "institucion": i.institucion,
                "responsable": i.responsable,
                "fecha": i.fecha,
                "estado": i.estado,
            }
        )
    return Lectura(filas, mas_reciente([d for _, d in documentos], "updatedAt", "createdAt"))


async def _instituciones_crudas(contexto: Contexto) -> list[tuple[Any, str, Documento]]:
    tipos = list(INSTITUCIONES)
    listas = await asyncio.gather(*(_documentos(contexto, INSTITUCIONES[t]) for t in tipos))
    return [(t, i, datos) for t, lista in zip(tipos, listas, strict=True) for i, datos in lista]


async def _instituciones(contexto: Contexto) -> Lectura:
    documentos = await _instituciones_crudas(contexto)
    filas = []
    for tipo, identificador, datos in documentos:
        i = leer_institucion(tipo, identificador, datos)
        distrito = i.distrito if i.distrito and i.distrito.lower() != "por confirmar" else None
        filas.append(
            {
                "id": i.id,
                "nombre": i.nombre,
                "tipo": i.tipo,
                "programa": "EBA" if i.tipo == "CEBA" else "ETP",
                "gestion": i.gestion,
                "distrito": distrito,
                "alumnos": i.alumnos,
                "docentes": i.docentes,
                "tiene_codigo_modular": any(datos.get(c) for c in CODIGOS if c != "codigoLocal"),
                "tiene_correo": bool(datos.get("correoInstitucional")),
                "ficha_pendiente": i.ficha_pendiente,
            }
        )
    return Lectura(filas, mas_reciente([d for *_, d in documentos], "updatedAt", "actualizadoEn"))


def _lista(datos: Documento, campo: str) -> list[dict[str, Any]]:
    valor = datos.get(campo)
    return [e for e in valor if isinstance(e, dict)] if isinstance(valor, list) else []


def _entero(valor: object) -> int | None:
    texto = str(valor if valor is not None else "").strip()
    return int(texto) if texto.isdigit() else None


async def _programas(contexto: Contexto) -> Lectura:
    documentos = [x for x in await _instituciones_crudas(contexto) if x[0] == "CETPRO"]
    filas = []
    for tipo, identificador, datos in documentos:
        institucion = leer_institucion(tipo, identificador, datos)
        for orden, programa in enumerate(_lista(datos, "programas"), 1):
            nombre = " ".join(str(programa.get("programa") or "").split())
            filas.append(
                {
                    "id": f"{identificador}/{orden}",
                    "programa": nombre or None,
                    "cetpro": institucion.nombre,
                    "distrito": institucion.distrito,
                    "estudiantes": _entero(programa.get("estudiantes")),
                }
            )
    return Lectura(filas, mas_reciente([d for *_, d in documentos], "updatedAt", "actualizadoEn"))


async def _sedes(contexto: Contexto) -> Lectura:
    documentos = [x for x in await _instituciones_crudas(contexto) if x[0] == "CEBA"]
    filas = []
    for tipo, identificador, datos in documentos:
        institucion = leer_institucion(tipo, identificador, datos)
        for orden, sede in enumerate(_lista(datos, "sedes"), 1):
            filas.append(
                {
                    "id": f"{identificador}/{orden}",
                    "ceba": institucion.nombre,
                    "tipo": str(sede.get("tipoSede") or "").strip() or None,
                    "direccion": str(sede.get("direccion") or "").strip() or None,
                    "distrito": str(sede.get("distrito") or institucion.distrito or "").strip() or None,
                }
            )
    return Lectura(filas, mas_reciente([d for *_, d in documentos], "updatedAt", "actualizadoEn"))


async def _reclamos(contexto: Contexto) -> Lectura:
    """Solo fechas y estado: los datos de la persona que reclama no salen de Firestore."""
    documentos = await _documentos(contexto, RECLAMOS)
    filas = [
        {
            "codigo": str(datos.get("codigo") or identificador),
            "tipo": str(datos.get("tipo") or "").strip().lower() or None,
            "estado": str(datos.get("estado") or "pendiente"),
            "fecha_registro": leer_fecha(datos.get("createdAt")),
            "fecha_respuesta": leer_fecha(datos.get("atendidoEn")),
        }
        for identificador, datos in documentos
    ]
    return Lectura(filas, mas_reciente([d for _, d in documentos], "updatedAt", "createdAt"))


FUENTES: Final[dict[str, Tabla]] = {
    "actividades": Tabla(
        descripcion="Actividades del planificador, una fila por actividad",
        sistema="Planificador",
        origen=f"Firestore/{ACTIVIDADES}",
        permiso=Permiso.ACTIVIDADES_LEER,
        identificador="id",
        titulo="titulo",
        cargar=_actividades,
        columnas={
            "id": Columna("text", "Identificador", "id"),
            "titulo": Columna("text", "Nombre de la actividad", "title"),
            "tipo": Columna("text", "Clase: monitoreo, reunión, gestión y otras", "type", cerrada=True),
            "estado": Columna("text", "pendiente, en_proceso, completado o cancelado", "estado, status", cerrada=True),
            "prioridad": Columna("text", "alta, media o baja", "priority", cerrada=True),
            "avance": Columna("integer", "Porcentaje de avance", "progreso, progress"),
            "fecha_inicio": Columna("date", "Primer día", "date"),
            "fecha_fin": Columna("date", "Último día; el primero si no se indicó otro", "endDate, date"),
            "especialistas": Columna("text[]", "Personas asignadas", "assigned"),
        },
    ),
    "expedientes": Tabla(
        descripcion="Expedientes de E-SINAD con su último movimiento y el seguimiento del área",
        sistema="E-SINAD y seguimiento del área",
        origen="PostgreSQL/expedientes_actuales",
        permiso=Permiso.EXPEDIENTES_LEER,
        identificador="numero",
        titulo="asunto",
        sincronizacion="esinad",
        consulta="""
            SELECT e.numero, e.asunto, e.remitente, e.fecha_ingreso, e.situacion, e.seguimiento, e.ultima_derivacion,
                   e.ultimo_destino, e.ultima_semana,
                   COALESCE(r.nombre, p.nombre, e.ultimo_especialista, 'Persona ' || e.ultimo_especialista_id)
                       AS especialista
            FROM public.expedientes_actuales e
            LEFT JOIN public.personas p ON p.especialista_id = e.ultimo_especialista_id
            LEFT JOIN public.personas r ON r.id = e.responsable_id
            WHERE NOT e.historico
        """,
        columnas={
            "numero": Columna("text", "Número de expediente", "expedientes.numero"),
            "asunto": Columna("text", "Asunto", "expedientes.asunto"),
            "remitente": Columna("text", "Oficina o persona que lo envía", "expedientes.remitente"),
            "fecha_ingreso": Columna("date", "Fecha de ingreso", "expedientes.fecha_ingreso"),
            "situacion": Columna(
                "text", "en_tramite o archivado, según su último destino", "movimientos.destino", cerrada=True
            ),
            "seguimiento": Columna(
                "text", "pendiente, en_atencion o atendido, según el área", "seguimientos.estado", cerrada=True
            ),
            "ultima_derivacion": Columna("date", "Fecha del último movimiento", "movimientos.fecha_derivacion"),
            "ultimo_destino": Columna("text", "Destino del último movimiento", "movimientos.destino"),
            "ultima_semana": Columna("text", "Semana ISO del último movimiento", "movimientos.semana"),
            "especialista": Columna(
                "text",
                "Responsable del área o, si no hay, quien hizo el último movimiento",
                "seguimientos.responsable_id, movimientos.especialista_id",
            ),
        },
    ),
    "movimientos": Tabla(
        descripcion="Movimientos de expedientes registrados en E-SINAD",
        sistema="E-SINAD",
        origen="PostgreSQL/movimientos",
        permiso=Permiso.PRODUCCION_LEER,
        identificador="id",
        titulo="numero",
        sincronizacion="esinad",
        consulta="""
            SELECT m.id::text AS id, m.numero, m.semana, m.etapa, m.fecha_ingreso, m.fecha_derivacion, m.destino,
                   COALESCE(p.nombre, 'Persona ' || m.especialista_id) AS especialista
            FROM public.movimientos m LEFT JOIN public.personas p ON p.especialista_id = m.especialista_id
            WHERE m.especialista_id IS NOT NULL
        """,
        columnas={
            "id": Columna("text", "Identificador", "movimientos.id"),
            "numero": Columna("text", "Número de expediente", "movimientos.numero"),
            "semana": Columna("text", "Semana en la que se cargó", "movimientos.semana"),
            "etapa": Columna("text", "Etapa del trámite", "movimientos.etapa", cerrada=True),
            "fecha_ingreso": Columna("date", "Ingreso del expediente", "movimientos.fecha_ingreso"),
            "fecha_derivacion": Columna("date", "Fecha del movimiento", "movimientos.fecha_derivacion"),
            "destino": Columna("text", "A dónde se derivó", "movimientos.destino"),
            "especialista": Columna("text", "Quién lo procesó", "movimientos.especialista_id"),
        },
    ),
    "documentos_emitidos": Tabla(
        descripcion="Informes, oficios y memorándums que emitió el equipo, según E-SINAD",
        sistema="E-SINAD",
        origen="PostgreSQL/documentos_emitidos",
        permiso=Permiso.PRODUCCION_LEER,
        identificador="documento",
        titulo="asunto",
        sincronizacion="esinad",
        consulta="""
            SELECT d.documento, d.categoria, d.numero, d.semana, d.asunto, d.fecha_derivacion,
                   COALESCE(p.nombre, 'Persona ' || d.especialista_id) AS especialista
            FROM public.documentos_emitidos d LEFT JOIN public.personas p ON p.especialista_id = d.especialista_id
            WHERE d.especialista_id IS NOT NULL
        """,
        columnas={
            "documento": Columna("text", "Tipo y número del documento", "documentos_emitidos.documento"),
            "categoria": Columna(
                "text", "Informe, oficio, múltiple o memorándum", "documentos_emitidos.categoria", cerrada=True
            ),
            "numero": Columna("text", "Expediente al que responde", "documentos_emitidos.numero"),
            "semana": Columna("text", "Semana en la que se cargó", "documentos_emitidos.semana"),
            "asunto": Columna("text", "Asunto", "documentos_emitidos.asunto"),
            "fecha_derivacion": Columna("date", "Fecha de emisión", "documentos_emitidos.fecha_derivacion"),
            "especialista": Columna("text", "Quién lo emitió", "documentos_emitidos.especialista_id"),
        },
    ),
    "fichas": Tabla(
        descripcion="Fichas de monitoreo a docentes y directivos",
        sistema="Monitoreo",
        origen=", ".join(f"Firestore/{c}" for c in FICHAS.values()),
        permiso=Permiso.MONITOREO_LEER,
        identificador="id",
        titulo="titulo",
        cargar=_fichas,
        columnas={
            "id": Columna("text", "Identificador", "id"),
            "titulo": Columna("text", "Persona monitoreada e institución", "docenteNombre, institucionNombre"),
            "sujeto": Columna("text", "docente o directivo", "colección", cerrada=True),
            "programa": Columna("text", "EBA o ETP", "colección", cerrada=True),
            "fecha": Columna("date", "Fecha de la visita", "fechaEjecucionISO"),
            "institucion_id": Columna("text", "Institución del directorio", "institucionId, cebaId, cetproId"),
            "institucion": Columna("text", "Nombre de la institución", "institucionNombre"),
            "monitor": Columna("text", "Quién realizó la visita", "monitorNombre"),
            "promedio": Columna("numeric", "Promedio de 1 a 4; vacío si no se calificó", "promedioGeneral"),
            "nivel": Columna("text", "Nivel de logro: I, II, III o IV", "promedioGeneral", cerrada=True),
            "firma_monitor": Columna("boolean", "Tiene la firma de quien monitorea", "firmaMonitorDataUrl"),
            "firma_docente": Columna("boolean", "Tiene la firma de la persona monitoreada", "firmaDocenteDataUrl"),
        },
    ),
    "informes": Tabla(
        descripcion="Informes de monitoreo y asistencia técnica",
        sistema="Monitoreo",
        origen=f"Firestore/{INFORMES}",
        permiso=Permiso.MONITOREO_LEER,
        identificador="id",
        titulo="titulo",
        cargar=_informes,
        columnas={
            "id": Columna("text", "Identificador", "id"),
            "titulo": Columna("text", "Asunto", "informe.asunto"),
            "clase": Columna("text", "Clase de informe", "tipoMonitoreo, tipo", cerrada=True),
            "programa": Columna("text", "EBA o ETP", "programa", cerrada=True),
            "institucion": Columna("text", "Institución", "institucionNombre"),
            "responsable": Columna("text", "Quién lo elaboró", "especialistaNombre"),
            "fecha": Columna("date", "Fecha", "fecha, createdAt"),
            "estado": Columna("text", "borrador, generado o finalizado", "estado", cerrada=True),
        },
    ),
    "instituciones": Tabla(
        descripcion="Directorio de CEBA y CETPRO",
        sistema="Directorio institucional",
        origen=", ".join(f"Firestore/{c}" for c in INSTITUCIONES.values()),
        permiso=Permiso.INSTITUCIONES_LEER,
        identificador="id",
        titulo="nombre",
        cargar=_instituciones,
        columnas={
            "id": Columna("text", "Identificador", "id"),
            "nombre": Columna("text", "Nombre", "nombre"),
            "tipo": Columna("text", "CEBA o CETPRO", "colección", cerrada=True),
            "programa": Columna("text", "EBA para un CEBA, ETP para un CETPRO", "colección", cerrada=True),
            "gestion": Columna("text", "Tipo de gestión", "tipoGestion", cerrada=True),
            "distrito": Columna("text", "Distrito confirmado", "distrito", cerrada=True),
            "alumnos": Columna("integer", "Estudiantes", "alumnosCenso"),
            "docentes": Columna("integer", "Docentes", "totalDocentes"),
            "tiene_codigo_modular": Columna("boolean", "Registra su código modular", "codigoModular y variantes"),
            "tiene_correo": Columna("boolean", "Registra su correo institucional", "correoInstitucional"),
            "ficha_pendiente": Columna("boolean", "Aún no entrega su ficha", "fichaPendiente"),
        },
    ),
    "programas": Tabla(
        descripcion="Programas de estudio de cada CETPRO, una fila por programa e institución",
        sistema="Directorio institucional",
        origen=f"Firestore/{INSTITUCIONES['CETPRO']}",
        permiso=Permiso.INSTITUCIONES_LEER,
        identificador="id",
        titulo="programa",
        cargar=_programas,
        columnas={
            "id": Columna("text", "Institución y posición en su lista", "id, programas"),
            "programa": Columna("text", "Nombre del programa", "programas.programa"),
            "cetpro": Columna("text", "Institución que lo ofrece", "nombre"),
            "distrito": Columna("text", "Distrito de la institución", "distrito", cerrada=True),
            "estudiantes": Columna("integer", "Estudiantes del programa", "programas.estudiantes"),
        },
    ),
    "sedes": Tabla(
        descripcion="Sedes de cada CEBA además de la principal",
        sistema="Directorio institucional",
        origen=f"Firestore/{INSTITUCIONES['CEBA']}",
        permiso=Permiso.INSTITUCIONES_LEER,
        identificador="id",
        titulo="ceba",
        cargar=_sedes,
        columnas={
            "id": Columna("text", "Institución y posición en su lista", "id, sedes"),
            "ceba": Columna("text", "Institución", "nombre"),
            "tipo": Columna("text", "Clase de sede", "sedes.tipoSede", cerrada=True),
            "direccion": Columna("text", "Dirección", "sedes.direccion"),
            "distrito": Columna("text", "Distrito", "sedes.distrito, distrito", cerrada=True),
        },
    ),
    "reclamos": Tabla(
        descripcion="Libro de Reclamaciones, sin datos de la persona que reclama",
        sistema="Libro de Reclamaciones",
        origen=f"Firestore/{RECLAMOS}",
        permiso=Permiso.RECLAMOS_LEER,
        identificador="codigo",
        titulo="tipo",
        cargar=_reclamos,
        columnas={
            "codigo": Columna("text", "Código del reclamo", "codigo"),
            "tipo": Columna("text", "Reclamo o queja", "tipo", cerrada=True),
            "estado": Columna("text", "pendiente, en_tramite, atendida o desestimada", "estado", cerrada=True),
            "fecha_registro": Columna("date", "Día en que se registró", "createdAt"),
            "fecha_respuesta": Columna("date", "Día en que se respondió", "atendidoEn"),
        },
    ),
}


def titulo_visible(valor: object) -> str | None:
    """El título de un registro sale hacia un modelo de IA: se le ocultan los DNI."""
    texto = depurar(valor)
    return texto if isinstance(texto, str) else None


def como_json(valor: object) -> str:
    if isinstance(valor, date):
        return valor.isoformat()
    raise TypeError(f"No se puede convertir {type(valor).__name__}")
