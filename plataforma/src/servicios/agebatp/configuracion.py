"""Configuración leída del entorno. Ningún valor sensible tiene un valor por defecto."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import AnyHttpUrl, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracion(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AGEBATP_", extra="ignore")

    entorno: Literal["local", "pruebas", "produccion"]
    proyecto: str = Field(description="Proyecto de Google Cloud que contiene Firestore")
    base_firestore: str = "(default)"

    bd_servidor: str = Field(description="Host, o directorio del socket de Cloud SQL")
    bd_puerto: int = 5432
    bd_nombre: str = "agebatp"
    bd_usuario: str
    bd_clave: SecretStr | None = Field(default=None, description="Vacía: se usa la identidad de Google del servicio")
    bd_conexiones: int = Field(default=5, ge=1, le=50)

    solo_lectura: bool = False

    proyecto_nube: str | None = Field(
        default=None, description="Proyecto con los modelos y los documentos. Vacío: el mismo de Firestore"
    )
    region_ia: str = Field(default="global", description="Dónde se llama a los modelos de Gemini")
    modelo_vectores: str = "gemini-embedding-2"
    modelo_redaccion: str = Field(default="gemini-3.8-flash", description="Propone borradores de definiciones")
    modelo_agente: str = Field(default="gemini-3.8-flash", description="Responde en la web y redacta informes")
    modelo_orden: str = Field(default="semantic-ranker-default-005", description="Vacío: se ordena sin este paso")
    relevancia_minima: float = Field(default=0.2, ge=0, le=1, description="Debajo de este puntaje no es evidencia")

    deposito: str | None = Field(default=None, description="Bucket donde se dejan los documentos")
    deposito_informes: str | None = Field(default=None, description="Bucket con las fichas y los informes en Word")
    acceso_drive: SecretStr | None = Field(default=None, description="Permiso de la cuenta de Drive, en JSON")
    carpeta_drive: str | None = Field(default=None, description="Carpeta principal de las fichas en ese Drive")
    deposito_esinad: str | None = Field(default=None, description="Bucket con las entregas de E-SINAD Sync")
    region_ocr: str = "us"
    procesador_ocr: str | None = Field(default=None, description="Id del procesador de Document AI")
    version_ocr: str = "pretrained-layout-parser-v1.0-2024-06-03"

    proveedor_ia: Literal["google", "cloudflare"] = "google"
    cloudflare_cuenta: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$", description="Id de la cuenta")
    cloudflare_clave: SecretStr | None = Field(default=None, description="Token con permiso solo de Workers AI")
    cloudflare_modelo: str = "@cf/google/gemma-4-26b-a4b-it"
    cloudflare_vectores: str = "@cf/baai/bge-m3"
    cloudflare_orden: str = Field(default="@cf/baai/bge-reranker-base", description="Vacío: se ordena sin este paso")
    ocr_local: bool = Field(default=False, description="Lee lo escaneado con Tesseract, en vez de Document AI")
    carpeta_archivos: Path | None = Field(
        default=None, description="Carpeta del servidor para los archivos. Vacía: Cloud Storage"
    )

    @model_validator(mode="after")
    def _exigir_cuenta_de_cloudflare(self) -> Self:
        if self.con_cloudflare and not (self.cloudflare_cuenta and self.cloudflare_clave):
            raise ValueError("Cloudflare necesita AGEBATP_CLOUDFLARE_CUENTA y AGEBATP_CLOUDFLARE_CLAVE")
        return self

    @property
    def archivo_drive(self) -> Path | None:
        """Dónde queda el permiso de Drive en un servidor sin Secret Manager."""
        return self.carpeta_archivos / "secretos" / "drive.json" if self.carpeta_archivos else None

    @property
    def con_cloudflare(self) -> bool:
        return self.proveedor_ia == "cloudflare"

    @property
    def proyecto_google(self) -> str:
        return self.proyecto_nube or self.proyecto


class ConfiguracionServicio(Configuracion):
    """Lo común a los servicios que atienden a personas."""

    origenes_permitidos: list[str] = []
    cuota_por_minuto: int = Field(default=60, ge=1)

    @model_validator(mode="after")
    def _sin_emulador(self) -> Self:
        if self.entorno != "local" and os.environ.get("FIRESTORE_EMULATOR_HOST"):
            raise ValueError("FIRESTORE_EMULATOR_HOST solo se admite en el entorno local")
        return self


class ConfiguracionMCP(ConfiguracionServicio):
    url_publica: AnyHttpUrl = Field(description="Dirección exacta del servidor MCP, con /mcp")
    emisor: AnyHttpUrl = Field(description="Servidor de identidad que firma los tokens")
    url_claves: AnyHttpUrl | None = Field(default=None, description="JWKS. Vacía: la de Keycloak para el emisor")

    @property
    def audiencia(self) -> str:
        return str(self.url_publica)

    @property
    def direccion_claves(self) -> str:
        if self.url_claves is not None:
            return str(self.url_claves)
        return f"{str(self.emisor).rstrip('/')}/protocol/openid-connect/certs"

    @model_validator(mode="after")
    def _exigir_entorno_seguro(self) -> Self:
        if self.entorno == "local":
            return self
        if self.url_publica.scheme != "https" or self.emisor.scheme != "https":
            raise ValueError("Fuera del entorno local, el MCP y el emisor deben usar https")
        return self


class ConfiguracionAPI(ConfiguracionServicio):
    """Servicio que usa la web: agente, avisos, informes, personal y reclamos."""

    url_claves_web: AnyHttpUrl = Field(
        default=AnyHttpUrl("https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com"),
        description="Claves públicas con las que Firebase firma los tokens",
    )
    cuota_por_minuto: int = Field(default=120, ge=1)
    agente_turnos_por_dia: int = Field(default=150, ge=1)
    cuenta_whatsapp: str | None = Field(
        default=None, description="Cuenta de servicio del agente de WhatsApp. Vacía: ese canal está cerrado"
    )
    url_claves_google: AnyHttpUrl = Field(
        default=AnyHttpUrl("https://www.googleapis.com/oauth2/v3/certs"),
        description="Claves públicas con las que Google firma la identidad de una cuenta de servicio",
    )
    plantilla_seguridad: str | None = Field(
        default=None,
        pattern=r"^projects/[^/]+/locations/[^/]+/templates/[^/]+$",
        description="Plantilla de Model Armor. Vacía: todo cambio que pida el agente espera aprobación",
    )
    cola_informes: str | None = Field(default=None, description="Cola de Cloud Tasks, con su ruta completa")
    url_informes: AnyHttpUrl | None = Field(default=None, description="Servicio que prepara los informes")
    cuenta_informes: str | None = Field(default=None, description="Identidad con la que la cola llama a ese servicio")

    @model_validator(mode="after")
    def _exigir_claves_de_google(self) -> Self:
        if self.entorno != "local" and any(
            url.host != "www.googleapis.com" for url in (self.url_claves_web, self.url_claves_google)
        ):
            raise ValueError("Fuera del entorno local, los tokens se comprueban con las claves de Google")
        if self.cola_informes and not (self.url_informes and self.cuenta_informes):
            raise ValueError("La cola de informes necesita AGEBATP_URL_INFORMES y AGEBATP_CUENTA_INFORMES")
        return self


class ConfiguracionAvisos(Configuracion):
    url_web: AnyHttpUrl = Field(description="Dirección de la web, para los enlaces de los avisos")

    correo_servidor: str | None = Field(default=None, description="SMTP con STARTTLS. Vacío: no se envían correos")
    correo_puerto: int = 587
    correo_usuario: str | None = None
    correo_clave: SecretStr | None = None
    correo_remitente: str = ""

    whatsapp_numero_id: str | None = Field(default=None, description="Id del número en Meta. Vacío: sin WhatsApp")
    whatsapp_clave: SecretStr | None = None
    whatsapp_plantilla: str = "aviso_agebatp"
    whatsapp_version: str = "v26.0"

    @model_validator(mode="after")
    def _exigir_remitente(self) -> Self:
        if self.correo_servidor and "@" not in self.correo_remitente:
            raise ValueError("Para enviar correos indica AGEBATP_CORREO_REMITENTE")
        return self


@lru_cache
def configuracion() -> Configuracion:
    return Configuracion()


@lru_cache
def configuracion_mcp() -> ConfiguracionMCP:
    return ConfiguracionMCP()


@lru_cache
def configuracion_api() -> ConfiguracionAPI:
    return ConfiguracionAPI()


@lru_cache
def configuracion_avisos() -> ConfiguracionAvisos:
    return ConfiguracionAvisos()
