"""Fechas de Lima y semanas ISO 8601, con una sola definición para todos los canales."""

import re
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

LIMA = ZoneInfo("America/Lima")
PATRON_SEMANA = r"^\d{4}-W(0[1-9]|[1-4]\d|5[0-3])$"


def ahora() -> datetime:
    return datetime.now(UTC)


def hoy_lima() -> date:
    return ahora().astimezone(LIMA).date()


def semana_iso(dia: date) -> str:
    """Semana ISO de una fecha. El año es el de la semana: el 1 de enero de 2027 es 2026-W53."""
    anio, semana, _ = dia.isocalendar()
    return f"{anio}-W{semana:02d}"


def es_semana(texto: str) -> bool:
    if not re.match(PATRON_SEMANA, texto):
        return False
    try:
        date.fromisocalendar(int(texto[:4]), int(texto[6:]), 1)
    except ValueError:
        return False
    return True


def rango_semana(semana: str) -> tuple[date, date]:
    """Lunes y domingo de una semana ISO."""
    lunes = date.fromisocalendar(int(semana[:4]), int(semana[6:]), 1)
    return lunes, lunes + timedelta(days=6)


def leer_fecha(valor: object) -> date | None:
    """Convierte los formatos que guarda la versión 1. Lo que no es una fecha válida queda vacío."""
    if isinstance(valor, datetime):
        return valor.astimezone(LIMA).date() if valor.tzinfo else valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor or "").strip()
    if encontrado := re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", texto):
        anio, mes, dia = (int(parte) for parte in encontrado.groups())
    elif encontrado := re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})", texto):
        dia, mes, anio = (int(parte) for parte in encontrado.groups())
    else:
        return None
    try:
        return date(anio, mes, dia)
    except ValueError:
        return None
