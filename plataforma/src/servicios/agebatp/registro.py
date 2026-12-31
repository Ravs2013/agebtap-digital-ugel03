"""Registros en JSON con los campos que reconoce Cloud Logging."""

import json
import logging
import sys
from typing import Any

_CAMPOS_BASE = frozenset(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {
    "message",
    "asctime",
    "taskName",
    "color_message",
}


class FormatoNube(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entrada: dict[str, Any] = {
            "severity": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
        }
        entrada.update({clave: valor for clave, valor in record.__dict__.items() if clave not in _CAMPOS_BASE})
        if record.exc_info:
            entrada["stack_trace"] = self.formatException(record.exc_info)
        return json.dumps(entrada, ensure_ascii=False, default=str)


def configurar_registro() -> None:
    salida = logging.StreamHandler(sys.stdout)
    salida.setFormatter(FormatoNube())
    raiz = logging.getLogger()
    raiz.handlers = [salida]
    raiz.setLevel(logging.INFO)
    for ruidoso in ("mcp", "httpx", "google"):
        logging.getLogger(ruidoso).setLevel(logging.WARNING)
