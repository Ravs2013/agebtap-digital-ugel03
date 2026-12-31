"""Alta y baja del personal. Cada paso se puede repetir: si algo falla a la mitad, volver a pedirlo lo completa."""

import logging
from typing import Annotated, Any, Final, Literal
from uuid import UUID

from google.cloud import firestore
from pydantic import Field

from agebatp.consulta import Modelo
from agebatp.datos.firestore import USUARIOS
from agebatp.datos.postgres import Piscina
from agebatp.errores import Conflicto, ErrorNegocio, NoEncontrado
from agebatp.personas.cuentas import CuentasWeb
from agebatp.personas.modelos import Persona
from agebatp.personas.permisos import Permiso, exigir

_registro = logging.getLogger(__name__)
_CANDADO: Final = 7_203_004


class NuevoIntegrante(Modelo):
    nombre: Annotated[str, Field(min_length=5, max_length=120)]
    correo: Annotated[str, Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=200)]
    cargo: Annotated[str, Field(min_length=3, max_length=120)]
    # La administración técnica solo se otorga desde la línea de comandos.
    rol: Literal["personal", "jefatura"] = "personal"
    telefono: Annotated[str | None, Field(pattern=r"^\d{9,15}$")] = None


class Alta(Modelo):
    persona_id: UUID
    nombre: str
    correo: str
    rol: str
    especialista_id: int
    enlace_enviado: Annotated[bool, Field(description="Falso si el correo con el enlace no salió: hay que reenviarlo")]


class Integrante(Modelo):
    persona_id: UUID
    nombre: str
    correo: str
    rol: str
    especialista_id: int | None
    activo: bool
    tiene_cuenta: Annotated[bool, Field(description="Falso si todavía no puede entrar a la web")]


class ServicioPersonal:
    def __init__(self, piscina: Piscina, cliente: firestore.AsyncClient, cuentas: CuentasWeb) -> None:
        self._piscina = piscina
        self._cliente = cliente
        self._cuentas = cuentas

    async def dar_de_alta(self, administra: Persona, nuevo: NuevoIntegrante) -> Alta:
        exigir(administra, Permiso.PERSONAL_GESTIONAR)
        correo, nombre = nuevo.correo.strip().lower(), " ".join(nuevo.nombre.split())
        perfiles = await self._perfiles()
        previos = [(i, d) for i, d in perfiles if str(d.get("email") or "").strip().lower() == correo]
        if otro := next((d for _, d in previos if d.get("rol") not in {None, "publico", "personal", "jefatura"}), None):
            raise Conflicto(f"Ese correo ya se usa en la web con el rol {otro['rol']}.")

        # Primero se reserva el lugar en la base: si dos altas coinciden, la segunda espera.
        numeros = [int(d["staffId"]) for _, d in perfiles if str(d.get("staffId") or "").isdigit()]
        propio = next((int(d["staffId"]) for _, d in previos if str(d.get("staffId") or "").isdigit()), None)
        await self._comprobar_libre(correo)
        cuenta = await self._cuentas.buscar(correo) or await self._cuentas.crear(correo, nombre)
        async with self._piscina.connection() as conexion, conexion.transaction():
            await conexion.execute("SELECT pg_advisory_xact_lock(%s)", (_CANDADO,))
            cursor = await conexion.execute(
                """
                INSERT INTO personas (correo, nombre, rol, activo, uid_firebase, especialista_id)
                VALUES (%(correo)s, %(nombre)s, %(rol)s, true, %(uid)s, COALESCE(
                    (SELECT %(propio)s::integer WHERE NOT EXISTS (
                        SELECT FROM personas WHERE especialista_id = %(propio)s AND correo <> %(correo)s)),
                    greatest(%(mayor)s, (SELECT COALESCE(max(especialista_id), 0) FROM personas)) + 1))
                ON CONFLICT (correo) DO UPDATE SET
                    nombre = EXCLUDED.nombre, rol = EXCLUDED.rol, activo = true, uid_firebase = EXCLUDED.uid_firebase,
                    especialista_id = COALESCE(personas.especialista_id, EXCLUDED.especialista_id),
                    actualizado_en = now()
                RETURNING id, especialista_id
                """,
                {
                    "correo": correo,
                    "nombre": nombre,
                    "rol": nuevo.rol,
                    "uid": cuenta.uid,
                    "propio": propio,
                    "mayor": max(numeros, default=0),
                },
            )
            fila = await cursor.fetchone()
        if fila is None:
            raise RuntimeError("La base no devolvió a la persona guardada")
        if not cuenta.activa:
            await self._cuentas.activar(cuenta.uid, activa=True)
        await self._guardar_perfil(cuenta.uid, nuevo, nombre, correo, fila["especialista_id"], previos)
        return Alta(
            persona_id=fila["id"],
            nombre=nombre,
            correo=correo,
            rol=nuevo.rol,
            especialista_id=fila["especialista_id"],
            enlace_enviado=await self._enviar_enlace(correo),
        )

    async def listar(self, administra: Persona) -> list[Integrante]:
        """El equipo del área, con quienes están de baja al final. Las direcciones de las instituciones no salen."""
        exigir(administra, Permiso.PERSONAL_GESTIONAR)
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "SELECT id AS persona_id, nombre, correo, rol, especialista_id, activo, "
                "uid_firebase IS NOT NULL AS tiene_cuenta FROM personas WHERE rol <> 'director' "
                "ORDER BY activo DESC, nombre"
            )
            return [Integrante.model_validate(f) for f in await cursor.fetchall()]

    async def reenviar_enlace(self, administra: Persona, persona_id: UUID) -> bool:
        exigir(administra, Permiso.PERSONAL_GESTIONAR)
        fila = await self._leer(persona_id)
        if not fila["activo"]:
            raise Conflicto("Esa persona está de baja.")
        return await self._enviar_enlace(fila["correo"])

    async def crear_enlace(self, administra: Persona, persona_id: UUID) -> str:
        """Para quien no puede abrir su correo: la administración le entrega el enlace en persona o por un canal seguro.

        Quien tiene el enlace puede elegir la contraseña. Por eso no sirve para otra persona que administra, y queda en
        la auditoría quién lo pidió.
        """
        exigir(administra, Permiso.PERSONAL_GESTIONAR)
        fila = await self._leer(persona_id)
        if not fila["activo"] or not fila["uid_firebase"]:
            raise Conflicto("Esa persona está de baja o todavía no tiene cuenta.")
        if fila["rol"] not in {"personal", "jefatura"}:
            raise ErrorNegocio("Desde aquí solo se crean enlaces para personal y jefatura.")
        return await self._cuentas.crear_enlace_de_clave(fila["correo"])

    async def dar_de_baja(self, administra: Persona, persona_id: UUID) -> None:
        """Cierra sus sesiones y le quita el acceso. Sus registros se conservan con su nombre."""
        exigir(administra, Permiso.PERSONAL_GESTIONAR)
        if persona_id == administra.id:
            raise ErrorNegocio("No puedes darte de baja a ti.")
        fila = await self._leer(persona_id)
        if fila["rol"] not in {"personal", "jefatura"}:
            raise ErrorNegocio("Desde aquí solo se da de baja a personal y jefatura.")
        async with self._piscina.connection() as conexion:
            await conexion.execute(
                "UPDATE personas SET activo = false, actualizado_en = now() WHERE id = %s", (persona_id,)
            )
        if uid := fila["uid_firebase"]:
            await self._cuentas.activar(uid, activa=False)
            referencia = self._cliente.collection(USUARIOS).document(uid)
            if (await referencia.get()).exists:
                # La web decide lo que muestra con este rol; una sesión abierta deja de ver datos al momento.
                await referencia.update({"activo": False, "rol": "publico", "updatedAt": firestore.SERVER_TIMESTAMP})

    async def _comprobar_libre(self, correo: str) -> None:
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute("SELECT rol, activo FROM personas WHERE correo = %s", (correo,))
            fila = await cursor.fetchone()
        if fila and fila["rol"] not in {"personal", "jefatura"}:
            raise Conflicto(f"Ese correo ya tiene acceso con el rol {fila['rol']}.")

    async def _leer(self, persona_id: UUID) -> dict[str, Any]:
        async with self._piscina.connection() as conexion:
            cursor = await conexion.execute(
                "SELECT correo, rol, activo, uid_firebase FROM personas WHERE id = %s", (persona_id,)
            )
            fila = await cursor.fetchone()
        if fila is None:
            raise NoEncontrado("No existe esa persona.")
        return fila

    async def _perfiles(self) -> list[tuple[str, dict[str, Any]]]:
        return [(d.id, d.to_dict() or {}) async for d in self._cliente.collection(USUARIOS).stream()]

    async def _guardar_perfil(
        self,
        uid: str,
        nuevo: NuevoIntegrante,
        nombre: str,
        correo: str,
        numero: int,
        previos: list[tuple[str, dict[str, Any]]],
    ) -> None:
        """Perfil que lee la web. El provisional sin cuenta (`staff_N`) se reemplaza, para que no salga dos veces."""
        lote = self._cliente.batch()
        coleccion = self._cliente.collection(USUARIOS)
        perfil: dict[str, Any] = {
            "nombre": nombre,
            "cargo": nuevo.cargo,
            "email": correo,
            "rol": nuevo.rol,
            "staffId": numero,
            "activo": True,
            "updatedAt": firestore.SERVER_TIMESTAMP,
        }
        if nuevo.telefono:
            perfil["telefono"] = nuevo.telefono
        if not any(i == uid for i, _ in previos):
            perfil["createdAt"] = firestore.SERVER_TIMESTAMP
        lote.set(coleccion.document(uid), perfil, merge=True)
        for identificador, _ in previos:
            if identificador.startswith("staff_"):
                lote.delete(coleccion.document(identificador))
        await lote.commit()

    async def _enviar_enlace(self, correo: str) -> bool:
        try:
            await self._cuentas.enviar_enlace_de_clave(correo)
        except Exception:
            _registro.exception("No se pudo enviar el enlace para elegir la clave")
            return False
        return True
