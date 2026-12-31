"""Servicios de Google que usan los documentos: lector óptico, vectores, ordenamiento y depósito de archivos."""

import asyncio
import contextlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Final

import google.auth
from google import genai
from google.api_core.client_options import ClientOptions
from google.api_core.exceptions import NotFound
from google.auth.transport.requests import AuthorizedSession
from google.cloud import documentai, storage
from google.genai import types

from agebatp.configuracion import Configuracion
from agebatp.documentos.extraccion import Bloque, TipoBloque

DIMENSIONES: Final = 1_536
_SIMULTANEAS: Final = 8
_PERMISO: Final = "https://www.googleapis.com/auth/cloud-platform"
_ESPERA_ORDEN: Final = 6  # segundos: si tarda más, es mejor responder con el orden previo
_REINTENTOS: Final = types.HttpRetryOptions(attempts=4, http_status_codes=[408, 429, 500, 502, 503, 504])


def crear_cliente_ia(configuracion: Configuracion) -> genai.Client:
    return genai.Client(
        vertexai=True,
        project=configuracion.proyecto_google,
        location=configuracion.region_ia,
        http_options=types.HttpOptions(timeout=60_000, retry_options=_REINTENTOS),
    )


class VectoresGemini:
    """Cada texto va en su propia llamada: este modelo une en un solo vector lo que recibe junto."""

    def __init__(self, configuracion: Configuracion) -> None:
        self.modelo = configuracion.modelo_vectores
        self._configuracion = configuracion
        self._abierto: genai.Client | None = None
        self._turnos = asyncio.Semaphore(_SIMULTANEAS)

    @property
    def _cliente(self) -> genai.Client:
        """Se abre con el primer uso: el servidor debe arrancar aunque este servicio no responda."""
        if self._abierto is None:
            self._abierto = crear_cliente_ia(self._configuracion)
        return self._abierto

    async def _vector(self, texto: str) -> list[float]:
        async with self._turnos:
            respuesta = await self._cliente.aio.models.embed_content(
                model=self.modelo,
                contents=types.Content(role="user", parts=[types.Part(text=texto)]),
                config=types.EmbedContentConfig(output_dimensionality=DIMENSIONES),
            )
        valores = respuesta.embeddings[0].values if respuesta.embeddings else None
        if not valores or len(valores) != DIMENSIONES:
            raise RuntimeError("El modelo no devolvió un vector del tamaño esperado")
        return list(valores)

    async def de_documentos(self, textos: Sequence[tuple[str, str]]) -> list[list[float]]:
        return list(
            await asyncio.gather(*(self._vector(f"title: {titulo} | text: {texto}") for titulo, texto in textos))
        )

    async def de_consulta(self, consulta: str) -> list[float]:
        return await self._vector(f"task: search result | query: {consulta}")


class OrdenadorGoogle:
    """Compara la pregunta con cada fragmento completo. Es más preciso que comparar vectores."""

    def __init__(self, proyecto: str, modelo: str) -> None:
        self._modelo = modelo
        self._proyecto = proyecto
        self._url = (
            f"https://discoveryengine.googleapis.com/v1/projects/{proyecto}/locations/global"
            "/rankingConfigs/default_ranking_config:rank"
        )
        self._sesion: AuthorizedSession | None = None

    def _pedir(self, cuerpo: dict[str, Any]) -> dict[str, Any]:
        if self._sesion is None:
            credenciales, _ = google.auth.default(scopes=[_PERMISO])
            self._sesion = AuthorizedSession(credenciales)
        respuesta = self._sesion.post(
            self._url, json=cuerpo, headers={"X-Goog-User-Project": self._proyecto}, timeout=_ESPERA_ORDEN
        )
        respuesta.raise_for_status()
        contenido: dict[str, Any] = respuesta.json()
        return contenido

    async def puntuar(self, consulta: str, textos: Sequence[tuple[str, str]]) -> list[float]:
        cuerpo = {
            "model": self._modelo,
            "query": consulta,
            "records": [{"id": str(i), "title": t, "content": c} for i, (t, c) in enumerate(textos)],
            "ignoreRecordDetailsInResponse": True,
        }
        respuesta = await asyncio.to_thread(self._pedir, cuerpo)
        puntajes = {r["id"]: float(r.get("score", 0)) for r in respuesta.get("records", [])}
        return [puntajes.get(str(i), 0.0) for i in range(len(textos))]


def _texto_de(bloques: Iterable[Any]) -> str:
    partes = []
    for bloque in bloques:
        if bloque.text_block.text:
            partes.append(" ".join(bloque.text_block.text.split()))
        partes.append(_texto_de(bloque.text_block.blocks))
        partes.extend(_texto_de(e.blocks) for e in bloque.list_block.list_entries)
    return " ".join(p for p in partes if p)


def bloques_de_documento(bloques: Iterable[Any]) -> list[Bloque]:
    """Aplana el árbol que devuelve Document AI. Los encabezados y pies de página se descartan."""
    planos: list[Bloque] = []
    for bloque in bloques:
        pagina = bloque.page_span.page_start or None
        texto = bloque.text_block
        if texto.type_ in {"header", "footer"}:
            continue
        if contenido := " ".join(texto.text.split()):
            tipo: TipoBloque = "titulo" if texto.type_.startswith(("heading", "title", "subtitle")) else "texto"
            planos.append(Bloque(tipo, contenido, pagina))
        planos.extend(bloques_de_documento(texto.blocks))
        filas = [
            " | ".join(_texto_de(celda.blocks) for celda in fila.cells)
            for fila in (*bloque.table_block.header_rows, *bloque.table_block.body_rows)
        ]
        if filas:
            if bloque.table_block.caption:
                planos.append(Bloque("texto", bloque.table_block.caption, pagina))
            planos.append(Bloque("tabla", "\n".join(filas), pagina))
        for entrada in bloque.list_block.list_entries:
            if contenido := _texto_de(entrada.blocks):
                planos.append(Bloque("texto", f"- {contenido}", pagina))
    return planos


class LectorDocumentAI:
    def __init__(self, proyecto: str, region: str, procesador: str, version: str) -> None:
        self._cliente = documentai.DocumentProcessorServiceAsyncClient(
            client_options=ClientOptions(api_endpoint=f"{region}-documentai.googleapis.com")
        )
        self._nombre = f"projects/{proyecto}/locations/{region}/processors/{procesador}/processorVersions/{version}"

    async def leer(self, pdf: bytes) -> list[Bloque]:
        respuesta = await self._cliente.process_document(
            request=documentai.ProcessRequest(
                name=self._nombre,
                raw_document=documentai.RawDocument(content=pdf, mime_type="application/pdf"),
            ),
            timeout=180,
        )
        return bloques_de_documento(respuesta.document.document_layout.blocks)


@dataclass(frozen=True)
class Archivo:
    ruta: str
    tamano: int


class DepositoGoogle:
    def __init__(self, proyecto: str, nombre: str) -> None:
        self._bucket = storage.Client(project=proyecto).bucket(nombre)

    async def listar(self, prefijo: str) -> list[Archivo]:
        def listar() -> list[Archivo]:
            return [Archivo(b.name, b.size or 0) for b in self._bucket.list_blobs(prefix=prefijo)]

        return await asyncio.to_thread(listar)

    async def leer(self, ruta: str) -> bytes:
        contenido: bytes = await asyncio.to_thread(lambda: self._bucket.blob(ruta).download_as_bytes(timeout=120))
        return contenido

    async def guardar(self, ruta: str, contenido: bytes, tipo: str) -> None:
        await asyncio.to_thread(
            lambda: self._bucket.blob(ruta).upload_from_string(contenido, content_type=tipo, timeout=120)
        )

    async def borrar(self, ruta: str) -> None:
        def borrar() -> None:
            with contextlib.suppress(NotFound):
                self._bucket.blob(ruta).delete(timeout=60)

        await asyncio.to_thread(borrar)

    async def mover(self, ruta: str, destino: str) -> None:
        def mover() -> None:
            origen = self._bucket.blob(ruta)
            self._bucket.copy_blob(origen, self._bucket, destino)
            origen.delete()

        await asyncio.to_thread(mover)
