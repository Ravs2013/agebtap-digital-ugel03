import { useState } from 'react';
import { Plataforma } from '../../api/plataforma';

const VACIO = { nombre: '', cargo: '', correo: '', telefono: '', rol: 'personal' };

/** La persona recibe un enlace para elegir su contraseña. Nadie más la conoce. */
export default function AltaPersonal({ alTerminar }) {
    const [datos, setDatos] = useState(VACIO);
    const [enviando, setEnviando] = useState(false);
    const [error, setError] = useState('');

    const campo = (nombre) => ({
        value: datos[nombre],
        onChange: (e) => setDatos({ ...datos, [nombre]: e.target.value }),
    });

    const enviar = async (evento) => {
        evento.preventDefault();
        setEnviando(true);
        setError('');
        try {
            const alta = await Plataforma.darDeAlta({ ...datos, telefono: datos.telefono.replace(/\D/g, '') || null });
            alTerminar(alta);
        } catch (falla) {
            setError(falla.message);
            setEnviando(false);
        }
    };

    return (
        <form className="pl-formulario pl-formulario--dos" onSubmit={enviar}>
            <label>Nombre completo<input required minLength={5} maxLength={120} {...campo('nombre')} /></label>
            <label>Cargo<input required minLength={3} maxLength={120} placeholder="Especialista ETP" {...campo('cargo')} /></label>
            <label>Correo<input required type="email" maxLength={200} {...campo('correo')} /></label>
            <label>Teléfono, con el código del país<input type="tel" placeholder="51 987 654 321" {...campo('telefono')} /></label>
            <label>Acceso
                <select {...campo('rol')}>
                    <option value="personal">Personal</option>
                    <option value="jefatura">Jefatura</option>
                </select>
            </label>
            {error && <p className="pl-error pl-ancho" role="alert">{error}</p>}
            <p className="pl-nota pl-ancho">Recibirá un correo con un enlace para elegir su contraseña. Si no usa ese buzón, luego puedes crear el enlace y entregárselo.</p>
            <button type="submit" className="pl-boton pl-ancho" disabled={enviando}>
                {enviando ? 'Agregando' : 'Agregar al equipo'}
            </button>
        </form>
    );
}
