"""Elige, según la configuración, quién pone los modelos y dónde se guardan los archivos."""

from typing import Protocol

from agebatp.agente.modelo import ModeloConversacional, ModeloGemini
from agebatp.cloudflare import FichasCloudflare, ModeloCloudflare, OrdenadorCloudflare, VectoresCloudflare
from agebatp.configuracion import Configuracion
from agebatp.documentos.busqueda import Ordenador
from agebatp.documentos.carpeta import DepositoLocal
from agebatp.documentos.extraccion import LectorOptico
from agebatp.documentos.google import DepositoGoogle, LectorDocumentAI, OrdenadorGoogle, VectoresGemini
from agebatp.documentos.ingesta import Vectorizador
from agebatp.documentos.optico import LectorTesseract
from agebatp.monitoreo.informes.modelos_google import FichasGemini
from agebatp.monitoreo.informes.redaccion import Redactor
from agebatp.monitoreo.informes.servicio import LectorFichas

type Deposito = DepositoGoogle | DepositoLocal


class ModeloFichas(LectorFichas, Redactor, Protocol):
    """Lee las fichas y redacta la interpretación."""


def crear_modelo(c: Configuracion) -> ModeloConversacional:
    return ModeloCloudflare(c) if c.con_cloudflare else ModeloGemini(c)


def crear_vectores(c: Configuracion) -> Vectorizador:
    return VectoresCloudflare(c) if c.con_cloudflare else VectoresGemini(c)


def crear_ordenador(c: Configuracion) -> Ordenador | None:
    if c.con_cloudflare:
        return OrdenadorCloudflare(c) if c.cloudflare_orden else None
    return OrdenadorGoogle(c.proyecto_google, c.modelo_orden) if c.modelo_orden else None


def crear_modelo_fichas(c: Configuracion) -> ModeloFichas:
    return FichasCloudflare(c) if c.con_cloudflare else FichasGemini(c)


def crear_optico(c: Configuracion) -> LectorOptico | None:
    if c.ocr_local:
        return LectorTesseract()
    if c.procesador_ocr:
        return LectorDocumentAI(c.proyecto_google, c.region_ocr, c.procesador_ocr, c.version_ocr)
    return None


def _crear_deposito(c: Configuracion, carpeta: str, bucket: str | None) -> Deposito | None:
    if c.carpeta_archivos:
        return DepositoLocal(c.carpeta_archivos / carpeta)
    return DepositoGoogle(c.proyecto_google, bucket) if bucket else None


def deposito_de_documentos(c: Configuracion) -> Deposito | None:
    return _crear_deposito(c, "documentos", c.deposito)


def deposito_de_informes(c: Configuracion) -> Deposito | None:
    return _crear_deposito(c, "informes", c.deposito_informes)


def deposito_de_esinad(c: Configuracion) -> Deposito | None:
    return _crear_deposito(c, "esinad", c.deposito_esinad)
