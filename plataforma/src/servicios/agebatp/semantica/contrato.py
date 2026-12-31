"""Contrato de un concepto: qué significa, de dónde sale y cómo se calcula."""

import hashlib
import json
import re
from collections.abc import Mapping
from importlib.resources import files
from typing import Annotated, Any, Final, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

type Identificador = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{2,59}$")]
type Calculo = Literal["conteo", "porcentaje", "promedio", "suma"]

_REFERENCIA: Final = re.compile(r"\{\{\s*([a-z0-9_]+)\s*\}\}")
_PARAMETRO: Final = re.compile(r"(?<![:\w]):([a-z_]+)\b")
_DEL_PERIODO: Final = frozenset({"inicio", "fin"})


class _Estricto(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)


class Validacion(_Estricto):
    """Condición que todo registro debe cumplir para que el valor sea confiable."""

    id: Identificador
    descripcion: str
    regla: str


class Dimension(_Estricto):
    """Forma de desglosar o filtrar el concepto."""

    expresion: str
    multiple: bool = False


class Contrato(_Estricto):
    id: Identificador
    version: Annotated[int, Field(ge=1)]
    nombre: str
    area: str
    definicion: str
    unidad: str
    sinonimos: list[str] = []
    base_legal: str | None = None
    conflicto: Annotated[str | None, Field(description="Versiones distintas que este contrato reemplaza")] = None
    por_decidir: Annotated[str | None, Field(description="Lo que debe confirmar quien aprueba")] = None

    fuente: str
    otras_fuentes: list[str] = []
    calculo: Calculo
    poblacion: Annotated[str, Field(description="Registros que se evalúan")] = "true"
    regla: Annotated[str, Field(description="Registros que cumplen el concepto")] = "true"
    valor: Annotated[str | None, Field(description="Número que se suma o promedia")] = None
    parametros: dict[Identificador, int] = {}
    periodo: Annotated[str | None, Field(description="Fecha que ubica cada registro en un periodo")] = None
    dimensiones: dict[Identificador, Dimension] = {}
    validaciones: list[Validacion] = []
    antiguedad_maxima_horas: Annotated[int, Field(ge=1)] = 24

    @model_validator(mode="after")
    def _coherente(self) -> Self:
        if (self.valor is not None) != (self.calculo in {"promedio", "suma"}):
            raise ValueError("`valor` es obligatorio en un promedio o una suma, y no va en los demás cálculos")
        if self.fuente in self.otras_fuentes:
            raise ValueError("La fuente principal no se repite en `otras_fuentes`")
        if len({v.id for v in self.validaciones}) != len(self.validaciones):
            raise ValueError("Hay validaciones con el mismo id")
        usados = {p for texto in self.expresiones() for p in _PARAMETRO.findall(texto)}
        if usados - _DEL_PERIODO != set(self.parametros):
            raise ValueError("Los parámetros declarados y los que usan las reglas no coinciden")
        return self

    def expresiones(self) -> list[str]:
        return [
            self.poblacion,
            self.regla,
            *filter(None, (self.valor, self.periodo)),
            *(d.expresion for d in self.dimensiones.values()),
            *(v.regla for v in self.validaciones),
        ]

    @property
    def depende_de(self) -> list[str]:
        return sorted({c for texto in self.expresiones() for c in _REFERENCIA.findall(texto)})

    @property
    def fuentes(self) -> list[str]:
        return [self.fuente, *self.otras_fuentes]

    @property
    def huella(self) -> str:
        contenido = json.dumps(self.model_dump(mode="json"), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(contenido.encode()).hexdigest()


def a_sql(texto: str, contrato: Contrato, catalogo: Mapping[str, Contrato], camino: tuple[str, ...] = ()) -> str:
    """Reemplaza los parámetros por su valor y cada referencia a otro concepto por la regla de ese concepto."""

    def parametro(encontrado: re.Match[str]) -> str:
        nombre = encontrado.group(1)
        return f"%({nombre})s::date" if nombre in _DEL_PERIODO else str(contrato.parametros[nombre])

    def referencia(encontrado: re.Match[str]) -> str:
        otro = catalogo.get(encontrado.group(1))
        if otro is None:
            raise ValueError(f"{contrato.id} depende de {encontrado.group(1)}, que no existe")
        if otro.id in (*camino, contrato.id):
            raise ValueError(f"{contrato.id} y {otro.id} dependen uno del otro")
        if not set(otro.fuentes) <= set(contrato.fuentes) or otro.fuente != contrato.fuente:
            raise ValueError(f"{contrato.id} no declara las fuentes de {otro.id}")
        return f"({a_sql(otro.regla, otro, catalogo, (*camino, contrato.id))})"

    return _REFERENCIA.sub(referencia, _PARAMETRO.sub(parametro, texto.replace("%", "%%")))


def leer_contratos() -> dict[str, Contrato]:
    """Contratos del repositorio. El nombre del archivo es el id del concepto."""
    contratos: dict[str, Contrato] = {}
    carpeta = files("agebatp.semantica") / "contratos"
    for archivo in sorted(carpeta.iterdir(), key=lambda a: a.name):
        if not archivo.name.endswith(".yaml"):
            continue
        datos: dict[str, Any] = yaml.safe_load(archivo.read_text(encoding="utf-8"))
        contrato = Contrato.model_validate(datos)
        if archivo.name != f"{contrato.id}.yaml":
            raise ValueError(f"{archivo.name} debería llamarse {contrato.id}.yaml")
        contratos[contrato.id] = contrato
    return contratos
