import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react';
import { Plataforma } from '../../api/plataforma';
import Icon from '../Icon';

const Respuesta = lazy(() => import('./Respuesta'));
const LARGO_MAXIMO = 4_000;
const FECHA = new Intl.DateTimeFormat('es-PE', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'America/Lima' });
const VISTAS = { chat: 'Asistente AGEBATP', conversaciones: 'Conversaciones', recuerdos: 'Lo que recuerdo de ti' };

export default function Asistente({ perfil }) {
    const [abierto, setAbierto] = useState(false);
    const [vista, setVista] = useState('chat');
    const [turnos, setTurnos] = useState([]);
    const [conversacion, setConversacion] = useState(null);
    const [texto, setTexto] = useState('');
    const [ocupado, setOcupado] = useState(false);
    const [error, setError] = useState('');
    const final = useRef(null);

    useEffect(() => {
        final.current?.scrollIntoView({ block: 'end' });
    }, [turnos, abierto, vista]);

    const cambiar = (id, datos) =>
        setTurnos((previos) => previos.map((t) => (t.id === id ? { ...t, ...datos } : t)));

    const enviar = async (evento) => {
        evento?.preventDefault();
        const pregunta = texto.trim();
        if (!pregunta || ocupado) return;
        setTexto('');
        await responder({ id: crypto.randomUUID(), pregunta });
    };

    const responder = async ({ id, pregunta }) => {
        setOcupado(true);
        setTurnos((previos) => [
            ...previos.filter((t) => t.id !== id),
            { id, pregunta, estado: 'en_curso', pasos: [], respuesta: null, util: null },
        ]);
        try {
            const turno = await Plataforma.preguntar({
                id,
                conversacion,
                texto: pregunta,
                alAvanzar: (paso) => cambiar(id, { paso: paso.titulo }),
            });
            setConversacion(turno.conversacion_id);
            cambiar(id, turno);
        } catch (falla) {
            cambiar(id, { estado: 'sin_respuesta', falla: falla.message });
        } finally {
            setOcupado(false);
        }
    };

    const aprobar = async (turno, accion) => {
        const respuesta = await Plataforma.aprobarAccion(accion.id);
        cambiar(turno.id, {
            respuesta: { ...turno.respuesta, acciones: turno.respuesta.acciones.filter((a) => a.id !== accion.id) },
        });
        setTurnos((previos) => [...previos, { id: accion.id, pregunta: null, estado: 'listo', respuesta, util: null }]);
    };

    const valorar = async (turno, util) => {
        cambiar(turno.id, { util });
        await Plataforma.valorar(turno.id, util).catch(() => cambiar(turno.id, { util: turno.util }));
    };

    const empezar = () => {
        setTurnos([]);
        setConversacion(null);
        setVista('chat');
        setError('');
    };

    const retomar = async (id) => {
        try {
            setTurnos(await Plataforma.conversacion(id));
            setConversacion(id);
            setVista('chat');
            setError('');
        } catch (falla) {
            setError(falla.message);
        }
    };

    if (!abierto) {
        return (
            <button type="button" className="pl-burbuja" onClick={() => setAbierto(true)} aria-label="Abrir el asistente">
                <Icon name="message" size={24} />
            </button>
        );
    }

    return (
        <section className="pl-asistente" aria-label={VISTAS.chat}>
            <header className="pl-asistente__titulo">
                {vista !== 'chat' && (
                    <button type="button" className="pl-icono" onClick={() => setVista('chat')} aria-label="Volver">
                        <Icon name="chevronLeft" size={18} />
                    </button>
                )}
                <h2>{VISTAS[vista]}</h2>
                {vista === 'chat' && (
                    <>
                        <button type="button" className="pl-icono" onClick={empezar} disabled={ocupado}
                            aria-label="Conversación nueva" title="Conversación nueva"><Icon name="plus" size={18} /></button>
                        <button type="button" className="pl-icono" onClick={() => setVista('conversaciones')} disabled={ocupado}
                            aria-label="Conversaciones" title="Conversaciones"><Icon name="list" size={18} /></button>
                        <button type="button" className="pl-icono" onClick={() => setVista('recuerdos')}
                            aria-label={VISTAS.recuerdos} title={VISTAS.recuerdos}><Icon name="settings" size={18} /></button>
                    </>
                )}
                <button type="button" className="pl-icono" onClick={() => setAbierto(false)} aria-label="Cerrar">
                    <Icon name="x" size={18} />
                </button>
            </header>
            {error && <p className="pl-error" role="alert">{error}</p>}
            {vista === 'conversaciones' && (
                <Guardados leer={leerConversaciones} borrar={Plataforma.borrarConversacion}
                    vacio="Todavía no tienes conversaciones." alAbrir={retomar}
                    alBorrar={(id) => id === conversacion && empezar()} />
            )}
            {vista === 'recuerdos' && (
                <Guardados leer={leerRecuerdos} borrar={Plataforma.olvidar}
                    vacio="Todavía no guardé nada. Solo tú puedes ver esta lista." />
            )}
            {vista === 'chat' && (
                <>
                    <div className="pl-chat" aria-live="polite">
                        {turnos.length === 0 && (
                            <p className="pl-vacio">
                                Hola, {perfil.nombre.split(' ')[0]}. Pregunta por actividades, expedientes, monitoreo,
                                instituciones o documentos del área, o pídeme registrar un cambio.
                            </p>
                        )}
                        {turnos.map((turno) => (
                            <Turno key={turno.id} turno={turno} alValorar={(util) => valorar(turno, util)}
                                alAprobar={(accion) => aprobar(turno, accion)}
                                alReintentar={ocupado ? null : () => responder(turno)} />
                        ))}
                        <div ref={final} />
                    </div>
                    <form className="pl-entrada" onSubmit={enviar}>
                        <textarea value={texto} rows={2} maxLength={LARGO_MAXIMO} aria-label="Tu pregunta"
                            placeholder="Escribe tu pregunta" onChange={(e) => setTexto(e.target.value)}
                            onKeyDown={(e) => {
                                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) enviar(e);
                            }} />
                        <button type="submit" className="pl-boton" disabled={ocupado || !texto.trim()}>Enviar</button>
                    </form>
                </>
            )}
        </section>
    );
}

function Turno({ turno, alValorar, alAprobar, alReintentar }) {
    const { respuesta } = turno;
    return (
        <>
            {turno.pregunta && <p className="pl-pregunta">{turno.pregunta}</p>}
            {turno.estado === 'en_curso' && (
                <p className="pl-trabajando"><span className="pl-giro" />{turno.paso || 'Pensando'}</p>
            )}
            {turno.estado === 'sin_respuesta' && (
                <p className="pl-error" role="alert">
                    {turno.falla}{' '}
                    {alReintentar && <button type="button" className="pl-enlace" onClick={alReintentar}>Reintentar</button>}
                </p>
            )}
            {respuesta && (
                <article className="pl-respuesta">
                    <Suspense fallback={<p>{respuesta.texto}</p>}><Respuesta texto={respuesta.texto} /></Suspense>
                    {respuesta.avisos.map((aviso) => <p key={aviso} className="pl-nota">{aviso}</p>)}
                    {respuesta.acciones.map((accion) => (
                        <Accion key={accion.id} accion={accion} alAprobar={() => alAprobar(accion)} />
                    ))}
                    {respuesta.fuentes.length > 0 && (
                        <details className="pl-fuentes">
                            <summary>Fuentes ({respuesta.fuentes.length})</summary>
                            <ol>
                                {respuesta.fuentes.map((fuente) => (
                                    <li key={fuente.numero} value={fuente.numero}>
                                        {[fuente.consulta, fuente.sistema, ...fuente.documentos].filter(Boolean).join('. ')}
                                        {fuente.actualizado_en && `. Datos del ${FECHA.format(new Date(fuente.actualizado_en))}`}
                                    </li>
                                ))}
                            </ol>
                        </details>
                    )}
                    {turno.pregunta && turno.estado === 'listo' && (
                        <div className="pl-valoracion">
                            {[[true, 'Me sirvió'], [false, 'No me sirvió']].map(([util, etiqueta]) => (
                                <button key={etiqueta} type="button" className="pl-enlace" aria-pressed={turno.util === util}
                                    onClick={() => alValorar(util)}>{etiqueta}</button>
                            ))}
                        </div>
                    )}
                </article>
            )}
        </>
    );
}

const legible = (valor) => {
    if (valor === null || valor === undefined || valor === '') return '';
    if (typeof valor === 'boolean') return valor ? 'Sí' : 'No';
    if (Array.isArray(valor)) return valor.map(legible).join(', ');
    if (typeof valor === 'object') {
        return Object.entries(valor).map(([c, v]) => `${c.replace(/_/g, ' ')}: ${legible(v)}`).join('; ');
    }
    return String(valor);
};

function Accion({ accion, alAprobar }) {
    const [estado, setEstado] = useState('pendiente');
    const [error, setError] = useState('');

    const aprobar = async () => {
        setEstado('enviando');
        setError('');
        try {
            await alAprobar();
        } catch (falla) {
            setError(falla.message);
            setEstado('pendiente');
        }
    };

    return (
        <div className="pl-accion">
            <strong>{accion.titulo}</strong>
            <dl>
                {Object.entries(accion.detalle).map(([campo, valor]) => legible(valor) && (
                    <div key={campo}><dt>{campo.replace(/_/g, ' ')}</dt><dd>{legible(valor)}</dd></div>
                ))}
            </dl>
            {error && <p className="pl-error" role="alert">{error}</p>}
            <button type="button" className="pl-boton" onClick={aprobar} disabled={estado === 'enviando'}>
                {estado === 'enviando' ? 'Aplicando' : 'Aprobar el cambio'}
            </button>
        </div>
    );
}

const leerConversaciones = async () =>
    (await Plataforma.conversaciones()).elementos.map((c) => ({ id: c.id, texto: c.titulo, fecha: c.actualizada_en }));
const leerRecuerdos = async () =>
    (await Plataforma.recuerdos()).map((r) => ({ id: r.id, texto: r.texto, fecha: r.creado_en }));

function Guardados({ leer, borrar, vacio, alAbrir, alBorrar }) {
    const [lista, setLista] = useState(null);
    const [error, setError] = useState('');

    const cargar = useCallback(() => {
        leer().then(setLista).catch((falla) => setError(falla.message));
    }, [leer]);
    useEffect(cargar, [cargar]);

    const quitar = async (id) => {
        try {
            await borrar(id);
            alBorrar?.(id);
            setLista((previa) => previa.filter((x) => x.id !== id));
        } catch (falla) {
            setError(falla.message);
        }
    };

    return (
        <ul className="pl-lista pl-guardados">
            {error && <li className="pl-error" role="alert">{error}</li>}
            {lista?.length === 0 && <li className="pl-vacio">{vacio}</li>}
            {lista?.map((x) => (
                <li key={x.id} className="pl-guardado">
                    {alAbrir ? <button type="button" className="pl-guardado__texto" onClick={() => alAbrir(x.id)}>{x.texto}</button>
                        : <span className="pl-guardado__texto">{x.texto}</span>}
                    <time dateTime={x.fecha}>{FECHA.format(new Date(x.fecha))}</time>
                    <button type="button" className="pl-icono" onClick={() => quitar(x.id)} aria-label={`Borrar ${x.texto}`}>
                        <Icon name="trash" size={15} />
                    </button>
                </li>
            ))}
        </ul>
    );
}
