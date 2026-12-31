/* Redacción de ejemplo para el entorno local. Sin una clave de Gemini, el informe y el oficio de monitoreo
   se componen aquí con los datos registrados, en el mismo formato JSON que se le pide al modelo. */
import { ANTECEDENTES_2026 } from '../data/antecedentes2026.js';

const NIVEL = ['I', 'II', 'III', 'IV'];
const ALTERNATIVAS = [
  'Elaborar con el docente una ficha de seguimiento semanal y verificar su aplicación en la siguiente visita.',
  'Realizar una observación entre pares y compartir una sesión modelo en la reunión de trabajo colegiado.',
  'Brindar asistencia técnica focalizada y revisar en conjunto los instrumentos de evaluación.',
];

const rubricasDe = (d) => d.ficha?.rubricasETP || d.ficha?.instrumento1?.criterios || [];
const nivelGeneral = (d) => NIVEL[Math.min(4, Math.max(1, Math.round(d.promedioGeneral || 1))) - 1];
const sinPunto = (texto) => String(texto || '').trim().replace(/\.$/, '');
const minuscula = (texto) => texto.charAt(0).toLowerCase() + texto.slice(1);
const listar = (nombres) => (nombres.length < 2 ? nombres.join('') : `${nombres.slice(0, -1).join(', ')} y ${nombres.at(-1)}`);

function documentosFaltantes({ documentosPedagogicos: d = {} }) {
  const nombres = { planEstudios: 'el plan de estudios', unidadDidactica: 'la unidad didáctica', sesionAprendizaje: 'la sesión de aprendizaje', silabo: 'el sílabo sellado' };
  return Object.keys(nombres).filter((k) => !d[k]).map((k) => nombres[k]);
}

function parrafoDocente(d) {
  const rubricas = rubricasDe(d).filter((r) => r.nivel);
  const mejor = [...rubricas].sort((a, b) => b.nivel - a.nivel)[0];
  const menor = [...rubricas].sort((a, b) => a.nivel - b.nivel)[0];
  const faltan = documentosFaltantes(d);
  return [
    `${d.nombre}: obtuvo un promedio de ${Number(d.promedioGeneral || 0).toFixed(2)}, que corresponde al Nivel ${nivelGeneral(d)}.`,
    mejor && `Destaca en el desempeño «${sinPunto(mejor.titulo)}», con Nivel ${NIVEL[mejor.nivel - 1]}.`,
    menor && menor !== mejor && `Requiere acompañamiento en «${sinPunto(menor.titulo)}», donde alcanzó el Nivel ${NIVEL[menor.nivel - 1]}.`,
    faltan.length ? `Al momento de la visita no presentó ${listar(faltan)}.` : 'Presentó completa la documentación pedagógica obligatoria.',
  ].filter(Boolean).join(' ');
}

export function redactarInforme(docentes, institucion) {
  const sumar = (campo) => docentes.reduce((n, d) => n + (Number(d.datosSesion?.[campo]) || 0), 0);
  const [matriculados, presentes] = [sumar('matriculados'), sumar('presentes')];
  const asistencia = matriculados ? ((100 * presentes) / matriculados).toFixed(1) : '0.0';
  const niveles = docentes.flatMap((d) => rubricasDe(d).map((r) => r.nivel).filter(Boolean));
  const logrados = niveles.filter((n) => n >= 3).length;
  const compromisos = docentes.flatMap((d) => (d.compromisosMejora || []).filter((c) => c.desempenoPorMejorar?.trim()).map((c) => ({ ...c, docente: d.nombre })));
  return {
    asunto: `MONITOREO Y ACOMPAÑAMIENTO PEDAGÓGICO A LA INSTITUCIÓN EDUCATIVA "${institucion}"`,
    referencia: 'Plan de Trabajo AGEBATP 2026',
    antecedentes: ANTECEDENTES_2026,
    analisis: [
      `De ${matriculados} estudiantes matriculados en las aulas observadas asistieron ${presentes}, lo que equivale al ${asistencia} %. Se recomienda registrar los motivos de inasistencia y comunicarlos a la dirección para activar el seguimiento oportuno.`,
      `De ${niveles.length} valoraciones registradas, ${logrados} se ubican en los niveles III y IV. Los resultados permiten orientar el acompañamiento hacia los desempeños que aún se encuentran en los niveles I y II.`,
      ...docentes.map(parrafoDocente),
    ],
    conclusiones: [
      `Se monitoreó a ${docentes.length} docentes de la institución educativa, con la ficha y las rúbricas vigentes para el año 2026.`,
      `El ${niveles.length ? Math.round((100 * logrados) / niveles.length) : 0} % de las valoraciones alcanza los niveles III y IV.`,
    ],
    conclusionesTabla: compromisos.map((c, i) => ({
      docente: c.docente,
      nudoCritico: `${c.docente}: ${minuscula(sinPunto(c.desempenoPorMejorar))}.`,
      alternativa: `${sinPunto(c.compromisoMejora)}. ${ALTERNATIVAS[i % ALTERNATIVAS.length]}`,
    })),
    recomendaciones: [
      'A la dirección de la institución: programar una reunión de trabajo colegiado para socializar los resultados y acordar las acciones de mejora.',
      'A los docentes monitoreados: incorporar en sus próximas sesiones los compromisos asumidos y conservar las evidencias de su aplicación.',
      'Al equipo del AGEBATP: realizar una segunda visita para verificar el avance de los compromisos y brindar asistencia técnica donde corresponda.',
    ],
  };
}

export function redactarOficio(docentes, felicitacion) {
  const nombres = listar(docentes.map((d) => d.nombre));
  return {
    asunto: felicitacion ? 'FELICITACIÓN PEDAGÓGICA' : 'RECOMENDACIÓN PEDAGÓGICA',
    cuerpo: [
      `Es grato dirigirme a usted para saludarlo cordialmente y comunicarle los resultados del monitoreo y acompañamiento pedagógico realizado a ${nombres}, en el marco del Plan de Trabajo del AGEBATP 2026.`,
      felicitacion
        ? 'Los docentes observados alcanzaron un nivel de desempeño satisfactorio en las rúbricas aplicadas. En ese sentido, se expresa el reconocimiento a la labor desarrollada en beneficio de los estudiantes.'
        : 'Durante la visita se identificaron fortalezas en la práctica docente y aspectos que requieren acompañamiento, los cuales constan en el acta y en los compromisos de mejora suscritos.',
      'Se solicita a su despacho hacer seguimiento a los acuerdos, programar una reunión de trabajo colegiado y conservar las evidencias de las acciones realizadas para la siguiente visita.',
    ],
    despedida: 'Hago propicia la ocasión para expresarle los sentimientos de mi especial consideración y estima.',
  };
}

/** Atiende las solicitudes del asistente de monitoreo. Devuelve `null` si el ejemplo no cubre lo que se pide. */
export function redactarEjemplo(solicitud) {
  const texto = solicitud?.contents?.[0]?.parts?.[0]?.text || '';
  const datos = texto.match(/^Docentes Monitoreados: (\[.*\])$/m);
  if (!datos) return null;
  const docentes = JSON.parse(datos[1]);
  const oficio = texto.match(/^Genera un Oficio de (\w+)/m);
  const institucion = texto.match(/^Institución: (.+)$/m)?.[1];
  return JSON.stringify(oficio ? redactarOficio(docentes, oficio[1] === 'felicitacion') : redactarInforme(docentes, institucion));
}
