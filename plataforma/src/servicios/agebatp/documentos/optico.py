"""Lectura de páginas escaneadas en el propio servidor, con Tesseract. No envía nada a un servicio externo."""

import asyncio
import base64
import io
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Final

import pypdfium2

from agebatp.documentos.extraccion import ArchivoNoAdmitido, Bloque, bloques_de_lineas

_PUNTOS: Final = 72
_RESOLUCION: Final = 200  # puntos por pulgada: con menos, Tesseract confunde letras; con más, solo tarda
_LADO_MAXIMO: Final = 3_500
_LADO_PARA_MODELO: Final = 1_600
_SEGUNDOS: Final = 120
_PDFIUM: Final = threading.Lock()
_TURNO = asyncio.Semaphore(1)  # una página a la vez: el servidor se comparte con otros sistemas


def _imagen(pagina: pypdfium2.PdfPage, escala: float, lado: int) -> bytes:
    """JPEG de la página, sin pasar de `lado` aunque el PDF declare un tamaño enorme."""
    escala = min(escala, lado / max(*pagina.get_size(), 1))
    salida = io.BytesIO()
    pagina.render(scale=escala).to_pil().convert("RGB").save(salida, "JPEG", quality=85)
    return salida.getvalue()


@contextmanager
def _abrir(pdf: bytes) -> Iterator[pypdfium2.PdfDocument]:
    """PDFium no admite dos hilos a la vez, ni con documentos distintos."""
    with _PDFIUM:
        documento = pypdfium2.PdfDocument(pdf)
        try:
            yield documento
        finally:
            documento.close()


def _total(pdf: bytes) -> int:
    with _abrir(pdf) as documento:
        return len(documento)


def _pagina(pdf: bytes, indice: int, lado: int) -> bytes:
    with _abrir(pdf) as documento:
        return _imagen(documento[indice], _RESOLUCION / _PUNTOS, lado)


def paginas_en_imagen(pdf: bytes, maximo: int) -> list[str]:
    """Cada página como imagen, en la forma en que la reciben los modelos."""
    if (total := _total(pdf)) > maximo:
        raise ArchivoNoAdmitido(f"La ficha tiene {total} páginas; el máximo es {maximo}.")
    imagenes = (_pagina(pdf, i, _LADO_PARA_MODELO) for i in range(total))
    return [f"data:image/jpeg;base64,{base64.b64encode(i).decode()}" for i in imagenes]


class LectorTesseract:
    """Cumple `LectorOptico`."""

    async def leer(self, pdf: bytes) -> list[Bloque]:
        bloques: list[Bloque] = []
        async with _TURNO:
            for indice in range(await asyncio.to_thread(_total, pdf)):  # de a una, para no juntarlas en memoria
                imagen = await asyncio.to_thread(_pagina, pdf, indice, _LADO_MAXIMO)
                bloques += bloques_de_lineas((await self._reconocer(imagen)).splitlines(), indice + 1)
        return bloques

    async def _reconocer(self, imagen: bytes) -> str:
        proceso = await asyncio.create_subprocess_exec(
            *("tesseract", "stdin", "stdout", "-l", "spa", "--dpi", str(_RESOLUCION)),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            salida, error = await asyncio.wait_for(proceso.communicate(imagen), _SEGUNDOS)
        finally:
            if proceso.returncode is None:
                proceso.kill()
                await proceso.wait()
        if proceso.returncode:
            raise RuntimeError(f"Tesseract falló: {error.decode(errors='replace')[:200]}")
        return salida.decode(errors="replace")
