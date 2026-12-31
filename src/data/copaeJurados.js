/* ═══════════════════════════════════════════════════════════════
   JURADOS EVALUADORES OFICIALES — PRECONGRESO COPAE UGEL San Aurelio
   Credenciales para los 2 jurados oficiales
   ═══════════════════════════════════════════════════════════════ */

export const JURADOS_OFICIALES_COPAE = [
  {
    numeroJurado: 1,
    slot: 1,
    correo: 'jurado1copae@ugel-sanaurelio.example',
    nombreCompleto: 'Jurado Evaluador N.° 1',
    cargo: 'Jurado Evaluador 1 — Precongreso COPAE UGEL San Aurelio',
    dni: ''
  },
  {
    numeroJurado: 2,
    slot: 2,
    correo: 'jurado2copae@ugel-sanaurelio.example',
    nombreCompleto: 'Jurado Evaluador N.° 2',
    cargo: 'Jurado Evaluador 2 — Precongreso COPAE UGEL San Aurelio',
    dni: ''
  }
];

export function esCorreoJuradoCOPAE(correo) {
  if (!correo || typeof correo !== 'string') return false;
  const c = correo.trim().toLowerCase();
  return c === 'jurado1copae@ugel-sanaurelio.example' || c === 'jurado2copae@ugel-sanaurelio.example' || (c.startsWith('jurado') && c.includes('copae'));
}

export function descomponerCredencialCOPAE(correo) {
  if (!esCorreoJuradoCOPAE(correo)) return null;
  const c = correo.trim().toLowerCase();
  const m = c.match(/^jurado([12])copae@ugel-sanaurelio\.example$/);
  const numeroJurado = m ? Number(m[1]) : (c.includes('1') ? 1 : 2);
  const jurado = JURADOS_OFICIALES_COPAE.find(j => j.numeroJurado === numeroJurado) || {
    numeroJurado,
    slot: numeroJurado,
    correo: c,
    nombreCompleto: `Jurado Evaluador N.° ${numeroJurado}`,
    cargo: `Jurado Evaluador ${numeroJurado} — Precongreso COPAE UGEL San Aurelio`,
    dni: ''
  };
  return jurado;
}
