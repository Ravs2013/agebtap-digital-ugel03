"""Forma común de las respuestas: de dónde sale el dato, de cuándo es y si hay más."""

from collections.abc import Sequence
from datetime import datetime
from typing import Annotated, Any, Self

from pydantic import BaseModel, ConfigDict, Field

LIMITE_MAXIMO = 100


class Modelo(BaseModel):
    model_config = ConfigDict(frozen=True)


class Fuente(Modelo):
    """Origen verificable del dato."""

    sistema: str
    origen: Annotated[str, Field(description="Tabla o colección consultada")]
    actualizado_en: Annotated[datetime | None, Field(description="Fecha del dato más reciente incluido")] = None


class Pagina[T](Modelo):
    """Parte de un resultado. `total` cuenta todo lo que cumple los filtros, no solo lo devuelto."""

    total: int
    desde: int
    siguiente: Annotated[int | None, Field(description="Valor de `desde` para pedir más; vacío si no hay más")]
    elementos: list[T]

    @classmethod
    def crear(cls, elementos: list[T], total: int, desde: int) -> Self:
        fin = desde + len(elementos)
        return cls(total=total, desde=desde, siguiente=fin if elementos and fin < total else None, elementos=elementos)

    @classmethod
    def cortar(cls, todos: Sequence[T], desde: int, limite: int) -> Self:
        return cls.crear(list(todos[desde : desde + limite]), len(todos), desde)


def mas_reciente(documentos: Sequence[dict[str, Any]], *campos: str) -> datetime | None:
    fechas = [d[campo] for d in documentos for campo in campos if isinstance(d.get(campo), datetime)]
    return max(fechas, default=None)
