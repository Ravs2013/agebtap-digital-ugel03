"""Cambios de muchas actividades a la vez: repetir en el tiempo y encontrar horarios que se cruzan."""

import calendar
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, time, timedelta
from itertools import combinations
from typing import Annotated, Final, Literal

from pydantic import Field

from agebatp.actividades.modelos import Estado, ResumenActividad, separar_horario
from agebatp.consulta import Modelo

type Frecuencia = Literal["semanal", "quincenal", "mensual"]

_DIAS: Final[Mapping[str, int]] = {"semanal": 7, "quincenal": 14}


class ActividadEnCruce(Modelo):
    id: Annotated[str | None, Field(description="Vacío si todavía no se creó")]
    titulo: str
    horario: str


class Cruce(Modelo):
    """Una persona con dos actividades en el mismo horario."""

    especialista_id: int
    nombre: str | None
    fecha: Annotated[date, Field(description="Primer día en que se cruzan")]
    actividades: list[ActividadEnCruce]


def _sumar_meses(dia: date, meses: int) -> date:
    """El 31 de enero más un mes es el último día de febrero."""
    anio, mes = divmod(dia.year * 12 + dia.month - 1 + meses, 12)
    return date(anio, mes + 1, min(dia.day, calendar.monthrange(anio, mes + 1)[1]))


def fechas_repetidas(inicio: date, frecuencia: Frecuencia, hasta: date, maximo: int) -> list[date]:
    """Desde `inicio` hasta `hasta`, ambos incluidos. Devuelve una más que el máximo si no caben todas."""
    fechas: list[date] = []
    while len(fechas) <= maximo:
        n = len(fechas)
        dia = _sumar_meses(inicio, n) if frecuencia == "mensual" else inicio + timedelta(days=_DIAS[frecuencia] * n)
        if dia > hasta:
            break
        fechas.append(dia)
    return fechas


def _horas(horario: str | None) -> tuple[time, time] | None:
    inicio, fin = separar_horario(horario or "")
    try:
        desde = time.fromisoformat(inicio.zfill(5))
        return desde, time.fromisoformat(fin.zfill(5)) if fin else desde
    except ValueError:
        return None


def _se_cruzan(a: tuple[time, time], b: tuple[time, time]) -> bool:
    """Una que termina a las 11:00 no choca con otra que empieza a las 11:00."""
    return a[0] == b[0] or (a[0] < b[1] and b[0] < a[1])


def buscar_cruces(actividades: Iterable[ResumenActividad], entre: Sequence[ResumenActividad] = ()) -> list[Cruce]:
    """Compara las que tienen horario y no están canceladas. Con `entre`, solo los cruces en que participa alguna."""
    por_persona: dict[int, list[tuple[ResumenActividad, tuple[time, time]]]] = {}
    for actividad in (*actividades, *entre):
        horas = _horas(actividad.horario)
        if horas is None or actividad.fecha_inicio is None or actividad.estado is Estado.CANCELADO:
            continue
        for asignado in actividad.asignados:
            por_persona.setdefault(asignado.especialista_id, []).append((actividad, horas))
    interesan = {id(a) for a in entre}
    cruces = []
    for especialista, propias in por_persona.items():
        for (a, horas_a), (b, horas_b) in combinations(propias, 2):
            if interesan and id(a) not in interesan and id(b) not in interesan:
                continue
            if a.fecha_inicio is None or b.fecha_inicio is None:
                continue
            dia = max(a.fecha_inicio, b.fecha_inicio)
            ultimo = min(a.fecha_fin or a.fecha_inicio, b.fecha_fin or b.fecha_inicio)
            if dia <= ultimo and _se_cruzan(horas_a, horas_b):
                nombre = next(x.nombre for x in a.asignados if x.especialista_id == especialista)
                cruces.append(
                    Cruce(
                        especialista_id=especialista,
                        nombre=nombre,
                        fecha=dia,
                        actividades=[
                            ActividadEnCruce(id=x.id or None, titulo=x.titulo, horario=x.horario or "") for x in (a, b)
                        ],
                    )
                )
    return sorted(cruces, key=lambda c: (c.fecha, c.nombre or "", c.especialista_id))
