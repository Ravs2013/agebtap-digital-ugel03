"""Modelos de Cloudflare Workers AI. Al acabarse el uso gratuito del día responden con un error: no cobran."""

import asyncio
import contextlib
import json
import math
import re
from collections.abc import Sequence
from typing import Any, Final
from uuid import uuid4

import httpx2
from google.genai import types
from pydantic import ValidationError

from agebatp.agente.modelo import SALIDA_MAXIMA, Llamada, Respuesta
from agebatp.configuracion import Configuracion
from agebatp.consulta import Modelo
from agebatp.documentos.google import DIMENSIONES
from agebatp.documentos.optico import paginas_en_imagen
from agebatp.errores import ErrorNegocio
from agebatp.monitoreo.fichas import Programa
from agebatp.monitoreo.informes.fichas import FichaLeida
from agebatp.monitoreo.informes.modelos_google import INTENTOS, LEER, IlegibleError, pedido_de_ficha

_API: Final = "https://api.cloudflare.com/client/v4/accounts"
_SIN_CUPO: Final = 3036
_REPETIR: Final = frozenset({408, 429, 500, 502, 503, 504})
_ESPERAS: Final = (1, 3, 8)
_POR_ENVIO: Final = 32
_LETRAS_POR_FRAGMENTO: Final = 1_500  # el modelo que ordena solo lee el comienzo de cada texto
_PAGINAS_DE_FICHA: Final = 8
_BLOQUE: Final = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$")


class CupoAgotado(ErrorNegocio):
    """Se terminó el uso gratuito del día. Repetir la petición no sirve hasta que se renueve."""

    def __init__(self) -> None:
        super().__init__("Se terminó el uso gratuito de IA por hoy. Se renueva a las 7 p. m., hora de Lima.")


class ClienteCloudflare:
    def __init__(self, configuracion: Configuracion, transporte: httpx2.AsyncBaseTransport | None = None) -> None:
        c = configuracion
        if not (c.cloudflare_cuenta and c.cloudflare_clave):
            raise ValueError("Faltan AGEBATP_CLOUDFLARE_CUENTA o AGEBATP_CLOUDFLARE_CLAVE")
        self._http = httpx2.AsyncClient(
            base_url=f"{_API}/{c.cloudflare_cuenta}/ai/",
            headers={"Authorization": f"Bearer {c.cloudflare_clave.get_secret_value()}"},
            timeout=90,
            transport=transporte,
        )

    async def pedir(self, ruta: str, cuerpo: dict[str, Any]) -> dict[str, Any]:
        for espera in (*_ESPERAS, None):
            try:
                respuesta = await self._http.post(ruta, json=cuerpo)
            except httpx2.TransportError:
                if espera is None:
                    raise
            else:
                if respuesta.is_success:
                    contenido: dict[str, Any] = respuesta.json()
                    return contenido
                if respuesta.status_code == 429 and _SIN_CUPO in _codigos(respuesta):
                    raise CupoAgotado
                if respuesta.status_code not in _REPETIR or espera is None:
                    # Sin el cuerpo: podría repetir lo que se envió, que tiene datos personales.
                    raise RuntimeError(f"Workers AI respondió {respuesta.status_code} {sorted(_codigos(respuesta))}")
            await asyncio.sleep(espera)
        raise AssertionError("inalcanzable")

    async def conversar(self, modelo: str, mensajes: list[dict[str, Any]], **opciones: Any) -> dict[str, Any]:
        return await self.pedir("v1/chat/completions", {"model": modelo, "messages": mensajes, **opciones})


def _codigos(respuesta: httpx2.Response) -> set[int]:
    try:
        cuerpo = respuesta.json()
        errores = (cuerpo.get("errors") or [cuerpo.get("error")]) if isinstance(cuerpo, dict) else []
        return {int(e["code"]) for e in errores if isinstance(e, dict) and str(e.get("code", "")).isdigit()}
    except ValueError:
        return set()


def _mensajes(instrucciones: str, contenidos: Sequence[types.Content]) -> list[dict[str, Any]]:
    """Pasa la conversación al formato de OpenAI, que es el que entiende Workers AI."""
    mensajes: list[dict[str, Any]] = [{"role": "system", "content": instrucciones}]
    for contenido in contenidos:
        partes = contenido.parts or []
        for parte in partes:
            if parte.function_response:
                r = parte.function_response
                mensajes.append(
                    {
                        "role": "tool",
                        "tool_call_id": r.id,
                        "name": r.name,
                        "content": json.dumps(r.response, ensure_ascii=False),
                    }
                )
        texto = "".join(p.text for p in partes if p.text and not p.thought)
        llamadas = [
            {
                "id": p.function_call.id,
                "type": "function",
                "function": {
                    "name": p.function_call.name,
                    "arguments": json.dumps(p.function_call.args or {}, ensure_ascii=False),
                },
            }
            for p in partes
            if p.function_call
        ]
        if llamadas:
            mensajes.append({"role": "assistant", "content": texto, "tool_calls": llamadas})
        elif texto:
            mensajes.append({"role": "assistant" if contenido.role == "model" else "user", "content": texto})
    return mensajes


def _argumentos(escritos: Any) -> dict[str, Any]:
    if isinstance(escritos, str):
        with contextlib.suppress(ValueError):
            escritos = json.loads(escritos or "{}")
    # Con un nombre que ninguna herramienta admite, el modelo recibe el error y corrige su llamada.
    return escritos if isinstance(escritos, dict) else {"argumentos_ilegibles": str(escritos)[:200]}


class ModeloCloudflare:
    """Cumple `ModeloConversacional`."""

    def __init__(self, configuracion: Configuracion, cliente: ClienteCloudflare | None = None) -> None:
        self.nombre = configuracion.cloudflare_modelo
        self._cliente = cliente or ClienteCloudflare(configuracion)

    async def responder(
        self,
        instrucciones: str,
        contenidos: Sequence[types.Content],
        funciones: Sequence[types.FunctionDeclaration],
    ) -> Respuesta:
        opciones: dict[str, Any] = {"max_completion_tokens": SALIDA_MAXIMA}
        if funciones:
            opciones["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": f.name,
                        "description": f.description,
                        "parameters": f.parameters_json_schema,
                    },
                }
                for f in funciones
            ]
        datos = await self._cliente.conversar(self.nombre, _mensajes(instrucciones, contenidos), **opciones)
        opcion = (datos.get("choices") or [{}])[0]
        mensaje, uso = opcion.get("message") or {}, datos.get("usage") or {}
        texto = (mensaje.get("content") or "").strip()
        llamadas = [
            Llamada(
                x["function"]["name"],
                _argumentos(x["function"].get("arguments")),
                x.get("id") or f"llamada-{uuid4().hex[:12]}",
            )
            for x in mensaje.get("tool_calls") or []
        ]
        partes = [types.Part(text=texto)] if texto else []
        partes += [
            types.Part(function_call=types.FunctionCall(id=x.id, name=x.nombre, args=x.argumentos)) for x in llamadas
        ]
        return Respuesta(
            contenido=types.Content(role="model", parts=partes),
            texto=texto,
            llamadas=llamadas,
            completa=bool(partes) and opcion.get("finish_reason") in {None, "stop", "tool_calls"},
            tokens_entrada=int(uso.get("prompt_tokens") or 0),
            tokens_salida=int(uso.get("completion_tokens") or 0),
        )

    async def resumir(self, instrucciones: str, texto: str) -> str:
        mensajes = [{"role": "system", "content": instrucciones}, {"role": "user", "content": texto}]
        return _texto(await self._cliente.conversar(self.nombre, mensajes, max_completion_tokens=2_048))


def _texto(datos: dict[str, Any]) -> str:
    opcion = (datos.get("choices") or [{}])[0]
    return str((opcion.get("message") or {}).get("content") or "").strip()


class VectoresCloudflare:
    """Cumple `Vectorizador`. Completa cada vector con ceros hasta el tamaño de la columna: el ángulo no cambia."""

    def __init__(self, configuracion: Configuracion, cliente: ClienteCloudflare | None = None) -> None:
        self.modelo = configuracion.cloudflare_vectores
        self._cliente = cliente or ClienteCloudflare(configuracion)

    async def _vectores(self, textos: Sequence[str]) -> list[list[float]]:
        datos = await self._cliente.pedir("v1/embeddings", {"model": self.modelo, "input": list(textos)})
        filas = sorted(datos.get("data") or [], key=lambda f: f.get("index", 0))
        vectores = [[float(v) for v in f["embedding"]] for f in filas]
        if len(vectores) != len(textos) or any(not 0 < len(v) <= DIMENSIONES or not any(v) for v in vectores):
            raise RuntimeError("El modelo no devolvió un vector válido por cada texto")
        return [v + [0.0] * (DIMENSIONES - len(v)) for v in vectores]

    async def de_documentos(self, textos: Sequence[tuple[str, str]]) -> list[list[float]]:
        completos = [f"{titulo}\n{texto}" for titulo, texto in textos]
        vectores: list[list[float]] = []
        for i in range(0, len(completos), _POR_ENVIO):
            vectores += await self._vectores(completos[i : i + _POR_ENVIO])
        return vectores

    async def de_consulta(self, consulta: str) -> list[float]:
        return (await self._vectores([consulta]))[0]


class OrdenadorCloudflare:
    """Cumple `Ordenador`: compara la pregunta con cada fragmento y devuelve un puntaje de 0 a 1."""

    def __init__(self, configuracion: Configuracion, cliente: ClienteCloudflare | None = None) -> None:
        self._modelo = configuracion.cloudflare_orden
        self._cliente = cliente or ClienteCloudflare(configuracion)

    async def puntuar(self, consulta: str, textos: Sequence[tuple[str, str]]) -> list[float]:
        contextos = [{"text": f"{titulo}\n{texto}"[:_LETRAS_POR_FRAGMENTO]} for titulo, texto in textos]
        datos = await self._cliente.pedir(
            f"run/{self._modelo}", {"query": consulta, "contexts": contextos, "top_k": len(contextos)}
        )
        filas = (datos.get("result") or {}).get("response") or []
        if not filas:
            raise RuntimeError("El modelo no devolvió puntajes")
        puntajes = {int(f["id"]): float(f["score"]) for f in filas}
        if any(not 0 <= p <= 1 for p in puntajes.values()):
            puntajes = {i: 1 / (1 + math.exp(-max(-50.0, min(50.0, p)))) for i, p in puntajes.items()}
        return [puntajes.get(i, 0.0) for i in range(len(textos))]


class FichasCloudflare:
    """Cumple `LectorFichas` y `Redactor`. Lee las fichas como imágenes, porque este modelo no recibe PDF."""

    def __init__(self, configuracion: Configuracion, cliente: ClienteCloudflare | None = None) -> None:
        self._modelo = configuracion.cloudflare_modelo
        self._cliente = cliente or ClienteCloudflare(configuracion)

    async def _pedir(self, instrucciones: str, contenido: Any, esquema: type[Modelo]) -> str:
        forma = json.dumps(esquema.model_json_schema(), ensure_ascii=False)
        mensajes = [
            {
                "role": "system",
                "content": f"{instrucciones}\n\nResponde solo con un objeto JSON que cumpla este esquema:\n{forma}",
            },
            {"role": "user", "content": contenido},
        ]
        datos = await self._cliente.conversar(
            self._modelo, mensajes, max_completion_tokens=SALIDA_MAXIMA, temperature=0
        )
        return _BLOQUE.sub("", _texto(datos))

    async def leer(self, pdf: bytes, programa: Programa) -> FichaLeida:
        imagenes = await asyncio.to_thread(paginas_en_imagen, pdf, _PAGINAS_DE_FICHA)
        partes: list[dict[str, Any]] = [{"type": "image_url", "image_url": {"url": i}} for i in imagenes]
        partes.append({"type": "text", "text": pedido_de_ficha(programa)})
        for _ in range(INTENTOS):
            try:
                return FichaLeida.model_validate_json(await self._pedir(LEER, partes, FichaLeida))
            except ValidationError:
                continue
        raise IlegibleError("El modelo no pudo transcribir la ficha")

    async def redactar(self, instrucciones: str, datos: str, esquema: type[Modelo]) -> str:
        return await self._pedir(instrucciones, datos, esquema)
