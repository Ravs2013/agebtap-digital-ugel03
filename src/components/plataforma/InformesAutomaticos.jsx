import { useCallback, useEffect, useState } from 'react';
import { Plataforma } from '../../api/plataforma';

const ESTADOS = { recibido: 'En espera', en_proceso: 'En preparación', listo: 'Listo para revisar', fallido: 'No se pudo preparar' };
const FICHAS_MAXIMAS = 15;
const MB_MAXIMOS = 25;
const CADA_MS = 15_000;
const FECHA = new Intl.DateTimeFormat('es-PE', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'America/Lima' });

/** Fichas escaneadas de entrada, borrador revisado de salida. `informes` son los documentos que ya lee la web. */
export default function InformesAutomaticos({ informes, alRevisar, avisar }) {
    const [preparaciones, setPreparaciones] = useState([]);
    const [ocupado, setOcupado] = useState('');
    const [error, setError] = useState('');

    const cargar = useCallback(() => {
        Plataforma.preparaciones().then(setPreparaciones).catch((falla) => setError(falla.message));
    }, []);
    useEffect(cargar, [cargar]);

    const enCurso = preparaciones.some((p) => p.estado === 'recibido' || p.estado === 'en_proceso');
    useEffect(() => {
        if (!enCurso) return undefined;
        const reloj = setInterval(cargar, CADA_MS);
        return () => clearInterval(reloj);
    }, [enCurso, cargar]);

    const aprobar = async (id) => {
        if (!confirm('¿Aprobar el informe? Se genera el Word con el texto que revisaste.')) return;
        setOcupado(id);
        try {
            await Plataforma.aprobarInforme(id);
            avisar('Informe aprobado. Ya puedes descargar el Word.');
        } catch (falla) {
            avisar(falla.message, 'error');
        } finally {
            setOcupado('');
        }
    };

    const descargar = async (id) => {
        setOcupado(id);
        try {
            const url = URL.createObjectURL(await Plataforma.descargarInforme(id));
            const enlace = document.createElement('a');
            enlace.href = url;
            enlace.download = `${id}.docx`;
            enlace.click();
            setTimeout(() => URL.revokeObjectURL(url), 10_000);
        } catch (falla) {
            avisar(falla.message, 'error');
        } finally {
            setOcupado('');
        }
    };

    return (
        <section className="pl-seccion">
            <h3>Informe a partir de las fichas</h3>
            <p className="pl-nota">
                Sube las fichas escaneadas de la visita. El sistema las lee, calcula los resultados y redacta el borrador.
                Tú lo revisas y lo apruebas.
            </p>
            <Envio alEnviar={cargar} />
            {error && <p className="pl-error" role="alert">{error}</p>}
            <ul className="pl-lista">
                {preparaciones.map((p) => {
                    const informe = informes.find((i) => i.id === p.informe_id);
                    const aprobado = informe?.estado === 'finalizado' && informe?.aprobadoPor;
                    return (
                        <li key={p.id} className="pl-preparacion">
                            <div className="pl-fila">
                                <strong>{informe?.institucionNombre || `Informe ${p.programa}`}</strong>
                                <span className="pl-etiqueta">{aprobado ? 'Aprobado' : ESTADOS[p.estado]}</span>
                                <time dateTime={p.creada_en}>{FECHA.format(new Date(p.creada_en))}</time>
                            </div>
                            {p.fichas_archivadas_en && <p className="pl-nota">Las fichas están en el Drive de la jefatura.</p>}
                            {p.error && <p className="pl-error">{p.error}</p>}
                            {p.observaciones.length > 0 && !aprobado && (
                                <details open>
                                    <summary>Compara con las fichas ({p.observaciones.length})</summary>
                                    <ul>
                                        {p.observaciones.map((o) => (
                                            <li key={`${o.archivo}/${o.campo}/${o.detalle}`}>
                                                <strong>{o.archivo}, {o.campo}:</strong> {o.detalle}
                                            </li>
                                        ))}
                                    </ul>
                                </details>
                            )}
                            {informe && (
                                <div className="pl-fila">
                                    <button type="button" className="pl-enlace" onClick={() => alRevisar(informe)}>
                                        {aprobado ? 'Ver' : 'Revisar y corregir'}
                                    </button>
                                    {aprobado ? (
                                        <button type="button" className="pl-boton" disabled={ocupado === informe.id}
                                            onClick={() => descargar(informe.id)}>Descargar Word</button>
                                    ) : (
                                        <button type="button" className="pl-boton" disabled={ocupado === informe.id}
                                            onClick={() => aprobar(informe.id)}>Aprobar</button>
                                    )}
                                </div>
                            )}
                        </li>
                    );
                })}
            </ul>
        </section>
    );
}

function Envio({ alEnviar }) {
    const [programa, setPrograma] = useState('EBA');
    const [envio, setEnvio] = useState({ id: null, fichas: [] });
    const [enviando, setEnviando] = useState(false);
    const [error, setError] = useState('');

    const elegir = (evento) => {
        const fichas = [...evento.target.files];
        const peso = fichas.reduce((suma, f) => suma + f.size, 0);
        if (fichas.length > FICHAS_MAXIMAS) setError(`Envía hasta ${FICHAS_MAXIMAS} fichas.`);
        else if (peso > MB_MAXIMOS * 1024 * 1024) setError(`Las fichas pesan más de ${MB_MAXIMOS} MB en total.`);
        else setError('');
        setEnvio({ id: crypto.randomUUID(), fichas });
    };

    const enviar = async (evento) => {
        evento.preventDefault();
        const formulario = evento.target;
        setEnviando(true);
        setError('');
        try {
            // El identificador se conserva si falla, para que reintentar no prepare dos informes.
            await Plataforma.prepararInforme({ ...envio, programa });
            formulario.reset();
            setEnvio({ id: null, fichas: [] });
            alEnviar();
        } catch (falla) {
            setError(falla.message);
        } finally {
            setEnviando(false);
        }
    };

    return (
        <form className="pl-formulario pl-formulario--dos" onSubmit={enviar}>
            <label>Programa
                <select value={programa} onChange={(e) => setPrograma(e.target.value)}>
                    <option value="EBA">EBA</option>
                    <option value="ETP">ETP</option>
                </select>
            </label>
            <label>Fichas, un archivo por docente (PDF, JPG o PNG)
                <input type="file" required multiple accept=".pdf,.jpg,.jpeg,.png" onChange={elegir} />
            </label>
            {error && <p className="pl-error pl-ancho" role="alert">{error}</p>}
            <button type="submit" className="pl-boton pl-ancho" disabled={enviando || !envio.fichas.length}>
                {enviando ? 'Enviando' : 'Preparar informe'}
            </button>
        </form>
    );
}
