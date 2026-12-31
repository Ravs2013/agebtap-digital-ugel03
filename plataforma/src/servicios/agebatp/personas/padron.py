"""Alta de personas desde un padrón CSV revisado por la administración.

Los perfiles de la web se exportan solo como propuesta: nadie recibe acceso sin que una persona lo confirme.
"""

import csv
import json
import secrets
from pathlib import Path
from typing import Annotated, Literal, Self

from google.cloud import firestore
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from agebatp.datos.firestore import USUARIOS
from agebatp.datos.postgres import Conexion
from agebatp.personas.modelos import Rol
from agebatp.personas.repositorio import guardar_persona

_ROLES_CON_ACCESO = tuple(Rol)


def _vacio(valor: object) -> object:
    return None if isinstance(valor, str) and not valor.strip() else valor


type Opcional[T] = Annotated[T | None, BeforeValidator(_vacio)]


class FilaPadron(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    correo: Annotated[str, Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
    nombre: Annotated[str, Field(min_length=3)]
    rol: Rol
    activo: bool = True
    uid_firebase: Opcional[str] = None
    especialista_id: Opcional[int] = None
    institucion_tipo: Opcional[Literal["CEBA", "CETPRO"]] = None
    institucion_id: Opcional[str] = None

    @model_validator(mode="after")
    def _director_con_institucion(self) -> Self:
        if self.rol is Rol.DIRECTOR and not (self.institucion_tipo and self.institucion_id):
            raise ValueError("Un director necesita institucion_tipo e institucion_id")
        return self


async def exportar_propuesta(cliente: firestore.AsyncClient, destino: Path) -> int:
    """Escribe los perfiles internos de Firestore como inactivos: nadie entra sin que alguien lo active."""
    filas: list[dict[str, object]] = []
    async for documento in (
        cliente.collection(USUARIOS)
        .where(filter=firestore.FieldFilter("rol", "in", [str(rol) for rol in _ROLES_CON_ACCESO]))
        .stream()
    ):
        datos = documento.to_dict() or {}
        filas.append(
            {
                "correo": str(datos.get("email") or "").strip().lower(),
                "nombre": datos.get("nombre") or datos.get("nombreCompleto") or "",
                "rol": datos.get("rol"),
                "activo": "false",
                "uid_firebase": documento.id,
                "especialista_id": datos.get("staffId") or "",
                "institucion_tipo": datos.get("institucionTipo") or "",
                "institucion_id": datos.get("institucionId") or "",
            }
        )
    filas.sort(key=lambda fila: (str(fila["rol"]), str(fila["correo"])))
    with destino.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=list(FilaPadron.model_fields))
        escritor.writeheader()
        escritor.writerows(filas)
    return len(filas)


def leer_padron(origen: Path) -> list[FilaPadron]:
    with origen.open(encoding="utf-8-sig", newline="") as archivo:
        filas = [FilaPadron.model_validate(fila) for fila in csv.DictReader(archivo)]
    correos = [fila.correo.lower() for fila in filas]
    if repetidos := sorted({correo for correo in correos if correos.count(correo) > 1}):
        raise ValueError(f"Correos repetidos en el padrón: {', '.join(repetidos)}")
    return filas


def generar_cuentas(filas: list[FilaPadron], cuentas: Path, claves: Path) -> int:
    """Prepara las cuentas de las personas activas para importarlas en Keycloak.

    La clave sirve para un solo ingreso: Keycloak obliga a cambiarla y a configurar el segundo factor. El correo
    se marca como verificado porque la administración ya confirmó de quién es.
    """
    activas = [fila for fila in filas if fila.activo]
    temporales = {fila.correo.lower(): secrets.token_urlsafe(12) for fila in activas}
    usuarios = [
        {
            "username": fila.correo.lower(),
            "email": fila.correo.lower(),
            "emailVerified": True,
            "firstName": fila.nombre,
            "enabled": True,
            "realmRoles": ["default-roles-agebatp"],  # la importación no lo asigna, y sin él no se renueva la sesión
            "credentials": [{"type": "password", "value": temporales[fila.correo.lower()]}],
            "requiredActions": ["UPDATE_PASSWORD"],
        }
        for fila in activas
    ]
    for archivo in (cuentas, claves):
        archivo.touch(mode=0o600, exist_ok=False)
    cuentas.write_text(json.dumps({"users": usuarios}, ensure_ascii=False, indent=2), encoding="utf-8")
    with claves.open("w", encoding="utf-8", newline="") as archivo_claves:
        csv.writer(archivo_claves).writerows([("correo", "clave_temporal"), *temporales.items()])
    return len(activas)


async def aplicar_padron(conexion: Conexion, filas: list[FilaPadron]) -> int:
    """Todo o nada. Quien no aparece en el archivo conserva su acceso anterior."""
    async with conexion.transaction():
        for fila in filas:
            await guardar_persona(conexion, fila.model_dump(mode="json"))
    return len(filas)
