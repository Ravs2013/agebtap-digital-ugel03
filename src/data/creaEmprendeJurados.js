/* CREA Y EMPRENDE: jurados y credenciales
   Usuario: cyecat{a|b|c}.g{grupo}.j{número}@ugel-sanaurelio.example
   Datos ficticios: no corresponden a personas, instituciones ni proyectos reales. */

import { CYE_CONFIG } from './creaEmprendeConfig';

export function credencialCYE(categoria, grupo, numero) {
  return `cyecat${String(categoria).toLowerCase()}.g${Number(grupo)}.j${Number(numero)}${CYE_CONFIG.dominioCredenciales}`;
}

const jurado = (categoria, grupo, numero, apellidos, nombres, dni, cargo, institucion, opts = {}) => ({
  categoria,
  categorias: [categoria],
  grupo,
  numeroCredencial: numero,
  correo: opts.correo || credencialCYE(categoria, grupo, numero),
  apellidos,
  nombres,
  nombreCompleto: `${apellidos}, ${nombres}`.toUpperCase(),
  dni: dni || '00000000',
  cargo,
  institucion,
  perfil: cargo,
  origen: 'padron',
  ...opts
});

const JURADOS_CYE = [
  jurado('A', 1, 1, 'Pradera Alba', 'Ximena Kiara', '99000101', 'Catedrático', 'Institución de ejemplo'),
  jurado('A', 1, 2, 'Faro Quebrada', 'Pablo Hugo', '99000102', 'Docente', 'Institución de ejemplo'),
  jurado('A', 1, 3, 'Umbral Trigo', 'Camila Bruno', '99000103', 'Docente', 'Institución de ejemplo'),
  jurado('A', 2, 1, 'Duna Marea', 'Bruno Olga', '99000104', 'Catedrático', 'Institución de ejemplo'),
  jurado('A', 2, 2, 'Huerta Valle', 'Saúl Yago', '99000105', 'Especialista en Educación', 'Institución de ejemplo'),
  jurado('A', 2, 3, 'Girasol Cedro', 'Olga Gala', '99000106', 'Docente', 'Institución de ejemplo'),
  jurado('B', 1, 1, 'Valle Nogal', 'Yago Hugo', '99000107', 'Especialista en Educación', 'Institución de ejemplo'),
  jurado('B', 1, 2, 'Pradera Girasol', 'Hugo Ximena', '99000108', 'Catedrático', 'Institución de ejemplo'),
  jurado('B', 1, 3, 'Faro Valle', 'Camila Fabián', '99000109', 'Catedrático', 'Institución de ejemplo'),
  jurado('B', 2, 1, 'Bosque Nogal', 'Yago Renata', '99000110', 'Directora', 'Institución de ejemplo'),
  jurado('B', 2, 2, 'Sierra Cedro', 'Saúl Nicolás', '99000111', 'Docente', 'Institución de ejemplo'),
  jurado('B', 2, 3, 'Zafiro Valle', 'Joel Adela', '99000112', 'Catedrático', 'Institución de ejemplo'),
  jurado('C', 1, 1, 'Olmo Nogal', 'Gala Mara', '99000113', 'Catedrático', 'Institución de ejemplo'),
  jurado('C', 1, 2, 'Cedro Sierra', 'Adela Renata', '99000114', 'Directora', 'Institución de ejemplo'),
  jurado('C', 1, 3, 'Huerta Faro', 'Fabián Ulises', '99000115', 'Directora', 'Institución de ejemplo')
];

const PATRON_CREDENCIAL_CYE = /^(?:cye\.?)?cat([abc])\.?g(\d+)\.?j(\d+)@ugel-sanaurelio\.example$/i;
const PATRON_CREDENCIAL_CYE_LEGACY = /^grupo(\d+)jurado(\d+)@ugel-sanaurelio\.example$/i;

export function esCorreoJuradoCYE(correo) {
  const c = String(correo || '').trim().toLowerCase();
  if (PATRON_CREDENCIAL_CYE.test(c) || PATRON_CREDENCIAL_CYE_LEGACY.test(c)) return true;
  return JURADOS_CYE.some(j => j.correo.toLowerCase() === c);
}

export function descomponerCredencialCYE(correo) {
  const c = String(correo || '').trim().toLowerCase();
  const m = PATRON_CREDENCIAL_CYE.exec(c);
  if (m) {
    return {
      categoria: m[1].toUpperCase(),
      grupo: Number(m[2]),
      numeroCredencial: Number(m[3])
    };
  }
  const mLeg = PATRON_CREDENCIAL_CYE_LEGACY.exec(c);
  if (mLeg) {
    return {
      grupo: Number(mLeg[1]),
      numeroCredencial: Number(mLeg[2])
    };
  }
  const j = JURADOS_CYE.find(x => x.correo.toLowerCase() === c);
  if (j) {
    return {
      categoria: j.categoria,
      grupo: j.grupo,
      numeroCredencial: j.numeroCredencial
    };
  }
  return null;
}

function categoriasDeJurado(j) {
  return j.categorias || (j.categoria ? [j.categoria] : []);
}

/** Padrón completo: base del Excel + altas registradas en Firestore (estas prevalecen). */
export function combinarJuradosCYE(juradosFirestore = []) {
  const mapa = new Map();
  JURADOS_CYE.forEach(j => mapa.set(j.correo, j));
  juradosFirestore.forEach(j => {
    const clave = j.correo || `dni-${j.dni}`;
    mapa.set(clave, { ...mapa.get(clave), ...j, origen: j.origen || 'alta' });
  });
  return Array.from(mapa.values()).sort((a, b) =>
    (a.grupo - b.grupo) || ((a.numeroCredencial || 99) - (b.numeroCredencial || 99)));
}

export function getJuradoCYEPorCorreo(correo, juradosFirestore = []) {
  const c = String(correo || '').trim().toLowerCase();
  return combinarJuradosCYE(juradosFirestore).find(j => String(j.correo || '').toLowerCase() === c) || null;
}

export function juradosDeGrupo(grupo, juradosFirestore = []) {
  return combinarJuradosCYE(juradosFirestore).filter(j => Number(j.grupo) === Number(grupo));
}

export function siguienteNumeroCredencial(categoria, grupo, juradosFirestore = []) {
  const usados = juradosDeGrupo(grupo, juradosFirestore).filter(j => categoriasDeJurado(j).includes(categoria)).map(j => Number(j.numeroCredencial) || 0);
  return usados.length ? Math.max(...usados) + 1 : 1;
}

export function bloqueFirmanteDesdeJurado(j) {
  if (!j) return null;
  return {
    apellidos: j.apellidos || '',
    nombres: j.nombres || '',
    nombreCompleto: j.nombreCompleto || `${j.apellidos || ''}, ${j.nombres || ''}`.toUpperCase(),
    dni: j.dni || '',
    institucion: j.institucion || '',
    cargo: j.cargo || '',
    correo: j.correo || '',
    grupo: j.grupo || null,
    juradoRef: j.dni || j.correo || ''
  };
}
