"""Línea de comandos: servidor, migraciones, sincronización y accesos."""

import asyncio
import logging
import os
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any
from uuid import UUID

import typer
import uvicorn

from agebatp.agente.conversaciones import borrar_conversaciones_antiguas
from agebatp.agente.evaluacion import evaluar_agente, leer_casos_agente
from agebatp.api.servidor import crear_api, crear_servicio_informes
from agebatp.avisos.canales import abrir_canales
from agebatp.avisos.envio import despachar
from agebatp.avisos.vencimientos import avisar_vencimientos
from agebatp.avisos.vigilancia import vigilar_actividades
from agebatp.configuracion import (
    Configuracion,
    configuracion,
    configuracion_api,
    configuracion_avisos,
    configuracion_mcp,
)
from agebatp.datos.firestore import crear_cliente
from agebatp.datos.migrador import conceder, migrar
from agebatp.datos.postgres import abrir_conexion, abrir_piscina
from agebatp.documentos.busqueda import ServicioDocumentos
from agebatp.documentos.drive import AccesoDrive, Autorizacion, Drive, guardar_acceso
from agebatp.documentos.evaluacion import evaluar, leer_casos
from agebatp.documentos.google import (
    DepositoGoogle,
    LectorDocumentAI,
    OrdenadorGoogle,
    VectoresGemini,
    crear_cliente_ia,
)
from agebatp.documentos.ingesta import Ingesta, reindexar, retirar
from agebatp.expedientes.historico import ResultadoHistorico, cargar_historico
from agebatp.expedientes.sincronizacion import sincronizar
from agebatp.mcp.servidor import crear_aplicacion
from agebatp.monitoreo.informes.archivo import Archivadas, archivar_fichas
from agebatp.operacion.controles import limpiar_controles
from agebatp.personas.padron import aplicar_padron, exportar_propuesta, generar_cuentas, leer_padron
from agebatp.personas.repositorio import desvincular_cuenta
from agebatp.reclamos.servicio import plazo_de_reclamos, registrar_nuevos
from agebatp.registro import configurar_registro
from agebatp.semantica.calculo import Lecturas
from agebatp.semantica.catalogo import publicar
from agebatp.semantica.contrato import leer_contratos
from agebatp.semantica.propuesta import a_yaml, proponer
from agebatp.semantica.seguimiento import medir, verificar
from agebatp.semantica.servicio import nombres_del_equipo

aplicacion = typer.Typer(no_args_is_help=True, add_completion=False, pretty_exceptions_show_locals=False)
base = typer.Typer(no_args_is_help=True, help="Base de datos")
personas = typer.Typer(no_args_is_help=True, help="Accesos de las personas")
semantica = typer.Typer(no_args_is_help=True, help="Definiciones del área")
fichas = typer.Typer(no_args_is_help=True, help="Fichas de monitoreo en el Drive de la jefatura")
avisos = typer.Typer(no_args_is_help=True, help="Avisos a las personas")
agente = typer.Typer(no_args_is_help=True, help="Agente de la web")
documentos = typer.Typer(no_args_is_help=True, help="Documentos que se pueden buscar")
aplicacion.add_typer(base, name="base")
aplicacion.add_typer(semantica, name="semantica")
aplicacion.add_typer(documentos, name="documentos")
aplicacion.add_typer(fichas, name="fichas")
aplicacion.add_typer(avisos, name="avisos")
aplicacion.add_typer(agente, name="agente")
aplicacion.add_typer(personas, name="personas")

_registro = logging.getLogger("agebatp")


@aplicacion.callback()
def _preparar() -> None:
    configurar_registro()


@aplicacion.command()
def mcp() -> None:
    """Inicia el servidor MCP."""
    _servir(crear_aplicacion(configuracion_mcp()))


@aplicacion.command()
def api() -> None:
    """Inicia el servicio que usa la web: agente, avisos, informes, personal y reclamos."""
    _servir(crear_api(configuracion_api()))


@aplicacion.command()
def informes() -> None:
    """Inicia el servicio que prepara los informes de monitoreo. Solo lo llama su cola."""
    _servir(crear_servicio_informes(configuracion()))


def _servir(servicio: Any) -> None:
    uvicorn.run(
        servicio,
        host="0.0.0.0",  # noqa: S104 - dentro del contenedor
        port=int(os.environ.get("PORT", "8080")),
        log_config=None,
        access_log=False,
        server_header=False,
        proxy_headers=True,
        timeout_graceful_shutdown=8,
    )


@aplicacion.command("sincronizar-expedientes")
def sincronizar_expedientes(
    recargar: Annotated[bool, typer.Option("--recargar", help="Vuelve a leer todas las entregas del portal")] = False,
) -> None:
    """Carga las entregas del portal, copia las semanas de la web y limpia los controles vencidos."""

    async def ejecutar() -> bool:
        historico = ResultadoHistorico()
        ajustes = configuracion()
        async with abrir_conexion(ajustes) as conexion:
            await conexion.set_autocommit(True)
            if ajustes.deposito_esinad:
                deposito = DepositoGoogle(ajustes.proyecto_google, ajustes.deposito_esinad)
                historico = await cargar_historico(conexion, deposito, desde_cero=recargar)
                _registro.info("Histórico cargado", extra=asdict(historico))
            resultado = await sincronizar(crear_cliente(ajustes), conexion)
            await limpiar_controles(conexion)
        _registro.info("Expedientes sincronizados", extra=asdict(resultado))
        return not (historico.parciales or historico.rechazadas)

    if not asyncio.run(ejecutar()):  # lo demás ya quedó cargado; el error hace que alguien lo revise
        raise typer.Exit(1)


@base.command("migrar")
def base_migrar(
    conceder_a: Annotated[list[str] | None, typer.Option(help="rol=usuario, por ejemplo agebatp_mcp=mcp@p.iam")] = None,
) -> None:
    """Aplica las migraciones, publica las definiciones y une cada identidad de servicio con su rol."""

    async def ejecutar() -> None:
        async with abrir_conexion(configuracion()) as conexion:
            aplicadas = await migrar(conexion)
            conceptos = await publicar(conexion, leer_contratos())
            for par in conceder_a or []:
                rol, _, usuario = par.partition("=")
                await conceder(conexion, rol, usuario)
        _registro.info("Base al día", extra={"aplicadas": aplicadas, "conceptos": conceptos})

    asyncio.run(ejecutar())


@semantica.command("verificar")
def semantica_verificar() -> None:
    """Calcula todas las definiciones con los datos de hoy y guarda el resultado."""

    async def ejecutar() -> list[str]:
        ajustes = configuracion()
        async with abrir_conexion(ajustes) as conexion:
            return await verificar(conexion, crear_cliente(ajustes))

    if rotos := asyncio.run(ejecutar()):
        _registro.error("Hay definiciones que no se pueden calcular", extra={"conceptos": rotos})
        raise typer.Exit(1)
    _registro.info("Definiciones verificadas")


@semantica.command("medir")
def semantica_medir() -> None:
    """Muestra cuántas definiciones son oficiales, cuánto se usan y qué datos hay que corregir."""

    async def ejecutar() -> str:
        async with abrir_conexion(configuracion()) as conexion:
            return (await medir(conexion)).model_dump_json(indent=2)

    typer.echo(asyncio.run(ejecutar()))


@semantica.command("proponer")
def semantica_proponer(
    pedido: Annotated[str, typer.Argument(help="El concepto, en palabras del área")],
    destino: Annotated[Path, typer.Argument(help="Archivo YAML donde se escribe el borrador")],
) -> None:
    """Escribe un borrador de definición con Gemini y lo prueba contra la base. No lo publica."""

    async def ejecutar() -> str:
        ajustes = configuracion()
        async with abrir_conexion(ajustes) as conexion:
            lecturas = Lecturas(crear_cliente(ajustes), await nombres_del_equipo(conexion))
            contrato = await proponer(
                crear_cliente_ia(ajustes), ajustes.modelo_redaccion, conexion, lecturas, leer_contratos(), pedido
            )
        return a_yaml(contrato)

    if destino.exists():
        raise typer.BadParameter("Ese archivo ya existe")
    destino.write_text(asyncio.run(ejecutar()), encoding="utf-8")
    _registro.info("Borrador escrito. Revísalo antes de publicarlo", extra={"archivo": str(destino)})


def _deposito(ajustes: Configuracion) -> DepositoGoogle | None:
    return DepositoGoogle(ajustes.proyecto_google, ajustes.deposito) if ajustes.deposito else None


@documentos.command("procesar")
def documentos_procesar() -> None:
    """Recibe los archivos nuevos del depósito y los informes finalizados, y los deja listos para buscar."""

    async def ejecutar() -> bool:
        ajustes = configuracion()
        optico = (
            LectorDocumentAI(ajustes.proyecto_google, ajustes.region_ocr, ajustes.procesador_ocr, ajustes.version_ocr)
            if ajustes.procesador_ocr
            else None
        )
        async with abrir_conexion(ajustes) as conexion:
            await conexion.set_autocommit(True)
            ingesta = Ingesta(conexion, VectoresGemini(ajustes), _deposito(ajustes), optico)
            resultado = await ingesta.ejecutar(crear_cliente(ajustes))
        _registro.info("Documentos procesados", extra=asdict(resultado))
        return not (resultado.con_error or resultado.rechazados)

    # Lo demás ya quedó listo. Terminar con error hace que alguien reciba el aviso y revise esos archivos.
    if not asyncio.run(ejecutar()):
        _registro.error("Hay documentos que no se pudieron cargar. Revísalos con `agebatp documentos estado`")
        raise typer.Exit(1)


@documentos.command("estado")
def documentos_estado() -> None:
    """Lista los documentos que faltan procesar, fallaron o necesitan una revisión."""

    async def ejecutar() -> list[str]:
        async with abrir_conexion(configuracion()) as conexion:
            cursor = await conexion.execute(
                "SELECT id, estado, intentos, origen, avisos FROM documentos "
                "WHERE estado <> 'listo' ORDER BY estado, origen"
            )
            return [
                f"{f['id']}  {f['estado']}  intentos: {f['intentos']}  {f['origen']}  {' '.join(f['avisos'])}"
                for f in await cursor.fetchall()
            ]

    typer.echo("\n".join(asyncio.run(ejecutar())) or "Todos los documentos están listos.")


@documentos.command("reindexar")
def documentos_reindexar(
    todos: Annotated[bool, typer.Option("--todos", help="También los que ya usan el modelo actual")] = False,
) -> None:
    """Pone en cola los documentos procesados con otro modelo de vectores."""

    async def ejecutar() -> int:
        ajustes = configuracion()
        async with abrir_conexion(ajustes) as conexion:
            return await reindexar(conexion, ajustes.modelo_vectores, todos=todos)

    _registro.info("Documentos en cola", extra={"documentos": asyncio.run(ejecutar())})


@documentos.command("retirar")
def documentos_retirar(documento: UUID) -> None:
    """Quita un documento de la búsqueda y aparta su archivo."""

    async def ejecutar() -> bool:
        ajustes = configuracion()
        async with abrir_conexion(ajustes) as conexion:
            return await retirar(conexion, _deposito(ajustes), documento)

    if not asyncio.run(ejecutar()):
        raise typer.BadParameter("No hay un archivo con ese id")
    _registro.info("Documento retirado", extra={"documento_id": str(documento)})


@documentos.command("evaluar")
def documentos_evaluar(casos: Path) -> None:
    """Mide la búsqueda con un YAML de preguntas y los documentos que las responden."""

    async def ejecutar() -> str:
        ajustes = configuracion()
        ordenador = OrdenadorGoogle(ajustes.proyecto_google, ajustes.modelo_orden) if ajustes.modelo_orden else None
        async with abrir_piscina(ajustes) as piscina:
            servicio = ServicioDocumentos(piscina, VectoresGemini(ajustes), ordenador, ajustes.relevancia_minima)
            return (await evaluar(servicio, leer_casos(casos))).model_dump_json(indent=2)

    typer.echo(asyncio.run(ejecutar()))


@fichas.command("archivar")
def fichas_archivar() -> None:
    """Pasa las fichas de los informes aprobados al Drive de la jefatura y borra la copia temporal."""

    async def ejecutar() -> Archivadas:
        c = configuracion()
        if not (c.acceso_drive and c.carpeta_drive and c.deposito_informes):
            raise typer.BadParameter("Faltan AGEBATP_ACCESO_DRIVE, AGEBATP_CARPETA_DRIVE o AGEBATP_DEPOSITO_INFORMES")
        drive = Drive.abrir(AccesoDrive.model_validate_json(c.acceso_drive.get_secret_value()))
        await drive.cuenta()  # si la autorización venció, se sabe aunque no haya nada pendiente
        temporal = DepositoGoogle(c.proyecto_google, c.deposito_informes)
        async with abrir_conexion(c) as conexion:
            await conexion.set_autocommit(True)
            return await archivar_fichas(conexion, crear_cliente(c), temporal, drive, c.carpeta_drive)

    resultado = asyncio.run(ejecutar())
    _registro.info("Fichas archivadas", extra=asdict(resultado))
    if resultado.con_error:
        raise typer.Exit(1)


@fichas.command("autorizar-drive")
def fichas_autorizar_drive(
    cuenta: Annotated[str, typer.Argument(help="Correo de la cuenta de Google que guardará las fichas")],
    proyecto: Annotated[str, typer.Option(help="Proyecto donde está el secreto agebatp-drive")],
    cliente_id: Annotated[str, typer.Option(prompt="Identificador del cliente")],
    cliente_secreto: Annotated[str, typer.Option(prompt="Secreto del cliente", hide_input=True)],
) -> None:
    """Pide el permiso a la dueña de la cuenta y lo guarda en Secret Manager, sin mostrarlo."""
    autorizacion = Autorizacion(cliente_id, cliente_secreto)
    typer.echo(f"Abre este enlace con la cuenta {cuenta} y acepta:\n\n{autorizacion.direccion}\n")
    typer.echo("Al terminar, el navegador muestra una página que no carga. Es normal: copia su dirección completa.")
    direccion_final = typer.prompt("Dirección", hide_input=True)
    try:
        acceso = autorizacion.terminar(direccion_final)
    except ValueError as error:
        raise typer.BadParameter(str(error)) from error
    autorizada = asyncio.run(Drive.abrir(acceso).cuenta())
    if autorizada.lower() != cuenta.lower():
        raise typer.BadParameter("Se autorizó otra cuenta. No se guardó nada")
    guardar_acceso(proyecto, acceso)
    typer.echo("Permiso guardado.")


@avisos.command("revisar")
def avisos_revisar() -> None:
    """Avisa los cambios de actividades, controla el plazo de los reclamos nuevos y envía lo pendiente."""

    async def ejecutar() -> list[str]:
        ajustes = configuracion_avisos()
        cliente = crear_cliente(ajustes)
        fallas = []
        async with abrir_conexion(ajustes) as conexion:
            await conexion.set_autocommit(True)
            # Si una fuente falla, las otras siguen: un problema con reclamos no debe callar las actividades.
            for nombre, revision in (
                ("actividades", vigilar_actividades(conexion, cliente)),
                ("reclamos", registrar_nuevos(conexion, cliente, plazo_de_reclamos())),
            ):
                try:
                    creados = await revision
                    _registro.info("Revisión terminada", extra={"fuente": nombre, "nuevos": creados})
                except Exception:
                    _registro.exception("Falló una revisión", extra={"fuente": nombre})
                    fallas.append(nombre)
            resultado = await despachar(conexion, abrir_canales(ajustes), str(ajustes.url_web))
        _registro.info("Avisos enviados", extra=asdict(resultado))
        return fallas

    if asyncio.run(ejecutar()):
        raise typer.Exit(1)


@avisos.command("vencimientos")
def avisos_vencimientos() -> None:
    """Prepara el resumen de plazos de cada persona. Repetirlo el mismo día no envía otro."""

    async def ejecutar() -> int:
        ajustes = configuracion()
        async with abrir_conexion(ajustes) as conexion:
            await conexion.set_autocommit(True)
            await borrar_conversaciones_antiguas(conexion)
            return await avisar_vencimientos(conexion, crear_cliente(ajustes))

    _registro.info("Vencimientos avisados", extra={"personas": asyncio.run(ejecutar())})


@agente.command("evaluar")
def agente_evaluar(
    correo: Annotated[str, typer.Argument(help="Persona con cuyos permisos se responde")],
    casos: Annotated[Path | None, typer.Option(help="YAML con otros casos. Vacío: los del sistema")] = None,
) -> None:
    """Hace preguntas reales al agente y comprueba qué consultó y qué respondió. No puede cambiar datos."""

    async def ejecutar() -> tuple[str, bool]:
        evaluacion = await evaluar_agente(configuracion_api(), correo, leer_casos_agente(casos))
        return evaluacion.model_dump_json(indent=2), not evaluacion.fallidos

    texto, aprobada = asyncio.run(ejecutar())
    typer.echo(texto)
    if not aprobada:
        raise typer.Exit(1)


@personas.command("exportar")
def personas_exportar(destino: Path) -> None:
    """Escribe los perfiles internos de la web en un CSV, todos inactivos, para que una persona los revise."""
    total = asyncio.run(exportar_propuesta(crear_cliente(configuracion()), destino))
    _registro.info("Propuesta de accesos escrita", extra={"personas": total, "archivo": str(destino)})


@personas.command("aplicar")
def personas_aplicar(origen: Path) -> None:
    """Da de alta o actualiza los accesos de un CSV ya revisado."""
    filas = leer_padron(origen)

    async def ejecutar() -> int:
        async with abrir_conexion(configuracion()) as conexion:
            return await aplicar_padron(conexion, filas)

    _registro.info("Accesos aplicados", extra={"personas": asyncio.run(ejecutar())})


@personas.command("cuentas")
def personas_cuentas(origen: Path, cuentas: Path, claves: Path) -> None:
    """Genera desde el mismo CSV las cuentas para importar en Keycloak y la lista de claves temporales."""
    total = generar_cuentas(leer_padron(origen), cuentas, claves)
    _registro.info("Cuentas generadas", extra={"personas": total})


@personas.command("desvincular")
def personas_desvincular(correo: str) -> None:
    """Olvida la cuenta enlazada a un correo, para que la persona vuelva a enlazarse al entrar."""

    async def ejecutar() -> bool:
        async with abrir_conexion(configuracion()) as conexion:
            return await desvincular_cuenta(conexion, correo)

    if not asyncio.run(ejecutar()):
        raise typer.BadParameter("No hay una persona con ese correo")
    _registro.info("Cuenta desvinculada")


if __name__ == "__main__":
    aplicacion()
