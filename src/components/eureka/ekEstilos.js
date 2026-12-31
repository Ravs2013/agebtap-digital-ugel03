/* ═══════════════════════════════════════════════════════════════
   EUREKA 2026 — SISTEMA DE ESTILOS PROFESIONAL DEL MÓDULO
   Estilo visual unificado y premium basado en Juegos Florales.
   Navy institucional, acentos dorados y esmeralda, alto contraste,
   tarjetas elevadas y botones con gradientes ejecutivos.
   ═══════════════════════════════════════════════════════════════ */

import { C, CE } from '../../data/eurekaCatalogos';

export { C, CE };

export const S = {
  tarjeta: {
    background: '#FFFFFF',
    border: '1px solid #DADADA',
    borderRadius: 8,
    boxShadow: '0 2px 8px rgba(26, 26, 26,0.06)',
    transition: 'all 0.2s ease'
  },

  seccion: {
    background: '#FFFFFF',
    border: '1px solid #DADADA',
    borderRadius: 8,
    padding: '20px 22px',
    marginBottom: 20,
    boxShadow: '0 1px 4px rgba(26, 26, 26,0.04)'
  },

  tituloSeccion: {
    fontSize: 14,
    fontWeight: 800,
    color: '#3C3C3C',
    textTransform: 'uppercase',
    letterSpacing: 0.6,
    marginBottom: 14,
    paddingBottom: 10,
    borderBottom: '2px solid #E4E4E4',
    display: 'flex',
    alignItems: 'center',
    gap: 8
  },

  etiqueta: {
    display: 'block',
    fontSize: 11,
    fontWeight: 700,
    color: '#6B6B6B',
    textTransform: 'uppercase',
    letterSpacing: 0.5,
    marginBottom: 5
  },

  input: {
    width: '100%',
    padding: '9px 12px',
    fontSize: 13,
    fontWeight: 600,
    color: '#3C3C3C',
    background: '#FFFFFF',
    border: '1px solid #DADADA',
    borderRadius: 6,
    outline: 'none',
    boxSizing: 'border-box',
    fontFamily: 'inherit',
    transition: 'border-color 0.15s, box-shadow 0.15s'
  },

  textarea: {
    width: '100%',
    padding: '10px 12px',
    fontSize: 13,
    lineHeight: 1.5,
    color: '#2B2B2B',
    background: '#FFFFFF',
    border: '1px solid #DADADA',
    borderRadius: 6,
    outline: 'none',
    boxSizing: 'border-box',
    fontFamily: 'inherit',
    minHeight: 80,
    resize: 'vertical'
  },

  tabla: {
    width: '100%',
    borderCollapse: 'collapse',
    fontSize: 12,
    border: '1px solid #DADADA'
  },

  th: {
    background: '#4A4A4A', // Navy profundo idéntico a Juegos Florales (Imagen 2)
    color: '#FFFFFF',
    fontSize: 12,
    fontWeight: 700,
    textTransform: 'uppercase',
    letterSpacing: 0.4,
    padding: '10px 12px',
    textAlign: 'left',
    border: '1px solid #DADADA'
  },

  td: {
    padding: '10px 12px',
    border: '1px solid #DADADA',
    verticalAlign: 'middle',
    color: '#2B2B2B',
    fontSize: 12.5,
    lineHeight: 1.45
  },

  chip: (fondo, texto, borde) => ({
    display: 'inline-flex',
    alignItems: 'center',
    gap: 6,
    padding: '3px 9px',
    borderRadius: 4,
    fontSize: 11,
    fontWeight: 700,
    background: fondo,
    color: texto,
    border: `1px solid ${borde || fondo}`,
    whiteSpace: 'nowrap'
  })
};

export function btn(tipo = 'primario', extra = {}) {
  const base = {
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    padding: '8px 14px',
    fontSize: 12,
    fontWeight: 700,
    borderRadius: 6,
    cursor: 'pointer',
    fontFamily: "'DM Sans', sans-serif",
    transition: 'all 0.15s ease',
    whiteSpace: 'nowrap',
    boxSizing: 'border-box',
    border: 'none'
  };
  const variantes = {
    primario: { background: '#4A4A4A', color: '#FFFFFF', border: 'none', boxShadow: '0 2px 4px rgba(74, 74, 74,0.15)' },
    secundario: { background: '#FFFFFF', color: '#3C3C3C', border: '1px solid #DADADA' },
    institucional: { background: '#585858', color: '#FFFFFF', border: 'none' },
    exito: { background: '#15803D', color: '#FFFFFF', border: 'none', boxShadow: '0 2px 4px rgba(21,128,61,0.2)' },
    dorado: { background: '#DC0413', color: '#FFFFFF', border: 'none', boxShadow: '0 2px 4px rgba(220, 4, 19,0.2)' },
    real: {
      background: 'linear-gradient(135deg, #3C3C3C 0%, #4A4A4A 100%)',
      color: '#FFFFFF',
      border: '1px solid #858585',
      boxShadow: '0 2px 6px rgba(74, 74, 74, 0.25)'
    },
    indigo: {
      background: 'linear-gradient(135deg, #585858 0%, #3C3C3C 100%)',
      color: '#FFFFFF',
      border: '1px solid #717171',
      boxShadow: '0 2px 6px rgba(88, 88, 88, 0.25)'
    },
    peligroSuave: { background: '#FFF1F2', color: '#B91C1C', border: '1px solid #FECDD3' },
    peligro: { background: '#FEF2F2', color: '#B91C1C', border: '1px solid #FCA5A5' },
    critico: { background: '#B91C1C', color: '#FFFFFF', border: 'none' },
    plano: { background: 'transparent', color: '#6B6B6B', border: 'none' }
  };
  return { ...base, ...(variantes[tipo] || variantes.primario), ...extra };
}

export function btnDeshabilitado(estilo) {
  return { ...estilo, opacity: 0.5, cursor: 'not-allowed', boxShadow: 'none' };
}

/** Aviso de bloque: 'info' | 'exito' | 'alerta' | 'error' | 'eureka'. */
export function aviso(tipo = 'info') {
  const mapa = {
    info: { fondo: '#F4F4F4', borde: '#D4D4D4', texto: '#4A4A4A', acento: '#858585' },
    exito: { fondo: '#F0FDF4', borde: '#BBF7D0', texto: '#15803D', acento: '#22C55E' },
    alerta: { fondo: '#FFFBEB', borde: '#FDE68A', texto: '#B45309', acento: '#F59E0B' },
    error: { fondo: '#FEF2F2', borde: '#FECACA', texto: '#B91C1C', acento: '#EF4444' },
    eureka: { fondo: '#F4F4F4', borde: '#D4D4D4', texto: '#3C3C3C', acento: '#4A4A4A' }
  };
  const c = mapa[tipo] || mapa.info;
  return {
    background: c.fondo,
    border: `1px solid ${c.borde}`,
    borderLeft: `5px solid ${c.acento}`,
    borderRadius: 6,
    padding: '12px 16px',
    fontSize: 13,
    lineHeight: 1.5,
    color: c.texto
  };
}

/** Estado visual de una comprobación del panel de firmas. */
export function estadoCheck(ok, bloqueante) {
  if (ok) return { texto: 'ok', color: '#15803D', fondo: '#F0FDF4' };
  return bloqueante
    ? { texto: 'falta', color: '#B91C1C', fondo: '#FEF2F2' }
    : { texto: 'aviso', color: '#B45309', fondo: '#FFFBEB' };
}
