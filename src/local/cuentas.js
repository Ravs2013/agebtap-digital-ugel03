/* Cuentas del entorno local. Todas las personas son ficticias y la contraseña es pública a propósito. */
export const CLAVE_LOCAL = 'acceso2026';

export const CUENTAS_LOCALES = [
  { uid: 'local-admin', email: 'admin@ugel-sanaurelio.example', etiqueta: 'Administración', detalle: 'Todos los módulos', nombre: 'Andrés Luján Torres', rol: 'admin', cargo: 'Sistemas', staffId: 8 },
  { uid: 'local-jefatura', email: 'jefatura@ugel-sanaurelio.example', etiqueta: 'Jefatura', detalle: 'Seguimiento del área', nombre: 'Laura Sofía Medina Prado', rol: 'jefatura', cargo: 'Jefatura', staffId: 7 },
  { uid: 'local-personal', email: 'especialista@ugel-sanaurelio.example', etiqueta: 'Especialista', detalle: 'Monitoreo y actividades', nombre: 'Elena Campos Rey', rol: 'personal', cargo: 'Especialista EBA', staffId: 3 },
  { uid: 'local-director', email: 'direccion@ugel-sanaurelio.example', etiqueta: 'Dirección', detalle: 'Ficha de su institución', nombre: 'Adela Bosque Laguna', rol: 'director', cargo: 'Directora', institucionId: '9910001', institucionTipo: 'CEBA' },
  { uid: 'local-jurado', email: 'jurado1copae@ugel-sanaurelio.example', etiqueta: 'Jurado', detalle: 'Evaluación de COPAE', nombre: 'Jurado Evaluador N.° 1', rol: 'jurado', cargo: 'Jurado', modulo: 'copae', numeroJurado: 1 },
];
