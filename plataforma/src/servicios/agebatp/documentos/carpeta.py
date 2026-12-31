"""Depósito de archivos en una carpeta del servidor, con las mismas operaciones que el de Cloud Storage."""

import asyncio
import os
from pathlib import Path
from typing import Final
from uuid import uuid4

from agebatp.documentos.google import Archivo

_INCOMPLETO: Final = ".incompleto-"


class DepositoLocal:
    def __init__(self, raiz: Path) -> None:
        self._raiz = raiz.resolve()

    def _ubicar(self, ruta: str) -> Path:
        destino = (self._raiz / ruta).resolve()
        if destino == self._raiz or not destino.is_relative_to(self._raiz):
            raise ValueError("La ruta sale del depósito")
        return destino

    async def listar(self, prefijo: str) -> list[Archivo]:
        def listar() -> list[Archivo]:
            base = self._ubicar(prefijo) if prefijo.strip("/") else self._raiz
            return [
                Archivo(a.relative_to(self._raiz).as_posix(), a.stat().st_size)
                for a in sorted(base.rglob("*"))
                if a.is_file() and not a.is_symlink() and not a.name.startswith(_INCOMPLETO)
            ]

        return await asyncio.to_thread(listar)

    async def leer(self, ruta: str) -> bytes:
        return await asyncio.to_thread(self._ubicar(ruta).read_bytes)

    async def guardar(self, ruta: str, contenido: bytes, tipo: str) -> None:
        def guardar() -> None:
            destino = self._ubicar(ruta)
            destino.parent.mkdir(parents=True, exist_ok=True)
            # Se escribe aparte y se cambia de nombre al final: nadie llega a leer un archivo a medias.
            parcial = destino.with_name(f"{_INCOMPLETO}{uuid4().hex}")
            try:
                with parcial.open("wb") as archivo:
                    archivo.write(contenido)
                    archivo.flush()
                    os.fsync(archivo.fileno())
                parcial.replace(destino)
            finally:
                parcial.unlink(missing_ok=True)

        await asyncio.to_thread(guardar)

    async def borrar(self, ruta: str) -> None:
        await asyncio.to_thread(self._ubicar(ruta).unlink, missing_ok=True)

    async def mover(self, ruta: str, destino: str) -> None:
        def mover() -> None:
            final = self._ubicar(destino)
            final.parent.mkdir(parents=True, exist_ok=True)
            self._ubicar(ruta).replace(final)

        await asyncio.to_thread(mover)
