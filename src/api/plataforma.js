/* API de AGEBATP Digital: agente, avisos, informes, personal y reclamos. */

import { auth } from '../firebase/config';
import { leerEventos } from './eventos';

const BASE = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '');
const ESPERA_MS = 4_000;
const INTENTOS = 45;

/** Sin la dirección de la API, la web funciona sin estos módulos. */
export const plataformaActiva = Boolean(BASE);

class ErrorPlataforma extends Error {
    constructor(mensaje, codigo = 0) {
        super(mensaje);
        this.codigo = codigo;
    }
}

const esperar = (ms) => new Promise((listo) => setTimeout(listo, ms));

async function enviar(ruta, { metodo = 'GET', datos, formulario } = {}) {
    if (!BASE) throw new ErrorPlataforma('Este módulo todavía no está activado.');
    if (!auth.currentUser) throw new ErrorPlataforma('Inicia sesión otra vez.', 401);
    const cabeceras = { Authorization: `Bearer ${await auth.currentUser.getIdToken()}` };
    if (datos !== undefined) cabeceras['Content-Type'] = 'application/json';
    let respuesta;
    try {
        respuesta = await fetch(`${BASE}/v1${ruta}`, {
            method: metodo,
            headers: cabeceras,
            body: formulario ?? (datos === undefined ? undefined : JSON.stringify(datos)),
        });
    } catch {
        throw new ErrorPlataforma('No hay conexión con el servidor. Vuelve a intentarlo.');
    }
    if (!respuesta.ok) {
        const cuerpo = await respuesta.json().catch(() => ({}));
        throw new ErrorPlataforma(cuerpo.detail || 'El servidor no pudo responder. Vuelve a intentarlo.', respuesta.status);
    }
    return respuesta;
}

async function pedir(ruta, opciones) {
    const respuesta = await enviar(ruta, opciones);
    return respuesta.status === 204 ? null : respuesta.json();
}

/**
 * Pregunta al agente y devuelve el turno. Si la conexión se corta, vuelve a pedir el mismo mensaje: el servidor
 * entrega la respuesta sin repetir los cambios.
 */
async function preguntar({ id, conversacion, texto, alAvanzar }) {
    const datos = { id, conversacion_id: conversacion, texto };
    let fallas = 0;
    for (let intento = 0; intento < INTENTOS; intento += 1) {
        try {
            const respuesta = await enviar('/agente/mensajes', { metodo: 'POST', datos });
            for await (const evento of leerEventos(respuesta.body)) {
                if (evento.nombre === 'paso') alAvanzar?.(evento.datos);
                if (evento.nombre === 'error') throw new ErrorPlataforma(evento.datos.mensaje, 422);
                if (evento.nombre === 'respuesta' && evento.datos.estado !== 'en_curso') return evento.datos;
            }
        } catch (error) {
            fallas += 1;
            if (error.codigo || fallas >= 3) {
                throw error instanceof ErrorPlataforma
                    ? error
                    : new ErrorPlataforma('Se cortó la conexión. Vuelve a intentarlo.');
            }
        }
        await esperar(ESPERA_MS);
    }
    throw new ErrorPlataforma('La respuesta está tardando demasiado. Revísala más tarde en tus conversaciones.');
}

export const Plataforma = {
    perfil: () => pedir('/yo'),

    preguntar,
    aprobarAccion: (id) => pedir(`/agente/acciones/${id}`, { metodo: 'POST' }),
    conversaciones: () => pedir('/agente/conversaciones'),
    conversacion: (id) => pedir(`/agente/conversaciones/${id}`),
    borrarConversacion: (id) => pedir(`/agente/conversaciones/${id}`, { metodo: 'DELETE' }),
    valorar: (id, util) => pedir(`/agente/mensajes/${id}/valoracion`, { metodo: 'PUT', datos: { util } }),
    recuerdos: () => pedir('/agente/recuerdos'),
    olvidar: (id) => pedir(`/agente/recuerdos/${id}`, { metodo: 'DELETE' }),

    avisos: () => pedir('/avisos?limite=30'),
    marcarLeidos: (avisos = null) => pedir('/avisos/leidos', { metodo: 'POST', datos: { avisos } }),
    preferencias: () => pedir('/avisos/preferencias'),
    guardarPreferencias: (datos) => pedir('/avisos/preferencias', { metodo: 'PUT', datos }),

    prepararInforme: ({ id, programa, fichas }) => {
        const formulario = new FormData();
        formulario.append('id', id);
        formulario.append('programa', programa);
        for (const ficha of fichas) formulario.append('fichas', ficha);
        return pedir('/informes/preparaciones', { metodo: 'POST', formulario });
    },
    preparaciones: () => pedir('/informes/preparaciones'),
    aprobarInforme: (id) => pedir(`/informes/${encodeURIComponent(id)}/aprobacion`, { metodo: 'POST' }),
    descargarInforme: async (id) => (await enviar(`/informes/${encodeURIComponent(id)}/documento`)).blob(),

    equipo: () => pedir('/personal'),
    darDeAlta: (datos) => pedir('/personal', { metodo: 'POST', datos }),
    reenviarEnlace: (id) => pedir(`/personal/${id}/enlace`, { metodo: 'POST' }),
    crearEnlace: (id) => pedir(`/personal/${id}/enlace-directo`, { metodo: 'POST' }),
    darDeBaja: (id) => pedir(`/personal/${id}`, { metodo: 'DELETE' }),

    reclamos: (soloAbiertos) => pedir(`/reclamos?solo_abiertos=${soloAbiertos}`),
    reclamo: (codigo) => pedir(`/reclamos/${encodeURIComponent(codigo)}`),
    asignarReclamo: (codigo, responsable_id) =>
        pedir(`/reclamos/${encodeURIComponent(codigo)}/responsable`, { metodo: 'PUT', datos: { responsable_id } }),
    cerrarReclamo: (codigo, datos) =>
        pedir(`/reclamos/${encodeURIComponent(codigo)}/respuesta`, { metodo: 'POST', datos }),
};
