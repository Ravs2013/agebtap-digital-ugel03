import { useCallback, useEffect, useState } from 'react';
import { Plataforma } from '../../api/plataforma';
import { PERMISO } from './usePlataforma';

const CAMPOS = [
    ['nombreCompleto', 'Nombre'], ['documentoTipo', 'Documento'], ['documentoNumero', 'Número'], ['telefono', 'Teléfono'],
    ['email', 'Correo'], ['direccion', 'Dirección'], ['representanteNombre', 'Representante'],
    ['representanteDocumento', 'Documento del representante'], ['detalle', 'Detalle'], ['pedido', 'Pedido'],
    ['respuesta', 'Respuesta'], ['atendidoPor', 'Atendido por'],
];
const RESPUESTA_MINIMA = 20;

const dia = (fecha) => fecha.split('-').reverse().join('/');

/** Libro de Reclamaciones: plazos, responsables y respuestas. La jefatura los ve todos; responde la administración o la persona a cargo. */
export default function Reclamos({ puede, personaId, avisar }) {
    const [soloAbiertos, setSoloAbiertos] = useState(true);
    const [reclamos, setReclamos] = useState(null);
    const [equipo, setEquipo] = useState([]);
    const [elegido, setElegido] = useState(null);
    const [error, setError] = useState('');
    const asigna = puede(PERMISO.ASIGNAR_RECLAMOS);

    const cargar = useCallback(() => {
        Plataforma.reclamos(soloAbiertos)
            .then((lista) => { setReclamos(lista); setError(''); })
            .catch((falla) => setError(falla.message));
    }, [soloAbiertos]);
    useEffect(cargar, [cargar]);

    useEffect(() => {
        if (asigna) {
            Plataforma.equipo().then((lista) => setEquipo(lista.filter((p) => p.activo)))
                .catch((falla) => setError(falla.message));
        }
    }, [asigna]);

    const abrir = async (codigo) => {
        try {
            setElegido(await Plataforma.reclamo(codigo));
        } catch (falla) {
            avisar(falla.message, 'error');
        }
    };

    const asignar = async (codigo, responsable) => {
        try {
            await Plataforma.asignarReclamo(codigo, responsable);
            avisar('Responsable asignado. Recibirá un aviso.', 'success');
            cargar();
        } catch (falla) {
            avisar(falla.message, 'error');
        }
    };

    return (
        <section className="pl-seccion">
            <header className="pl-panel__titulo">
                <h2>Libro de Reclamaciones</h2>
                <label className="pl-casilla">
                    <input type="checkbox" checked={!soloAbiertos} onChange={(e) => setSoloAbiertos(!e.target.checked)} />
                    Mostrar los cerrados
                </label>
            </header>
            {error && <p className="pl-error" role="alert">{error}</p>}
            {reclamos?.length === 0 && <p className="pl-vacio">No hay reclamos por atender.</p>}
            {reclamos?.length > 0 && (
                <div className="pl-tabla">
                    <table>
                        <thead><tr><th>Código</th><th>Tipo</th><th>Registrado</th><th>Vence</th><th>Responsable</th><th /></tr></thead>
                        <tbody>
                            {reclamos.map((r) => (
                                <tr key={r.codigo}>
                                    <td>{r.codigo}</td>
                                    <td>{r.tipo || 'Sin tipo'}</td>
                                    <td>{dia(r.registrado_el)}</td>
                                    <td className={r.vencido && !r.cerrado_en ? 'pl-vencido' : ''}>
                                        {r.cerrado_en ? 'Cerrado' : r.vence_el ? dia(r.vence_el) : 'Faltan los feriados del año'}
                                        {r.vencido && !r.cerrado_en && ', vencido'}
                                    </td>
                                    <td>
                                        {asigna && !r.cerrado_en ? (
                                            <select value={r.responsable_id || ''} aria-label={`Responsable de ${r.codigo}`}
                                                onChange={(e) => asignar(r.codigo, e.target.value)}>
                                                <option value="" disabled>Sin asignar</option>
                                                {equipo.map((p) => <option key={p.persona_id} value={p.persona_id}>{p.nombre}</option>)}
                                            </select>
                                        ) : r.responsable || 'Sin asignar'}
                                    </td>
                                    <td><button type="button" className="pl-enlace" onClick={() => abrir(r.codigo)}>Abrir</button></td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
            {elegido && (
                <Detalle reclamo={elegido} responde={asigna || elegido.responsable_id === personaId} alCerrar={() => setElegido(null)}
                    avisar={avisar} alResponder={() => { setElegido(null); cargar(); }} />
            )}
        </section>
    );
}

function Detalle({ reclamo, responde, alCerrar, alResponder, avisar }) {
    const [respuesta, setRespuesta] = useState('');
    const [resultado, setResultado] = useState('atendida');
    const [enviando, setEnviando] = useState(false);

    const responder = async (evento) => {
        evento.preventDefault();
        if (!confirm('¿Registrar la respuesta y cerrar el reclamo? No se puede volver a abrir desde aquí.')) return;
        setEnviando(true);
        try {
            await Plataforma.cerrarReclamo(reclamo.codigo, { resultado, respuesta: respuesta.trim() });
            avisar(`Reclamo ${reclamo.codigo} cerrado.`, 'success');
            alResponder();
        } catch (falla) {
            avisar(falla.message, 'error');
            setEnviando(false);
        }
    };

    return (
        <div className="pl-detalle">
            <header className="pl-panel__titulo">
                <h3>{reclamo.codigo}</h3>
                <button type="button" className="pl-enlace" onClick={alCerrar}>Cerrar</button>
            </header>
            <dl>
                {CAMPOS.map(([campo, etiqueta]) => reclamo.contenido[campo] && (
                    <div key={campo}><dt>{etiqueta}</dt><dd>{String(reclamo.contenido[campo])}</dd></div>
                ))}
            </dl>
            {!reclamo.cerrado_en && !responde && (
                <p className="pl-nota">Responde la administración o la persona a cargo.</p>
            )}
            {!reclamo.cerrado_en && responde && (
                <form className="pl-formulario" onSubmit={responder}>
                    <label>Resultado
                        <select value={resultado} onChange={(e) => setResultado(e.target.value)}>
                            <option value="atendida">Atendido</option>
                            <option value="desestimada">Desestimado</option>
                        </select>
                    </label>
                    <label>Respuesta que se comunicó a la persona
                        <textarea required rows={5} minLength={RESPUESTA_MINIMA} maxLength={5000} value={respuesta}
                            onChange={(e) => setRespuesta(e.target.value)} />
                    </label>
                    <p className="pl-nota">El sistema no envía esta respuesta. Regístrala después de comunicarla.</p>
                    <button type="submit" className="pl-boton" disabled={enviando}>Registrar y cerrar</button>
                </form>
            )}
        </div>
    );
}
