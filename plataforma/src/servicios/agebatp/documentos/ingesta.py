"""Lleva los documentos nuevos a la búsqueda: los recibe, extrae su texto, lo divide y calcula sus vectores."""

import hashlib
import json
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import PurePosixPath
from typing import Any, Final, Protocol, cast
from uuid import UUID

from google.cloud import firestore

from agebatp.datos.firestore import INFORMES
from agebatp.datos.postgres import Conexion
from agebatp.documentos.extraccion import (
    TAMANO_MAXIMO,
    TIPOS_ADMITIDOS,
    ArchivoNoAdmitido,
    Bloque,
    Extraccion,
    LectorOptico,
    expedientes_citados,
    extraer,
    fecha_del_documento,
)
from agebatp.documentos.fragmentos import Fragmento, fragmentar
from agebatp.documentos.modelos import ACCESOS, TIPOS
from agebatp.monitoreo.fichas import leer_informe
from agebatp.privacidad import depurar, ocultar_dni_sueltos

ENTRADA: Final = "entrada/"
RECHAZADOS: Final = "rechazados/"
RETIRADOS: Final = "retirados/"
INTENTOS_MAXIMOS: Final = 3
_CANDADO: Final = 7_203_003
_SOLO_LETRAS: Final = 30

_registro = logging.getLogger(__name__)


class Deposito(Protocol):
    async def listar(self, prefijo: str) -> Sequence[Any]: ...
    async def leer(self, ruta: str) -> bytes: ...
    async def mover(self, ruta: str, destino: str) -> None: ...


class Vectorizador(Protocol):
    modelo: str

    async def de_documentos(self, textos: Sequence[tuple[str, str]]) -> list[list[float]]: ...
    async def de_consulta(self, consulta: str) -> list[float]: ...


@dataclass
class Resultado:
    recibidos: int = 0
    rechazados: int = 0
    listos: int = 0
    en_revision: int = 0
    con_error: int = 0
    informes: int = 0
    informes_retirados: int = 0


@dataclass(frozen=True)
class _Datos:
    titulo: str
    fecha: date | None
    expedientes: list[str]


def ruta_original(huella: str, nombre: str) -> str:
    return f"originales/{huella}{PurePosixPath(nombre).suffix.lower()}"


def _titulo_de(nombre: str) -> str:
    """El nombre del archivo, que la persona eligió, es más confiable que la primera línea del documento."""
    return ocultar_dni_sueltos(" ".join(PurePosixPath(nombre).stem.replace("_", " ").split()))[:300]


def como_vector(valores: Sequence[float]) -> str:
    return "[" + ",".join(f"{v:.7g}" for v in valores) + "]"


class Ingesta:
    def __init__(
        self,
        conexion: Conexion,
        vectores: Vectorizador,
        deposito: Deposito | None = None,
        optico: LectorOptico | None = None,
    ) -> None:
        self._conexion = conexion
        self._vectores = vectores
        self._deposito = deposito
        self._optico = optico
        self.resultado = Resultado()

    async def ejecutar(self, cliente: firestore.AsyncClient) -> Resultado:
        """Se puede repetir o cortar en cualquier punto: la siguiente vez sigue con lo que falta."""
        cursor = await self._conexion.execute("SELECT pg_try_advisory_lock(%s) AS libre", (_CANDADO,))
        fila = await cursor.fetchone()
        if not fila or not fila["libre"]:
            _registro.warning("Otra carga de documentos sigue en curso")
            return self.resultado
        try:
            await self._recibir()
            await self._procesar_archivos()
            await self._procesar_informes(cliente)
        finally:
            await self._conexion.execute("SELECT pg_advisory_unlock(%s)", (_CANDADO,))
        return self.resultado

    # Archivos del depósito

    async def _recibir(self) -> None:
        if self._deposito is None:
            return
        for archivo in await self._deposito.listar(ENTRADA):
            if archivo.ruta.endswith("/"):
                continue
            partes = archivo.ruta.removeprefix(ENTRADA).split("/")
            ubicado = len(partes) == 3 and partes[0] in ACCESOS and partes[1] in TIPOS
            extension = PurePosixPath(archivo.ruta).suffix.lower()
            if not ubicado or extension not in TIPOS_ADMITIDOS or archivo.tamano > TAMANO_MAXIMO:
                await self._deposito.mover(archivo.ruta, RECHAZADOS + archivo.ruta.removeprefix(ENTRADA))
                self.resultado.rechazados += 1
                _registro.warning("Archivo rechazado por su carpeta, su tipo o su tamaño", extra={"tipo": extension})
                continue
            acceso, tipo, nombre = partes
            huella = hashlib.sha256(await self._deposito.leer(archivo.ruta)).hexdigest()
            # Primero la fila y después el archivo: si se corta en medio, la siguiente vez se repite sin perder nada.
            await self._anotar(f"archivo/{acceso}/{tipo}/{nombre}", huella, nombre, tipo, acceso)
            await self._deposito.mover(archivo.ruta, ruta_original(huella, nombre))
            self.resultado.recibidos += 1

    async def _anotar(self, origen: str, huella: str, nombre: str, tipo: str, acceso: str) -> None:
        """Un archivo con el mismo nombre y carpeta reemplaza al anterior, que deja de encontrarse de inmediato."""
        async with self._conexion.transaction():
            await self._conexion.execute(
                "DELETE FROM fragmentos f USING documentos d "
                "WHERE d.id = f.documento_id AND d.origen = %s AND d.huella <> %s",
                (origen, huella),
            )
            await self._conexion.execute(
                """
                INSERT INTO documentos (origen, huella, nombre, titulo, tipo, acceso, tipo_contenido)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (origen) DO UPDATE SET
                    huella = EXCLUDED.huella, estado = 'pendiente', intentos = 0, avisos = '{}', recibido_en = now()
                WHERE documentos.huella <> EXCLUDED.huella OR documentos.estado = 'error'
                """,
                (
                    origen,
                    huella,
                    nombre,
                    _titulo_de(nombre),
                    tipo,
                    acceso,
                    TIPOS_ADMITIDOS[PurePosixPath(nombre).suffix.lower()],
                ),
            )

    async def _procesar_archivos(self) -> None:
        if self._deposito is None:
            return
        cursor = await self._conexion.execute(
            "SELECT id, huella, nombre, titulo FROM documentos WHERE origen LIKE 'archivo/%%' "
            "AND estado IN ('pendiente', 'error') AND intentos < %s ORDER BY recibido_en",
            (INTENTOS_MAXIMOS,),
        )
        for fila in await cursor.fetchall():
            # Se cuenta antes de empezar: un archivo que tumba el proceso no se reintenta para siempre.
            await self._conexion.execute("UPDATE documentos SET intentos = intentos + 1 WHERE id = %s", (fila["id"],))
            try:
                contenido = await self._deposito.leer(ruta_original(fila["huella"], fila["nombre"]))
                extraccion = await extraer(fila["nombre"], contenido, self._optico)
                texto = "\n".join(b.texto for b in extraccion.bloques)
                datos = _Datos(fila["titulo"], fecha_del_documento(texto), expedientes_citados(texto))
                await self._guardar(fila["id"], datos, extraccion)
            except ArchivoNoAdmitido as error:
                await self._fallar(fila["id"], str(error), definitivo=True)
            except Exception as error:
                _registro.exception("No se pudo procesar un documento", extra={"documento_id": str(fila["id"])})
                await self._fallar(fila["id"], f"Falló el procesamiento ({type(error).__name__}).", definitivo=False)

    async def _fallar(self, documento: UUID, motivo: str, *, definitivo: bool) -> None:
        self.resultado.con_error += 1
        await self._conexion.execute(
            "UPDATE documentos SET estado = 'error', avisos = %s, intentos = CASE WHEN %s THEN %s ELSE intentos END "
            "WHERE id = %s",
            ([motivo], definitivo, INTENTOS_MAXIMOS, documento),
        )

    async def _guardar(self, documento: UUID, datos: _Datos, extraccion: Extraccion) -> None:
        """Reemplaza los fragmentos en una transacción: una búsqueda ve el documento anterior o el nuevo completo."""
        fragmentos = fragmentar(extraccion.bloques)
        if not fragmentos:
            raise ArchivoNoAdmitido("El documento no tiene texto que se pueda buscar.")
        vectores = await self._vectores.de_documentos([(encabezar(datos.titulo, f), f.texto) for f in fragmentos])
        estado = "revision" if extraccion.avisos else "listo"
        async with self._conexion.transaction(), self._conexion.cursor() as cursor:
            await cursor.execute("DELETE FROM fragmentos WHERE documento_id = %s", (documento,))
            await cursor.executemany(
                "INSERT INTO fragmentos (documento_id, orden, seccion, pagina_inicio, pagina_fin, texto, vector) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s::vector)",
                [
                    (documento, i, f.seccion, f.pagina_inicio, f.pagina_fin, f.texto, como_vector(v))
                    for i, (f, v) in enumerate(zip(fragmentos, vectores, strict=True), 1)
                ],
            )
            await cursor.execute(
                "UPDATE documentos SET estado = %s, titulo = %s, fecha = %s, expedientes = %s, paginas = %s, "
                "paginas_ocr = %s, avisos = %s, modelo = %s, procesado_en = now() WHERE id = %s",
                (
                    estado,
                    datos.titulo,
                    datos.fecha,
                    datos.expedientes,
                    extraccion.paginas,
                    extraccion.paginas_ocr,
                    extraccion.avisos,
                    self._vectores.modelo,
                    documento,
                ),
            )
        if estado == "listo":
            self.resultado.listos += 1
        else:
            self.resultado.en_revision += 1

    # Informes de monitoreo finalizados, que ya están en Firestore

    async def _procesar_informes(self, cliente: firestore.AsyncClient) -> None:
        cursor = await self._conexion.execute(
            "SELECT id, origen, huella, estado, intentos FROM documentos WHERE origen LIKE 'informe/%%'"
        )
        guardados = {f["origen"]: f for f in await cursor.fetchall()}
        leidos = 0
        vistos: set[str] = set()
        async for documento in cliente.collection(INFORMES).stream():
            leidos += 1
            crudo = documento.to_dict() or {}
            resumen = leer_informe(documento.id, crudo)
            bloques = bloques_de_informe(crudo)
            if resumen.estado != "finalizado" or not bloques:
                continue
            origen = f"informe/{documento.id}"
            vistos.add(origen)
            datos = _Datos(
                titulo=ocultar_dni_sueltos(resumen.asunto or f"Informe de {resumen.institucion or 'monitoreo'}")[:300],
                fecha=resumen.fecha,
                expedientes=expedientes_citados("\n".join(b.texto for b in bloques)),
            )
            huella = hashlib.sha256(
                json.dumps([datos.titulo, str(datos.fecha), [(b.tipo, b.texto) for b in bloques]]).encode()
            ).hexdigest()
            anterior = guardados.get(origen)
            if anterior and anterior["huella"] == huella:
                terminado = anterior["estado"] in {"listo", "revision"}
                if terminado or anterior["intentos"] >= INTENTOS_MAXIMOS:
                    continue
            await self._guardar_informe(origen, huella, datos, bloques)
        if not leidos:
            if guardados:
                _registro.error("Firestore no devolvió informes y la búsqueda sí tiene. No se retiró ninguno.")
            return
        if sobrantes := [o for o in guardados if o not in vistos]:
            await self._conexion.execute("DELETE FROM documentos WHERE origen = ANY(%s)", (sobrantes,))
            self.resultado.informes_retirados = len(sobrantes)

    async def _guardar_informe(self, origen: str, huella: str, datos: _Datos, bloques: list[Bloque]) -> None:
        cursor = await self._conexion.execute(
            """
            INSERT INTO documentos (origen, huella, nombre, titulo, tipo, acceso, tipo_contenido, intentos)
            VALUES (%(origen)s, %(huella)s, %(titulo)s, %(titulo)s, 'informe', 'equipo', 'application/json', 1)
            ON CONFLICT (origen) DO UPDATE SET
                huella = EXCLUDED.huella, estado = 'pendiente',
                intentos = CASE WHEN documentos.huella = EXCLUDED.huella THEN documentos.intentos + 1 ELSE 1 END
            RETURNING id
            """,
            {"origen": origen, "huella": huella, "titulo": datos.titulo},
        )
        fila = cast(Mapping[str, Any], await cursor.fetchone())
        try:
            await self._guardar(fila["id"], datos, Extraccion(bloques))
            self.resultado.informes += 1
        except Exception as error:
            _registro.exception("No se pudo procesar un informe", extra={"documento_id": str(fila["id"])})
            await self._fallar(fila["id"], f"Falló el procesamiento ({type(error).__name__}).", definitivo=False)


def encabezar(titulo: str, fragmento: Fragmento) -> str:
    return f"{titulo} - {fragmento.seccion}" if fragmento.seccion else titulo


_PARTES_DE_INFORME: Final = {
    "asunto": "Asunto",
    "antecedentes": "Antecedentes",
    "analisis": "Análisis",
    "conclusionesTabla": "Conclusiones",
    "conclusiones": "Conclusiones",
    "recomendaciones": "Recomendaciones",
}


def _texto_plano(valor: Any) -> str:
    if isinstance(valor, dict):
        return ". ".join(t for t in (_texto_plano(v) for v in valor.values()) if t)
    if isinstance(valor, list):
        return "\n".join(t for t in (_texto_plano(v) for v in valor) if t)
    return " ".join(str(valor).split()) if isinstance(valor, str | int | float) and valor != "" else ""


def bloques_de_informe(datos: Mapping[str, Any]) -> list[Bloque]:
    """Las partes escritas del informe. Las firmas y los datos privados ya se quitaron al depurarlo."""
    informe = datos.get("informe")
    contenido = depurar(informe) if isinstance(informe, dict) else {}
    bloques: list[Bloque] = []
    for campo, titulo in _PARTES_DE_INFORME.items():
        partes = contenido.get(campo)
        textos = [_texto_plano(p) for p in (partes if isinstance(partes, list) else [partes])]
        if textos := [t for t in textos if t]:
            bloques.append(Bloque("titulo", titulo))
            bloques.extend(Bloque("texto", t) for t in textos)
    escrito = sum(len(b.texto) for b in bloques if b.tipo == "texto")
    return bloques if escrito >= _SOLO_LETRAS else []


# Administración


async def reindexar(conexion: Conexion, modelo: str, *, todos: bool) -> int:
    """Vuelve a poner en cola lo procesado con otro modelo, o todo. Mientras tanto se sigue encontrando."""
    cursor = await conexion.execute(
        "UPDATE documentos SET estado = 'pendiente', intentos = 0 "
        "WHERE estado IN ('listo', 'revision') AND (%s OR modelo IS DISTINCT FROM %s)",
        (todos, modelo),
    )
    return cursor.rowcount


async def retirar(conexion: Conexion, deposito: Deposito | None, documento: UUID) -> bool:
    """Quita un documento de la búsqueda. Su archivo pasa a `retirados/` si ningún otro documento lo usa."""
    cursor = await conexion.execute(
        "DELETE FROM documentos d WHERE id = %s AND origen LIKE 'archivo/%%' "
        "RETURNING huella, nombre, "
        "(SELECT count(*) FROM documentos o WHERE o.huella = d.huella AND o.id <> d.id) AS otros",
        (documento,),
    )
    fila = await cursor.fetchone()
    if fila is None:
        return False
    if deposito is not None and not fila["otros"]:
        ruta = ruta_original(fila["huella"], fila["nombre"])
        await deposito.mover(ruta, RETIRADOS + PurePosixPath(ruta).name)
    return True
