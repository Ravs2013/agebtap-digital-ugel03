/* ═══ Shared Data & Configuration ═══ */

export const STAFF = [
    { id: 1, name: "Carla Beatriz Rivas Montero", role: "Especialista ETP", phone: "51900000001", email: "carla.rivas@ugel-sanaurelio.example", initials: "CR" },
    { id: 2, name: "Diego Martín Paredes Luna", role: "Especialista ETP", phone: "51900000002", email: "diego.paredes@ugel-sanaurelio.example", initials: "DP" },
    { id: 3, name: "Elena Campos Rey", role: "Especialista EBA", phone: "51900000003", email: "elena.campos@ugel-sanaurelio.example", initials: "EC" },
    { id: 4, name: "Bruno Salas Ortega", role: "Especialista ETP", phone: "51900000004", email: "bruno.salas@ugel-sanaurelio.example", initials: "BS" },
    { id: 5, name: "Marta Inés Robles Vidal", role: "Especialista EBA", phone: "51900000005", email: "marta.robles@ugel-sanaurelio.example", initials: "MR" },
    { id: 6, name: "Paula Andrea Nieto Bravo", role: "Especialista ETP", phone: "51900000006", email: "paula.nieto@ugel-sanaurelio.example", initials: "PN" },
    { id: 7, name: "Laura Sofía Medina Prado", role: "Jefatura", phone: "51900000007", email: "laura.medina@ugel-sanaurelio.example", initials: "LM" },
    { id: 8, name: "Andrés Luján Torres", role: "Sistemas", phone: "51900000008", email: "andres.sistemas@ugel-sanaurelio.example", initials: "AD" },
    { id: 9, name: "Irene Lucía Vega Molina", role: "Asistente EBA", phone: "", email: "irene.vega@ugel-sanaurelio.example", initials: "IV" },
    { id: 10, name: "Noelia Ruth Ferrer Gil", role: "Asistente ETP", phone: "", email: "noelia.ferrer@ugel-sanaurelio.example", initials: "NF" },
];

/* ═══ Expedientes — ahora se cargan desde Google Sheets (no hardcoded) ═══ */

export const priorityConfig = {
    alta: { color: "#B91C1C", bg: "#FEF2F2", border: "#FECACA", label: "ALTA" },
    media: { color: "#B45309", bg: "#FFFBEB", border: "#FDE68A", label: "MEDIA" },
    baja: { color: "#15803D", bg: "#F0FDF4", border: "#BBF7D0", label: "BAJA" }
};

export const statusConfig = {
    pendiente: { color: "#64748B", bg: "#F1F5F9", label: "Pendiente" },
    en_proceso: { color: "#1D4ED8", bg: "#EFF6FF", label: "En Proceso" },
    completado: { color: "#15803D", bg: "#F0FDF4", label: "Completado" },
    retrasado: { color: "#B91C1C", bg: "#FEF2F2", label: "Retrasado" }
};

export const typeConfig = {
    estrategica: { color: "#7C3AED", bg: "#F5F3FF", label: "Acción Estratégica" },
    reunion: { color: "#0369A1", bg: "#F0F9FF", label: "Reunion" },
    asistencia_tecnica: { color: "#C2410C", bg: "#FFF7ED", label: "Asistencia Técnica" },
    monitoreo: { color: "#0F766E", bg: "#F0FDFA", label: "Monitoreo" },
    gestion: { color: "#4338CA", bg: "#EEF2FF", label: "Gestión Documentaria" }
};

export const monthNames = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"];
export const dayNames = ["Dom", "Lun", "Mar", "Mie", "Jue", "Vie", "Sab"];

export function getDaysInMonth(y, m) { return new Date(y, m + 1, 0).getDate(); }
export function getFirstDayOfMonth(y, m) { return new Date(y, m, 1).getDay(); }
export function fmtDate(y, m, d) { return `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`; }
export function todayStr() {
    const d = new Date();
    return fmtDate(d.getFullYear(), d.getMonth(), d.getDate());
}

/* ═══ Especialistas autorizados para monitoreo — AGEBATP ═══ */
export const ESPECIALISTAS_MONITOREO = [
  {
    id: 'elena-campos',
    nombre: 'Elena Campos Rey',
    email: 'elena.campos@ugel-sanaurelio.example',
    dni: '99000001',
    cargo: 'Especialista de Educación Básica Alternativa',
    cargoCorto: 'Especialista de EBA',
    programa: 'EBA',
    institucionTipo: 'CEBA',
    puedeElegirPrograma: false
  },
  {
    id: 'irene-vega',
    nombre: 'Irene Lucía Vega Molina',
    email: 'irene.vega@ugel-sanaurelio.example',
    dni: '99000002',
    cargo: 'Asistente de Monitoreo y Evaluación Pedagógica de EBA',
    cargoCorto: 'Asistente de EBA',
    programa: 'EBA',
    institucionTipo: 'CEBA',
    puedeElegirPrograma: false
  },
  {
    id: 'diego-paredes',
    nombre: 'Diego Martín Paredes Luna',
    email: 'diego.paredes@ugel-sanaurelio.example',
    dni: '99000003',
    cargo: 'Especialista de Educación Técnico-Productiva',
    cargoCorto: 'Especialista de ETP',
    programa: 'ETP',
    institucionTipo: 'CETPRO',
    puedeElegirPrograma: false
  },
  {
    id: 'bruno-salas',
    nombre: 'Bruno Salas Ortega',
    email: 'bruno.salas@ugel-sanaurelio.example',
    dni: '99000004',
    cargo: 'Especialista de Educación Técnico-Productiva',
    cargoCorto: 'Especialista de ETP',
    programa: 'ETP',
    institucionTipo: 'CETPRO',
    puedeElegirPrograma: false
  },
  {
    id: 'noelia-ferrer',
    nombre: 'Noelia Ruth Ferrer Gil',
    email: 'noelia.ferrer@ugel-sanaurelio.example',
    dni: '99000005',
    cargo: 'Asistente de Monitoreo y Evaluación Pedagógica de ETP',
    cargoCorto: 'Asistente de ETP',
    programa: 'ETP',
    institucionTipo: 'CETPRO',
    puedeElegirPrograma: false
  },
  {
    id: 'laura-medina',
    nombre: 'Laura Sofía Medina Prado',
    email: 'laura.medina@ugel-sanaurelio.example',
    dni: '99000006',
    cargo: 'Jefa del Área de Gestión de la Educación Básica Alternativa y Técnico Productiva',
    cargoCorto: 'Jefa de AGEBATP',
    programa: null,
    institucionTipo: null,
    puedeElegirPrograma: true
  }
];

export const JEFATURA_AGEBATP = {
  nombre: 'Laura Sofía Medina Prado',
  cargo: 'Jefa del Área de Gestión de la Educación Básica Alternativa y Técnico Productiva'
};
