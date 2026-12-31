"""Fichas de monitoreo a docentes y directivos, y sus informes."""

import asyncio
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from datetime import date
from typing import Annotated, Any, Final, Literal

from google.cloud import firestore
from pydantic import Field

from agebatp.consulta import Fuente, Modelo, Pagina, mas_reciente
from agebatp.datos.firestore import FICHAS, INFORMES, Documento, id_valido
from agebatp.errores import NoEncontrado
from agebatp.privacidad import depurar, normalizar
from agebatp.tiempo import hoy_lima, leer_fecha

type Sujeto = Literal["docente", "directivo"]
type Programa = Literal["EBA", "ETP"]
type EstadoInforme = Literal["borrador", "generado", "finalizado"]

_ROMANOS: Final = {1: "I", 2: "II", 3: "III", 4: "IV"}


class ResumenFicha(Modelo):
    id: str
    sujeto: Sujeto
    programa: Programa
    fecha: date | None
    institucion: str | None
    monitoreado: str | None
    monitor: str | None
    promedio: Annotated[float | None, Field(description="De 1 a 4; vacío si la ficha no tiene calificación")]
    nivel: str | None


class ResultadoFichas(Modelo):
    fuente: Fuente
    promedio_general: Annotated[float | None, Field(description="Promedio de las fichas calificadas")]
    calificadas: int
    sin_calificar: int
    por_nivel: dict[str, int]
    criterio: str = (
        "Nivel = promedio de la ficha redondeado: IV desde 3.5, III desde 2.5, II desde 1.5. "
        "Las fichas sin calificación no entran en el promedio."
    )
    fichas: Pagina[ResumenFicha]


class DetalleFicha(ResumenFicha):
    contenido: Annotated[dict[str, Any], Field(description="Ficha completa, sin firmas y con DNI oculto")]


class ResumenInforme(Modelo):
    id: str
    clase: str | None
    programa: str | None
    institucion: str | None
    asunto: str | None
    responsable: str | None
    fecha: date | None
    estado: str
    numero: Annotated[str | None, Field(description="El que escribió la persona; vacío si falta")] = None


class ResultadoInformes(Modelo):
    fuente: Fuente
    por_estado: dict[str, int]
    ultimo_numero: Annotated[
        int | None,
        Field(
            description="Mayor número de informe escrito este año en el sistema. No incluye los informes hechos fuera, "
            "así que el siguiente lo confirma quien lleva el registro"
        ),
    ]
    informes: Pagina[ResumenInforme]


class DetalleInforme(ResumenInforme):
    contenido: Annotated[dict[str, Any], Field(description="Informe, acta y oficio, sin firmas y con DNI oculto")]


def nivel_de(promedio: float | None) -> str | None:
    if promedio is None:
        return None
    return _ROMANOS[max(1, min(4, int(promedio + 0.5)))]


def _promedio(datos: Mapping[str, Any]) -> float | None:
    """Cero significa sin calificar: la escala empieza en 1. `promedioNivel` lo escribió el MCP anterior."""
    for campo in ("promedioGeneral", "promedioNivel"):
        valor = datos.get(campo)
        if isinstance(valor, int | float) and 1 <= valor <= 4:
            return round(float(valor), 2)
    return None


def leer_ficha(sujeto: Sujeto, programa: Programa, identificador: str, datos: Mapping[str, Any]) -> ResumenFicha:
    promedio = _promedio(datos)
    return ResumenFicha(
        id=identificador,
        sujeto=sujeto,
        programa=programa,
        fecha=leer_fecha(datos.get("fechaEjecucionISO") or datos.get("fechaEjecucion")),
        institucion=datos.get("institucionNombre") or None,
        monitoreado=datos.get("docenteNombre") or datos.get("directorNombre") or None,
        monitor=datos.get("monitorNombre") or datos.get("especialistaNombre") or None,
        promedio=promedio,
        nivel=nivel_de(promedio),
    )


def leer_informe(identificador: str, datos: Mapping[str, Any]) -> ResumenInforme:
    informe = datos.get("informe")
    return ResumenInforme(
        id=identificador,
        clase=datos.get("tipoMonitoreo") or datos.get("tipo") or None,
        programa=datos.get("programa") or None,
        institucion=datos.get("institucionNombre") or None,
        asunto=informe.get("asunto") if isinstance(informe, dict) else None,
        responsable=datos.get("especialistaNombre") or None,
        fecha=leer_fecha(datos.get("fecha")) or leer_fecha(datos.get("createdAt")),
        estado=str(datos.get("estado") or "borrador"),
        numero=(str(informe.get("numero") or "").strip() or None) if isinstance(informe, dict) else None,
    )


def ultimo_numero(informes: Iterable[ResumenInforme], anio: int) -> int | None:
    """Los números se escriben a mano: `012`, `12-2026` o el código completo."""
    usados = [
        int(encontrado[1])
        for i in informes
        if i.fecha and i.fecha.year == anio and (encontrado := re.match(r"\D*(\d{1,5})\b", i.numero or ""))
    ]
    return max((n for n in usados if n != anio), default=None)


def _en_periodo(fecha: date | None, inicio: date | None, fin: date | None) -> bool:
    if inicio is None and fin is None:
        return True
    return fecha is not None and (inicio is None or fecha >= inicio) and (fin is None or fecha <= fin)


def _contiene(buscado: str | None, *campos: str | None) -> bool:
    return not buscado or normalizar(buscado) in normalizar(" ".join(c or "" for c in campos))


class ServicioMonitoreo:
    def __init__(self, cliente: firestore.AsyncClient) -> None:
        self._cliente = cliente

    async def _leer(self, coleccion: str) -> list[tuple[str, Documento]]:
        return [(d.id, d.to_dict() or {}) async for d in self._cliente.collection(coleccion).stream()]

    async def _uno(self, coleccion: str, identificador: str) -> Documento | None:
        if not id_valido(identificador):
            return None
        documento = await self._cliente.collection(coleccion).document(identificador).get()
        return documento.to_dict() if documento.exists else None

    async def buscar_fichas(
        self,
        *,
        sujeto: Sujeto,
        programa: Programa | None,
        inicio: date | None,
        fin: date | None,
        institucion: str | None,
        persona: str | None,
        nivel: str | None,
        desde: int,
        limite: int,
    ) -> ResultadoFichas:
        programas: list[Programa] = [programa] if programa else ["EBA", "ETP"]
        colecciones = [FICHAS[(sujeto, p)] for p in programas]
        listas = await asyncio.gather(*(self._leer(c) for c in colecciones))
        fichas: list[ResumenFicha] = []
        documentos: list[Documento] = []
        for clase, lista in zip(programas, listas, strict=True):
            for identificador, datos in lista:
                ficha = leer_ficha(sujeto, clase, identificador, datos)
                if (
                    _en_periodo(ficha.fecha, inicio, fin)
                    and _contiene(institucion, ficha.institucion)
                    and _contiene(persona, ficha.monitoreado, ficha.monitor)
                    and (nivel is None or ficha.nivel == nivel)
                ):
                    fichas.append(ficha)
                    documentos.append(datos)
        fichas.sort(key=lambda f: f.fecha or date.min, reverse=True)
        notas = [f.promedio for f in fichas if f.promedio is not None]
        return ResultadoFichas(
            fuente=Fuente(
                sistema="Monitoreo",
                origen=", ".join(f"Firestore/{c}" for c in colecciones),
                actualizado_en=mas_reciente(documentos, "updatedAt", "createdAt"),
            ),
            promedio_general=round(sum(notas) / len(notas), 2) if notas else None,
            calificadas=len(notas),
            sin_calificar=len(fichas) - len(notas),
            por_nivel=dict(sorted(Counter(f.nivel for f in fichas if f.nivel).items())),
            fichas=Pagina[ResumenFicha].cortar(fichas, desde, limite),
        )

    async def obtener_ficha(self, identificador: str) -> DetalleFicha:
        for (sujeto, programa), coleccion in FICHAS.items():
            if (datos := await self._uno(coleccion, identificador)) is not None:
                resumen = leer_ficha(sujeto, programa, identificador, datos)  # type: ignore[arg-type]
                return DetalleFicha(**resumen.model_dump(), contenido=depurar(datos))
        raise NoEncontrado(f"No existe la ficha {identificador}.")

    async def buscar_informes(
        self,
        *,
        inicio: date | None,
        fin: date | None,
        texto: str | None,
        programa: Programa | None,
        estado: EstadoInforme | None,
        desde: int,
        limite: int,
    ) -> ResultadoInformes:
        informes: list[ResumenInforme] = []
        documentos: list[Documento] = []
        leidos = [(leer_informe(identificador, datos), datos) for identificador, datos in await self._leer(INFORMES)]
        for informe, datos in leidos:
            if (
                _en_periodo(informe.fecha, inicio, fin)
                and _contiene(texto, informe.asunto, informe.institucion, informe.responsable)
                and (programa is None or informe.programa == programa)
                and (estado is None or informe.estado == estado)
            ):
                informes.append(informe)
                documentos.append(datos)
        informes.sort(key=lambda i: i.fecha or date.min, reverse=True)
        return ResultadoInformes(
            fuente=Fuente(
                sistema="Monitoreo",
                origen=f"Firestore/{INFORMES}",
                actualizado_en=mas_reciente(documentos, "createdAt"),
            ),
            por_estado=dict(Counter(i.estado for i in informes)),
            ultimo_numero=ultimo_numero((i for i, _ in leidos), hoy_lima().year),
            informes=Pagina[ResumenInforme].cortar(informes, desde, limite),
        )

    async def obtener_informe(self, identificador: str) -> DetalleInforme:
        datos = await self._uno(INFORMES, identificador)
        if datos is None:
            raise NoEncontrado(f"No existe el informe {identificador}.")
        contenido = {parte: datos[parte] for parte in ("informe", "acta", "oficio", "comentarios") if datos.get(parte)}
        return DetalleInforme(**leer_informe(identificador, datos).model_dump(), contenido=depurar(contenido))
