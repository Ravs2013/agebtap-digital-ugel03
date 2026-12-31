"""Conversación con Gemini. El resto del agente no depende de este proveedor."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Final, Protocol

from google import genai
from google.genai import types

from agebatp.configuracion import Configuracion
from agebatp.documentos.google import crear_cliente_ia

_SALIDA_MAXIMA: Final = 8_192


@dataclass(frozen=True)
class Llamada:
    nombre: str
    argumentos: dict[str, Any]
    id: str | None = None


@dataclass
class Respuesta:
    """`contenido` se devuelve al modelo sin tocarlo: lleva las firmas de su razonamiento."""

    contenido: types.Content
    texto: str
    llamadas: list[Llamada] = field(default_factory=list)
    completa: bool = True
    tokens_entrada: int = 0
    tokens_salida: int = 0


class ModeloConversacional(Protocol):
    nombre: str

    async def responder(
        self,
        instrucciones: str,
        contenidos: Sequence[types.Content],
        funciones: Sequence[types.FunctionDeclaration],
    ) -> Respuesta:
        """Un paso: una respuesta escrita, o las herramientas que el modelo quiere usar."""

    async def resumir(self, instrucciones: str, texto: str) -> str: ...


def texto_de(contenido: types.Content) -> str:
    return "".join(p.text for p in contenido.parts or [] if p.text and not p.thought).strip()


class ModeloGemini:
    def __init__(self, configuracion: Configuracion) -> None:
        self.nombre = configuracion.modelo_agente
        self._configuracion = configuracion
        self._abierto: genai.Client | None = None

    @property
    def _cliente(self) -> genai.Client:
        if self._abierto is None:
            self._abierto = crear_cliente_ia(self._configuracion)
        return self._abierto

    async def responder(
        self,
        instrucciones: str,
        contenidos: Sequence[types.Content],
        funciones: Sequence[types.FunctionDeclaration],
    ) -> Respuesta:
        respuesta = await self._cliente.aio.models.generate_content(
            model=self.nombre,
            contents=list(contenidos),
            config=types.GenerateContentConfig(
                system_instruction=instrucciones,
                tools=[types.Tool(function_declarations=list(funciones))] if funciones else None,
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.MEDIUM),
                max_output_tokens=_SALIDA_MAXIMA,
            ),
        )
        uso = respuesta.usage_metadata
        candidato = respuesta.candidates[0] if respuesta.candidates else None
        contenido = (candidato.content if candidato else None) or types.Content(role="model", parts=[])
        return Respuesta(
            contenido=contenido,
            texto=texto_de(contenido),
            llamadas=[
                Llamada(p.function_call.name or "", dict(p.function_call.args or {}), p.function_call.id)
                for p in contenido.parts or []
                if p.function_call
            ],
            completa=candidato is not None and candidato.finish_reason in {None, types.FinishReason.STOP},
            tokens_entrada=(uso.prompt_token_count or 0) if uso else 0,
            tokens_salida=((uso.candidates_token_count or 0) + (uso.thoughts_token_count or 0)) if uso else 0,
        )

    async def resumir(self, instrucciones: str, texto: str) -> str:
        respuesta = await self._cliente.aio.models.generate_content(
            model=self.nombre,
            contents=[types.Content(role="user", parts=[types.Part(text=texto)])],
            config=types.GenerateContentConfig(
                system_instruction=instrucciones,
                thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW),
                max_output_tokens=2_048,
            ),
        )
        return (respuesta.text or "").strip()
