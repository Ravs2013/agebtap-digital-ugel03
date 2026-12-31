"""Archivos en Drive, contra un servicio en memoria."""

from datetime import date
from urllib.parse import parse_qs, urlsplit

import pytest

from agebatp.documentos.drive import Autorizacion, CopiaDistinta, Drive, carpeta_de_mes, nombre_seguro
from tests.drive import DriveDePrueba


async def test_guardar_no_repite() -> None:
    servicio = DriveDePrueba()
    ruta = ["Fichas", "2026", "EBA"]
    primero = await Drive(servicio.sesion()).guardar(ruta, "a/b.pdf", b"uno", "application/pdf", "ficha/1")
    otra_vez = await Drive(servicio.sesion()).guardar(ruta, "a/b.pdf", b"uno", "application/pdf", "ficha/1")
    assert primero == otra_vez
    assert servicio.rutas() == ["Fichas/2026/EBA/a b.pdf"]

    # La dueña cambia el nombre de una carpeta: se sigue usando la misma.
    next(e for e in servicio.elementos.values() if e["name"] == "EBA")["name"] = "Alternativa"
    await Drive(servicio.sesion()).guardar(ruta, "c.pdf", b"dos", "application/pdf", "ficha/2")
    assert servicio.rutas() == ["Fichas/2026/Alternativa/a b.pdf", "Fichas/2026/Alternativa/c.pdf"]

    # La borra: se crea otra.
    for elemento in servicio.elementos.values():
        elemento["trashed"] = elemento["name"] != "Fichas" and elemento["name"] != "2026"
    await Drive(servicio.sesion()).guardar(ruta, "d.pdf", b"tres", "application/pdf", "ficha/3")
    assert "Fichas/2026/EBA/d.pdf" in servicio.rutas()


async def test_una_copia_incompleta_no_vale() -> None:
    servicio = DriveDePrueba()
    servicio.corta_archivos = True
    with pytest.raises(CopiaDistinta):
        await Drive(servicio.sesion()).guardar(["F"], "a.pdf", b"uno", "application/pdf", "x")
    servicio.corta_archivos = False
    await Drive(servicio.sesion()).guardar(["F"], "a.pdf", b"uno", "application/pdf", "x")
    assert [e["contenido"] for e in servicio.elementos.values() if "contenido" in e] == [b"un", b"uno"]


def test_nombres() -> None:
    assert nombre_seguro('  CEBA "Uno" / N.° 5: tarde. ') == "CEBA Uno N.° 5 tarde"
    assert nombre_seguro("///") == "Sin nombre"
    assert carpeta_de_mes(date(2026, 3, 9)) == "03 - Marzo"


def test_autorizacion() -> None:
    autorizacion = Autorizacion("cliente", "secreto")
    pedido = parse_qs(urlsplit(autorizacion.direccion).query)
    assert pedido["scope"] == ["https://www.googleapis.com/auth/drive.file"]
    assert (pedido["access_type"], pedido["code_challenge_method"]) == (["offline"], ["S256"])
    estado = pedido["state"][0]
    assert autorizacion.codigo_de(f"http://localhost/?state={estado}&code=abc") == "abc"
    with pytest.raises(ValueError, match="no corresponde"):
        autorizacion.codigo_de("http://localhost/?state=otro&code=abc")
    with pytest.raises(ValueError, match="No se dio"):
        autorizacion.codigo_de(f"http://localhost/?state={estado}&error=access_denied")
