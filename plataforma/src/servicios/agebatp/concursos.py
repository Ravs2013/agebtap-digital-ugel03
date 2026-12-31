"""Avance y resultados oficiales de los concursos, tal como los cerró cada jurado en la web.

Solo lectura. Los puntajes, los empates, los sorteos y las firmas son decisiones del jurado: se registran en la web, y
una IA no los escribe ni los anticipa. Los participantes son menores de edad, así que solo salen la institución y el
título del trabajo.
"""

import asyncio
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Annotated, Any, Final, Literal

from google.cloud import firestore
from pydantic import Field

from agebatp.consulta import Fuente, Modelo, mas_reciente
from agebatp.datos.firestore import CONCURSOS, Documento

type Concurso = Literal["juegos_florales", "eureka", "crea_y_emprende", "copae"]
type EstadoCierre = Literal["pendiente", "borrador", "cerrado"]

_JURADOS: Final[Mapping[Concurso, int]] = {"juegos_florales": 3, "eureka": 3, "crea_y_emprende": 3, "copae": 2}
_GRUPO: Final[Mapping[Concurso, tuple[str, ...]]] = {
    "juegos_florales": ("disciplinaId", "categoria"),
    "eureka": ("categoria", "areaId"),
    "crea_y_emprende": ("categoria",),
    "copae": (),
}
_TERMINADAS: Final = frozenset({"registrada", "firmada"})
_CRITERIOS_COPAE: Final = 5


class Puesto(Modelo):
    puesto: int
    institucion: str | None
    trabajo: str | None


class GrupoConcurso(Modelo):
    grupo: Annotated[str, Field(description="Disciplina, área o categoría")]
    participantes: int
    fichas_terminadas: int
    fichas_esperadas: Annotated[int, Field(description="Una por jurado y participante")]
    consolidado: EstadoCierre | None
    acta: EstadoCierre | None
    resultados: Annotated[list[Puesto], Field(description="Vacío hasta que el jurado cierre el acta")]


class ResultadoConcurso(Modelo):
    fuente: Fuente
    concurso: Concurso
    grupos: list[GrupoConcurso]
    aclaracion: str


def _grupo(concurso: Concurso, datos: Mapping[str, Any]) -> str:
    return " / ".join(str(datos.get(c) or "sin registrar") for c in _GRUPO[concurso]) or "Único"


def _terminada(concurso: Concurso, datos: Mapping[str, Any]) -> bool:
    if concurso != "copae":
        return datos.get("estado") in _TERMINADAS
    puntajes = datos.get("puntajes")
    validos = [v for v in puntajes.values() if v in range(1, 5)] if isinstance(puntajes, dict) else []
    return bool(datos.get("esNsp")) or len(validos) >= _CRITERIOS_COPAE


def _cierre(datos: Mapping[str, Any] | None) -> EstadoCierre:
    if datos is None:
        return "pendiente"
    return "cerrado" if str(datos.get("estado") or "") in {"cerrado", "cerrada"} else "borrador"


def _puestos(acta: Mapping[str, Any] | None) -> list[Puesto]:
    if _cierre(acta) != "cerrado" or acta is None:
        return []
    return sorted(
        (
            Puesto(
                puesto=int(r["puesto"]),
                institucion=r.get("institucion") or None,
                trabajo=r.get("nombreProyecto") or r.get("nombreTrabajo") or None,
            )
            for r in acta.get("resultados") or []
            if isinstance(r, dict) and str(r.get("puesto") or "").isdigit()
        ),
        key=lambda p: p.puesto,
    )


class ServicioConcursos:
    def __init__(self, cliente: firestore.AsyncClient) -> None:
        self._cliente = cliente

    async def _leer(self, coleccion: str) -> list[tuple[str, Documento]]:
        return [(d.id, d.to_dict() or {}) async for d in self._cliente.collection(coleccion).stream()]

    async def consultar(self, concurso: Concurso) -> ResultadoConcurso:
        prefijo, con_acta = CONCURSOS[concurso], concurso != "copae"
        nombres = ["Participantes", "Evaluaciones", *(["Consolidados", "Actas"] if con_acta else [])]
        leidas = await asyncio.gather(*(self._leer(f"{prefijo}{n}") for n in nombres))
        participantes, evaluaciones = leidas[0], leidas[1]
        grupo_de = {i: _grupo(concurso, d) for i, d in participantes}
        por_grupo = Counter(grupo_de.values())
        referencia = "cebaId" if concurso == "copae" else "participanteId"
        # Las fichas de alguien que ya se retiró no cuentan.
        terminadas = Counter(
            grupo_de[str(d.get(referencia))]
            for _, d in evaluaciones
            if str(d.get(referencia)) in grupo_de and _terminada(concurso, d)
        )
        consolidados, actas = (self._por_grupo(concurso, c) for c in (leidas[2:4] if con_acta else ([], [])))
        return ResultadoConcurso(
            fuente=Fuente(
                sistema="Concursos",
                origen=f"Firestore/{prefijo}Participantes",
                actualizado_en=mas_reciente([d for leida in leidas for _, d in leida], "updatedAt"),
            ),
            concurso=concurso,
            grupos=[
                GrupoConcurso(
                    grupo=grupo,
                    participantes=cantidad,
                    fichas_terminadas=terminadas[grupo],
                    fichas_esperadas=cantidad * _JURADOS[concurso],
                    consolidado=_cierre(consolidados.get(grupo)) if con_acta else None,
                    acta=_cierre(actas.get(grupo)) if con_acta else None,
                    resultados=_puestos(actas.get(grupo)),
                )
                for grupo, cantidad in sorted(por_grupo.items())
            ],
            aclaracion="Los resultados son los del acta cerrada por el jurado. Mientras no se cierre, no hay ganadores."
            if con_acta
            else "Este concurso no guarda un acta con resultados. El orden de mérito se ve en la web.",
        )

    @staticmethod
    def _por_grupo(concurso: Concurso, documentos: Iterable[tuple[str, Documento]]) -> dict[str, Documento]:
        return {_grupo(concurso, d): d for _, d in documentos}
