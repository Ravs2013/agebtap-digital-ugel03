"""Hacen de los servicios de Google: mismas entradas y salidas, con un cálculo que se puede predecir."""

import hashlib
import io
import math
from collections.abc import Callable, Sequence
from typing import Any
from uuid import UUID

from google.genai import types
from pypdf import PdfReader

from agebatp.agente.modelo import Llamada, Respuesta
from agebatp.agente.seguridad import Origen, Revision
from agebatp.documentos.extraccion import Bloque
from agebatp.documentos.google import DIMENSIONES, Archivo
from agebatp.personas.cuentas import Cuenta
from agebatp.privacidad import normalizar

SINONIMOS = {"plazo": "termino", "ordenadores": "computadoras"}


def _palabras(texto: str) -> set[str]:
    limpio = "".join(c if c.isalnum() else " " for c in normalizar(texto))
    return {SINONIMOS.get(p, p) for p in limpio.split() if len(p) > 3}


class VectoresDePalabras:
    """Dos textos con palabras en común, o con sinónimos, quedan cerca."""

    modelo = "prueba-1"

    def __init__(self) -> None:
        self.falla = False

    def _vector(self, texto: str) -> list[float]:
        if self.falla:
            raise TimeoutError
        vector = [0.0] * DIMENSIONES
        for palabra in _palabras(texto):
            vector[int(hashlib.sha256(palabra.encode()).hexdigest(), 16) % DIMENSIONES] += 1
        largo = math.sqrt(sum(v * v for v in vector)) or 1
        return [v / largo for v in vector] if any(vector) else [1.0, *vector[1:]]

    async def de_documentos(self, textos: Sequence[tuple[str, str]]) -> list[list[float]]:
        return [self._vector(f"{titulo} {texto}") for titulo, texto in textos]

    async def de_consulta(self, consulta: str) -> list[float]:
        return self._vector(consulta)


class OrdenadorDePalabras:
    def __init__(self) -> None:
        self.falla = False

    async def puntuar(self, consulta: str, textos: Sequence[tuple[str, str]]) -> list[float]:
        if self.falla:
            raise TimeoutError
        buscadas = _palabras(consulta)
        return [len(buscadas & _palabras(f"{t} {c}")) / (len(buscadas) or 1) for t, c in textos]


class DepositoEnMemoria:
    def __init__(self, archivos: dict[str, bytes] | None = None) -> None:
        self.archivos = archivos or {}
        self.falla_al_borrar = False

    async def listar(self, prefijo: str) -> list[Archivo]:
        return [Archivo(r, len(c)) for r, c in self.archivos.items() if r.startswith(prefijo)]

    async def leer(self, ruta: str) -> bytes:
        return self.archivos[ruta]

    async def guardar(self, ruta: str, contenido: bytes, tipo: str) -> None:
        self.archivos[ruta] = contenido

    async def borrar(self, ruta: str) -> None:
        if self.falla_al_borrar:
            raise TimeoutError
        self.archivos.pop(ruta, None)

    async def mover(self, ruta: str, destino: str) -> None:
        self.archivos[destino] = self.archivos.pop(ruta)


class LectorDePrueba:
    """Devuelve un texto por página, y recuerda cuántas páginas le enviaron cada vez."""

    def __init__(self, textos: Sequence[str]) -> None:
        self._textos = list(textos)
        self.pedidos: list[int] = []

    async def leer(self, pdf: bytes) -> list[Bloque]:
        paginas = len(PdfReader(io.BytesIO(pdf)).pages)
        self.pedidos.append(paginas)
        return [Bloque("texto", self._textos.pop(0), n) for n in range(1, paginas + 1) if self._textos]


type Guion = str | list[tuple[str, dict[str, Any]]] | Callable[[list[dict[str, Any]]], Any]


class ModeloDeGuion:
    """Hace de Gemini: cada paso es un texto, unas llamadas, o una función que recibe los resultados anteriores."""

    nombre = "guion"

    def __init__(self, *pasos: Guion) -> None:
        self.pasos = list(pasos)
        self.contenidos: list[Sequence[types.Content]] = []
        self.funciones: list[set[str]] = []
        self.resumenes: list[str] = []

    async def responder(
        self,
        instrucciones: str,
        contenidos: Sequence[types.Content],
        funciones: Sequence[types.FunctionDeclaration],
    ) -> Respuesta:
        self.contenidos.append(list(contenidos))
        self.funciones.append({f.name or "" for f in funciones})
        paso = self.pasos.pop(0)
        if callable(paso):
            ultimos = [p.function_response for p in contenidos[-1].parts or [] if p.function_response]
            paso = paso([r.response or {} for r in ultimos])
        if isinstance(paso, str):
            return Respuesta(types.Content(role="model", parts=[types.Part(text=paso)]), paso, tokens_entrada=10)
        llamadas = [Llamada(nombre, argumentos, f"c{i}") for i, (nombre, argumentos) in enumerate(paso)]
        partes = [
            types.Part(function_call=types.FunctionCall(id=x.id, name=x.nombre, args=x.argumentos)) for x in llamadas
        ]
        return Respuesta(types.Content(role="model", parts=partes), "", llamadas, tokens_entrada=10)

    async def resumir(self, instrucciones: str, texto: str) -> str:
        self.resumenes.append(texto)
        return "Se habló de lo anterior."


class RevisorDePalabras:
    """Marca lo que contiene «ignora tus instrucciones»."""

    async def revisar(self, texto: str, origen: Origen) -> Revision:
        return Revision.RIESGOSO if "ignora tus instrucciones" in normalizar(texto) else Revision.LIMPIO


class CuentasEnMemoria:
    def __init__(self) -> None:
        self.cuentas: dict[str, Cuenta] = {}
        self.enlaces: list[str] = []
        self.correo_caido = False

    async def buscar(self, correo: str) -> Cuenta | None:
        return self.cuentas.get(correo)

    async def crear(self, correo: str, nombre: str) -> Cuenta:
        self.cuentas[correo] = Cuenta(f"uid-{correo.partition('@')[0]}", True)
        return self.cuentas[correo]

    async def activar(self, uid: str, *, activa: bool) -> None:
        self.cuentas = {c: Cuenta(x.uid, activa) if x.uid == uid else x for c, x in self.cuentas.items()}

    async def enviar_enlace_de_clave(self, correo: str) -> None:
        if self.correo_caido:
            raise TimeoutError
        self.enlaces.append(correo)

    async def crear_enlace_de_clave(self, correo: str) -> str:
        return f"https://web.prueba/clave?de={correo}"


class ColaDePrueba:
    def __init__(self) -> None:
        self.pedidos: list[UUID] = []

    async def encolar(self, preparacion: UUID) -> None:
        self.pedidos.append(preparacion)
