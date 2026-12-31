"""Tipos de documento y quién puede leer cada uno."""

from typing import Final, Literal, get_args

from agebatp.personas.modelos import Persona, Rol

type TipoDocumento = Literal["norma", "guia", "informe", "oficio", "acta", "expediente", "otro"]
type Acceso = Literal["publico", "todos", "equipo", "jefatura"]

TIPOS: Final[tuple[str, ...]] = get_args(TipoDocumento.__value__)
ACCESOS: Final[tuple[str, ...]] = get_args(Acceso.__value__)

_POR_ROL: Final[dict[Rol, list[Acceso]]] = {
    Rol.ADMIN: ["publico", "todos", "equipo", "jefatura"],
    Rol.JEFATURA: ["publico", "todos", "equipo", "jefatura"],
    Rol.PERSONAL: ["publico", "todos", "equipo"],
    Rol.DIRECTOR: ["publico", "todos"],
}


PUBLICO: Final[list[Acceso]] = ["publico"]  # lo que puede leer quien no tiene cuenta


def accesos_de(persona: Persona) -> list[Acceso]:
    return _POR_ROL[persona.rol]
