"""Mide la búsqueda con preguntas reales cuya respuesta se conoce."""

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated

import yaml
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from agebatp.consulta import Modelo
from agebatp.documentos.busqueda import FiltroDocumentos, ServicioDocumentos
from agebatp.documentos.modelos import ACCESOS

_LIMITE = 5


class Caso(BaseModel):
    """Una pregunta y el documento que la responde. Sin documento, la búsqueda no debería devolver nada."""

    model_config = ConfigDict(extra="forbid")

    pregunta: Annotated[str, Field(min_length=3)]
    documento: Annotated[str | None, Field(description="Título, o parte de él")] = None
    contiene: Annotated[str | None, Field(description="Frase que debe estar en el fragmento")] = None


class Medida(Modelo):
    casos: int
    primero: Annotated[float, Field(description="Proporción de preguntas cuyo primer resultado es el correcto")]
    entre_cinco: Annotated[float, Field(description="Proporción con el correcto entre los cinco primeros")]
    posicion_media: Annotated[float, Field(description="Promedio de 1/posición del primer acierto (MRR)")]


class Evaluacion(Modelo):
    con_reordenamiento: Medida
    sin_reordenamiento: Medida
    falsas_evidencias: Annotated[int, Field(description="Preguntas sin respuesta que igual devolvieron algo")]
    sin_respuesta: int
    fallidas: list[str]


def leer_casos(ruta: Path) -> list[Caso]:
    return TypeAdapter(list[Caso]).validate_python(yaml.safe_load(ruta.read_text(encoding="utf-8")))


def _medir(posiciones: Sequence[int | None]) -> Medida:
    total = len(posiciones) or 1
    return Medida(
        casos=len(posiciones),
        primero=round(sum(p == 1 for p in posiciones) / total, 3),
        entre_cinco=round(sum(p is not None for p in posiciones) / total, 3),
        posicion_media=round(sum(1 / p for p in posiciones if p) / total, 3),
    )


async def evaluar(servicio: ServicioDocumentos, casos: Sequence[Caso]) -> Evaluacion:
    async def posicion(caso: Caso, *, ordenar: bool) -> int | None:
        resultado = await servicio.buscar_con_acceso(
            ACCESOS,  # type: ignore[arg-type]
            caso.pregunta,
            FiltroDocumentos(),
            _LIMITE,
            ordenar=ordenar,
        )
        for numero, f in enumerate(resultado.fragmentos, 1):
            del_documento = (caso.documento or "").lower() in f.titulo.lower()
            if del_documento and (caso.contiene or "").lower() in f.texto.lower():
                return numero
        return None

    con_respuesta = [c for c in casos if c.documento]
    sin_respuesta = [c for c in casos if not c.documento]
    ordenadas = [await posicion(c, ordenar=True) for c in con_respuesta]
    return Evaluacion(
        con_reordenamiento=_medir(ordenadas),
        sin_reordenamiento=_medir([await posicion(c, ordenar=False) for c in con_respuesta]),
        falsas_evidencias=sum([await posicion(c, ordenar=True) is not None for c in sin_respuesta]),
        sin_respuesta=len(sin_respuesta),
        fallidas=[c.pregunta for c, p in zip(con_respuesta, ordenadas, strict=True) if p is None],
    )
