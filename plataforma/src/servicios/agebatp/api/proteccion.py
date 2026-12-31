"""Lo que se comprueba antes de leer una petición: quién la envía y cuánto pesa."""

from typing import Final

from fastapi.responses import JSONResponse
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from agebatp.monitoreo.informes.servicio import BYTES_MAXIMOS

_ABIERTAS: Final = frozenset({"/salud", "/listo", "/docs", "/openapi.json"})  # las dos últimas, solo en local
_CON_ARCHIVOS: Final = "/v1/informes/preparaciones"
_WHATSAPP: Final = "/v1/whatsapp/"
_BYTES_TEXTO: Final = 64 * 1024
_BYTES_ARCHIVOS: Final = BYTES_MAXIMOS + 1024 * 1024  # lo que agrega el formulario
_CABECERAS: Final = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
}


class Proteccion:
    """FastAPI lee el cuerpo antes de comprobar a la persona. Aquí se rechaza sin haberlo leído."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        async def enviar(mensaje: Message) -> None:
            if mensaje["type"] == "http.response.start":
                MutableHeaders(scope=mensaje).update(_CABECERAS)
            await send(mensaje)

        rechazo = None if scope["path"] in _ABIERTAS else await self._revisar(scope)
        await (rechazo or self._app)(scope, receive, enviar)

    @staticmethod
    async def _revisar(scope: Scope) -> JSONResponse | None:
        cabeceras = Headers(scope=scope)
        esquema, _, token = cabeceras.get("authorization", "").partition(" ")
        contexto = scope["app"].state.contexto
        valido = False
        if esquema.lower() == "bearer" and token:
            # Cada canal acepta solo su propio token: el de una persona no abre el de WhatsApp, ni al revés.
            if scope["path"].startswith(_WHATSAPP):
                valido = await contexto.verificador_whatsapp.es_valido(token)
            elif uid := await contexto.verificador.leer_uid(token):
                scope.setdefault("state", {})["uid"] = uid
                valido = True
        if not valido:
            return JSONResponse(
                {"detail": "Inicia sesión otra vez."}, status_code=401, headers={"WWW-Authenticate": "Bearer"}
            )
        if "transfer-encoding" in cabeceras:
            return JSONResponse({"detail": "El envío debe indicar su tamaño."}, status_code=411)
        limite = _BYTES_ARCHIVOS if scope["path"] == _CON_ARCHIVOS else _BYTES_TEXTO
        if int(cabeceras.get("content-length") or 0) > limite:
            return JSONResponse({"detail": "El envío es demasiado grande."}, status_code=413)
        return None
