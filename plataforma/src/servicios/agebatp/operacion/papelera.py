"""Eliminación reversible: el documento pasa a la papelera en la misma transacción que lo borra."""

import uuid
from datetime import datetime
from typing import Any, Final, Literal, cast

from google.cloud import firestore

from agebatp.consulta import Modelo
from agebatp.datos.firestore import ACTIVIDADES, EVIDENCIAS, INFORMES, PAPELERA, Documento, en_transaccion, id_valido
from agebatp.errores import Conflicto, NoEncontrado, PermisoDenegado
from agebatp.personas.modelos import Persona
from agebatp.personas.permisos import Permiso, puede

type TipoEliminable = Literal["actividad", "informe"]

_COLECCIONES: Final[dict[str, tuple[str, tuple[str, ...]]]] = {
    "actividad": (ACTIVIDADES, (EVIDENCIAS,)),
    "informe": (INFORMES, ()),
}
_ELIMINAR_AJENOS: Final[dict[str, Permiso]] = {
    "actividad": Permiso.ACTIVIDADES_ELIMINAR_TODAS,
    "informe": Permiso.INFORMES_ELIMINAR_TODOS,
}


class ElementoEliminable(Modelo):
    tipo: str
    id: str
    titulo: str
    subelementos: int


class ElementoEliminado(Modelo):
    papelera_id: str
    tipo: str
    id: str
    titulo: str
    eliminado_por: str
    eliminado_en: datetime | None


def _es_propio(datos: Documento, persona: Persona) -> bool:
    """El nombre visible no prueba quién creó algo; solo cuentan los identificadores de cuenta."""
    if datos.get("creadoPorPersona") == str(persona.id):
        return True
    return persona.uid_firebase is not None and datos.get("creadoPor") == persona.uid_firebase


def _titulo(datos: Documento) -> str:
    informe = datos.get("informe")
    asunto = informe.get("asunto") if isinstance(informe, dict) else None
    return str(datos.get("title") or asunto or datos.get("institucionNombre") or "Sin título")


class Papelera:
    def __init__(self, cliente: firestore.AsyncClient) -> None:
        self._cliente = cliente

    async def revisar(self, persona: Persona, tipo: TipoEliminable, identificador: str) -> ElementoEliminable:
        """Comprueba que exista y que la persona pueda eliminarlo, sin cambiar nada."""
        referencia, subcolecciones = self._origen(tipo, identificador)
        documento = await referencia.get()
        if not documento.exists:
            raise NoEncontrado(f"No existe {tipo} con id {identificador}.")
        datos = documento.to_dict() or {}
        self._autorizar(persona, tipo, datos)
        cantidad = 0
        for nombre in subcolecciones:
            cantidad += len([d async for d in referencia.collection(nombre).stream()])
        return ElementoEliminable(tipo=tipo, id=identificador, titulo=_titulo(datos), subelementos=cantidad)

    async def eliminar(
        self, persona: Persona, tipo: TipoEliminable, identificador: str, motivo: str
    ) -> ElementoEliminado:
        referencia, subcolecciones = self._origen(tipo, identificador)
        destino = self._cliente.collection(PAPELERA).document(uuid.uuid4().hex)

        async def mover(transaccion: firestore.AsyncTransaction) -> str:
            documento = await referencia.get(transaction=transaccion)
            if not documento.exists:
                raise NoEncontrado(f"No existe {tipo} con id {identificador}.")
            datos = documento.to_dict() or {}
            self._autorizar(persona, tipo, datos)
            hijos = {
                nombre: [d async for d in referencia.collection(nombre).stream(transaction=transaccion)]
                for nombre in subcolecciones
            }
            transaccion.create(
                destino,
                {
                    "tipo": tipo,
                    "documentoId": identificador,
                    "titulo": _titulo(datos),
                    "datos": datos,
                    "subcolecciones": {n: {d.id: d.to_dict() for d in docs} for n, docs in hijos.items()},
                    "motivo": motivo,
                    "eliminadoPor": str(persona.id),
                    "eliminadoPorNombre": persona.nombre,
                    "eliminadoEn": firestore.SERVER_TIMESTAMP,
                    "restauradoEn": None,
                },
            )
            for docs in hijos.values():
                for hijo in docs:
                    transaccion.delete(hijo.reference)
            transaccion.delete(referencia)
            return _titulo(datos)

        await en_transaccion(self._cliente, mover)
        return self._describir(destino.id, (await destino.get()).to_dict() or {})

    async def listar(self, persona: Persona, limite: int) -> list[ElementoEliminado]:
        """Lo pendiente de restaurar que esta persona puede restaurar."""
        consulta = self._cliente.collection(PAPELERA).where(filter=firestore.FieldFilter("restauradoEn", "==", None))
        if not puede(persona, Permiso.PAPELERA_RESTAURAR_TODO):
            consulta = consulta.where(filter=firestore.FieldFilter("eliminadoPor", "==", str(persona.id)))
        elementos = [self._describir(d.id, d.to_dict() or {}) async for d in consulta.stream()]
        elementos.sort(key=lambda e: e.eliminado_en.timestamp() if e.eliminado_en else 0, reverse=True)
        return elementos[:limite]

    async def restaurar(self, persona: Persona, papelera_id: str) -> ElementoEliminado:
        if not id_valido(papelera_id):
            raise NoEncontrado("Ese elemento no está en la papelera.")
        guardado = self._cliente.collection(PAPELERA).document(papelera_id)

        async def devolver(transaccion: firestore.AsyncTransaction) -> Documento:
            documento = await guardado.get(transaction=transaccion)
            datos: Documento = documento.to_dict() or {}
            ajeno = datos.get("eliminadoPor") != str(persona.id)
            if not documento.exists or (ajeno and not puede(persona, Permiso.PAPELERA_RESTAURAR_TODO)):
                raise NoEncontrado("Ese elemento no está en la papelera.")
            if datos.get("restauradoEn") is not None:
                raise Conflicto("Ese elemento ya se restauró.")
            referencia, _ = self._origen(cast(TipoEliminable, datos["tipo"]), str(datos["documentoId"]))
            if (await referencia.get(transaction=transaccion)).exists:
                raise Conflicto("Ya existe un elemento con el mismo id; no se puede restaurar encima.")
            transaccion.set(referencia, datos["datos"])
            hijos: dict[str, dict[str, Any]] = datos.get("subcolecciones") or {}
            for nombre, documentos in hijos.items():
                for identificador, contenido in documentos.items():
                    transaccion.set(referencia.collection(nombre).document(identificador), contenido)
            transaccion.update(guardado, {"restauradoEn": firestore.SERVER_TIMESTAMP, "restauradoPor": str(persona.id)})
            return datos

        return self._describir(papelera_id, await en_transaccion(self._cliente, devolver))

    def _origen(
        self, tipo: TipoEliminable, identificador: str
    ) -> tuple[firestore.AsyncDocumentReference, tuple[str, ...]]:
        if not id_valido(identificador):
            raise NoEncontrado(f"No existe {tipo} con id {identificador}.")
        coleccion, subcolecciones = _COLECCIONES[tipo]
        return self._cliente.collection(coleccion).document(identificador), subcolecciones

    @staticmethod
    def _autorizar(persona: Persona, tipo: TipoEliminable, datos: Documento) -> None:
        if puede(persona, _ELIMINAR_AJENOS[tipo]):
            return
        if tipo == "informe" and datos.get("estado") != "borrador":
            raise PermisoDenegado("Solo la jefatura puede eliminar un informe que ya no es borrador.")
        if not _es_propio(datos, persona):
            raise PermisoDenegado("Solo puedes eliminar lo que creaste. Pídeselo a la jefatura.")

    @staticmethod
    def _describir(papelera_id: str, datos: Documento) -> ElementoEliminado:
        fecha = datos.get("eliminadoEn")
        return ElementoEliminado(
            papelera_id=papelera_id,
            tipo=str(datos.get("tipo")),
            id=str(datos.get("documentoId")),
            titulo=str(datos.get("titulo")),
            eliminado_por=str(datos.get("eliminadoPorNombre")),
            eliminado_en=fecha if isinstance(fecha, datetime) else None,
        )
