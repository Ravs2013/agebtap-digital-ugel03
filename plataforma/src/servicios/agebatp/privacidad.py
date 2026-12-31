"""Protección de datos personales antes de que salgan hacia un modelo de IA."""

import re
import unicodedata
from typing import Any

_LIMITE_TEXTO = 4_000
_DNI_EN_TEXTO = re.compile(r"(\bD\.?\s?N\.?\s?I\.?\b\D{0,12})(\d{5})(\d{3})\b", re.IGNORECASE)
_CAMPO_PRIVADO = re.compile(r"password|clave|firma|dataurl|base64|token|personal(es)?$", re.IGNORECASE)
_CAMPO_INTERNO = re.compile(r"^_|uid$|^links?$|^link|url$", re.IGNORECASE)


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes ni espacios repetidos, para comparar y buscar."""
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")
    return " ".join(sin_tildes.lower().split())


_OCHO_CIFRAS = re.compile(r"(?<![\w./-])(\d{5})(\d{3})(?![\w/-]|\.\d)")
_FECHA_COMPACTA = re.compile(r"(19|20)\d{2}(0[1-9]|1[0-2])([0-2]\d|3[01])")


def ocultar_dni_sueltos(texto: str) -> str:
    """Oculta los DNI de un documento, aunque estén solos en una tabla. Una fecha como 20260512 se conserva."""

    def ocultar(encontrado: re.Match[str]) -> str:
        numero = encontrado.group(0)
        return numero if _FECHA_COMPACTA.fullmatch(numero) else f"*****{encontrado.group(2)}"

    return _OCHO_CIFRAS.sub(ocultar, _DNI_EN_TEXTO.sub(r"\1*****\3", texto))


def ocultar_dni(valor: object) -> str | None:
    digitos = str(valor or "").strip()
    if not digitos:
        return None
    return "*" * max(len(digitos) - 3, 0) + digitos[-3:]


def depurar(valor: Any, campo: str = "") -> Any:  # noqa: PLR0911
    """Copia un documento sin firmas, enlaces ni datos privados, y con los DNI ocultos.

    El DNI completo nunca sale por este medio: ninguna tarea del equipo con una IA lo necesita.
    """
    if isinstance(valor, dict):
        return {
            clave: limpio
            for clave, contenido in valor.items()
            if not _CAMPO_PRIVADO.search(str(clave)) and not _CAMPO_INTERNO.search(str(clave))
            if (limpio := depurar(contenido, str(clave))) not in (None, "", [], {})
        }
    if isinstance(valor, list | tuple):
        return [depurar(elemento, campo) for elemento in valor]
    if "dni" in campo.lower():
        return ocultar_dni(valor)
    if isinstance(valor, str):
        if valor.startswith("data:"):
            return None
        texto = _DNI_EN_TEXTO.sub(r"\1*****\3", valor)
        return texto if len(texto) <= _LIMITE_TEXTO else f"{texto[:_LIMITE_TEXTO]} [texto recortado]"
    if hasattr(valor, "isoformat"):
        return valor.isoformat()
    return valor if isinstance(valor, int | float | bool) else None
