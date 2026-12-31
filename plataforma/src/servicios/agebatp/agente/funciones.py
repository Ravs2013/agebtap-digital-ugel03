"""Describe las herramientas del catálogo al modelo y valida los argumentos que este escribe."""

from collections.abc import Iterable, Mapping
from functools import lru_cache
from typing import Any, Final

from google.genai import types
from pydantic import BaseModel, ConfigDict, ValidationError, create_model

from agebatp.errores import ErrorNegocio
from agebatp.herramientas.catalogo import Herramienta

# Lo que Gemini entiende de un esquema. El resto de los límites los comprueba Pydantic al recibir los argumentos.
_ADMITIDAS: Final = frozenset(
    {"type", "description", "enum", "properties", "required", "items", "anyOf", "format", "minimum", "maximum"}
)


@lru_cache(maxsize=128)
def argumentos_de(herramienta: Herramienta) -> type[BaseModel]:
    campos: dict[str, Any] = {
        p.name: (p.annotation, ... if p.default is p.empty else p.default)
        for p in herramienta.firma.parameters.values()
    }
    return create_model(f"Argumentos_{herramienta.nombre}", __config__=ConfigDict(extra="forbid"), **campos)


def simplificar(esquema: Any, definiciones: Mapping[str, Any]) -> Any:
    """Resuelve las referencias y quita lo que el modelo no admite."""
    if isinstance(esquema, list):
        return [simplificar(e, definiciones) for e in esquema]
    if not isinstance(esquema, dict):
        return esquema
    if referencia := esquema.get("$ref"):
        destino = definiciones[str(referencia).rsplit("/", 1)[-1]]
        propias = {c: v for c, v in esquema.items() if c != "$ref"}
        return simplificar({**destino, **propias}, definiciones)
    limpio: dict[str, Any] = {}
    for clave, valor in esquema.items():
        if clave == "properties":
            limpio[clave] = {nombre: simplificar(e, definiciones) for nombre, e in valor.items()}
        elif clave == "const":
            limpio["enum"] = [valor]
        elif clave in _ADMITIDAS:
            limpio[clave] = simplificar(valor, definiciones)
    # «Texto o vacío» es un campo opcional: basta con no exigirlo.
    opciones = limpio.get("anyOf")
    if opciones and len(utiles := [o for o in opciones if o.get("type") != "null"]) < len(opciones):
        del limpio["anyOf"]
        limpio = {**(utiles[0] if len(utiles) == 1 else {"anyOf": utiles}), **limpio}
    return limpio


def declarar(herramientas: Iterable[Herramienta]) -> list[types.FunctionDeclaration]:
    declaraciones = []
    for herramienta in herramientas:
        esquema = argumentos_de(herramienta).model_json_schema()
        declaraciones.append(
            types.FunctionDeclaration(
                name=herramienta.nombre,
                description=herramienta.descripcion,
                parameters_json_schema=simplificar(esquema, esquema.get("$defs", {})),
            )
        )
    return declaraciones


def leer_argumentos(herramienta: Herramienta, escritos: Mapping[str, Any]) -> dict[str, Any]:
    modelo = argumentos_de(herramienta)
    try:
        validos = modelo.model_validate(dict(escritos))
    except ValidationError as error:
        fallas = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'argumentos'}: {e['msg']}" for e in error.errors()[:5])
        raise ErrorNegocio(f"Argumentos no válidos. {fallas}") from error
    return {campo: getattr(validos, campo) for campo in modelo.model_fields}


def resultado_a_json(resultado: Any) -> dict[str, Any]:
    """Los campos vacíos se omiten: ocupan espacio y no dicen nada."""
    if isinstance(resultado, BaseModel):
        return resultado.model_dump(mode="json", exclude_none=True)
    return {"resultado": resultado}
