/* JUEGOS FLORALES: credenciales de jurado
   Al iniciar sesión, el correo se resuelve a este registro y completa nombre, DNI, cargo y número de jurado.
   Datos ficticios: no corresponden a personas, instituciones ni proyectos reales. */

const CREDENCIALES_JURADOS = [
  {
    "disciplinaId": "teatro",
    "disciplina": "TEATRO",
    "numeroJurado": 1,
    "email": "juradoteatro1@ugel-sanaurelio.example",
    "dni": "99000136",
    "apellidoPaterno": "BOSQUE",
    "apellidoMaterno": "ALBA",
    "nombres": "INÉS BRUNO",
    "nombreCompleto": "BOSQUE ALBA, INÉS BRUNO",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "teatro",
    "disciplina": "TEATRO",
    "numeroJurado": 2,
    "email": "juradoteatro2@ugel-sanaurelio.example",
    "dni": "99000137",
    "apellidoPaterno": "OLMO",
    "apellidoMaterno": "CEDRO",
    "nombres": "YAGO PABLO",
    "nombreCompleto": "OLMO CEDRO, YAGO PABLO",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "teatro",
    "disciplina": "TEATRO",
    "numeroJurado": 3,
    "email": "juradoteatro3@ugel-sanaurelio.example",
    "dni": "99000138",
    "apellidoPaterno": "GIRASOL",
    "apellidoMaterno": "CEDRO",
    "nombres": "SAÚL ADELA",
    "nombreCompleto": "GIRASOL CEDRO, SAÚL ADELA",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "baile_urbano",
    "disciplina": "BAILE URBANO",
    "numeroJurado": 1,
    "email": "juradobaileurbano1@ugel-sanaurelio.example",
    "dni": "99000139",
    "apellidoPaterno": "PRADERA",
    "apellidoMaterno": "FARO",
    "nombres": "TAMARA LEANDRO",
    "nombreCompleto": "PRADERA FARO, TAMARA LEANDRO",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "baile_urbano",
    "disciplina": "BAILE URBANO",
    "numeroJurado": 2,
    "email": "juradobaileurbano2@ugel-sanaurelio.example",
    "dni": "99000140",
    "apellidoPaterno": "ZAFIRO",
    "apellidoMaterno": "VALLE",
    "nombres": "CAMILA JOEL",
    "nombreCompleto": "ZAFIRO VALLE, CAMILA JOEL",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "baile_urbano",
    "disciplina": "BAILE URBANO",
    "numeroJurado": 3,
    "email": "juradobaileurbano3@ugel-sanaurelio.example",
    "dni": "99000141",
    "apellidoPaterno": "PRADERA",
    "apellidoMaterno": "DUNA",
    "nombres": "BRUNO JOEL",
    "nombreCompleto": "PRADERA DUNA, BRUNO JOEL",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "danza_tradicional",
    "disciplina": "DANZA TRADICIONAL",
    "numeroJurado": 1,
    "email": "juradodanzatradicional1@ugel-sanaurelio.example",
    "dni": "99000142",
    "apellidoPaterno": "VALLE",
    "apellidoMaterno": "MAREA",
    "nombres": "NICOLÁS NICOLÁS",
    "nombreCompleto": "VALLE MAREA, NICOLÁS NICOLÁS",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "danza_tradicional",
    "disciplina": "DANZA TRADICIONAL",
    "numeroJurado": 2,
    "email": "juradodanzatradicional2@ugel-sanaurelio.example",
    "dni": "99000143",
    "apellidoPaterno": "RIBERA",
    "apellidoMaterno": "ZAFIRO",
    "nombres": "TAMARA DARÍO",
    "nombreCompleto": "RIBERA ZAFIRO, TAMARA DARÍO",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "danza_tradicional",
    "disciplina": "DANZA TRADICIONAL",
    "numeroJurado": 3,
    "email": "juradodanzatradicional3@ugel-sanaurelio.example",
    "dni": "99000144",
    "apellidoPaterno": "LAGUNA",
    "apellidoMaterno": "SIERRA",
    "nombres": "SAÚL PABLO",
    "nombreCompleto": "LAGUNA SIERRA, SAÚL PABLO",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "canto_solista",
    "disciplina": "CANTO SOLISTA",
    "numeroJurado": 1,
    "email": "juradocantosolista1@ugel-sanaurelio.example",
    "dni": "99000145",
    "apellidoPaterno": "TRIGO",
    "apellidoMaterno": "MAREA",
    "nombres": "TAMARA GALA",
    "nombreCompleto": "TRIGO MAREA, TAMARA GALA",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "canto_solista",
    "disciplina": "CANTO SOLISTA",
    "numeroJurado": 2,
    "email": "juradocantosolista2@ugel-sanaurelio.example",
    "dni": "99000146",
    "apellidoPaterno": "OLMO",
    "apellidoMaterno": "UMBRAL",
    "nombres": "YAGO OLGA",
    "nombreCompleto": "OLMO UMBRAL, YAGO OLGA",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "canto_solista",
    "disciplina": "CANTO SOLISTA",
    "numeroJurado": 3,
    "email": "juradocantosolista3@ugel-sanaurelio.example",
    "dni": "99000147",
    "apellidoPaterno": "FARO",
    "apellidoMaterno": "SIERRA",
    "nombres": "INÉS EMILIA",
    "nombreCompleto": "FARO SIERRA, INÉS EMILIA",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "ensamble_instrumental",
    "disciplina": "ENSAMBLE INSTRUMENTAL",
    "numeroJurado": 1,
    "email": "juradoensambleinstrumental1@ugel-sanaurelio.example",
    "dni": "99000148",
    "apellidoPaterno": "PRADERA",
    "apellidoMaterno": "UMBRAL",
    "nombres": "RENATA TAMARA",
    "nombreCompleto": "PRADERA UMBRAL, RENATA TAMARA",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "ensamble_instrumental",
    "disciplina": "ENSAMBLE INSTRUMENTAL",
    "numeroJurado": 2,
    "email": "juradoensambleinstrumental2@ugel-sanaurelio.example",
    "dni": "99000149",
    "apellidoPaterno": "ALBA",
    "apellidoMaterno": "ALBA",
    "nombres": "XIMENA XIMENA",
    "nombreCompleto": "ALBA ALBA, XIMENA XIMENA",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "ensamble_instrumental",
    "disciplina": "ENSAMBLE INSTRUMENTAL",
    "numeroJurado": 3,
    "email": "juradoensambleinstrumental3@ugel-sanaurelio.example",
    "dni": "99000150",
    "apellidoPaterno": "CEDRO",
    "apellidoMaterno": "CEDRO",
    "nombres": "TAMARA ZOE",
    "nombreCompleto": "CEDRO CEDRO, TAMARA ZOE",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "banda_escolar",
    "disciplina": "BANDA ESCOLAR DE MUSICA",
    "numeroJurado": 1,
    "email": "juradobandaescolar1@ugel-sanaurelio.example",
    "dni": "99000151",
    "apellidoPaterno": "LAGUNA",
    "apellidoMaterno": "HUERTA",
    "nombres": "ULISES ADELA",
    "nombreCompleto": "LAGUNA HUERTA, ULISES ADELA",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "banda_escolar",
    "disciplina": "BANDA ESCOLAR DE MUSICA",
    "numeroJurado": 2,
    "email": "juradobandaescolar2@ugel-sanaurelio.example",
    "dni": "99000152",
    "apellidoPaterno": "SIERRA",
    "apellidoMaterno": "DUNA",
    "nombres": "ADELA HUGO",
    "nombreCompleto": "SIERRA DUNA, ADELA HUGO",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "banda_escolar",
    "disciplina": "BANDA ESCOLAR DE MUSICA",
    "numeroJurado": 3,
    "email": "juradobandaescolar3@ugel-sanaurelio.example",
    "dni": "99000153",
    "apellidoPaterno": "GIRASOL",
    "apellidoMaterno": "VALLE",
    "nombres": "VERA NICOLÁS",
    "nombreCompleto": "GIRASOL VALLE, VERA NICOLÁS",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "pintura",
    "disciplina": "PINTURA",
    "numeroJurado": 1,
    "email": "juradopintura1@ugel-sanaurelio.example",
    "dni": "99000154",
    "apellidoPaterno": "BOSQUE",
    "apellidoMaterno": "ESTRELLA",
    "nombres": "CAMILA INÉS",
    "nombreCompleto": "BOSQUE ESTRELLA, CAMILA INÉS",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "pintura",
    "disciplina": "PINTURA",
    "numeroJurado": 2,
    "email": "juradopintura2@ugel-sanaurelio.example",
    "dni": "99000155",
    "apellidoPaterno": "MAREA",
    "apellidoMaterno": "PRADERA",
    "nombres": "XIMENA INÉS",
    "nombreCompleto": "MAREA PRADERA, XIMENA INÉS",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "pintura",
    "disciplina": "PINTURA",
    "numeroJurado": 3,
    "email": "juradopintura3@ugel-sanaurelio.example",
    "dni": "99000156",
    "apellidoPaterno": "ESTRELLA",
    "apellidoMaterno": "ESTRELLA",
    "nombres": "BRUNO ZOE",
    "nombreCompleto": "ESTRELLA ESTRELLA, BRUNO ZOE",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "escultura",
    "disciplina": "ESCULTURA",
    "numeroJurado": 1,
    "email": "juradoescultura1@ugel-sanaurelio.example",
    "dni": "99000157",
    "apellidoPaterno": "DUNA",
    "apellidoMaterno": "PRADERA",
    "nombres": "OLGA SAÚL",
    "nombreCompleto": "DUNA PRADERA, OLGA SAÚL",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "escultura",
    "disciplina": "ESCULTURA",
    "numeroJurado": 2,
    "email": "juradoescultura2@ugel-sanaurelio.example",
    "dni": "99000158",
    "apellidoPaterno": "UMBRAL",
    "apellidoMaterno": "FARO",
    "nombres": "OLGA ULISES",
    "nombreCompleto": "UMBRAL FARO, OLGA ULISES",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "escultura",
    "disciplina": "ESCULTURA",
    "numeroJurado": 3,
    "email": "juradoescultura3@ugel-sanaurelio.example",
    "dni": "99000159",
    "apellidoPaterno": "HUERTA",
    "apellidoMaterno": "SIERRA",
    "nombres": "VERA ZOE",
    "nombreCompleto": "HUERTA SIERRA, VERA ZOE",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "fotografia",
    "disciplina": "FOTOGRAFIA",
    "numeroJurado": 1,
    "email": "juradofotografia1@ugel-sanaurelio.example",
    "dni": "99000160",
    "apellidoPaterno": "VALLE",
    "apellidoMaterno": "CEDRO",
    "nombres": "INÉS DARÍO",
    "nombreCompleto": "VALLE CEDRO, INÉS DARÍO",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "fotografia",
    "disciplina": "FOTOGRAFIA",
    "numeroJurado": 2,
    "email": "juradofotografia2@ugel-sanaurelio.example",
    "dni": "99000161",
    "apellidoPaterno": "TRIGO",
    "apellidoMaterno": "RIBERA",
    "nombres": "FABIÁN LEANDRO",
    "nombreCompleto": "TRIGO RIBERA, FABIÁN LEANDRO",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "fotografia",
    "disciplina": "FOTOGRAFIA",
    "numeroJurado": 3,
    "email": "juradofotografia3@ugel-sanaurelio.example",
    "dni": "99000162",
    "apellidoPaterno": "BOSQUE",
    "apellidoMaterno": "NOGAL",
    "nombres": "OLGA JOEL",
    "nombreCompleto": "BOSQUE NOGAL, OLGA JOEL",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "arte_tradicional",
    "disciplina": "ARTE TRADICIONAL",
    "numeroJurado": 1,
    "email": "juradoartetradicional1@ugel-sanaurelio.example",
    "dni": "99000163",
    "apellidoPaterno": "ALBA",
    "apellidoMaterno": "GIRASOL",
    "nombres": "YAGO ADELA",
    "nombreCompleto": "ALBA GIRASOL, YAGO ADELA",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "arte_tradicional",
    "disciplina": "ARTE TRADICIONAL",
    "numeroJurado": 2,
    "email": "juradoartetradicional2@ugel-sanaurelio.example",
    "dni": "99000164",
    "apellidoPaterno": "SIERRA",
    "apellidoMaterno": "UMBRAL",
    "nombres": "INÉS INÉS",
    "nombreCompleto": "SIERRA UMBRAL, INÉS INÉS",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "arte_tradicional",
    "disciplina": "ARTE TRADICIONAL",
    "numeroJurado": 3,
    "email": "juradoartetradicional3@ugel-sanaurelio.example",
    "dni": "99000165",
    "apellidoPaterno": "PRADERA",
    "apellidoMaterno": "MAREA",
    "nombres": "XIMENA EMILIA",
    "nombreCompleto": "PRADERA MAREA, XIMENA EMILIA",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "poesia",
    "disciplina": "POESIA",
    "numeroJurado": 1,
    "email": "juradopoesia1@ugel-sanaurelio.example",
    "dni": "99000166",
    "apellidoPaterno": "TRIGO",
    "apellidoMaterno": "PRADERA",
    "nombres": "SAÚL RENATA",
    "nombreCompleto": "TRIGO PRADERA, SAÚL RENATA",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "poesia",
    "disciplina": "POESIA",
    "numeroJurado": 2,
    "email": "juradopoesia2@ugel-sanaurelio.example",
    "dni": "99000167",
    "apellidoPaterno": "LAGUNA",
    "apellidoMaterno": "CEDRO",
    "nombres": "KIARA TAMARA",
    "nombreCompleto": "LAGUNA CEDRO, KIARA TAMARA",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "poesia",
    "disciplina": "POESIA",
    "numeroJurado": 3,
    "email": "juradopoesia3@ugel-sanaurelio.example",
    "dni": "99000168",
    "apellidoPaterno": "RIBERA",
    "apellidoMaterno": "DUNA",
    "nombres": "JOEL CAMILA",
    "nombreCompleto": "RIBERA DUNA, JOEL CAMILA",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "historietas_interactivas",
    "disciplina": "HISTORIETAS INTERACTIVAS",
    "numeroJurado": 1,
    "email": "juradohistorietas1@ugel-sanaurelio.example",
    "dni": "99000169",
    "apellidoPaterno": "DUNA",
    "apellidoMaterno": "FARO",
    "nombres": "SAÚL DARÍO",
    "nombreCompleto": "DUNA FARO, SAÚL DARÍO",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "historietas_interactivas",
    "disciplina": "HISTORIETAS INTERACTIVAS",
    "numeroJurado": 2,
    "email": "juradohistorietas2@ugel-sanaurelio.example",
    "dni": "99000170",
    "apellidoPaterno": "ALBA",
    "apellidoMaterno": "LAGUNA",
    "nombres": "VERA INÉS",
    "nombreCompleto": "ALBA LAGUNA, VERA INÉS",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "historietas_interactivas",
    "disciplina": "HISTORIETAS INTERACTIVAS",
    "numeroJurado": 3,
    "email": "juradohistorietas3@ugel-sanaurelio.example",
    "dni": "99000171",
    "apellidoPaterno": "ESTRELLA",
    "apellidoMaterno": "QUEBRADA",
    "nombres": "INÉS BRUNO",
    "nombreCompleto": "ESTRELLA QUEBRADA, INÉS BRUNO",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "corto_audiovisual",
    "disciplina": "CORTO AUDIOVISUAL",
    "numeroJurado": 1,
    "email": "juradocortoaudiovisual1@ugel-sanaurelio.example",
    "dni": "99000172",
    "apellidoPaterno": "FARO",
    "apellidoMaterno": "PRADERA",
    "nombres": "JOEL FABIÁN",
    "nombreCompleto": "FARO PRADERA, JOEL FABIÁN",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "corto_audiovisual",
    "disciplina": "CORTO AUDIOVISUAL",
    "numeroJurado": 2,
    "email": "juradocortoaudiovisual2@ugel-sanaurelio.example",
    "dni": "99000173",
    "apellidoPaterno": "VALLE",
    "apellidoMaterno": "DUNA",
    "nombres": "KIARA YAGO",
    "nombreCompleto": "VALLE DUNA, KIARA YAGO",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  },
  {
    "disciplinaId": "corto_audiovisual",
    "disciplina": "CORTO AUDIOVISUAL",
    "numeroJurado": 3,
    "email": "juradocortoaudiovisual3@ugel-sanaurelio.example",
    "dni": "99000174",
    "apellidoPaterno": "TRIGO",
    "apellidoMaterno": "ESTRELLA",
    "nombres": "XIMENA TAMARA",
    "nombreCompleto": "TRIGO ESTRELLA, XIMENA TAMARA",
    "cargo": "DOCENTE",
    "celular": "",
    "asignado": true,
    "observacion": ""
  }
];

/* ───── Helpers ───── */

/** Resuelve la credencial a partir del correo de inicio de sesión y categoría opcional. */
function getJuradoPorEmail(email, categoria = "") {
  const e = String(email || "").trim().toLowerCase();
  const catNorm = String(categoria || "").trim().toUpperCase();
  const matches = CREDENCIALES_JURADOS.filter(j => j.email.toLowerCase() === e);
  if (matches.length === 0) return null;
  if (matches.length === 1) return matches[0];

  if (catNorm) {
    const catMatch = matches.find(j => Array.isArray(j.categorias) && j.categorias.map(c => String(c).toUpperCase()).includes(catNorm));
    if (catMatch) return catMatch;
  }

  return matches.find(j => !j.categorias || j.categorias.length === 0) || matches[0];
}

/** Asientos de una disciplina, ordenados por número de jurado, filtrados opcionalmente por categoría. */
export function getJuradosDeDisciplina(disciplinaId, categoria = "") {
  const catNorm = String(categoria || "").trim().toUpperCase();
  const list = CREDENCIALES_JURADOS.filter(j => j.disciplinaId === disciplinaId);
  const juradosMap = new Map();

  list.forEach(j => {
    const num = j.numeroJurado;
    const tieneCategorias = Array.isArray(j.categorias) && j.categorias.length > 0;

    if (!juradosMap.has(num)) {
      juradosMap.set(num, j);
    } else {
      if (catNorm && tieneCategorias && j.categorias.map(c => String(c).toUpperCase()).includes(catNorm)) {
        juradosMap.set(num, j);
      } else if (!catNorm && !tieneCategorias) {
        juradosMap.set(num, j);
      }
    }
  });

  return Array.from(juradosMap.values()).sort((a, b) => a.numeroJurado - b.numeroJurado);
}

/** Valida DNI o Cédula/Carné de Extranjería (8 a 12 dígitos). */
function dniEsValido(dni) {
  return /^\d{8,12}$/.test(String(dni || "").trim());
}

/** Bloque listo para incrustar en la ficha, el A10 y el A11. */
export function construirBloqueJurado(email, categoria = "") {
  const j = getJuradoPorEmail(email, categoria);
  if (!j) return null;
  return {
    email: j.email,
    numeroJurado: j.numeroJurado,
    disciplinaId: j.disciplinaId,
    nombreCompleto: j.nombreCompleto,
    apellidoPaterno: j.apellidoPaterno,
    apellidoMaterno: j.apellidoMaterno,
    nombres: j.nombres,
    dni: j.dni,
    cargo: j.cargo,
    celular: j.celular,
    dniValido: dniEsValido(j.dni),
    requiereCompletarDatos: !j.asignado || !dniEsValido(j.dni),
    categorias: j.categorias || []
  };
}
