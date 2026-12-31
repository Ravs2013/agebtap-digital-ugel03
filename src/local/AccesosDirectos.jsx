import { useState } from 'react';
import { CLAVE_LOCAL, CUENTAS_LOCALES } from './cuentas';

/** Entrada por rol para recorrer la aplicación sin escribir credenciales. */
export default function AccesosDirectos({ alEntrar }) {
  const [entrando, setEntrando] = useState(false);
  const entrar = async (email) => {
    setEntrando(true);
    await alEntrar(email, CLAVE_LOCAL);
    setEntrando(false);
  };
  return (
    <section className="accesos" aria-labelledby="accesos-titulo">
      <h3 id="accesos-titulo"><span>Acceso directo por rol</span></h3>
      <div>
        {CUENTAS_LOCALES.map((c) => (
          <button key={c.uid} type="button" disabled={entrando} onClick={() => entrar(c.email)}>
            <strong>{c.etiqueta}</strong>
            <span>{c.detalle}</span>
          </button>
        ))}
      </div>
    </section>
  );
}
