"""Caché breve en memoria. Solo acelera: el sistema da el mismo resultado sin ella."""

import asyncio
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Hashable


class CacheBreve[Clave: Hashable, Valor]:
    """Guarda cada valor unos segundos y evita cargarlo dos veces a la vez."""

    def __init__(self, segundos: float, maximo: int = 1_000) -> None:
        self._segundos = segundos
        self._maximo = maximo
        self._valores: OrderedDict[Clave, tuple[float, Valor]] = OrderedDict()
        self._candados: dict[Clave, asyncio.Lock] = {}

    def _vigente(self, clave: Clave) -> tuple[bool, Valor | None]:
        guardado = self._valores.get(clave)
        if guardado is not None and guardado[0] > time.monotonic():
            return True, guardado[1]
        return False, None

    async def obtener(self, clave: Clave, cargar: Callable[[], Awaitable[Valor]]) -> Valor:
        hay, valor = self._vigente(clave)
        if hay:
            return valor  # type: ignore[return-value]
        candado = self._candados.setdefault(clave, asyncio.Lock())
        try:
            async with candado:
                hay, valor = self._vigente(clave)
                if hay:
                    return valor  # type: ignore[return-value]
                nuevo = await cargar()
                self._valores[clave] = (time.monotonic() + self._segundos, nuevo)
                self._valores.move_to_end(clave)
                while len(self._valores) > self._maximo:
                    self._valores.popitem(last=False)
                return nuevo
        finally:
            if not candado.locked():
                self._candados.pop(clave, None)

    def olvidar(self, clave: Clave) -> None:
        self._valores.pop(clave, None)

    def vaciar(self) -> None:
        self._valores.clear()
