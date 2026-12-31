import { useEffect, useState } from 'react';
import { Plataforma } from '../../api/plataforma';
import { destinoDeEnlace } from '../../api/eventos';
import Icon from '../Icon';

const ICONOS = { actividad: 'calendar', vencimientos: 'clock', reclamo: 'alert', informe: 'fileText' };
const FECHA = new Intl.DateTimeFormat('es-PE', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'America/Lima' });

export default function PanelAvisos({ bandeja, alActualizar, alAbrir, alCerrar }) {
    const [preferencias, setPreferencias] = useState(false);
    const avisos = bandeja.avisos.elementos;

    const marcar = async (ids) => {
        await Plataforma.marcarLeidos(ids).catch((error) => console.warn(error.message));
        alActualizar();
    };
    const abrir = (aviso) => {
        if (!aviso.leido_en) marcar([aviso.id]);
        const destino = destinoDeEnlace(aviso.enlace);
        if (destino) alAbrir(destino);
    };

    return (
        <section className="pl-panel" aria-label="Avisos">
            <header className="pl-panel__titulo">
                <h2>{preferencias ? 'Cómo recibir los avisos' : 'Avisos'}</h2>
                <div className="pl-fila">
                    {!preferencias && bandeja.sin_leer > 0 && (
                        <button type="button" className="pl-enlace" onClick={() => marcar(null)}>Marcar leídos</button>
                    )}
                    <button type="button" className="pl-icono" onClick={() => setPreferencias(!preferencias)}
                        aria-label={preferencias ? 'Volver a los avisos' : 'Cómo recibir los avisos'}>
                        <Icon name={preferencias ? 'chevronLeft' : 'settings'} size={16} />
                    </button>
                    <button type="button" className="pl-icono" onClick={alCerrar} aria-label="Cerrar">
                        <Icon name="x" size={16} />
                    </button>
                </div>
            </header>
            {preferencias ? <FormularioPreferencias alGuardar={() => setPreferencias(false)} /> : (
                <ul className="pl-lista">
                    {avisos.length === 0 && <li className="pl-vacio">No tienes avisos.</li>}
                    {avisos.map((aviso) => (
                        <li key={aviso.id}>
                            <button type="button" className={`pl-aviso ${aviso.leido_en ? '' : 'pl-aviso--nuevo'}`}
                                onClick={() => abrir(aviso)}>
                                <Icon name={ICONOS[aviso.tipo] || 'bell'} size={16} />
                                <span>
                                    <strong>{aviso.titulo}</strong>
                                    <span className="pl-aviso__cuerpo">{aviso.cuerpo}</span>
                                    <time dateTime={aviso.creado_en}>{FECHA.format(new Date(aviso.creado_en))}</time>
                                </span>
                            </button>
                        </li>
                    ))}
                </ul>
            )}
        </section>
    );
}

function FormularioPreferencias({ alGuardar }) {
    const [datos, setDatos] = useState(null);
    const [error, setError] = useState('');

    useEffect(() => {
        Plataforma.preferencias().then(setDatos).catch((e) => setError(e.message));
    }, []);

    const guardar = async (evento) => {
        evento.preventDefault();
        try {
            await Plataforma.guardarPreferencias({ ...datos, telefono: datos.telefono?.replace(/\D/g, '') || null });
            alGuardar();
        } catch (e) {
            setError(e.message);
        }
    };

    return (
        <form className="pl-formulario" onSubmit={guardar}>
            {error && <p className="pl-error" role="alert">{error}</p>}
            {datos && (
                <>
                    <label className="pl-casilla">
                        <input type="checkbox" checked={datos.correo}
                            onChange={(e) => setDatos({ ...datos, correo: e.target.checked })} />
                        Por correo
                    </label>
                    <label className="pl-casilla">
                        <input type="checkbox" checked={datos.whatsapp}
                            onChange={(e) => setDatos({ ...datos, whatsapp: e.target.checked })} />
                        Por WhatsApp
                    </label>
                    {datos.whatsapp && (
                        <label>
                            Número, con el código del país
                            <input type="tel" required value={datos.telefono || ''} placeholder="51 987 654 321"
                                onChange={(e) => setDatos({ ...datos, telefono: e.target.value })} />
                        </label>
                    )}
                    <button type="submit" className="pl-boton">Guardar</button>
                </>
            )}
        </form>
    );
}
