from enum import StrEnum
from typing import Literal
from uuid import UUID

from agebatp.consulta import Modelo


class Rol(StrEnum):
    ADMIN = "admin"
    JEFATURA = "jefatura"
    PERSONAL = "personal"
    DIRECTOR = "director"


type TipoInstitucion = Literal["CEBA", "CETPRO"]


class Persona(Modelo):
    id: UUID
    correo: str
    nombre: str
    rol: Rol
    activo: bool = True
    uid_firebase: str | None = None
    especialista_id: int | None = None
    institucion_tipo: TipoInstitucion | None = None
    institucion_id: str | None = None
