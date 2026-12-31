import { useCallback, useEffect, useState } from 'react';
import { Plataforma } from '../../api/plataforma';
import AltaPersonal from './AltaPersonal';

/** Altas, bajas y enlaces de acceso. Lo ve quien administra. */
export default function AccesosPersonal({ perfil, avisar }) {
    const [equipo, setEquipo] = useState(null);
    const [agregando, setAgregando] = useState(false);
    const [error, setError] = useState('');
    const [directo, setDirecto] = useState(null);

    const cargar = useCallback(() => {
        Plataforma.equipo().then(setEquipo).catch((falla) => setError(falla.message));
    }, []);
    useEffect(cargar, [cargar]);

    const hacer = async (accion, mensaje) => {
        try {
            const resultado = await accion();
            avisar(typeof mensaje === 'function' ? mensaje(resultado) : mensaje, 'success');
            cargar();
        } catch (falla) {
            avisar(falla.message, 'error');
        }
    };

    const alAgregar = (alta) => {
        setAgregando(false);
        cargar();
        if (alta.enlace_enviado) avisar(`${alta.nombre} ya es parte del equipo.`, 'success');
        else avisar(`${alta.nombre} se agregó, pero el correo no salió. Usa «Crear enlace» y entrégaselo.`, 'error');
    };

    const crearEnlace = async (persona) => {
        try {
            setDirecto({ persona, ...(await Plataforma.crearEnlace(persona.persona_id)) });
        } catch (falla) {
            avisar(falla.message, 'error');
        }
    };

    const baja = (persona) => {
        if (!confirm(`¿Dar de baja a ${persona.nombre}? Pierde el acceso ahora. Lo que registró se conserva.`)) return;
        hacer(() => Plataforma.darDeBaja(persona.persona_id), `${persona.nombre} ya no tiene acceso.`);
    };

    return (
        <section className="pl-seccion">
            <header className="pl-panel__titulo">
                <h3>Accesos del equipo</h3>
                <button type="button" className="pl-boton" onClick={() => setAgregando(!agregando)}>
                    {agregando ? 'Cancelar' : 'Agregar personal'}
                </button>
            </header>
            {agregando && <AltaPersonal alTerminar={alAgregar} />}
            {error && <p className="pl-error" role="alert">{error}</p>}
            {directo && (
                <div className="pl-detalle">
                    <label className="pl-directo">Enlace para {directo.persona.nombre}
                        <input readOnly value={directo.enlace} onFocus={(e) => e.target.select()} />
                    </label>
                    <p className="pl-nota">
                        Quien lo abra elige la contraseña de esta cuenta. Entrégalo solo a {directo.persona.nombre}. Sirve una vez y
                        vence pronto.
                    </p>
                    <div className="pl-fila">
                        <button type="button" className="pl-boton" onClick={() => navigator.clipboard.writeText(directo.enlace)
                            .then(() => avisar('Enlace copiado.', 'success'), () => avisar('Cópialo a mano.', 'error'))}>Copiar</button>
                        <button type="button" className="pl-enlace" onClick={() => setDirecto(null)}>Cerrar</button>
                    </div>
                </div>
            )}
            <ul className="pl-lista">
                {equipo?.map((p) => (
                    <li key={p.persona_id} className="pl-integrante">
                        <span><strong>{p.nombre}</strong><span>{p.correo}</span></span>
                        <span className="pl-etiqueta">{p.activo ? p.rol : 'de baja'}</span>
                        {p.activo && p.tiene_cuenta && (
                            <button type="button" className="pl-enlace" onClick={() => hacer(
                                () => Plataforma.reenviarEnlace(p.persona_id),
                                (r) => {
                                    if (!r.enviado) throw new Error('El correo no salió. Vuelve a intentarlo.');
                                    return `Se envió el enlace a ${p.correo}.`;
                                },
                            )}>Enviar por correo</button>
                        )}
                        {p.activo && p.tiene_cuenta && p.rol !== 'admin' && (
                            <button type="button" className="pl-enlace" onClick={() => crearEnlace(p)}>Crear enlace</button>
                        )}
                        {p.activo && p.rol !== 'admin' && p.persona_id !== perfil.id && (
                            <button type="button" className="pl-enlace pl-enlace--peligro" onClick={() => baja(p)}>Dar de baja</button>
                        )}
                    </li>
                ))}
            </ul>
        </section>
    );
}
