"""Matriz de permisos. Lo que no está escrito aquí está prohibido."""

from enum import StrEnum

from agebatp.errores import PermisoDenegado
from agebatp.personas.modelos import Persona, Rol


class Permiso(StrEnum):
    ACTIVIDADES_LEER = "leer actividades"
    ACTIVIDADES_ESCRIBIR = "crear y editar actividades"
    ACTIVIDADES_ELIMINAR_TODAS = "eliminar actividades de otras personas"
    EXPEDIENTES_LEER = "leer expedientes"
    EXPEDIENTES_SEGUIR = "dar seguimiento a expedientes"
    INSTITUCIONES_LEER = "leer el directorio"
    INSTITUCIONES_ESCRIBIR = "editar el directorio"
    MONITOREO_LEER = "leer fichas de monitoreo e informes"
    INFORMES_ELIMINAR_TODOS = "eliminar informes de otras personas"
    PRODUCCION_LEER = "leer la producción semanal"
    PERSONAL_LEER = "leer el equipo y su carga"
    PAPELERA_RESTAURAR_TODO = "restaurar lo que eliminaron otras personas"
    AUDITORIA_LEER = "leer la auditoría"
    CONCEPTOS_LEER = "consultar indicadores y sus definiciones"
    CONCEPTOS_APROBAR = "aprobar definiciones oficiales"
    RECLAMOS_LEER = "ver todos los reclamos"
    RECLAMOS_ATENDER = "ver y responder los reclamos a su cargo"
    CONCURSOS_LEER = "ver el avance y los resultados de los concursos"
    DOCUMENTOS_LEER = "buscar en los documentos"
    RECLAMOS_ASIGNAR = "asignar reclamos"
    INFORMES_PREPARAR = "preparar informes de monitoreo"
    PERSONAL_GESTIONAR = "dar de alta y de baja al personal"


_PERSONAL = frozenset(
    {
        Permiso.ACTIVIDADES_LEER,
        Permiso.ACTIVIDADES_ESCRIBIR,
        Permiso.EXPEDIENTES_LEER,
        Permiso.EXPEDIENTES_SEGUIR,
        Permiso.INSTITUCIONES_LEER,
        Permiso.MONITOREO_LEER,
        Permiso.PRODUCCION_LEER,
        Permiso.PERSONAL_LEER,
        Permiso.CONCEPTOS_LEER,
        Permiso.DOCUMENTOS_LEER,
        Permiso.INFORMES_PREPARAR,
        Permiso.RECLAMOS_ATENDER,
        Permiso.CONCURSOS_LEER,
    }
)
_JEFATURA = _PERSONAL | {
    Permiso.ACTIVIDADES_ELIMINAR_TODAS,
    Permiso.INSTITUCIONES_ESCRIBIR,
    Permiso.INFORMES_ELIMINAR_TODOS,
    Permiso.PAPELERA_RESTAURAR_TODO,
    Permiso.AUDITORIA_LEER,
    Permiso.CONCEPTOS_APROBAR,
    Permiso.RECLAMOS_LEER,
}

# La dirección de una institución ve y edita solo la suya (ver `exigir_institucion`), y busca solo en los documentos
# abiertos a todos.
_DIRECTOR = frozenset({Permiso.INSTITUCIONES_LEER, Permiso.INSTITUCIONES_ESCRIBIR, Permiso.DOCUMENTOS_LEER})

MATRIZ: dict[Rol, frozenset[Permiso]] = {
    Rol.ADMIN: frozenset(Permiso),
    Rol.JEFATURA: _JEFATURA,
    Rol.PERSONAL: _PERSONAL,
    Rol.DIRECTOR: _DIRECTOR,
}


def puede(persona: Persona, permiso: Permiso) -> bool:
    return persona.activo and permiso in MATRIZ[persona.rol]


def exigir(persona: Persona, permiso: Permiso) -> None:
    if not puede(persona, permiso):
        raise PermisoDenegado(f"Tu rol ({persona.rol}) no permite {permiso}.")


def exigir_institucion(persona: Persona, permiso: Permiso, tipo: str, identificador: str) -> None:
    """La dirección solo alcanza a su propia institución."""
    exigir(persona, permiso)
    if persona.rol is Rol.DIRECTOR and (persona.institucion_tipo, persona.institucion_id) != (tipo, identificador):
        raise PermisoDenegado("Solo puedes consultar y editar los datos de tu institución.")
