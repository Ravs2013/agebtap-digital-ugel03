"""Herramientas del servidor. Importar un módulo registra las suyas en el catálogo."""

from agebatp.herramientas.catalogo import Catalogo

CATALOGO = Catalogo()

from agebatp.herramientas import cambios, conocimiento, consultas  # noqa: E402

__all__ = ["CATALOGO", "cambios", "conocimiento", "consultas"]
