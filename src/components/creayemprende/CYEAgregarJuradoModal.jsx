import React, { useState } from 'react';
import Icon from '../Icon';
import { C, FUENTES, S, btn, btnDeshabilitado, aviso, MODAL_FONDO, MODAL_CAJA } from './cyeEstilos';
import { GRUPOS_BASE_CYE } from '../../data/creaEmprendeConfig';
import { credencialCYE, siguienteNumeroCredencial } from '../../data/creaEmprendeJurados';
import { agregarJuradoCYE } from '../../firebase/dbCreaEmprende';
import { soloDigitos } from '../../utils/creaEmprendeHelpers';

const FORMULARIO_VACIO = { asiento: GRUPOS_BASE_CYE[0].id, apellidos: '', nombres: '', dni: '', institucion: '', cargo: '' };

/**
 * Alta de un jurado que llega el mismo día. Queda disponible al instante en el Panel de
 * Firmas y, si se marca, recibe su credencial cyecat{a|b|c}.g{G}.j{N}@ugel-sanaurelio.example
 * con una contraseña aleatoria que se muestra una sola vez.
 */
export default function CYEAgregarJuradoModal({ abierto, onCerrar, onCreado, juradosFirestore = [], usuario, onToast }) {
  const [form, setForm] = useState(FORMULARIO_VACIO);
  const [crearCredencial, setCrearCredencial] = useState(true);
  const [guardando, setGuardando] = useState(false);
  const [resultado, setResultado] = useState(null);

  const { categoria, grupo } = GRUPOS_BASE_CYE.find(g => g.id === form.asiento);
  const credencial = credencialCYE(categoria, grupo, siguienteNumeroCredencial(categoria, grupo, juradosFirestore));
  const valido = form.apellidos.trim() && form.nombres.trim() && soloDigitos(form.dni).length === 8;

  if (!abierto) return null;

  const campo = (clave, etiqueta, extra = {}) => (
    <div style={{ marginBottom: 10 }}>
      <label style={S.etiqueta}>{etiqueta}</label>
      <input
        value={form[clave]}
        onChange={e => setForm(f => ({ ...f, [clave]: clave === 'dni' ? soloDigitos(e.target.value).slice(0, 8) : e.target.value }))}
        style={S.input}
        {...extra}
      />
    </div>
  );

  const guardar = async () => {
    try {
      setGuardando(true);
      const res = await agregarJuradoCYE({ ...form, categoria, grupo }, usuario, { juradosFirestore, crearCredencial });
      setResultado(res);
      if (onCreado) {
        onCreado({
          correo: res.correo, categoria, grupo, numeroCredencial: res.numeroCredencial, categorias: [categoria],
          apellidos: form.apellidos.trim(), nombres: form.nombres.trim(),
          nombreCompleto: `${form.apellidos.trim()}, ${form.nombres.trim()}`.toUpperCase(),
          dni: soloDigitos(form.dni), institucion: form.institucion.trim(), cargo: form.cargo.trim(), origen: 'alta'
        });
      }
      if (onToast) onToast(res.advertencia || 'Jurado agregado.', res.advertencia ? 'info' : 'success');
    } catch (err) {
      if (onToast) onToast(err.message, 'error');
    } finally {
      setGuardando(false);
    }
  };

  const cerrar = () => {
    setResultado(null);
    setForm(FORMULARIO_VACIO);
    onCerrar();
  };

  return (
    <div style={{ ...MODAL_FONDO, zIndex: 1300 }} onClick={e => e.stopPropagation()}>
      <div style={MODAL_CAJA}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14, paddingBottom: 10, borderBottom: `2px solid ${C.g100}` }}>
          <h3 style={{ margin: 0, fontSize: 16, color: C.navy2, fontFamily: FUENTES.sans }}>Agregar jurado</h3>
          <button type="button" onClick={cerrar} style={btn('plano', { padding: 4 })}><Icon name="x" size={18} /></button>
        </div>

        {resultado ? (
          <div>
            <div style={{ ...aviso('exito'), marginBottom: 14 }}>
              {resultado.credencialCreada ? 'Jurado registrado y credencial creada.' : 'Jurado registrado.'}
              {resultado.advertencia && <div style={{ marginTop: 4 }}>{resultado.advertencia}</div>}
            </div>
            {(resultado.credencialCreada || resultado.advertencia) && (
              <div style={{ background: C.g50, border: `1px solid ${C.border}`, borderRadius: 6, padding: 12, fontSize: 13, color: C.g800 }}>
                <div><strong>Usuario:</strong> <span style={{ fontFamily: FUENTES.mono }}>{resultado.correo}</span></div>
                {resultado.contrasena && (
                  <>
                    <div style={{ marginTop: 4 }}><strong>Contraseña:</strong> <span style={{ fontFamily: FUENTES.mono }}>{resultado.contrasena}</span></div>
                    <div style={{ marginTop: 6, fontSize: 12, color: C.g500 }}>Anótela ahora: no se volverá a mostrar.</div>
                  </>
                )}
              </div>
            )}
            <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 16 }}>
              <button type="button" onClick={cerrar} style={btn('primario')}>Listo</button>
            </div>
          </div>
        ) : (
          <>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
              <div style={{ marginBottom: 10 }}>
                <label style={S.etiqueta}>Categoría y grupo</label>
                <select value={form.asiento} onChange={e => setForm(f => ({ ...f, asiento: e.target.value }))} style={S.input}>
                  {GRUPOS_BASE_CYE.map(g => <option key={g.id} value={g.id}>Categoría {g.categoria}, grupo {g.grupo}</option>)}
                </select>
              </div>
              {campo('dni', 'DNI', { inputMode: 'numeric', placeholder: '8 dígitos' })}
            </div>
            {campo('apellidos', 'Apellidos', { placeholder: 'Como figuran en el DNI' })}
            {campo('nombres', 'Nombres')}
            {campo('institucion', 'Institución que representa')}
            {campo('cargo', 'Cargo (opcional)')}

            <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5, color: C.g800, margin: '6px 0 10px', cursor: 'pointer' }}>
              <input type="checkbox" checked={crearCredencial} onChange={e => setCrearCredencial(e.target.checked)} style={{ accentColor: C.navy3 }} />
              Crear credencial de acceso
            </label>
            {crearCredencial && (
              <div style={{ fontSize: 12, color: C.g500, background: C.g50, border: `1px solid ${C.border}`, borderRadius: 6, padding: '8px 10px' }}>
                Usuario: <span style={{ fontFamily: FUENTES.mono, color: C.navy2, fontWeight: 700 }}>{credencial}</span>. La contraseña aparecerá al terminar.
              </div>
            )}

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 18 }}>
              <button type="button" onClick={cerrar} style={btn('secundario')}>Cancelar</button>
              <button type="button" onClick={guardar} disabled={!valido || guardando} style={!valido || guardando ? btnDeshabilitado(btn('primario')) : btn('primario')}>
                <Icon name="userPlus" size={14} color={C.white} /> {guardando ? 'Registrando...' : 'Agregar jurado'}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
