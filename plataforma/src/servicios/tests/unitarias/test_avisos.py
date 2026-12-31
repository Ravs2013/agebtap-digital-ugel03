"""A quién se avisa y cómo sale cada mensaje."""

import smtplib
from email.message import EmailMessage
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from pydantic import ValidationError

from agebatp.avisos.bandeja import Preferencias
from agebatp.avisos.canales import CanalCorreo, CanalWhatsApp, Mensaje, NoEntregado, abrir_canales
from agebatp.avisos.vigilancia import Integrante, Vigilado, avisos_de_actividad
from agebatp.configuracion import ConfiguracionAvisos

ANA, BETO = Integrante(uuid4(), "uid-ana"), Integrante(uuid4(), "uid-beto")
EQUIPO = {3: ANA, 4: BETO}
ACTIVIDAD: dict[str, Any] = {
    "titulo": "Visita",
    "inicio": "2026-05-10",
    "fin": "2026-05-11",
    "horario": "09:00 - 11:00",
    "lugar": "CEBA Uno",
    "cancelada": False,
    "asignados": [3],
}
MENSAJE = Mensaje("Ana", "ana@prueba.pe", "51999888777", "Aviso\r\nBcc: x@y.z", "Cuerpo <b>\n\nFin", "https://w.pe/a")


def avisar(previo: dict[str, Any] | None, documento: dict[str, Any] | None = None, **cambios: Any) -> list[Any]:
    return avisos_de_actividad(Vigilado("act-1", ACTIVIDAD | cambios), previo, 2, documento or {}, EQUIPO)


def test_se_avisa_a_quien_le_interesa() -> None:
    assert [(a.persona_id, a.titulo) for a in avisar(None)] == [(ANA.id, "Tienes una actividad nueva: Visita")]
    assert avisar(None, {"creadoPor": "uid-ana"}) == []
    assert avisar(None, {"creadoPorPersona": str(ANA.id)}) == []
    assert avisar(ACTIVIDAD, titulo="Otro título") == []
    assert "Cambió" in avisar(ACTIVIDAD, lugar="CEBA Dos")[0].titulo
    cambio = {a.persona_id: a.titulo for a in avisar(ACTIVIDAD, asignados=[4])}
    assert "Ya no estás" in cambio[ANA.id]
    assert "nueva" in cambio[BETO.id]
    assert "Se canceló" in avisar(ACTIVIDAD, cancelada=True)[0].titulo
    assert avisar(None, cancelada=True) == []
    assert avisar(None, asignados=[99]) == []


def test_el_aviso_dice_cuando_y_donde() -> None:
    assert "Del 10/05/2026 al 11/05/2026, 09:00 - 11:00, CEBA Uno" in avisar(None)[0].cuerpo


def configuracion(**cambios: Any) -> ConfiguracionAvisos:
    return ConfiguracionAvisos.model_validate(
        {
            "entorno": "local",
            "proyecto": "p",
            "bd_servidor": "x",
            "bd_usuario": "x",
            "url_web": "https://w.pe",
            "correo_servidor": "smtp.prueba",
            "correo_remitente": "avisos@prueba.pe",
            "whatsapp_numero_id": "1",
            "whatsapp_clave": "k",
            **cambios,
        }
    )


class Smtp:
    enviados: list[EmailMessage]
    al_enviar: Exception | None = None
    al_salir: Exception | None = None

    def __init__(self, *_: Any, **__: Any) -> None:
        pass

    def __enter__(self) -> "Smtp":
        return self

    def __exit__(self, *_: Any) -> None:
        if self.al_salir:
            raise self.al_salir

    def starttls(self, context: Any) -> None:
        assert context.check_hostname

    def send_message(self, mensaje: EmailMessage) -> None:
        if self.al_enviar:
            raise self.al_enviar
        self.enviados.append(mensaje)


@pytest.fixture
def smtp(monkeypatch: pytest.MonkeyPatch) -> type[Smtp]:
    clase = type("SmtpDePrueba", (Smtp,), {"enviados": []})
    monkeypatch.setattr(smtplib, "SMTP", clase)
    return clase


async def test_correo(smtp: type[Smtp]) -> None:
    await CanalCorreo(configuracion()).enviar(MENSAJE)
    correo = smtp.enviados[0]
    assert correo["Subject"] == "Aviso Bcc: x@y.z"
    assert correo["Bcc"] is None
    html = correo.get_body(("html",))
    assert html is not None
    assert "&lt;b&gt;" in html.get_content()


async def test_si_el_servidor_ya_acepto_el_correo_no_se_repite(smtp: type[Smtp]) -> None:
    smtp.al_salir = smtplib.SMTPServerDisconnected()
    await CanalCorreo(configuracion()).enviar(MENSAJE)


@pytest.mark.parametrize(
    ("falla", "definitivo"),
    [
        (smtplib.SMTPRecipientsRefused({"a": (550, b"no")}), True),
        (smtplib.SMTPRecipientsRefused({"a": (450, b"luego")}), False),
        (smtplib.SMTPDataError(451, b"luego"), False),
    ],
)
async def test_un_rechazo_se_distingue_de_una_duda(smtp: type[Smtp], falla: Exception, definitivo: bool) -> None:
    smtp.al_enviar = falla
    with pytest.raises(NoEntregado) as error:
        await CanalCorreo(configuracion()).enviar(MENSAJE)
    assert error.value.definitivo is definitivo
    smtp.al_enviar = TimeoutError()  # no se sabe si llegó
    with pytest.raises(TimeoutError):
        await CanalCorreo(configuracion()).enviar(MENSAJE)


@pytest.mark.parametrize(("codigo", "definitivo"), [(200, None), (400, True), (429, False), (503, False)])
async def test_whatsapp(codigo: int, definitivo: bool | None) -> None:
    pedidos: list[dict[str, Any]] = []

    def post(url: str, **datos: Any) -> Any:
        pedidos.append(datos["json"])
        return SimpleNamespace(status_code=codigo)

    canal = CanalWhatsApp(configuracion(), SimpleNamespace(post=post))  # type: ignore[arg-type]
    if definitivo is None:
        await canal.enviar(MENSAJE)
    else:
        with pytest.raises(NoEntregado) as error:
            await canal.enviar(MENSAJE)
        assert error.value.definitivo is definitivo
    textos = [p["text"] for p in pedidos[0]["template"]["components"][0]["parameters"]]
    assert textos == ["Aviso Bcc: x@y.z", "Cuerpo <b> Fin"]


def test_solo_se_usan_los_canales_configurados() -> None:
    assert set(abrir_canales(configuracion())) == {"correo", "whatsapp"}
    assert abrir_canales(configuracion(correo_servidor=None, whatsapp_clave=None)) == {}
    with pytest.raises(ValidationError, match="REMITENTE"):
        configuracion(correo_remitente="")
    with pytest.raises(ValidationError, match="indica tu número"):
        Preferencias(whatsapp=True)
