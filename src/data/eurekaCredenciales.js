/* EUREKA: credenciales de jurado
   Datos ficticios: no corresponden a personas, instituciones ni proyectos reales. */

const JURADOS_EUREKA_OFICIALES = [
  {
    "correo": "eurekagrado1y2jurado1@ugel-sanaurelio.example",
    "nombreCompleto": "Girasol Huerta, Adela Ximena",
    "dni": "99000116",
    "telefono": "900000100",
    "correoPersonal": "jurado.eureka1@ugel-sanaurelio.example",
    "grupo": "A",
    "categoria": "A",
    "grados": "1 y 2 grado",
    "numeroJurado": 1
  },
  {
    "correo": "eurekagrado1y2jurado2@ugel-sanaurelio.example",
    "nombreCompleto": "Duna Huerta, Leandro Ulises",
    "dni": "99000117",
    "telefono": "900000101",
    "correoPersonal": "jurado.eureka2@ugel-sanaurelio.example",
    "grupo": "A",
    "categoria": "A",
    "grados": "1 y 2 grado",
    "numeroJurado": 2
  },
  {
    "correo": "eurekagrado1y2jurado3@ugel-sanaurelio.example",
    "nombreCompleto": "Sierra Nogal, Leandro Camila",
    "dni": "99000118",
    "telefono": "900000102",
    "correoPersonal": "jurado.eureka3@ugel-sanaurelio.example",
    "grupo": "A",
    "categoria": "A",
    "grados": "1 y 2 grado",
    "numeroJurado": 3
  },
  {
    "correo": "eurekagrado1y2jurado4@ugel-sanaurelio.example",
    "nombreCompleto": "Bosque Ribera, Vera Leandro",
    "dni": "99000119",
    "telefono": "900000103",
    "correoPersonal": "jurado.eureka4@ugel-sanaurelio.example",
    "grupo": "A",
    "categoria": "A",
    "grados": "1 y 2 grado",
    "numeroJurado": 4
  },
  {
    "correo": "eurekagrado3y4jurado1@ugel-sanaurelio.example",
    "nombreCompleto": "Quebrada Estrella, Ximena Joel",
    "dni": "99000120",
    "telefono": "900000104",
    "correoPersonal": "jurado.eureka5@ugel-sanaurelio.example",
    "grupo": "B",
    "categoria": "B",
    "grados": "3 y 4 grado",
    "numeroJurado": 1
  },
  {
    "correo": "eurekagrado3y4jurado2@ugel-sanaurelio.example",
    "nombreCompleto": "Nogal Girasol, Darío Camila",
    "dni": "99000121",
    "telefono": "900000105",
    "correoPersonal": "jurado.eureka6@ugel-sanaurelio.example",
    "grupo": "B",
    "categoria": "B",
    "grados": "3 y 4 grado",
    "numeroJurado": 2
  },
  {
    "correo": "eurekagrado3y4jurado3@ugel-sanaurelio.example",
    "nombreCompleto": "Olmo Nogal, Hugo Nicolás",
    "dni": "99000122",
    "telefono": "900000106",
    "correoPersonal": "jurado.eureka7@ugel-sanaurelio.example",
    "grupo": "B",
    "categoria": "B",
    "grados": "3 y 4 grado",
    "numeroJurado": 3
  },
  {
    "correo": "eurekagrado3y4jurado4@ugel-sanaurelio.example",
    "nombreCompleto": "Marea Nogal, Renata Ulises",
    "dni": "99000123",
    "telefono": "900000107",
    "correoPersonal": "jurado.eureka8@ugel-sanaurelio.example",
    "grupo": "B",
    "categoria": "B",
    "grados": "3 y 4 grado",
    "numeroJurado": 4
  },
  {
    "correo": "eurekagrado5y6jurado1@ugel-sanaurelio.example",
    "nombreCompleto": "Girasol Estrella, Darío Vera",
    "dni": "99000124",
    "telefono": "900000108",
    "correoPersonal": "jurado.eureka9@ugel-sanaurelio.example",
    "grupo": "C",
    "categoria": "C",
    "grados": "5 y 6 grado",
    "numeroJurado": 1
  },
  {
    "correo": "eurekagrado5y6jurado2@ugel-sanaurelio.example",
    "nombreCompleto": "Nogal Huerta, Darío Emilia",
    "dni": "99000125",
    "telefono": "900000109",
    "correoPersonal": "jurado.eureka10@ugel-sanaurelio.example",
    "grupo": "C",
    "categoria": "C",
    "grados": "5 y 6 grado",
    "numeroJurado": 2
  },
  {
    "correo": "eurekagrado5y6jurado3@ugel-sanaurelio.example",
    "nombreCompleto": "Olmo Estrella, Mara Olga",
    "dni": "99000126",
    "telefono": "900000110",
    "correoPersonal": "jurado.eureka11@ugel-sanaurelio.example",
    "grupo": "C",
    "categoria": "C",
    "grados": "5 y 6 grado",
    "numeroJurado": 3
  },
  {
    "correo": "eurekagrado5y6jurado4@ugel-sanaurelio.example",
    "nombreCompleto": "Laguna Estrella, Darío Inés",
    "dni": "99000127",
    "telefono": "900000111",
    "correoPersonal": "jurado.eureka12@ugel-sanaurelio.example",
    "grupo": "C",
    "categoria": "C",
    "grados": "5 y 6 grado",
    "numeroJurado": 4
  }
];

const CREDENCIALES_EUREKA_MAP = Object.fromEntries(
  JURADOS_EUREKA_OFICIALES.map(j => [j.correo.toLowerCase(), j])
);

/**
 * Resuelve la credencial de un jurado de Eureka a partir de su correo.
 */
export function descomponerCredencialEureka(correo) {
  if (!correo) return null;
  let c = correo.trim().toLowerCase();
  if (!c.includes('@')) {
    c = `${c}@ugel-sanaurelio.example`;
  }
  if (CREDENCIALES_EUREKA_MAP[c]) {
    return { ...CREDENCIALES_EUREKA_MAP[c] };
  }

  // Patrón alternativo genérico Primaria: eurekagrado{1y2|3y4|5y6}jurado{N}@ugel-sanaurelio.example
  const m = c.match(/^eurekagrado([135])y([246])jurado([1-4])@ugel-sanaurelio\.example$/);
  if (m) {
    const g1 = m[1];
    const g2 = m[2];
    const num = Number(m[3]);
    const cat = g1 === '1' ? 'A' : (g1 === '3' ? 'B' : 'C');
    return {
      correo: c,
      nombreCompleto: `JURADO ${num} — GRADO ${g1} Y ${g2}`,
      dni: '',
      telefono: '',
      grupo: cat,
      categoria: cat,
      grados: `${g1} y ${g2} grado`,
      numeroJurado: num
    };
  }

  // Patrón alternativo genérico por categoría: eureka(?:categoria|cat)?([a-e])jurado([1-4])@ugel-sanaurelio.example
  const mCat = c.match(/^eureka(?:categoria|cat)?([a-e])jurado([1-4])@ugel-sanaurelio\.example$/);
  if (mCat) {
    const cat = mCat[1].toUpperCase();
    const num = Number(mCat[2]);
    let grados = `Categoría ${cat}`;
    if (cat === 'A') grados = '1 y 2 grado';
    else if (cat === 'B') grados = '3 y 4 grado';
    else if (cat === 'C') grados = '5 y 6 grado';
    else if (cat === 'D') grados = '1 y 2 grado de secundaria';
    else if (cat === 'E') grados = '3, 4 y 5 grado de secundaria';

    return {
      correo: c,
      nombreCompleto: `JURADO ${num} — CATEGORÍA ${cat}`,
      dni: '',
      telefono: '',
      grupo: cat,
      categoria: cat,
      grados,
      numeroJurado: num
    };
  }

  return null;
}
