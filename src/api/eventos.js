/** Lee los eventos que envía el agente (formato `text/event-stream`). Las líneas de latido se ignoran. */
export async function* leerEventos(cuerpo) {
    const lector = cuerpo.pipeThrough(new TextDecoderStream()).getReader();
    let pendiente = '';
    try {
        for (;;) {
            const { value, done } = await lector.read();
            if (done) return;
            pendiente += value;
            const bloques = pendiente.split('\n\n');
            pendiente = bloques.pop();
            for (const bloque of bloques) {
                const evento = interpretar(bloque);
                if (evento) yield evento;
            }
        }
    } finally {
        lector.cancel().catch(() => {});
    }
}

function interpretar(bloque) {
    let nombre = 'message';
    const datos = [];
    for (const linea of bloque.split('\n')) {
        if (linea.startsWith('event:')) nombre = linea.slice(6).trim();
        if (linea.startsWith('data:')) datos.push(linea.slice(5).trimStart());
    }
    return datos.length ? { nombre, datos: JSON.parse(datos.join('\n')) } : null;
}

/** Convierte el enlace de un aviso en la pestaña que debe abrir la web. */
export function destinoDeEnlace(enlace) {
    const parametros = new URLSearchParams((enlace || '').split('?')[1] || '');
    if (parametros.has('actividad')) return { pestana: 'actividades', actividad: parametros.get('actividad') };
    if (parametros.has('informe')) return { pestana: 'monitoreo', seccion: 'informes', informe: parametros.get('informe') };
    if (parametros.get('modulo') === 'monitoreo') return { pestana: 'monitoreo', seccion: 'informes' };
    if (parametros.get('modulo') === 'reclamos') return { pestana: 'reclamos' };
    return null;
}
