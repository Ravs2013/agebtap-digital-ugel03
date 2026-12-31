"""Errores que una persona o un modelo pueden entender y corregir."""


class ErrorNegocio(Exception):
    """Falla esperada. Su mensaje se muestra tal cual a quien hizo la consulta."""


class NoEncontrado(ErrorNegocio):
    """El recurso no existe, o la persona no puede saber que existe."""


class PermisoDenegado(ErrorNegocio):
    """El rol de la persona no permite la operación."""


class Conflicto(ErrorNegocio):
    """La operación choca con el estado actual de los datos."""


class CuotaExcedida(ErrorNegocio):
    """La persona superó su límite de consultas por minuto."""
