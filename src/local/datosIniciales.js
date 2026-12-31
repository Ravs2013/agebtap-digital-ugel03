/* Datos ficticios con los que abre el entorno local. Las fechas se calculan a partir de hoy
   para que el calendario y las semanas siempre tengan contenido. */
import { CUENTAS_LOCALES } from './cuentas.js';
import { STAFF, ESPECIALISTAS_MONITOREO } from '../data/constants.js';
import { CEBAS_PARTICIPANTES_COPAE, CRITERIOS_EVALUACION_COPAE, COPAE_CONFIG } from '../data/copaeConfig.js';
import { FICHAS_INSTITUCIONALES_EBA_2026, ITEMS_MONITOREO_INSTITUCIONAL } from '../data/monitoreoInstitucionalEBAData.js';
import { PERSONAL_ESINAD, computePersonas, semanaActual } from '../utils/esinadHelpers.js';
import { redactarInforme, redactarOficio } from './redaccionEjemplo.js';
import { anioDeSemana, calcularAcumuladoAnual } from '../utils/acumuladoAnual.js';

const DIA = 86400000;

/** Generador con semilla: la aplicación muestra siempre las mismas cifras. */
function crearAzar(semilla) {
  let s = semilla;
  const azar = () => { s = (s * 1664525 + 1013904223) % 4294967296; return s / 4294967296; };
  return { azar, entero: (a, b) => a + Math.floor(azar() * (b - a + 1)), elegir: (lista) => lista[Math.floor(azar() * lista.length)] };
}

const NOMBRES = ['Adela', 'Bruno', 'Camila', 'Darío', 'Emilia', 'Fabián', 'Gala', 'Hugo', 'Kiara', 'Leandro', 'Mara', 'Nicolás', 'Renata', 'Saúl', 'Tamara', 'Ulises'];
const APELLIDOS = ['Bosque', 'Cedro', 'Duna', 'Faro', 'Huerta', 'Laguna', 'Marea', 'Nogal', 'Olmo', 'Pradera', 'Ribera', 'Sierra', 'Trigo', 'Valle'];
const DISTRITOS = ['Distrito Central', 'Distrito Norte', 'Distrito Sur', 'Distrito del Mar'];
const AREAS = ['Comunicación', 'Matemática', 'Ciencia, Tecnología y Salud', 'Desarrollo Personal y Ciudadano', 'Educación para el Trabajo', 'Inglés'];
const PROGRAMAS = ['Panadería y Pastelería', 'Confección Textil', 'Peluquería y Barbería', 'Ofimática', 'Electricidad', 'Cocina', 'Carpintería', 'Diseño Gráfico'];
const CETPROS = ['Manos Creativas', 'Nuevo Oficio', 'Taller del Sol', 'Innova Técnica', 'Puerto Digital', 'Sabores del Valle', 'Hilo y Aguja', 'Rumbo Técnico', 'Punto de Partida', 'Casa de Oficios', 'Futuro Laboral', 'Semilla Técnica'];

const ymd = (fecha) => [fecha.getFullYear(), String(fecha.getMonth() + 1).padStart(2, '0'), String(fecha.getDate()).padStart(2, '0')].join('-');

function actividades(docs, hoy) {
  const enMes = (dia) => ymd(new Date(hoy.getFullYear(), hoy.getMonth(), dia));
  const filas = [
    ['Reunión de planificación mensual', 'reunion', 2, 2, '09:00 - 11:00', 'Sala de reuniones', 'alta', [7, 3, 2, 4], 4],
    ['Monitoreo pedagógico en CEBA', 'monitoreo', 5, 8, '18:00 - 21:00', 'Horizonte Azul', 'alta', [3, 9], 3],
    ['Asistencia técnica: evaluación formativa', 'asistencia_tecnica', 9, 9, '15:00 - 17:30', 'Auditorio', 'media', [3, 2], 2],
    ['Consolidado de matrícula CETPRO', 'gestion', 11, 13, '', 'Oficina', 'media', [4, 10], 1],
    ['Visita a talleres de confección', 'monitoreo', 14, 14, '09:00 - 12:00', 'Hilo y Aguja', 'media', [2], 0],
    ['Precongreso de COPAE', 'estrategica', 17, 17, '10:00 - 13:00', 'Auditorio', 'alta', [3, 5, 9], 2],
    ['Revisión de expedientes pendientes', 'gestion', 19, 20, '', 'Oficina', 'baja', [1, 6], 0],
    ['Feria de emprendimiento técnico', 'estrategica', 22, 23, '09:00 - 16:00', 'Patio central', 'alta', [2, 4, 10], 1],
    ['Balance de la gestión mensual', 'reunion', 27, 27, '10:00 - 12:00', 'Sala de reuniones', 'media', [7, 8], 0],
  ];
  const pasos = ['Coordinar con las instituciones', 'Preparar los materiales', 'Ejecutar la actividad', 'Elaborar el informe'];
  filas.forEach(([title, type, desde, hasta, time, location, priority, assigned, hechos], i) => {
    const progress = hechos * 25;
    const status = progress === 100 ? 'completado' : progress ? 'en_proceso' : 'pendiente';
    const id = `ACT-${i + 1}`;
    docs[`actividades/${id}`] = {
      id, title, type, date: enMes(desde), endDate: enMes(hasta), time, location, priority, assigned,
      description: 'Actividad de ejemplo para mostrar el seguimiento del plan mensual.', actions: pasos,
      checklist: Object.fromEntries(pasos.slice(0, hechos).map((_, k) => [k, true])),
      progress, progreso: progress, status, estado: status, attachments: [], created_by: 'Laura Sofía Medina Prado',
    };
  });
}

const resumenSupervision = (respuestas) => {
  const contar = (valor) => respuestas.filter((r) => r.respuesta === valor).length;
  const [si, no, noCorresponde] = ['Sí', 'No', 'No corresponde'].map(contar);
  const porcentajeCumplimiento = Number(((100 * si) / (si + no)).toFixed(1));
  return { totalPreguntas: respuestas.length, si, no, noCorresponde, sinMarcar: 0, aplicables: si + no, porcentajeCumplimiento };
};

const conteos = (items) => ({
  conformesSupervision2026: items.filter((it) => it.respuesta === 'Sí').length,
  noConformesSupervision2026: items.filter((it) => it.respuesta === 'No').length,
});

function directorios(docs, { azar, entero, elegir }) {
  let numero = 500;
  const dni = () => String(99000000 + (numero += 1));
  const persona = () => ({ nombres: elegir(NOMBRES), apellidoPaterno: elegir(APELLIDOS), apellidoMaterno: elegir(APELLIDOS) });
  const personal = (cantidad, campo, opciones) => Array.from({ length: cantidad }, () => {
    const p = persona();
    return {
      nombreCompleto: `${p.apellidoPaterno} ${p.apellidoMaterno}, ${p.nombres}`, dni: dni(), cargo: 'DOCENTE',
      situacion: elegir(['NOMBRADO', 'CONTRATADO']), [campo]: elegir(opciones), turno: elegir(['Tarde', 'Noche']), cicloGrado: 'Avanzado', observacion: '',
    };
  });

  FICHAS_INSTITUCIONALES_EBA_2026.forEach((f, i) => {
    const director = i === 0 ? { nombres: 'Adela', apellidoPaterno: 'Bosque', apellidoMaterno: 'Laguna' } : persona();
    const equipo = personal(entero(5, 9), 'area', AREAS);
    const nombrados = equipo.filter((p) => p.situacion === 'NOMBRADO').length;
    const itemsDetalle = ITEMS_MONITOREO_INSTITUCIONAL.map((it) => ({ num: it.numero, seccion: it.dimension, pregunta: it.texto, respuesta: f.respuestas[it.id] }));
    const { inicialIntermedio, avanzado, total } = f.alumnos;
    docs[`directorioCeba/${f.id}`] = {
      id: f.id, nombre: f.nombre, codigoLocal: f.codigoLocal, codigoModularAvanzado: f.codigoModular, codigoModularInicialIntermedio: String(Number(f.codigoModular) + 100),
      tipoGestion: 'ESTATAL', distrito: DISTRITOS[i % 4], direccion: `Calle de Ejemplo ${100 + i}`, rei: f.rei, cargo: 'DIRECTOR(A)', ...director, dni: dni(),
      correoInstitucional: f.director.correo, celular: f.director.celular, turnos: 'Tarde / Noche',
      totalDocentes: equipo.length, docentesNombrados: nombrados, docentesContratados: equipo.length - nombrados, directivosJerarquicos: 1, cantidadPerifericos: 1,
      sedes: [{ tipoSede: 'Sede central', direccion: `Calle de Ejemplo ${100 + i}`, formaAtencion: 'Presencial', dias: 'Lunes a viernes', horario: '18:00 - 22:00' }],
      areas: AREAS.slice(0, 4).map((area) => ({ area, ciclos: 'Avanzado', turnos: 'Noche', docentes: entero(1, 3), estudiantes: entero(20, 90) })),
      personal: equipo, matriculados2026Total: total.matriculados, asistentes2026Total: total.asistentes, porcentajeAsistencia2026: total.porcentajeAsistencia,
      matriculadosInicialIntermedio2026: inicialIntermedio.matriculados, asistentesInicialIntermedio2026: inicialIntermedio.asistentes,
      matriculadosAvanzado2026: avanzado.matriculados, asistentesAvanzado2026: avanzado.asistentes,
      seccionesInicialIntermedio2026: f.secciones.inicialIntermedio, seccionesAvanzado2026: f.secciones.avanzado,
      cumplimientoSupervision2026: f.estadisticas.porcentajeCumplimiento, ...conteos(itemsDetalle), condicionDirector: f.director.condicion, monitorSupervision: f.monitor.nombres,
      fechaVisitaSupervision: f.fechaVisita.split('/').reverse().join('-'), horaVisitaSupervision: f.horaVisita,
      supervision2026: { monitor: f.monitor.nombres, matriculadosTotal: total.matriculados, itemsDetalle, resumen: { ...f.estadisticas, porcentajeAsistencia: total.porcentajeAsistencia } },
    };
  });

  const preguntas = ['¿Los planes de estudio están actualizados?', '¿Los talleres cuentan con señalización de seguridad?', '¿Se registra la asistencia de estudiantes?', '¿Existe un plan de mantenimiento de equipos?', '¿Se realiza trabajo colegiado?', '¿Se cuenta con convenios para prácticas?'];
  CETPROS.forEach((nombre, i) => {
    const id = String(9920001 + i);
    const equipo = personal(entero(4, 8), 'programa', PROGRAMAS);
    const nombrados = equipo.filter((p) => p.situacion === 'NOMBRADO').length;
    const [primero, segundo] = [entero(60, 180), entero(60, 180)];
    const programas = [0, 1, 2].map((k) => ({ programa: PROGRAMAS[(i + k * 3) % PROGRAMAS.length], codigo: `PE-${i + 1}${k + 1}`, nivelFormativo: 'Auxiliar Técnico', turnos: 'Mañana', docentes: entero(1, 3), estudiantes: entero(15, 60) }));
    const itemsDetalle = preguntas.map((pregunta, k) => ({ num: k + 1, seccion: k < 3 ? 'Gestión pedagógica' : 'Gestión institucional', pregunta, respuesta: azar() < 0.8 ? 'Sí' : 'No' }));
    const resumen = resumenSupervision(itemsDetalle);
    docs[`directorioCetpro/${id}`] = {
      id, nombre: nombre.toUpperCase(), codigoModular: id, codigoLocal: String(990101 + i), tipoGestion: 'ESTATAL', distrito: DISTRITOS[(i + 1) % 4], direccion: `Avenida de Ejemplo ${200 + i}`,
      rei: String(1 + (i % 6)), cargo: 'DIRECTOR(A)', ...persona(), dni: dni(), correoInstitucional: `cetpro${i + 1}@ugel-sanaurelio.example`, celular: `900000${300 + i}`, turnos: 'Mañana, Tarde',
      totalDocentes: equipo.length, docentesNombrados: nombrados, docentesContratados: equipo.length - nombrados, directivosJerarquicos: 1,
      talleres: [{ tipoSede: 'Sede central', direccion: `Avenida de Ejemplo ${200 + i}`, turnos: 'Mañana', horario: '08:00 - 13:00' }],
      programas, ofertaFormativa: programas.map((p) => p.programa), formacionContinua: [], personal: equipo,
      matriculados2026_I: primero, matriculados2026_II: segundo, matriculados2026Total: primero + segundo, planesEstudio2026_I: 3, planesEstudio2026_II: 3,
      cumplimientoSupervision2026: resumen.porcentajeCumplimiento, ...conteos(itemsDetalle), condicionDirector: 'DESIGNADA', monitorSupervision: elegir(['DIEGO MARTÍN PAREDES LUNA', 'BRUNO SALAS ORTEGA']),
      fechaVisitaSupervision: '2026-10-06', horaVisitaSupervision: '09:00',
      supervision2026: { matricula: { m2026_1: primero, m2026_2: segundo, totalAnual: primero + segundo, planes2026_1: 3, planes2026_2: 3 }, aulas: { talleres2026_2: 4, aulas2026_2: 3 }, itemsDetalle, resumen },
    };
  });
}

const NIVELES = ['Nivel I', 'Nivel II', 'Nivel III', 'Nivel IV'];
const DESEMPENOS = ['involucraEstudiantes', 'promueveRazonamiento', 'evaluaProgreso', 'ambienteRespeto', 'regulaComportamiento'];
const PLANIFICACION = ['planificacionAnual', 'situacionSignificativa', 'secuenciaMetodologica', 'metodologiaActiva', 'usoPedagogicoRecursos'];
const promedio = (rubrica) => { const n = Object.values(rubrica).map((r) => r.nivel); return Number((n.reduce((a, b) => a + b, 0) / n.length).toFixed(2)); };

function monitoreos(docs, hoy, { azar, entero, elegir }) {
  const calificar = (claves) => Object.fromEntries(claves.map((clave) => {
    const nivel = azar() < 0.1 ? 1 : entero(2, 4);
    return [clave, { raw: String(nivel), letra: 'DCBA'[nivel - 1], nivel, mismatch: false }];
  }));
  const instituciones = (coleccion) => Object.entries(docs).filter(([ruta]) => ruta.startsWith(`${coleccion}/`)).map(([, d]) => d);
  const crear = (coleccion, programa, inst, nombre, i) => {
    const monitor = elegir(ESPECIALISTAS_MONITOREO.filter((e) => e.programa === programa));
    const fecha = new Date(hoy.getTime() - entero(3, 90) * DIA);
    const matriculados = entero(12, 34);
    const desempeno = calificar(DESEMPENOS);
    const planes = calificar(PLANIFICACION);
    const [promedioDesempeno, promedioPlanificacion] = [promedio(desempeno), promedio(planes)];
    const promedioGeneral = Number(((promedioDesempeno + promedioPlanificacion) / 2).toFixed(2));
    const id = `${coleccion}-${i + 1}`;
    docs[`${coleccion}/${id}`] = {
      id, programa, visita: 1, institucionCodigo: inst.codigoModular || inst.codigoModularAvanzado, institucionNombre: inst.nombre, monitorNombre: monitor.nombre,
      docenteNombre: nombre, docenteDni: String(99100000 + i), fechaEjecucion: ymd(fecha).split('-').reverse().join('/'), fechaEjecucionISO: ymd(fecha), estado: 'COMPLETADO',
      reiACargo: inst.rei, grado: elegir(['1.°', '2.°', '3.°', '4.°']), seccion: elegir(['A', 'B']), areaCurricular: programa === 'EBA' ? elegir(AREAS) : elegir(PROGRAMAS),
      estudiantesMatriculados: matriculados, estudiantesAsistentes: matriculados - entero(0, 7), estudiantesDiscapacidad: entero(0, 1),
      desempeno, planificacion: { presentaDocumentacion: true, planificaConUso: 'Sí', sesionEjecutada: true, ...planes },
      compromisos: 'Incorporar preguntas de mayor demanda cognitiva en la siguiente sesión.', recomendaciones: 'Compartir los criterios de evaluación al inicio.',
      fortalezas: 'Trato respetuoso y buena organización del aula.', aspectosAMejorar: 'Retroalimentación durante la actividad.', observaciones: '', comentarios: '', seccionesAdicionales: {},
      promedioDesempeno, promedioPlanificacion, promedioGeneral, nivelGeneralLabel: NIVELES[Math.min(4, Math.max(1, Math.round(promedioGeneral))) - 1],
      advertencias: [], archivoOrigen: 'ficha-de-monitoreo.pdf', cargadoPor: monitor.nombre,
    };
  };
  [['directorioCeba', 'Eba', 'EBA', 28], ['directorioCetpro', 'Etp', 'ETP', 20]].forEach(([directorio, sufijo, programa, total]) => {
    const lista = instituciones(directorio);
    for (let i = 0; i < total; i += 1) {
      const inst = lista[i % lista.length];
      crear(`monitoreoDocente${sufijo}`, programa, inst, inst.personal[i % inst.personal.length].nombreCompleto, i);
    }
    lista.slice(0, 8).forEach((inst, i) => crear(`monitoreoDirector${sufijo}`, programa, inst, `${inst.apellidoPaterno} ${inst.apellidoMaterno}, ${inst.nombres}`, i));
  });
}

/** Visitas de monitoreo listas para mostrar la redacción asistida, el informe y el oficio. */
function informesDeMonitoreo(docs, hoy) {
  const RUBRICAS = {
    EBA: ['Involucra activamente a los estudiantes en el proceso de aprendizaje.', 'Promueve el razonamiento, la creatividad y/o el pensamiento crítico.', 'Evalúa el progreso de los aprendizajes para retroalimentar a los estudiantes y adecuar su enseñanza.', 'Propicia un ambiente de respeto y proximidad.', 'Regula positivamente el comportamiento de los estudiantes.'],
    ETP: ['Planifica el proceso de enseñanza y aprendizaje.', 'Promueve el involucramiento de los estudiantes en el proceso de aprendizaje.', 'Promueve el dominio de procedimientos para la realización de trabajos técnicos.', 'Acompaña el proceso de aprendizaje de los estudiantes.', 'Promueve un clima propicio para el aprendizaje.'],
  };
  const COMPROMISOS = [
    ['Formular preguntas que exijan argumentar y comparar', 'Incorporar en cada sesión dos preguntas de mayor demanda cognitiva'],
    ['Retroalimentar durante la actividad y no solo al cierre', 'Registrar los avances con una lista de cotejo y comentar cada producto'],
    ['Comunicar los criterios de evaluación al inicio', 'Presentar los criterios en la pizarra y revisarlos con los estudiantes'],
  ];
  const crear = (id, programa, ruta, especialistaId, visitados, dias, numero) => {
    const inst = docs[ruta];
    const especialista = ESPECIALISTAS_MONITOREO.find((e) => e.id === especialistaId);
    const fecha = ymd(new Date(hoy.getTime() - dias * DIA));
    const director = `${inst.nombres} ${inst.apellidoPaterno} ${inst.apellidoMaterno}`;
    const codigo = inst.codigoModular || inst.codigoModularAvanzado;
    const docentes = visitados.map(({ niveles, matriculados, presentes, sinSilabo }, i) => {
      const { nombreCompleto, dni, area, programa: taller } = inst.personal[i];
      const [apellidos, nombres] = nombreCompleto.split(', ');
      const nombre = `${nombres} ${apellidos}`;
      const promedioGeneral = Number((niveles.reduce((a, b) => a + b, 0) / niveles.length).toFixed(2));
      const compromisosMejora = [{ desempenoPorMejorar: COMPROMISOS[i][0], compromisoMejora: COMPROMISOS[i][1] }];
      const documentosPedagogicos = { planEstudios: true, unidadDidactica: true, sesionAprendizaje: true, silabo: !sinSilabo };
      const datosSesion = { ciclo: 'Avanzado', moduloFormativo: area || taller, programaEstudio: area || taller, especialidad: area || taller, unidadDidactica: '', opcionOcupacional: '', nombreActividad: '', matriculados, presentes, turno: 'Noche', fechaObservacion: fecha, horaInicio: '18:30', horaTermino: '20:00' };
      const firmas = { docente: { nombre, dni }, observador: { nombre: especialista.nombre, dni: especialista.dni } };
      const comun = { documentosPedagogicos, compromisosMejora, firmas };
      const ficha = programa === 'EBA'
        ? { ...comun, datosGenerales: { institucionEducativa: inst.nombre, codigoModular: codigo, rei: inst.rei, docenteObservado: nombre, nivelEducativo: 'Educación Básica Alternativa', grado: 'Avanzado', seccion: 'A', areaCurricular: area, fecha, horaInicio: '18:30', horaFin: '20:00', estudiantesMatriculados: matriculados, estudiantesAsistentes: presentes, estudiantesDiscapacidad: 0, nombreMonitor: especialista.nombre }, instrumento1: { criterios: RUBRICAS.EBA.map((titulo, k) => ({ titulo, nivel: niveles[k], conductasObservables: '' })) } }
        : { ...comun, datosGeneralesCETPRO: { nombreCETPRO: inst.nombre, codigoModular: codigo, ugel: 'San Aurelio', rei: inst.rei, docenteNombre: nombre, docenteDNI: dni, monitorNombre: especialista.nombre, monitorDNI: especialista.dni, instancia: 'UGEL' }, datosSesion, rubricasETP: RUBRICAS.ETP.map((titulo, k) => ({ titulo, nivel: niveles[k], evidencias: '' })) };
      return { id: `docente-${i + 1}`, nombre, dni, telefono: '', correo: '', ...comun, datosSesion, ficha, promedioGeneral, nivelGeneralLabel: NIVELES[Math.round(promedioGeneral) - 1], observacionesFicha: '' };
    });
    const terminado = Boolean(numero);
    docs[`informesMonitoreo/${id}`] = {
      id, tipoMonitoreo: 'docente', tipo: 'consolidado_ie', programa, especialistaId, especialistaNombre: especialista.nombre, especialistaCargo: especialista.cargo,
      institucionTipo: especialista.institucionTipo, institucionNombre: inst.nombre, directorNombre: director, cargoDirector: 'Director(a)', codigoModular: programa === 'ETP' ? codigo : '',
      codigoModularInicialIntermedio: inst.codigoModularInicialIntermedio || '', codigoModularAvanzado: inst.codigoModularAvanzado || '', fecha, horaInicio: '18:00', horaFin: '21:00', docentes,
      acta: { fecha, horaCierre: '21:00', observaciones: '', especialistaDNI: especialista.dni, directorDNI: inst.dni },
      informe: terminado ? { ...redactarInforme(docentes, inst.nombre), numero } : null,
      oficio: terminado ? { ...redactarOficio(docentes, false), asunto: `RECOMENDACIÓN PEDAGÓGICA EN EL MARCO DEL MONITOREO Y ACOMPAÑAMIENTO AL ${especialista.institucionTipo} "${inst.nombre}".` } : null,
      links: { evidenciasOnedrive: '' }, estado: terminado ? 'finalizado' : 'borrador', paso: 4, createdAt: `${fecha}T17:00:00.000Z`,
    };
  };
  crear('INF-1', 'EBA', 'directorioCeba/9910001', 'elena-campos', [
    { niveles: [3, 2, 3, 4, 4], matriculados: 28, presentes: 24 }, { niveles: [3, 3, 2, 4, 3], matriculados: 25, presentes: 19, sinSilabo: true }, { niveles: [4, 3, 3, 4, 4], matriculados: 30, presentes: 27 },
  ], 2);
  crear('INF-2', 'ETP', 'directorioCetpro/9920001', 'bruno-salas', [
    { niveles: [3, 3, 4, 3, 4], matriculados: 22, presentes: 20 }, { niveles: [2, 3, 3, 2, 3], matriculados: 18, presentes: 15 },
  ], 12, '0027');
}

function expedientes(docs, hoy, { azar, entero, elegir }) {
  const categorias = { Informes: 'INFORME', Oficios: 'OFICIO', 'Of. Multiples': 'OFICIO MULTIPLE', Memorandums: 'MEMORANDUM' };
  const asuntos = ['Solicitud de asistencia técnica', 'Remisión de nóminas de matrícula', 'Consulta sobre horarios', 'Informe de actividades', 'Actualización de directorio', 'Solicitud de reunión'];
  const semanas = [];
  let correlativo = 0;
  for (let atras = 6; atras >= 0; atras -= 1) {
    const fecha = new Date(hoy.getTime() - atras * 7 * DIA);
    const semana = semanaActual(fecha);
    const documentos = [];
    const movimientos = [];
    PERSONAL_ESINAD.forEach((p) => {
      const cantidad = entero(4, 11);
      for (let i = 0; i < cantidad; i += 1) {
        correlativo += 1;
        const expediente = `SA2026-${String(correlativo).padStart(5, '0')}`;
        movimientos.push({ personId: p.id, hash: expediente });
        if (azar() < 0.65) {
          const categoria = elegir(Object.keys(categorias));
          documentos.push({
            tipoDocumento: `${categorias[categoria]} ${String(correlativo).padStart(5, '0')}-2026-SA`, categoria, especialista: p.nombre, personId: p.id, shortName: p.shortName, rol: p.rol, tipo: p.tipo,
            expediente, asuntoExpediente: elegir(asuntos), asuntoRespuesta: 'Atención de lo solicitado', remiteOficina: 'Mesa de partes', fechaIngreso: ymd(fecha), fechaDerivacion: ymd(fecha), destino: 'Institución educativa',
            linkDrive: null, linkOnedrive: null, carpetaUrl: null,
          });
        }
      }
    });
    const personas = computePersonas(documentos, movimientos);
    docs[`esinadSemanas/${semana}`] = { id: semana, semana, documentos, movimientos, personas, totalFilas: movimientos.length, fechaCarga: fecha.toISOString(), nombreArchivo: 'expedientes.xlsx', origen: 'local' };
    const entries = personas.map(({ personId, shortName, rol, tipo, procesadosSinad, ...conteo }) => ({ ...conteo, personId, shortName, rol, tipo, nombre: PERSONAL_ESINAD.find((p) => p.id === personId).nombreCompleto, procesados: procesadosSinad, pendientes: entero(0, 5) }));
    docs[`monitoreoSemanal/${semana}`] = { semana, entries };
    semanas.push({ semana, entries });
  }
  new Set(semanas.map((s) => anioDeSemana(s.semana))).forEach((anio) => {
    docs[`monitoreoAcumulado/${anio}`] = { id: anio, values: calcularAcumuladoAnual({ semanas, anio, idsPersonal: PERSONAL_ESINAD.map((p) => p.id) }) };
  });
}

function concursoCopae(docs, { entero }) {
  CEBAS_PARTICIPANTES_COPAE.slice(0, 14).forEach((ceba) => [1, 2].forEach((numeroJurado) => {
    const puntajes = Object.fromEntries(CRITERIOS_EVALUACION_COPAE.map((c) => [c.id, entero(2, 4)]));
    const id = `${ceba.id}__J${numeroJurado}`;
    docs[`copaeEvaluaciones/${id}`] = {
      id, cebaId: ceba.id, numeroJurado, puntajes, puntajeTotal: Object.values(puntajes).reduce((a, b) => a + b, 0), esNsp: false, observaciones: '',
      fecha: COPAE_CONFIG.fechaPorDefecto, eventoId: COPAE_CONFIG.eventoId, evaluadorOperativo: { uid: `local-jurado-${numeroJurado}`, correo: `jurado${numeroJurado}copae@ugel-sanaurelio.example`, nombreCompleto: `Jurado Evaluador N.° ${numeroJurado}` },
    };
  }));
}

/** Documentos iniciales por ruta: `{ "coleccion/id": datos }`. */
export function datosIniciales(hoy = new Date()) {
  const docs = {};
  const azar = crearAzar(3);
  CUENTAS_LOCALES.forEach(({ uid, email, nombre, rol, cargo, staffId, institucionId, institucionTipo, modulo, numeroJurado }) => {
    docs[`usuarios/${uid}`] = JSON.parse(JSON.stringify({ email, nombre, rol, cargo, staffId, institucionId, institucionTipo, modulo, numeroJurado, permisos: [] }));
  });
  STAFF.filter((s) => !CUENTAS_LOCALES.some((c) => c.staffId === s.id)).forEach((s) => {
    docs[`usuarios/local-staff-${s.id}`] = { email: s.email, nombre: s.name, rol: 'personal', cargo: s.role, staffId: s.id, telefono: s.phone, permisos: [] };
  });
  actividades(docs, hoy);
  directorios(docs, azar);
  monitoreos(docs, hoy, azar);
  informesDeMonitoreo(docs, hoy);
  expedientes(docs, hoy, azar);
  concursoCopae(docs, azar);
  return docs;
}
