"""Hace de la API de Google Drive: guarda en memoria y responde como el servicio real."""

import hashlib
import json
import re
from typing import Any
from urllib.parse import parse_qs, urlsplit

import requests
from requests.adapters import BaseAdapter


class DriveDePrueba(BaseAdapter):
    def __init__(self) -> None:
        super().__init__()
        self.elementos: dict[str, dict[str, Any]] = {}
        self.sin_espacio = False
        self.corta_archivos = False

    def sesion(self) -> requests.Session:
        sesion = requests.Session()
        sesion.mount("https://", self)
        return sesion

    def rutas(self) -> list[str]:
        def ruta(elemento: dict[str, Any]) -> str:
            padre = elemento["parents"][0]
            return (f"{ruta(self.elementos[padre])}/" if padre != "root" else "") + str(elemento["name"])

        return sorted(ruta(e) for e in self.elementos.values() if "contenido" in e)

    def _crear(self, cuerpo: dict[str, Any]) -> dict[str, Any]:
        identificador = f"id{len(self.elementos) + 1}"
        self.elementos[identificador] = {**cuerpo, "id": identificador, "webViewLink": f"https://drive/{identificador}"}
        return self.elementos[identificador]

    def send(self, request: requests.PreparedRequest, *_: Any, **__: Any) -> requests.Response:
        url = urlsplit(request.url or "")
        parametros = {k: v[0] for k, v in parse_qs(url.query).items()}
        cuerpo: Any = request.body or b""
        if url.path.endswith("/about"):
            return self._responder({"user": {"emailAddress": "jefatura@prueba.pe"}})
        if request.method == "GET":
            encontrada = re.fullmatch(
                r"appProperties has \{ key='agebatp' and value='([^']+)' \} and trashed = false", parametros["q"]
            )
            assert encontrada
            marca = encontrada[1]
            hallados = [
                e for e in self.elementos.values() if e["appProperties"]["agebatp"] == marca and not e.get("trashed")
            ]
            return self._responder({"files": [{k: v for k, v in e.items() if k != "contenido"} for e in hallados]})
        if request.method == "PUT":
            contenido = cuerpo[:-1] if self.corta_archivos else cuerpo
            nuevo = self._crear(json.loads(parametros["datos"]))
            nuevo |= {"contenido": contenido, "md5Checksum": hashlib.md5(contenido).hexdigest()}  # noqa: S324
            return self._responder({k: v for k, v in nuevo.items() if k != "contenido"})
        datos = json.loads(cuerpo)
        assert len(f"agebatp{datos['appProperties']['agebatp']}".encode()) <= 124  # límite de Drive
        if parametros.get("uploadType"):
            if self.sin_espacio:
                return self._responder({"error": {"errors": [{"reason": "storageQuotaExceeded"}]}}, 403)
            destino = requests.Request("PUT", "https://subida/", params={"datos": json.dumps(datos)}).prepare().url
            return self._responder({}, encabezados={"Location": destino or ""})
        return self._responder(self._crear(datos))

    @staticmethod
    def _responder(datos: Any, codigo: int = 200, encabezados: dict[str, str] | None = None) -> requests.Response:
        respuesta = requests.Response()
        respuesta.status_code = codigo
        respuesta._content = json.dumps(datos).encode()
        respuesta.headers.update(encabezados or {})
        return respuesta

    def close(self) -> None: ...
