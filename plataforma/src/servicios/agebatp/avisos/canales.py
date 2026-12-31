"""Canales por los que sale un aviso: correo y WhatsApp."""

import asyncio
import html
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from typing import Any, Final, Protocol

from requests import Session

from agebatp.configuracion import ConfiguracionAvisos

_ESPERA: Final = 20
_LIMITE_PARAMETRO: Final = 900  # una plantilla de WhatsApp admite 1024 letras en total


@dataclass(frozen=True)
class Mensaje:
    nombre: str
    correo: str
    telefono: str | None
    titulo: str
    cuerpo: str
    enlace: str | None


class NoEntregado(Exception):
    """El destino lo rechazó. `definitivo` si repetirlo daría lo mismo."""

    def __init__(self, motivo: str, *, definitivo: bool) -> None:
        super().__init__(motivo)
        self.definitivo = definitivo


class Canal(Protocol):
    async def enviar(self, mensaje: Mensaje) -> None:
        """Lanza `NoEntregado` si se sabe que no salió. Otra falla deja en duda si llegó, y no se repite."""


class CanalCorreo:
    def __init__(self, configuracion: ConfiguracionAvisos) -> None:
        self._c = configuracion

    def _redactar(self, mensaje: Mensaje) -> EmailMessage:
        correo = EmailMessage()
        correo["Subject"] = " ".join(mensaje.titulo.split())
        correo["From"] = formataddr(("AGEBATP Digital", self._c.correo_remitente))
        correo["To"] = formataddr((mensaje.nombre, mensaje.correo))
        correo["Date"] = formatdate()
        correo["Message-ID"] = make_msgid(domain=self._c.correo_remitente.rpartition("@")[2])
        correo["Auto-Submitted"] = "auto-generated"
        pie = "Recibes este correo porque trabajas en AGEBATP. Puedes apagarlo en Avisos, dentro de la web."
        enlace = f"\n\nVer en la web: {mensaje.enlace}" if mensaje.enlace else ""
        correo.set_content(f"{mensaje.titulo}\n\n{mensaje.cuerpo}{enlace}\n\n{pie}\n")
        parrafos = "".join(f"<p>{html.escape(p).replace(chr(10), '<br>')}</p>" for p in mensaje.cuerpo.split("\n\n"))
        boton = f'<p><a href="{html.escape(mensaje.enlace)}">Ver en la web</a></p>' if mensaje.enlace else ""
        correo.add_alternative(
            '<!doctype html><html lang="es"><body style="font-family:Arial,sans-serif;color:#1b2a3a;max-width:600px">'
            f'<h2 style="color:#1b3a5c">{html.escape(mensaje.titulo)}</h2>{parrafos}{boton}'
            f'<p style="color:#64748b;font-size:12px">{pie}</p></body></html>',
            subtype="html",
        )
        return correo

    def _entregar(self, mensaje: Mensaje) -> None:
        correo = self._redactar(mensaje)
        fase = "conectar"
        try:
            with smtplib.SMTP(self._c.correo_servidor or "", self._c.correo_puerto, timeout=_ESPERA) as servidor:
                servidor.starttls(context=ssl.create_default_context())
                if self._c.correo_usuario and self._c.correo_clave:
                    servidor.login(self._c.correo_usuario, self._c.correo_clave.get_secret_value())
                fase = "entregar"
                servidor.send_message(correo)
                fase = "entregado"
        except smtplib.SMTPRecipientsRefused as error:
            codigos = [codigo for codigo, _ in error.recipients.values()]
            raise NoEntregado("Dirección rechazada", definitivo=all(c >= 500 for c in codigos)) from error
        except smtplib.SMTPResponseException as error:
            raise NoEntregado(f"El servidor de correo respondió {error.smtp_code}", definitivo=False) from error
        except (OSError, smtplib.SMTPException) as error:
            if fase == "entregado":
                return  # solo falló la despedida: el servidor ya lo había aceptado
            if fase == "entregar":
                raise
            raise NoEntregado(f"Sin conexión con el correo ({type(error).__name__})", definitivo=False) from error

    async def enviar(self, mensaje: Mensaje) -> None:
        await asyncio.to_thread(self._entregar, mensaje)


class CanalWhatsApp:
    """Usa una plantilla aprobada por Meta con dos textos: el título y el cuerpo del aviso."""

    def __init__(self, configuracion: ConfiguracionAvisos, sesion: Session | None = None) -> None:
        self._c = configuracion
        self._sesion = sesion or Session()

    def _entregar(self, mensaje: Mensaje) -> None:
        if not mensaje.telefono or not self._c.whatsapp_clave:
            raise NoEntregado("La persona no tiene un número registrado", definitivo=True)
        cuerpo: dict[str, Any] = {
            "messaging_product": "whatsapp",
            "to": mensaje.telefono,
            "type": "template",
            "template": {
                "name": self._c.whatsapp_plantilla,
                "language": {"code": "es"},
                "components": [
                    {
                        "type": "body",
                        # Meta no admite saltos de línea dentro de un parámetro.
                        "parameters": [
                            {"type": "text", "text": " ".join(t.split())[:_LIMITE_PARAMETRO]}
                            for t in (mensaje.titulo, mensaje.cuerpo)
                        ],
                    }
                ],
            },
        }
        respuesta = self._sesion.post(
            f"https://graph.facebook.com/{self._c.whatsapp_version}/{self._c.whatsapp_numero_id}/messages",
            json=cuerpo,
            headers={"Authorization": f"Bearer {self._c.whatsapp_clave.get_secret_value()}"},
            timeout=_ESPERA,
        )
        if respuesta.status_code == 429 or respuesta.status_code >= 500:
            raise NoEntregado(f"WhatsApp respondió {respuesta.status_code}", definitivo=False)
        if respuesta.status_code >= 400:
            raise NoEntregado(f"WhatsApp rechazó el mensaje ({respuesta.status_code})", definitivo=True)

    async def enviar(self, mensaje: Mensaje) -> None:
        await asyncio.to_thread(self._entregar, mensaje)


def abrir_canales(configuracion: ConfiguracionAvisos) -> dict[str, Canal]:
    """Solo los que tienen configuración. Sin ninguno, los avisos se leen dentro de la web."""
    canales: dict[str, Canal] = {}
    if configuracion.correo_servidor:
        canales["correo"] = CanalCorreo(configuracion)
    if configuracion.whatsapp_numero_id and configuracion.whatsapp_clave:
        canales["whatsapp"] = CanalWhatsApp(configuracion)
    return canales
