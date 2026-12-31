"""Entrega cada pedido al servicio que prepara los informes."""

import asyncio
import base64
import json
from typing import Any, Final
from uuid import UUID

import google.auth
from google.auth.transport.requests import AuthorizedSession

_PERMISO: Final = "https://www.googleapis.com/auth/cloud-platform"
_YA_EXISTE: Final = 409


class ColaCloudTasks:
    """Cloud Tasks reintenta si el servicio falla y limita cuántos informes se preparan a la vez."""

    def __init__(self, cola: str, url: str, cuenta: str) -> None:
        self._cola = cola
        self._url = url.rstrip("/")
        self._cuenta = cuenta
        self._sesion: AuthorizedSession | None = None

    def _crear(self, preparacion: UUID) -> None:
        if self._sesion is None:
            credenciales, _ = google.auth.default(scopes=[_PERMISO])
            self._sesion = AuthorizedSession(credenciales)
        tarea: dict[str, Any] = {
            "name": f"{self._cola}/tasks/informe-{preparacion.hex}",
            "dispatchDeadline": "900s",
            "httpRequest": {
                "url": f"{self._url}/preparar",
                "httpMethod": "POST",
                "headers": {"Content-Type": "application/json"},
                "body": base64.b64encode(json.dumps({"preparacion": str(preparacion)}).encode()).decode(),
                "oidcToken": {"serviceAccountEmail": self._cuenta, "audience": self._url},
            },
        }
        respuesta = self._sesion.post(
            f"https://cloudtasks.googleapis.com/v2/{self._cola}/tasks", json={"task": tarea}, timeout=10
        )
        if respuesta.status_code != _YA_EXISTE:
            respuesta.raise_for_status()

    async def encolar(self, preparacion: UUID) -> None:
        await asyncio.to_thread(self._crear, preparacion)


class ColaEnTabla:
    """Sin Cloud Tasks, la fila del pedido ya es la cola: el programador busca las que siguen en `recibido`."""

    async def encolar(self, preparacion: UUID) -> None:
        return
