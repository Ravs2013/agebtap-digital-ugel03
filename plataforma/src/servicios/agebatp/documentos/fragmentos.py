"""Divide un documento en fragmentos que se entienden solos: por sección, con su página y sin partir frases."""

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Final

from agebatp.documentos.extraccion import Bloque
from agebatp.privacidad import ocultar_dni_sueltos

TAMANO: Final = 1_800
_SOLAPE: Final = 200
_FRASE: Final = re.compile(r"(?<=[.;:?!])\s+")
_MAYOR: Final = re.compile(r"^(T[IÍ]TULO|CAP[IÍ]TULO|SECCI[OÓ]N|ANEXO|[IVX]{1,5}[.)]|\d{1,2}[.)])", re.IGNORECASE)


@dataclass(frozen=True)
class Fragmento:
    seccion: str | None
    texto: str
    pagina_inicio: int | None
    pagina_fin: int | None


@dataclass(frozen=True)
class _Pieza:
    texto: str
    pagina: int | None


def _partir_texto(texto: str) -> Iterator[str]:
    """Por frases y, si una sola frase no cabe, por palabras."""
    actual = ""
    for frase in _FRASE.split(texto):
        if actual and len(actual) + len(frase) + 1 > TAMANO:
            yield actual
            actual = ""
        resto = frase
        while len(resto) > TAMANO:
            corte = resto.rfind(" ", 1, TAMANO)
            corte = corte if corte > 0 else TAMANO
            yield resto[:corte]
            resto = resto[corte:].strip()
        actual = f"{actual} {resto}".strip()
    if actual:
        yield actual


def _partir_tabla(texto: str) -> Iterator[str]:
    """Por filas, repitiendo la primera para que cada parte conserve los nombres de las columnas."""
    cabecera, *filas = texto.split("\n")
    if len(texto) <= TAMANO or not filas or len(cabecera) > TAMANO // 2:
        yield from [texto] if len(texto) <= TAMANO else _partir_texto(texto.replace("\n", "; "))
        return
    actual = cabecera
    for fila in filas:
        for parte in [fila] if len(cabecera) + len(fila) < TAMANO else _partir_texto(fila):
            if actual != cabecera and len(actual) + len(parte) + 1 > TAMANO:
                yield actual
                actual = cabecera
            actual = f"{actual}\n{parte}"
    yield actual


def _cola(texto: str) -> str:
    """Última frase de un fragmento, si es corta, para dar contexto al siguiente."""
    frase = _FRASE.split(texto)[-1]
    return frase if len(frase) <= _SOLAPE else ""


def _secciones(bloques: Sequence[Bloque]) -> Iterator[tuple[str | None, list[Bloque]]]:
    mayor: str | None = None
    menor: str | None = None
    grupo: list[Bloque] = []

    def nombre() -> str | None:
        return " > ".join(p for p in (mayor, menor) if p) or None

    titulos_seguidos = False
    for bloque in bloques:
        if bloque.tipo != "titulo":
            grupo.append(bloque)
            titulos_seguidos = False
            continue
        if grupo:
            yield nombre(), grupo
            grupo = []
        if _MAYOR.match(bloque.texto) or mayor is None:
            mayor, menor = bloque.texto, None
        elif titulos_seguidos and menor:
            menor = f"{menor}. {bloque.texto}"
        else:
            menor = bloque.texto
        titulos_seguidos = True
    if grupo or titulos_seguidos:
        yield nombre(), grupo


def fragmentar(bloques: Sequence[Bloque]) -> list[Fragmento]:
    fragmentos: list[Fragmento] = []
    for seccion, contenido in _secciones(bloques):
        titulo = ocultar_dni_sueltos(seccion)[:300] if seccion else None
        piezas = [
            _Pieza(parte, bloque.pagina)
            for bloque in contenido
            for parte in (_partir_tabla(bloque.texto) if bloque.tipo == "tabla" else _partir_texto(bloque.texto))
        ] or [_Pieza(seccion or "", None)]
        actual: list[_Pieza] = []

        def cerrar(actual: list[_Pieza], titulo: str | None = titulo) -> None:
            paginas = [p.pagina for p in actual if p.pagina is not None]
            fragmentos.append(
                Fragmento(
                    seccion=titulo,
                    texto=ocultar_dni_sueltos("\n".join(p.texto for p in actual)),
                    pagina_inicio=min(paginas, default=None),
                    pagina_fin=max(paginas, default=None),
                )
            )

        for pieza in piezas:
            if actual and sum(len(p.texto) + 1 for p in actual) + len(pieza.texto) > TAMANO:
                cerrar(actual)
                cola = _cola(actual[-1].texto)
                actual = [_Pieza(cola, actual[-1].pagina)] if cola else []
            actual.append(pieza)
        cerrar(actual)
    return [f for f in fragmentos if any(c.isalnum() for c in f.texto)]
