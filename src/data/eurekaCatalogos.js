/* ═══════════════════════════════════════════════════════════════
   FERIA ESCOLAR NACIONAL DE CIENCIA Y TECNOLOGÍA EUREKA 2026
   Catálogos, paleta de color y textos legales del módulo
   Etapa UGEL — UGEL 03 — DRELM
   ═══════════════════════════════════════════════════════════════ */

/** Paleta institucional AGEBATP heredada. No modificar. */
export const C = {
  navy: '#2B2B2B',
  navy2: '#3C3C3C',
  navy3: '#4A4A4A',
  azul: '#585858',
  azulClaro: '#717171',
  dorado: '#DC0413',
  doradoClaro: '#EAB308',
  gris900: '#1A1A1A',
  gris700: '#404040',
  gris500: '#6B6B6B',
  gris300: '#CFCFCF',
  gris200: '#E4E4E4',
  gris100: '#F2F2F2',
  gris50: '#FAFAFA',
  border: '#DADADA',
  blanco: '#FFFFFF',
  exito: '#15803D',
  alerta: '#B45309',
  error: '#B91C1C'
};

/** Acento cromático propio del módulo Eureka (logotipo oficial). */
export const CE = {
  // Los nombres se conservan por compatibilidad; los valores siguen la paleta azul
  // institucional de Juegos Florales y Crea y Emprende.
  verdeEureka: '#4A4A4A',
  verdeOscuro: '#3C3C3C',
  verdeHalo: '#D4D4D4',
  verdeFondo: '#F4F4F4',
  verdeBorde: '#D4D4D4',
  marronTexto: '#3D3128',
  acentoMorado: '#8C1D2B',
  acentoNaranja: '#E8663C',
  acentoRojo: '#D6453B',
  acentoAmbar: '#F0B429',
  acentoAzul: '#717171'
};

/** Equivalentes RGB para jsPDF (setFillColor / setTextColor). */
export const RGB = {
  // Paleta azul institucional en los PDF (sin verde), como en los demás módulos.
  verdeEureka: [74, 74, 74],
  verdeOscuro: [60, 60, 60],
  verdeHalo: [230, 230, 230],
  verdeFondo: [242, 242, 242],
  navy: [43, 43, 43],
  navy2: [60, 60, 60],
  navy3: [74, 74, 74],
  gris700: [64, 64, 64],
  gris500: [107, 107, 107],
  gris300: [207, 207, 207],
  gris100: [242, 242, 242],
  blanco: [255, 255, 255],
  error: [185, 28, 28],
  alerta: [180, 83, 9],
  exito: [21, 128, 61]
};

/** Tipos de miembro del jurado calificador (numeral 11 de las bases). */
export const TIPOS_MIEMBRO_JURADO = [
  { id: 'docente_eb', label: 'Docente de Educación Básica' },
  { id: 'profesional_academico', label: 'Profesional académico' },
  { id: 'por_definir', label: 'Por definir' }
];

/** Leyenda oficial de la escala de calificación de los anexos E15 a E18. */
export const LEYENDA_CALIFICACION_PONDERADA = {
  4: 'Evidencia un nivel superior a lo esperado respecto del criterio de evaluación.',
  3: 'Evidencia el nivel esperado, es decir cumple de manera satisfactoria con todo lo establecido en el criterio de evaluación.',
  2: 'Está próximo o cerca de cumplir lo establecido en el criterio de evaluación.',
  1: 'Muestra un nivel mínimo respecto de lo establecido en el criterio de evaluación.'
};

/** Textos legales literales que se imprimen en los anexos oficiales. */
export const TEXTOS_LEGALES = {
  declaracionEticaE19:
    'Declaro tener conocimiento de toda la información y normas generales para la evaluación de EUREKA y declaro igualmente no tener parentesco ni relación pedagógica con los participantes.',

  transicionActaE20:
    'Efectúa la calificación, en coherencia con las bases, procediéndose a declarar lo siguiente:',

  parrafoFinalizaUGEL:
    'En esta etapa finaliza la participación de la categoría {categoria}, reconociéndose a los tres primeros puestos del área de {areaNombre}, conforme a las bases específicas.',

  parrafoClasificaDRE:
    'El informe de proyecto que ocupa el primer puesto queda seleccionado como ganador y clasifica a la etapa DRE de la Feria Escolar Nacional de Ciencia y Tecnología – EUREKA {anio}.',

  pieDocumentoPreliminar:
    'DOCUMENTO PRELIMINAR — SIN SUSCRIPCIÓN DEL JURADO CALIFICADOR',

  avisoPanelPendiente:
    'El Panel de Firmas Oficial aún no ha sido sellado.',

  avisoNoProsigue:
    'Concluye su participación conforme al numeral 1 del Anexo correspondiente.',

  bannerEmpate:
    'Empate detectado en el {puesto}.° puesto. Conforme al numeral 11 de las bases, el jurado calificador debe resolverlo antes de emitir el acta.',

  pieInstitucional:
    'Bases Específicas EUREKA 2026 — XXXVI Feria Escolar Nacional de Ciencia y Tecnología — Etapa UGEL — UGEL 03'
};

/** Motivos del reclamo del Anexo E21 (Ficha Única de Reclamos). */
export const MOTIVOS_RECLAMO_E21 = [
  { id: 'mot_calificacion', label: 'Inconformidad con el resultado o calificación del jurado.' },
  { id: 'mot_organizacion', label: 'Inconformidad con la Organización por la presentación de los estudiantes.' },
  { id: 'mot_bases', label: 'Incumplimiento de las Bases de EUREKA.' },
  { id: 'mot_otro', label: 'Otro motivo del reclamo:' }
];

/** Reglas del Anexo E21 que se imprimen al pie del formato. */
export const REGLAS_E21 = [
  'El docente asesor debe llenar este formato en forma clara y legible, indicando el motivo del reclamo.',
  'El reclamo debe de ser presentado a la Comisión Organizadora, hasta veinticuatro (24) horas después de la publicación de los resultados; posteriormente al cumplimiento de dicho plazo no se aceptarán reclamos.',
  'El reclamo debe estar debidamente sustentado.'
];

/** Cronograma oficial de la etapa UGEL (Anexo del cronograma específico MINEDU). */
export const CRONOGRAMA_EUREKA_2026 = [
  { hito: 'Inscripción SICE para etapa UGEL', desde: '2026-08-24', hasta: '2026-09-04' },
  { hito: 'Desarrollo del concurso — Etapa UGEL', desde: '2026-09-07', hasta: '2026-09-11', destacado: true },
  { hito: 'Inscripción SICE para etapa DRE', desde: '2026-09-14', hasta: '2026-09-18' },
  { hito: 'Etapa DRE', desde: '2026-09-21', hasta: '2026-09-25' }
];
