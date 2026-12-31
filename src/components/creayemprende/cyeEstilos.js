/* ═══════════════════════════════════════════════════════════════
   CREA Y EMPRENDE 2026 — SISTEMA DE ESTILOS
   Paleta, tipografías y componentes idénticos al módulo de Juegos Florales:
   navy institucional, acento dorado, tarjetas con borde lateral de estado.
   ═══════════════════════════════════════════════════════════════ */

export const C = {
  navy1: '#2B2B2B',
  navy2: '#3C3C3C',
  navy3: '#4A4A4A',
  navy4: '#585858',
  gold: '#DC0413',
  goldLight: '#FFFFFF',
  bg: '#F5F5F5',
  white: '#FFFFFF',
  border: '#DADADA',
  g50: '#FAFAFA',
  g100: '#F2F2F2',
  g200: '#E4E4E4',
  g300: '#CFCFCF',
  g500: '#6B6B6B',
  g700: '#404040',
  g800: '#2B2B2B',
  g900: '#1A1A1A',
  green: '#15803D',
  amber: '#B45309',
  red: '#B91C1C',
  sky: '#585858'
};

export const FUENTES = {
  serif: "'DM Serif Display', Georgia, serif",
  sans: "'DM Sans', -apple-system, BlinkMacSystemFont, sans-serif",
  mono: "'JetBrains Mono', monospace"
};

export const S = {
  tarjeta: {
    background: C.white,
    border: `1px solid ${C.border}`,
    borderRadius: 8,
    boxShadow: '0 2px 8px rgba(26, 26, 26,0.06)'
  },
  seccion: {
    background: C.white,
    border: `1px solid ${C.border}`,
    borderRadius: 8,
    padding: '18px 20px',
    boxShadow: '0 1px 4px rgba(26, 26, 26,0.04)'
  },
  etiqueta: {
    display: 'block',
    fontSize: 11,
    fontWeight: 700,
    color: C.g500,
    textTransform: 'uppercase',
    letterSpacing: 0.4,
    marginBottom: 4
  },
  input: {
    width: '100%',
    padding: '8px 10px',
    fontSize: 13,
    fontWeight: 600,
    color: C.navy2,
    background: C.white,
    border: `1px solid ${C.border}`,
    borderRadius: 6,
    boxSizing: 'border-box',
    fontFamily: 'inherit'
  },
  textarea: {
    width: '100%',
    padding: '10px 12px',
    fontSize: 13,
    lineHeight: 1.5,
    color: C.g800,
    background: C.white,
    border: `1px solid ${C.border}`,
    borderRadius: 6,
    boxSizing: 'border-box',
    fontFamily: 'inherit',
    minHeight: 80,
    resize: 'vertical'
  },
  th: {
    padding: '10px 10px',
    border: `1px solid ${C.border}`,
    color: C.white,
    fontSize: 12,
    fontWeight: 700,
    textAlign: 'left',
    background: C.navy3
  },
  td: {
    padding: '8px 10px',
    border: `1px solid ${C.border}`,
    fontSize: 12,
    color: C.g800,
    verticalAlign: 'middle'
  },
  chip: (fondo, texto, borde) => ({
    display: 'inline-flex',
    alignItems: 'center',
    gap: 5,
    padding: '3px 9px',
    borderRadius: 4,
    fontSize: 10.5,
    fontWeight: 800,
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
    fontFamily: FUENTES.sans,
    whiteSpace: 'nowrap',
    boxSizing: 'border-box',
    border: 'none'
  };
  const variantes = {
    primario: { background: C.navy3, color: C.white },
    secundario: { background: C.white, color: C.navy2, border: `1px solid ${C.border}` },
    contorno: { background: C.white, color: C.navy3, border: `1px solid ${C.navy3}` },
    dorado: { background: C.gold, color: C.white },
    exito: { background: C.green, color: C.white, boxShadow: '0 2px 6px rgba(21,128,61,0.25)' },
    real: {
      background: 'linear-gradient(135deg, #3C3C3C 0%, #4A4A4A 100%)',
      color: C.white,
      border: '1px solid #858585',
      boxShadow: '0 2px 6px rgba(74, 74, 74, 0.25)'
    },
    indigo: {
      background: 'linear-gradient(135deg, #585858 0%, #3C3C3C 100%)',
      color: C.white,
      border: '1px solid #717171',
      boxShadow: '0 2px 6px rgba(88, 88, 88, 0.25)'
    },
    gris: { background: C.g100, color: C.navy2, border: `1px solid ${C.border}` },
    peligroSuave: { background: '#FFF1F2', color: C.red, border: '1px solid #FECDD3' },
    critico: { background: C.red, color: C.white },
    plano: { background: 'transparent', color: C.g500 }
  };
  return { ...base, ...(variantes[tipo] || variantes.primario), ...extra };
}

export function btnDeshabilitado(estilo) {
  return { ...estilo, opacity: 0.5, cursor: 'not-allowed', boxShadow: 'none' };
}

export function aviso(tipo = 'info') {
  const mapa = {
    info: { fondo: '#F4F4F4', borde: '#D4D4D4', texto: '#4A4A4A', acento: '#858585' },
    exito: { fondo: '#F0FDF4', borde: '#BBF7D0', texto: '#15803D', acento: '#22C55E' },
    alerta: { fondo: '#FFFBEB', borde: '#FDE68A', texto: '#B45309', acento: '#F59E0B' },
    error: { fondo: '#FEF2F2', borde: '#FECACA', texto: '#B91C1C', acento: '#EF4444' }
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

export function estadoCheck(ok, bloqueante) {
  if (ok) return { texto: 'ok', color: C.green, fondo: '#F0FDF4' };
  return bloqueante
    ? { texto: 'falta', color: C.red, fondo: '#FEF2F2' }
    : { texto: 'aviso', color: C.amber, fondo: '#FFFBEB' };
}

/** Contenedor modal estándar del sistema (se adapta a pantalla completa en móviles). */
export const MODAL_FONDO = {
  position: 'fixed',
  inset: 0,
  background: 'rgba(43, 43, 43,0.7)',
  zIndex: 1000,
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  padding: 20
};

export const MODAL_CAJA = {
  background: C.white,
  borderRadius: 8,
  padding: 24,
  width: '100%',
  maxWidth: 520,
  maxHeight: '92vh',
  overflowY: 'auto',
  boxShadow: '0 10px 30px rgba(0,0,0,0.3)'
};
