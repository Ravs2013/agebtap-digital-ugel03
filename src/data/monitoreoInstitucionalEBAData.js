/* MONITOREO INSTITUCIONAL EBA: dimensiones, ítems y fichas
   Datos ficticios: no corresponden a personas, instituciones ni proyectos reales. */

export const DIMENSIONES_INSTITUCIONALES = [
  {
    "id": "dim_a",
    "letra": "A",
    "cge": "CGE 3",
    "nombre": "Conformación de la Comisión de Racionalización",
    "descripcion": "Aforo reglamentario, balance de secciones y capacidad de atención."
  },
  {
    "id": "dim_b",
    "letra": "B",
    "cge": "CGE 1",
    "nombre": "Planificación Curricular y Textos EBA",
    "descripcion": "Contextualización curricular y articulación de textos oficiales de EBA."
  },
  {
    "id": "dim_c",
    "letra": "C",
    "cge": "CGE 1",
    "nombre": "Trabajo Colegiado y Comunidades Profesionales",
    "descripcion": "Reuniones de GIA y CPA para fortalecimiento pedagógico de docentes."
  },
  {
    "id": "dim_d",
    "letra": "D",
    "cge": "CGE 3",
    "nombre": "Uso y Conservación de Materiales Educativos",
    "descripcion": "Plan de conservación y distribución oportuna de textos escolares MINEDU."
  },
  {
    "id": "dim_e",
    "letra": "E",
    "cge": "CGE 2",
    "nombre": "Gestión Escolar y Comisiones (CGE 1 y CGE 2)",
    "descripcion": "CONEI, 3 Comités de Gestión Escolar, Instrumentos de Gestión y SIAGIE."
  },
  {
    "id": "dim_f",
    "letra": "F",
    "cge": "CGE 3",
    "nombre": "CGE 3 - Gestión de Condiciones Operativas y Seguridad",
    "descripcion": "Gestión del riesgo de desastres, simulacros, señalética e inspección técnica ITSE."
  },
  {
    "id": "dim_g",
    "letra": "G",
    "cge": "CGE 3",
    "nombre": "Infraestructura y Espacios Educativos",
    "descripcion": "Cerco perimétrico, aulas, techos, servicios higiénicos y mobiliario escolar."
  },
  {
    "id": "dim_h",
    "letra": "H",
    "cge": "CGE 3",
    "nombre": "Espacios Institucionales y Bienes Inmuebles",
    "descripcion": "Control de espacios arrendados, situaciones judiciales y almacén de fungibles."
  },
  {
    "id": "dim_i",
    "letra": "I",
    "cge": "CGE 3",
    "nombre": "Servicios Complementarios (Quiosco Escolar)",
    "descripcion": "Estándares sanitarios y lineamientos de Quiosco Escolar Saludable."
  },
  {
    "id": "dim_j",
    "letra": "J",
    "cge": "CGE 3",
    "nombre": "Inclusión y Accesibilidad",
    "descripcion": "Rampas y facilidades de acceso para personas con discapacidad."
  },
  {
    "id": "dim_k",
    "letra": "K",
    "cge": "CGE 5",
    "nombre": "CGE 5 - Gestión de la Convivencia Escolar",
    "descripcion": "Normas de convivencia en RI, Plan TOECE, disciplina positiva y SíseVe."
  },
  {
    "id": "dim_l",
    "letra": "L",
    "cge": "CGE 3",
    "nombre": "Gestión Patrimonial",
    "descripcion": "Inventario de bienes muebles, registro patrimonial y baja de textos en desuso."
  },
  {
    "id": "dim_m",
    "letra": "M",
    "cge": "CGE 3",
    "nombre": "Gestión de Recursos Propios y Actividades Productivas",
    "descripcion": "Contratos de concesión visados, RUC institucional y Libro Caja y Bancos."
  },
  {
    "id": "dim_n",
    "letra": "N",
    "cge": "CGE 3",
    "nombre": "Asistencia y Permanencia del Personal",
    "descripcion": "Partes mensuales vía mesa de partes virtual y Rol de Vacaciones con RD."
  },
  {
    "id": "dim_o",
    "letra": "O",
    "cge": "CGE 3",
    "nombre": "Administración de Personal y Legajos",
    "descripcion": "Base de datos institucional del personal y Kardex de licencias y permisos."
  }
];

export const ITEMS_MONITOREO_INSTITUCIONAL = [
  {
    "id": "item_03",
    "numero": 3,
    "dimensionId": "dim_a",
    "dimension": "A. Conformación de la Comisión de Racionalización",
    "texto": "¿La cantidad de secciones por grado y/o ciclo cumplen con el aforo reglamentario para EBA?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Nóminas de matrícula y verificación in situ de capacidad de aulas"
  },
  {
    "id": "item_04",
    "numero": 4,
    "dimensionId": "dim_b",
    "dimension": "B. Planificación Curricular y Textos EBA",
    "texto": "¿El CEBA cuenta con la planificación curricular y el uso del texto de EBA se encuentra contextualizado y orientado al logro del propósito de la sesión de aprendizaje?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Programación curricular, carpetas pedagógicas y textos de EBA"
  },
  {
    "id": "item_05",
    "numero": 5,
    "dimensionId": "dim_c",
    "dimension": "C. Trabajo Colegiado y Comunidades Profesionales",
    "texto": "¿El CEBA promueve el trabajo colegiado (GIA - CPA) para la mejora de los aprendizajes y horas efectivas?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Actas de reunión de GIA/CPA, bitácoras y registros de asistencia"
  },
  {
    "id": "item_06",
    "numero": 6,
    "dimensionId": "dim_d",
    "dimension": "D. Uso y Conservación de Materiales Educativos",
    "texto": "¿El CEBA cuenta con un plan de uso y conservación de textos escolares de EBA distribuidos por el MINEDU?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Plan de uso de textos escolares y registro de distribución PECOSA"
  },
  {
    "id": "item_07",
    "numero": 7,
    "dimensionId": "dim_e",
    "dimension": "E. Gestión Escolar y Comisiones (CGE 1 y CGE 2)",
    "texto": "¿El CEBA tiene conformado y reconocido el Consejo Educativo Institucional (CONEI) mediante Resolución Directoral con vigencia?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Resolución Directoral de conformación del CONEI y acta de instalación"
  },
  {
    "id": "item_08",
    "numero": 8,
    "dimensionId": "dim_e",
    "dimension": "E. Gestión Escolar y Comisiones (CGE 1 y CGE 2)",
    "texto": "¿El CEBA cuenta con los 3 Comités de Gestión Escolar conformados y reconocidos mediante Resolución Directoral (RVM N° 189-2021-MINEDU)?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Resoluciones Directorales de conformación de los 3 Comités de Gestión Escolar"
  },
  {
    "id": "item_09",
    "numero": 9,
    "dimensionId": "dim_e",
    "dimension": "E. Gestión Escolar y Comisiones (CGE 1 y CGE 2)",
    "texto": "¿El CEBA cuenta con los Instrumentos de Gestión Escolar aprobados mediante Resolución Directoral (PEI, PCI, PAT, RI)?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Resoluciones Directorales y documentos vigentes: PEI, PCI, PAT y RI"
  },
  {
    "id": "item_10a",
    "numero": "10a",
    "dimensionId": "dim_e",
    "dimension": "E. Gestión Escolar y Comisiones (CGE 1 y CGE 2)",
    "texto": "¿El CEBA cuenta con las Nóminas Oficiales y nóminas adicionales de matrícula registradas en el SIAGIE (Ciclo Inicial e Intermedio)?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Nóminas oficiales y adicionales aprobadas en SIAGIE"
  },
  {
    "id": "item_10b",
    "numero": "10b",
    "dimensionId": "dim_e",
    "dimension": "E. Gestión Escolar y Comisiones (CGE 1 y CGE 2)",
    "texto": "¿El CEBA cuenta con las Nóminas Oficiales y nóminas adicionales de matrícula registradas en el SIAGIE (Ciclo Avanzado)?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Nóminas oficiales y adicionales aprobadas en SIAGIE"
  },
  {
    "id": "item_11",
    "numero": 11,
    "dimensionId": "dim_e",
    "dimension": "E. Gestión Escolar y Comisiones (CGE 1 y CGE 2)",
    "texto": "¿El CEBA cuenta con el Libro de Reclamaciones físico o virtual y su aviso visible para la comunidad educativa?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Libro de reclamaciones foliado o código QR/virtual con cartel visible"
  },
  {
    "id": "item_12",
    "numero": 12,
    "dimensionId": "dim_f",
    "dimension": "F. CGE 3 - Gestión de Condiciones Operativas y Seguridad",
    "texto": "¿El local escolar presenta condiciones que ponen en riesgo la seguridad física de los estudiantes y el personal?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Inspección ocular de infraestructura, muros, accesos y zonas de evacuación"
  },
  {
    "id": "item_13",
    "numero": 13,
    "dimensionId": "dim_f",
    "dimension": "F. CGE 3 - Gestión de Condiciones Operativas y Seguridad",
    "texto": "¿El CEBA cuenta con el Plan de Gestión del Riesgo de Desastres aprobado mediante RD?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Resolución Directoral y documento del Plan de Gestión del Riesgo de Desastres"
  },
  {
    "id": "item_14",
    "numero": 14,
    "dimensionId": "dim_f",
    "dimension": "F. CGE 3 - Gestión de Condiciones Operativas y Seguridad",
    "texto": "¿El CEBA cuenta con la Comisión de Educación Ambiental y Gestión del Riesgo de Desastres y Brigadas conformadas con RD?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Resolución Directoral de conformación de Brigadas Escolares y Gestión de Riesgo"
  },
  {
    "id": "item_15",
    "numero": 15,
    "dimensionId": "dim_f",
    "dimension": "F. CGE 3 - Gestión de Condiciones Operativas y Seguridad",
    "texto": "¿El CEBA ha ejecutado los Simulacros Nacionales Escolares programados por el MINEDU con reporte en la plataforma?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Reportes y fichas de evaluación de simulacros en portal del MINEDU"
  },
  {
    "id": "item_16",
    "numero": 16,
    "dimensionId": "dim_f",
    "dimension": "F. CGE 3 - Gestión de Condiciones Operativas y Seguridad",
    "texto": "¿El local escolar cuenta con señalética de seguridad, evacuación y zonas seguras debidamente identificadas?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Inspección ocular de señalización en pasadizos, aulas y patios"
  },
  {
    "id": "item_17",
    "numero": 17,
    "dimensionId": "dim_f",
    "dimension": "F. CGE 3 - Gestión de Condiciones Operativas y Seguridad",
    "texto": "¿El CEBA cuenta con el Informe Técnico de Inspección de Seguridad en Edificaciones (ITSE) o reporte de la Municipalidad del año 2026?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Certificado ITSE o informe técnico municipal vigente emitido en 2026"
  },
  {
    "id": "item_18",
    "numero": 18,
    "dimensionId": "dim_g",
    "dimension": "G. Infraestructura y Espacios Educativos",
    "texto": "¿El local escolar cuenta con cerco perimétrico en buen estado de conservación que garantice la seguridad?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Verificación del cerco perimétrico y accesos principales"
  },
  {
    "id": "item_19",
    "numero": 19,
    "dimensionId": "dim_g",
    "dimension": "G. Infraestructura y Espacios Educativos",
    "texto": "¿Las estructuras de aulas y ambientes (muros, techos, columnas, vigas) se encuentran sin fisuras ni riesgo de colapso?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Inspección visual de elementos estructurales y pabellones"
  },
  {
    "id": "item_20",
    "numero": 20,
    "dimensionId": "dim_g",
    "dimension": "G. Infraestructura y Espacios Educativos",
    "texto": "¿El CEBA cuenta con almacén o ambiente adecuado para insumos y materiales educativos (Ciencia y Tecnología)?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Inspección del almacén o laboratorio de insumos y materiales"
  },
  {
    "id": "item_21",
    "numero": 21,
    "dimensionId": "dim_g",
    "dimension": "G. Infraestructura y Espacios Educativos",
    "texto": "¿Las aulas y ambientes presentan protección contra lluvias y filtraciones de agua en techos?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Verificación del estado de techos, coberturas y canaletas"
  },
  {
    "id": "item_22",
    "numero": 22,
    "dimensionId": "dim_g",
    "dimension": "G. Infraestructura y Espacios Educativos",
    "texto": "¿El CEBA cuenta con servicios básicos operativos (energía eléctrica, agua potable y desagüe)?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Verificación de operatividad de servicios básicos en el local"
  },
  {
    "id": "item_23",
    "numero": 23,
    "dimensionId": "dim_g",
    "dimension": "G. Infraestructura y Espacios Educativos",
    "texto": "¿Los servicios higiénicos se encuentran operativos, limpios y diferenciados por sexo?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Inspección de baterías de SS.HH., griferías, inodoros y limpieza"
  },
  {
    "id": "item_24",
    "numero": 24,
    "dimensionId": "dim_g",
    "dimension": "G. Infraestructura y Espacios Educativos",
    "texto": "¿El CEBA cuenta con mobiliario escolar suficiente, ergonómico y en buen estado de conservación?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Verificación de carpetas, sillas, mesas y escritorios en aulas"
  },
  {
    "id": "item_25",
    "numero": 25,
    "dimensionId": "dim_h",
    "dimension": "H. Espacios Institucionales y Bienes Inmuebles",
    "texto": "¿El local escolar cuenta con espacios arrendados a terceros con copia del contrato remitido a la UGEL San Aurelio?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Copia de contratos de arrendamiento y oficio de remisión a UGEL San Aurelio"
  },
  {
    "id": "item_26",
    "numero": 26,
    "dimensionId": "dim_h",
    "dimension": "H. Espacios Institucionales y Bienes Inmuebles",
    "texto": "¿El CEBA cuenta con espacios o ambientes en litigio o situación judicial informados a la UGEL San Aurelio?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Expedientes judiciales o informes remitidos a Procuraduría / UGEL San Aurelio"
  },
  {
    "id": "item_27",
    "numero": 27,
    "dimensionId": "dim_h",
    "dimension": "H. Espacios Institucionales y Bienes Inmuebles",
    "texto": "¿El CEBA cuenta con almacén o espacio adecuado para materiales fungibles clasificados e inventariados?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Inspección de almacén de fungibles e inventario interno"
  },
  {
    "id": "item_28",
    "numero": 28,
    "dimensionId": "dim_i",
    "dimension": "I. Servicios Complementarios (Quiosco Escolar)",
    "texto": "¿El quiosco, cafetería o comedor escolar se encuentra operativo y cumple con los estándares de Quiosco Escolar Saludable?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Contrato de quiosco, carné de sanidad y supervisión de alimentos saludables"
  },
  {
    "id": "item_29",
    "numero": 29,
    "dimensionId": "dim_j",
    "dimension": "J. Inclusión y Accesibilidad",
    "texto": "¿El local escolar cuenta con rampas y condiciones de accesibilidad para personas con discapacidad o movilidad reducida?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Inspección de rampas de acceso, pasamanos y señalización podotáctil"
  },
  {
    "id": "item_30",
    "numero": 30,
    "dimensionId": "dim_k",
    "dimension": "K. CGE 5 - Gestión de la Convivencia Escolar",
    "texto": "¿El Reglamento Interno contiene las Normas de Convivencia Escolar actualizadas y difundidas?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Reglamento Interno con capítulo de convivencia y carteles en aulas"
  },
  {
    "id": "item_31",
    "numero": 31,
    "dimensionId": "dim_k",
    "dimension": "K. CGE 5 - Gestión de la Convivencia Escolar",
    "texto": "¿El CEBA cuenta con el Plan de Tutoría, Orientación Educativa y Convivencia Escolar (TOECE) aprobado con RD?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Resolución Directoral y documento del Plan de TOECE"
  },
  {
    "id": "item_32",
    "numero": 32,
    "dimensionId": "dim_k",
    "dimension": "K. CGE 5 - Gestión de la Convivencia Escolar",
    "texto": "¿El CEBA aplica medidas correctivas formativas basadas en el respeto y la disciplina positiva sin violencia?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Protocolos de medidas correctivas y acuerdos de aula"
  },
  {
    "id": "item_33",
    "numero": 33,
    "dimensionId": "dim_k",
    "dimension": "K. CGE 5 - Gestión de la Convivencia Escolar",
    "texto": "¿El CEBA cuenta con el Libro de Registro de Incidencias y el reporte oportuno de casos en el portal SíseVe?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Libro de incidencias foliado y afiliación activa a la plataforma SíseVe"
  },
  {
    "id": "item_34",
    "numero": 34,
    "dimensionId": "dim_l",
    "dimension": "L. Gestión Patrimonial",
    "texto": "¿El CEBA cuenta con el inventario físico y la constancia de registro de bienes muebles patrimoniales ante la UGEL San Aurelio?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Informe de inventario patrimonial anual y oficio de remisión"
  },
  {
    "id": "item_35",
    "numero": 35,
    "dimensionId": "dim_l",
    "dimension": "L. Gestión Patrimonial",
    "texto": "¿El CEBA ha solicitado y gestionado la baja de textos escolares y material bibliográfico en desuso o deteriorado?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Oficio de solicitud de baja de textos en desuso remitido a UGEL San Aurelio"
  },
  {
    "id": "item_36",
    "numero": 36,
    "dimensionId": "dim_m",
    "dimension": "M. Gestión de Recursos Propios y Actividades Productivas",
    "texto": "¿El CEBA cuenta con contratos de concesión o cesión en uso de espacios aprobados y visados por la UGEL San Aurelio?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Contratos visados por comisión de recursos propios y UGEL San Aurelio"
  },
  {
    "id": "item_37",
    "numero": 37,
    "dimensionId": "dim_m",
    "dimension": "M. Gestión de Recursos Propios y Actividades Productivas",
    "texto": "¿El CEBA cuenta con número de RUC institucional activo y cumple con las declaraciones tributarias ante SUNAT?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Ficha RUC activo y declaraciones juradas mensuales SUNAT"
  },
  {
    "id": "item_38",
    "numero": 38,
    "dimensionId": "dim_m",
    "dimension": "M. Gestión de Recursos Propios y Actividades Productivas",
    "texto": "¿Se aplican y cobran las penalidades correspondientes en caso de incumplimiento de contratos de concesión?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Recibos de cobro de penalidades y cartas notariales de requerimiento"
  },
  {
    "id": "item_39a",
    "numero": "39a",
    "dimensionId": "dim_m",
    "dimension": "M. Gestión de Recursos Propios y Actividades Productivas",
    "texto": "¿El CEBA cuenta con el Libro Caja y Bancos al día con rendición de cuentas trimestral ante el CONEI y la UGEL San Aurelio?",
    "opciones": [
      "Sí",
      "No",
      "No corresponde"
    ],
    "evidencia": "Libro de Caja y Bancos legalizado y balances trimestrales informados"
  },
  {
    "id": "item_39b",
    "numero": "39b",
    "dimensionId": "dim_n",
    "dimension": "N. Asistencia y Permanencia del Personal",
    "texto": "¿El control de asistencia, tardanzas y permisos del personal se registra y remite mensualmente a través de mesa de partes virtual?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Partes mensuales de asistencia y reportes remitidos por mesa de partes"
  },
  {
    "id": "item_40",
    "numero": 40,
    "dimensionId": "dim_n",
    "dimension": "N. Asistencia y Permanencia del Personal",
    "texto": "¿El CEBA cuenta con el Rol de Vacaciones del personal docente y administrativo aprobado mediante RD y remitido a la UGEL San Aurelio?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Resolución Directoral de aprobación de rol de vacaciones y oficio remitido"
  },
  {
    "id": "item_41",
    "numero": 41,
    "dimensionId": "dim_o",
    "dimension": "O. Administración de Personal y Legajos",
    "texto": "¿El CEBA mantiene actualizada la base de datos con los legajos personales y datos de contacto de todo el personal?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Padrón institucional del personal docente, directivo y administrativo"
  },
  {
    "id": "item_42",
    "numero": 42,
    "dimensionId": "dim_o",
    "dimension": "O. Administración de Personal y Legajos",
    "texto": "¿El CEBA cuenta con el Kardex de control de licencias, permisos y justificaciones debidamente documentado?",
    "opciones": [
      "Sí",
      "No"
    ],
    "evidencia": "Kardex o archivo individual de licencias, permisos y descansos médicos"
  }
];

export const FICHAS_INSTITUCIONALES_EBA_2026 = [
  {
    "id": "9910001",
    "codigoLocal": "990001",
    "codigoModular": "9910001",
    "nombre": "HORIZONTE AZUL",
    "nombreCorto": "Horizonte Azul",
    "fechaVisita": "11/10/2026",
    "ugel": "San Aurelio",
    "rei": "6",
    "horaVisita": "18:30",
    "director": {
      "nombres": "KIARA YAGO UMBRAL SIERRA",
      "condicion": "ENCARGADO",
      "dni": "99000175",
      "celular": "900000200",
      "correo": "ceba1@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 2,
      "avanzado": 10,
      "total": 12
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 48,
        "asistentes": 43
      },
      "avanzado": {
        "matriculados": 256,
        "asistentes": 208
      },
      "total": {
        "matriculados": 304,
        "asistentes": 251,
        "porcentajeAsistencia": 82.57
      }
    },
    "monitor": {
      "nombres": "ELENA CAMPOS REY",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "Sí",
      "item_04": "Sí",
      "item_05": "Sí",
      "item_06": "No",
      "item_07": "Sí",
      "item_08": "Sí",
      "item_09": "Sí",
      "item_10a": "No",
      "item_10b": "Sí",
      "item_11": "Sí",
      "item_12": "No",
      "item_13": "No",
      "item_14": "Sí",
      "item_15": "Sí",
      "item_16": "Sí",
      "item_17": "Sí",
      "item_18": "Sí",
      "item_19": "Sí",
      "item_20": "Sí",
      "item_21": "No",
      "item_22": "No",
      "item_23": "Sí",
      "item_24": "No",
      "item_25": "Sí",
      "item_26": "Sí",
      "item_27": "Sí",
      "item_28": "Sí",
      "item_29": "Sí",
      "item_30": "Sí",
      "item_31": "Sí",
      "item_32": "No",
      "item_33": "Sí",
      "item_34": "Sí",
      "item_35": "Sí",
      "item_36": "Sí",
      "item_37": "No",
      "item_38": "Sí",
      "item_39a": "No",
      "item_39b": "No",
      "item_40": "No",
      "item_41": "Sí",
      "item_42": "No"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 29,
      "no": 13,
      "noCorresponde": 0,
      "sinMarcar": 0,
      "aplicables": 42,
      "porcentajeCumplimiento": 69
    }
  },
  {
    "id": "9910002",
    "codigoLocal": "990002",
    "codigoModular": "9910002",
    "nombre": "SEMILLAS DEL SABER",
    "nombreCorto": "Semillas del Saber",
    "fechaVisita": "08/10/2026",
    "ugel": "San Aurelio",
    "rei": "3",
    "horaVisita": "18:30",
    "director": {
      "nombres": "JOEL DARÍO UMBRAL QUEBRADA",
      "condicion": "DESIGNADA",
      "dni": "99000176",
      "celular": "900000201",
      "correo": "ceba2@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 4,
      "avanzado": 10,
      "total": 14
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 64,
        "asistentes": 60
      },
      "avanzado": {
        "matriculados": 193,
        "asistentes": 157
      },
      "total": {
        "matriculados": 257,
        "asistentes": 217,
        "porcentajeAsistencia": 84.44
      }
    },
    "monitor": {
      "nombres": "LAURA SOFÍA MEDINA PRADO",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "No",
      "item_04": "No corresponde",
      "item_05": "Sí",
      "item_06": "Sí",
      "item_07": "No",
      "item_08": "Sí",
      "item_09": "No",
      "item_10a": "Sí",
      "item_10b": "No",
      "item_11": "Sí",
      "item_12": "Sí",
      "item_13": "Sí",
      "item_14": "Sí",
      "item_15": "Sí",
      "item_16": "Sí",
      "item_17": "Sí",
      "item_18": "Sí",
      "item_19": "Sí",
      "item_20": "No",
      "item_21": "Sí",
      "item_22": "Sí",
      "item_23": "Sí",
      "item_24": "Sí",
      "item_25": "Sí",
      "item_26": "No corresponde",
      "item_27": "Sí",
      "item_28": "No",
      "item_29": "Sí",
      "item_30": "No",
      "item_31": "No",
      "item_32": "Sí",
      "item_33": "Sí",
      "item_34": "Sí",
      "item_35": "Sí",
      "item_36": "No",
      "item_37": "Sí",
      "item_38": "Sí",
      "item_39a": "Sí",
      "item_39b": "Sí",
      "item_40": "Sí",
      "item_41": "Sí",
      "item_42": "Sí"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 31,
      "no": 9,
      "noCorresponde": 2,
      "sinMarcar": 0,
      "aplicables": 40,
      "porcentajeCumplimiento": 77.5
    }
  },
  {
    "id": "9910003",
    "codigoLocal": "990003",
    "codigoModular": "9910003",
    "nombre": "PUERTO NUEVO",
    "nombreCorto": "Puerto Nuevo",
    "fechaVisita": "09/10/2026",
    "ugel": "San Aurelio",
    "rei": "6",
    "horaVisita": "18:30",
    "director": {
      "nombres": "INÉS ADELA UMBRAL SIERRA",
      "condicion": "DESIGNADA",
      "dni": "99000177",
      "celular": "900000202",
      "correo": "ceba3@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 5,
      "avanzado": 7,
      "total": 12
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 68,
        "asistentes": 60
      },
      "avanzado": {
        "matriculados": 168,
        "asistentes": 131
      },
      "total": {
        "matriculados": 236,
        "asistentes": 191,
        "porcentajeAsistencia": 80.93
      }
    },
    "monitor": {
      "nombres": "LAURA SOFÍA MEDINA PRADO",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "Sí",
      "item_04": "No",
      "item_05": "Sí",
      "item_06": "No",
      "item_07": "Sí",
      "item_08": "Sí",
      "item_09": "Sí",
      "item_10a": "Sí",
      "item_10b": "Sí",
      "item_11": "Sí",
      "item_12": "Sí",
      "item_13": "Sí",
      "item_14": "Sí",
      "item_15": "No",
      "item_16": "Sí",
      "item_17": "No",
      "item_18": "No",
      "item_19": "Sí",
      "item_20": "No",
      "item_21": "Sí",
      "item_22": "Sí",
      "item_23": "Sí",
      "item_24": "Sí",
      "item_25": "No",
      "item_26": "Sí",
      "item_27": "Sí",
      "item_28": "Sí",
      "item_29": "No",
      "item_30": "Sí",
      "item_31": "Sí",
      "item_32": "Sí",
      "item_33": "No corresponde",
      "item_34": "Sí",
      "item_35": "Sí",
      "item_36": "Sí",
      "item_37": "Sí",
      "item_38": "Sí",
      "item_39a": "No",
      "item_39b": "Sí",
      "item_40": "Sí",
      "item_41": "Sí",
      "item_42": "Sí"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 32,
      "no": 9,
      "noCorresponde": 1,
      "sinMarcar": 0,
      "aplicables": 41,
      "porcentajeCumplimiento": 78
    }
  },
  {
    "id": "9910004",
    "codigoLocal": "990004",
    "codigoModular": "9910004",
    "nombre": "LOS HORIZONTES",
    "nombreCorto": "Los Horizontes",
    "fechaVisita": "06/10/2026",
    "ugel": "San Aurelio",
    "rei": "6",
    "horaVisita": "18:30",
    "director": {
      "nombres": "YAGO NICOLÁS VALLE MAREA",
      "condicion": "ENCARGADO",
      "dni": "99000178",
      "celular": "900000203",
      "correo": "ceba4@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 3,
      "avanzado": 8,
      "total": 11
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 48,
        "asistentes": 42
      },
      "avanzado": {
        "matriculados": 123,
        "asistentes": 112
      },
      "total": {
        "matriculados": 171,
        "asistentes": 154,
        "porcentajeAsistencia": 90.06
      }
    },
    "monitor": {
      "nombres": "IRENE LUCÍA VEGA MOLINA",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "Sí",
      "item_04": "Sí",
      "item_05": "Sí",
      "item_06": "Sí",
      "item_07": "Sí",
      "item_08": "Sí",
      "item_09": "Sí",
      "item_10a": "Sí",
      "item_10b": "Sí",
      "item_11": "Sí",
      "item_12": "Sí",
      "item_13": "Sí",
      "item_14": "Sí",
      "item_15": "No",
      "item_16": "No",
      "item_17": "Sí",
      "item_18": "No",
      "item_19": "Sí",
      "item_20": "Sí",
      "item_21": "Sí",
      "item_22": "Sí",
      "item_23": "Sí",
      "item_24": "Sí",
      "item_25": "Sí",
      "item_26": "Sí",
      "item_27": "Sí",
      "item_28": "Sí",
      "item_29": "Sí",
      "item_30": "Sí",
      "item_31": "Sí",
      "item_32": "No",
      "item_33": "Sí",
      "item_34": "Sí",
      "item_35": "Sí",
      "item_36": "No corresponde",
      "item_37": "Sí",
      "item_38": "No corresponde",
      "item_39a": "Sí",
      "item_39b": "Sí",
      "item_40": "Sí",
      "item_41": "Sí",
      "item_42": "Sí"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 36,
      "no": 4,
      "noCorresponde": 2,
      "sinMarcar": 0,
      "aplicables": 40,
      "porcentajeCumplimiento": 90
    }
  },
  {
    "id": "9910005",
    "codigoLocal": "990005",
    "codigoModular": "9910005",
    "nombre": "NUEVA AURORA",
    "nombreCorto": "Nueva Aurora",
    "fechaVisita": "12/10/2026",
    "ugel": "San Aurelio",
    "rei": "3",
    "horaVisita": "18:30",
    "director": {
      "nombres": "RENATA OLGA NOGAL OLMO",
      "condicion": "ENCARGADO",
      "dni": "99000179",
      "celular": "900000204",
      "correo": "ceba5@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 5,
      "avanzado": 8,
      "total": 13
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 39,
        "asistentes": 36
      },
      "avanzado": {
        "matriculados": 299,
        "asistentes": 243
      },
      "total": {
        "matriculados": 338,
        "asistentes": 279,
        "porcentajeAsistencia": 82.54
      }
    },
    "monitor": {
      "nombres": "LAURA SOFÍA MEDINA PRADO",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "Sí",
      "item_04": "Sí",
      "item_05": "Sí",
      "item_06": "No",
      "item_07": "No",
      "item_08": "No",
      "item_09": "No corresponde",
      "item_10a": "Sí",
      "item_10b": "Sí",
      "item_11": "No",
      "item_12": "Sí",
      "item_13": "Sí",
      "item_14": "Sí",
      "item_15": "Sí",
      "item_16": "Sí",
      "item_17": "Sí",
      "item_18": "No",
      "item_19": "Sí",
      "item_20": "Sí",
      "item_21": "Sí",
      "item_22": "Sí",
      "item_23": "Sí",
      "item_24": "Sí",
      "item_25": "Sí",
      "item_26": "Sí",
      "item_27": "No",
      "item_28": "Sí",
      "item_29": "No",
      "item_30": "Sí",
      "item_31": "Sí",
      "item_32": "Sí",
      "item_33": "Sí",
      "item_34": "Sí",
      "item_35": "No",
      "item_36": "No",
      "item_37": "Sí",
      "item_38": "No",
      "item_39a": "No corresponde",
      "item_39b": "Sí",
      "item_40": "Sí",
      "item_41": "Sí",
      "item_42": "Sí"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 30,
      "no": 10,
      "noCorresponde": 2,
      "sinMarcar": 0,
      "aplicables": 40,
      "porcentajeCumplimiento": 75
    }
  },
  {
    "id": "9910006",
    "codigoLocal": "990006",
    "codigoModular": "9910006",
    "nombre": "CAMINO REAL",
    "nombreCorto": "Camino Real",
    "fechaVisita": "07/10/2026",
    "ugel": "San Aurelio",
    "rei": "1",
    "horaVisita": "18:30",
    "director": {
      "nombres": "GALA INÉS NOGAL PRADERA",
      "condicion": "ENCARGADO",
      "dni": "99000180",
      "celular": "900000205",
      "correo": "ceba6@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 4,
      "avanzado": 7,
      "total": 11
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 30,
        "asistentes": 24
      },
      "avanzado": {
        "matriculados": 148,
        "asistentes": 135
      },
      "total": {
        "matriculados": 178,
        "asistentes": 159,
        "porcentajeAsistencia": 89.33
      }
    },
    "monitor": {
      "nombres": "ELENA CAMPOS REY",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "Sí",
      "item_04": "Sí",
      "item_05": "Sí",
      "item_06": "Sí",
      "item_07": "Sí",
      "item_08": "No",
      "item_09": "Sí",
      "item_10a": "Sí",
      "item_10b": "Sí",
      "item_11": "Sí",
      "item_12": "No",
      "item_13": "Sí",
      "item_14": "Sí",
      "item_15": "No",
      "item_16": "Sí",
      "item_17": "Sí",
      "item_18": "Sí",
      "item_19": "No",
      "item_20": "Sí",
      "item_21": "Sí",
      "item_22": "No",
      "item_23": "Sí",
      "item_24": "No",
      "item_25": "Sí",
      "item_26": "Sí",
      "item_27": "Sí",
      "item_28": "Sí",
      "item_29": "No corresponde",
      "item_30": "Sí",
      "item_31": "No",
      "item_32": "Sí",
      "item_33": "No",
      "item_34": "Sí",
      "item_35": "Sí",
      "item_36": "Sí",
      "item_37": "Sí",
      "item_38": "No",
      "item_39a": "No",
      "item_39b": "Sí",
      "item_40": "Sí",
      "item_41": "No",
      "item_42": "Sí"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 30,
      "no": 11,
      "noCorresponde": 1,
      "sinMarcar": 0,
      "aplicables": 41,
      "porcentajeCumplimiento": 73.2
    }
  },
  {
    "id": "9910007",
    "codigoLocal": "990007",
    "codigoModular": "9910007",
    "nombre": "VALLE SERENO",
    "nombreCorto": "Valle Sereno",
    "fechaVisita": "13/10/2026",
    "ugel": "San Aurelio",
    "rei": "6",
    "horaVisita": "18:30",
    "director": {
      "nombres": "SAÚL PABLO LAGUNA PRADERA",
      "condicion": "ENCARGADO",
      "dni": "99000181",
      "celular": "900000206",
      "correo": "ceba7@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 4,
      "avanzado": 11,
      "total": 15
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 36,
        "asistentes": 29
      },
      "avanzado": {
        "matriculados": 148,
        "asistentes": 111
      },
      "total": {
        "matriculados": 184,
        "asistentes": 140,
        "porcentajeAsistencia": 76.09
      }
    },
    "monitor": {
      "nombres": "LAURA SOFÍA MEDINA PRADO",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "Sí",
      "item_04": "No",
      "item_05": "Sí",
      "item_06": "Sí",
      "item_07": "No corresponde",
      "item_08": "No corresponde",
      "item_09": "Sí",
      "item_10a": "Sí",
      "item_10b": "No",
      "item_11": "Sí",
      "item_12": "Sí",
      "item_13": "No",
      "item_14": "No corresponde",
      "item_15": "Sí",
      "item_16": "Sí",
      "item_17": "No",
      "item_18": "Sí",
      "item_19": "Sí",
      "item_20": "Sí",
      "item_21": "Sí",
      "item_22": "Sí",
      "item_23": "No",
      "item_24": "Sí",
      "item_25": "Sí",
      "item_26": "Sí",
      "item_27": "Sí",
      "item_28": "No",
      "item_29": "Sí",
      "item_30": "No",
      "item_31": "Sí",
      "item_32": "Sí",
      "item_33": "Sí",
      "item_34": "Sí",
      "item_35": "Sí",
      "item_36": "Sí",
      "item_37": "Sí",
      "item_38": "Sí",
      "item_39a": "Sí",
      "item_39b": "Sí",
      "item_40": "Sí",
      "item_41": "No",
      "item_42": "No"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 30,
      "no": 9,
      "noCorresponde": 3,
      "sinMarcar": 0,
      "aplicables": 39,
      "porcentajeCumplimiento": 76.9
    }
  },
  {
    "id": "9910008",
    "codigoLocal": "990008",
    "codigoModular": "9910008",
    "nombre": "LUZ DEL NORTE",
    "nombreCorto": "Luz del Norte",
    "fechaVisita": "13/10/2026",
    "ugel": "San Aurelio",
    "rei": "5",
    "horaVisita": "18:30",
    "director": {
      "nombres": "DARÍO INÉS QUEBRADA FARO",
      "condicion": "ENCARGADO",
      "dni": "99000182",
      "celular": "900000207",
      "correo": "ceba8@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 6,
      "avanzado": 8,
      "total": 14
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 41,
        "asistentes": 31
      },
      "avanzado": {
        "matriculados": 299,
        "asistentes": 280
      },
      "total": {
        "matriculados": 340,
        "asistentes": 311,
        "porcentajeAsistencia": 91.47
      }
    },
    "monitor": {
      "nombres": "LAURA SOFÍA MEDINA PRADO",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "Sí",
      "item_04": "Sí",
      "item_05": "Sí",
      "item_06": "Sí",
      "item_07": "Sí",
      "item_08": "Sí",
      "item_09": "Sí",
      "item_10a": "Sí",
      "item_10b": "Sí",
      "item_11": "Sí",
      "item_12": "Sí",
      "item_13": "No",
      "item_14": "Sí",
      "item_15": "Sí",
      "item_16": "No corresponde",
      "item_17": "No",
      "item_18": "Sí",
      "item_19": "Sí",
      "item_20": "Sí",
      "item_21": "Sí",
      "item_22": "Sí",
      "item_23": "No",
      "item_24": "Sí",
      "item_25": "No",
      "item_26": "No",
      "item_27": "Sí",
      "item_28": "No corresponde",
      "item_29": "Sí",
      "item_30": "No",
      "item_31": "Sí",
      "item_32": "Sí",
      "item_33": "Sí",
      "item_34": "Sí",
      "item_35": "Sí",
      "item_36": "Sí",
      "item_37": "No",
      "item_38": "No corresponde",
      "item_39a": "No",
      "item_39b": "Sí",
      "item_40": "Sí",
      "item_41": "Sí",
      "item_42": "Sí"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 31,
      "no": 8,
      "noCorresponde": 3,
      "sinMarcar": 0,
      "aplicables": 39,
      "porcentajeCumplimiento": 79.5
    }
  },
  {
    "id": "9910009",
    "codigoLocal": "990009",
    "codigoModular": "9910009",
    "nombre": "PUENTES DEL FUTURO",
    "nombreCorto": "Puentes del Futuro",
    "fechaVisita": "10/10/2026",
    "ugel": "San Aurelio",
    "rei": "5",
    "horaVisita": "18:30",
    "director": {
      "nombres": "LEANDRO XIMENA RIBERA BOSQUE",
      "condicion": "ENCARGADO",
      "dni": "99000183",
      "celular": "900000208",
      "correo": "ceba9@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 5,
      "avanzado": 8,
      "total": 13
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 47,
        "asistentes": 38
      },
      "avanzado": {
        "matriculados": 193,
        "asistentes": 147
      },
      "total": {
        "matriculados": 240,
        "asistentes": 185,
        "porcentajeAsistencia": 77.08
      }
    },
    "monitor": {
      "nombres": "ELENA CAMPOS REY",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "Sí",
      "item_04": "Sí",
      "item_05": "Sí",
      "item_06": "Sí",
      "item_07": "No",
      "item_08": "Sí",
      "item_09": "No",
      "item_10a": "Sí",
      "item_10b": "Sí",
      "item_11": "Sí",
      "item_12": "Sí",
      "item_13": "Sí",
      "item_14": "No corresponde",
      "item_15": "No corresponde",
      "item_16": "Sí",
      "item_17": "Sí",
      "item_18": "No",
      "item_19": "Sí",
      "item_20": "Sí",
      "item_21": "Sí",
      "item_22": "Sí",
      "item_23": "Sí",
      "item_24": "Sí",
      "item_25": "Sí",
      "item_26": "Sí",
      "item_27": "Sí",
      "item_28": "Sí",
      "item_29": "No",
      "item_30": "Sí",
      "item_31": "Sí",
      "item_32": "Sí",
      "item_33": "Sí",
      "item_34": "Sí",
      "item_35": "Sí",
      "item_36": "Sí",
      "item_37": "No",
      "item_38": "No corresponde",
      "item_39a": "No",
      "item_39b": "Sí",
      "item_40": "Sí",
      "item_41": "No",
      "item_42": "No"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 31,
      "no": 8,
      "noCorresponde": 3,
      "sinMarcar": 0,
      "aplicables": 39,
      "porcentajeCumplimiento": 79.5
    }
  },
  {
    "id": "9910010",
    "codigoLocal": "990010",
    "codigoModular": "9910010",
    "nombre": "MIRADOR DEL SUR",
    "nombreCorto": "Mirador del Sur",
    "fechaVisita": "08/10/2026",
    "ugel": "San Aurelio",
    "rei": "2",
    "horaVisita": "18:30",
    "director": {
      "nombres": "CAMILA SAÚL ZAFIRO PRADERA",
      "condicion": "ENCARGADO",
      "dni": "99000184",
      "celular": "900000209",
      "correo": "ceba10@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 4,
      "avanzado": 7,
      "total": 11
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 53,
        "asistentes": 48
      },
      "avanzado": {
        "matriculados": 196,
        "asistentes": 168
      },
      "total": {
        "matriculados": 249,
        "asistentes": 216,
        "porcentajeAsistencia": 86.75
      }
    },
    "monitor": {
      "nombres": "IRENE LUCÍA VEGA MOLINA",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "Sí",
      "item_04": "Sí",
      "item_05": "Sí",
      "item_06": "No",
      "item_07": "Sí",
      "item_08": "Sí",
      "item_09": "Sí",
      "item_10a": "Sí",
      "item_10b": "Sí",
      "item_11": "No",
      "item_12": "No",
      "item_13": "No",
      "item_14": "Sí",
      "item_15": "Sí",
      "item_16": "No",
      "item_17": "No",
      "item_18": "Sí",
      "item_19": "Sí",
      "item_20": "Sí",
      "item_21": "Sí",
      "item_22": "Sí",
      "item_23": "Sí",
      "item_24": "Sí",
      "item_25": "No",
      "item_26": "Sí",
      "item_27": "Sí",
      "item_28": "Sí",
      "item_29": "Sí",
      "item_30": "No",
      "item_31": "Sí",
      "item_32": "No",
      "item_33": "Sí",
      "item_34": "Sí",
      "item_35": "Sí",
      "item_36": "Sí",
      "item_37": "Sí",
      "item_38": "Sí",
      "item_39a": "Sí",
      "item_39b": "Sí",
      "item_40": "No",
      "item_41": "No",
      "item_42": "Sí"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 31,
      "no": 11,
      "noCorresponde": 0,
      "sinMarcar": 0,
      "aplicables": 42,
      "porcentajeCumplimiento": 73.8
    }
  },
  {
    "id": "9910011",
    "codigoLocal": "990011",
    "codigoModular": "9910011",
    "nombre": "BOSQUE CLARO",
    "nombreCorto": "Bosque Claro",
    "fechaVisita": "12/10/2026",
    "ugel": "San Aurelio",
    "rei": "2",
    "horaVisita": "18:30",
    "director": {
      "nombres": "BRUNO VERA HUERTA OLMO",
      "condicion": "ENCARGADO",
      "dni": "99000185",
      "celular": "900000210",
      "correo": "ceba11@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 6,
      "avanzado": 9,
      "total": 15
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 32,
        "asistentes": 29
      },
      "avanzado": {
        "matriculados": 215,
        "asistentes": 187
      },
      "total": {
        "matriculados": 247,
        "asistentes": 216,
        "porcentajeAsistencia": 87.45
      }
    },
    "monitor": {
      "nombres": "ELENA CAMPOS REY",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "No corresponde",
      "item_04": "Sí",
      "item_05": "Sí",
      "item_06": "Sí",
      "item_07": "Sí",
      "item_08": "No corresponde",
      "item_09": "Sí",
      "item_10a": "Sí",
      "item_10b": "No",
      "item_11": "No",
      "item_12": "No",
      "item_13": "Sí",
      "item_14": "No",
      "item_15": "Sí",
      "item_16": "Sí",
      "item_17": "Sí",
      "item_18": "Sí",
      "item_19": "Sí",
      "item_20": "Sí",
      "item_21": "No",
      "item_22": "Sí",
      "item_23": "Sí",
      "item_24": "Sí",
      "item_25": "Sí",
      "item_26": "Sí",
      "item_27": "Sí",
      "item_28": "Sí",
      "item_29": "Sí",
      "item_30": "Sí",
      "item_31": "Sí",
      "item_32": "Sí",
      "item_33": "No",
      "item_34": "Sí",
      "item_35": "Sí",
      "item_36": "Sí",
      "item_37": "Sí",
      "item_38": "Sí",
      "item_39a": "Sí",
      "item_39b": "No",
      "item_40": "No",
      "item_41": "No",
      "item_42": "Sí"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 31,
      "no": 9,
      "noCorresponde": 2,
      "sinMarcar": 0,
      "aplicables": 40,
      "porcentajeCumplimiento": 77.5
    }
  },
  {
    "id": "9910012",
    "codigoLocal": "990012",
    "codigoModular": "9910012",
    "nombre": "RUMBO ABIERTO",
    "nombreCorto": "Rumbo Abierto",
    "fechaVisita": "06/10/2026",
    "ugel": "San Aurelio",
    "rei": "4",
    "horaVisita": "18:30",
    "director": {
      "nombres": "HUGO TAMARA ALBA HUERTA",
      "condicion": "DESIGNADA",
      "dni": "99000186",
      "celular": "900000211",
      "correo": "ceba12@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 4,
      "avanzado": 6,
      "total": 10
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 44,
        "asistentes": 40
      },
      "avanzado": {
        "matriculados": 250,
        "asistentes": 243
      },
      "total": {
        "matriculados": 294,
        "asistentes": 283,
        "porcentajeAsistencia": 96.26
      }
    },
    "monitor": {
      "nombres": "ELENA CAMPOS REY",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "No",
      "item_04": "Sí",
      "item_05": "Sí",
      "item_06": "No",
      "item_07": "Sí",
      "item_08": "Sí",
      "item_09": "No",
      "item_10a": "Sí",
      "item_10b": "Sí",
      "item_11": "Sí",
      "item_12": "Sí",
      "item_13": "Sí",
      "item_14": "Sí",
      "item_15": "Sí",
      "item_16": "Sí",
      "item_17": "Sí",
      "item_18": "Sí",
      "item_19": "Sí",
      "item_20": "Sí",
      "item_21": "Sí",
      "item_22": "No",
      "item_23": "Sí",
      "item_24": "Sí",
      "item_25": "Sí",
      "item_26": "No",
      "item_27": "Sí",
      "item_28": "No",
      "item_29": "No",
      "item_30": "No",
      "item_31": "Sí",
      "item_32": "Sí",
      "item_33": "Sí",
      "item_34": "No corresponde",
      "item_35": "No",
      "item_36": "No",
      "item_37": "No corresponde",
      "item_38": "Sí",
      "item_39a": "Sí",
      "item_39b": "Sí",
      "item_40": "No",
      "item_41": "Sí",
      "item_42": "Sí"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 29,
      "no": 11,
      "noCorresponde": 2,
      "sinMarcar": 0,
      "aplicables": 40,
      "porcentajeCumplimiento": 72.5
    }
  },
  {
    "id": "9910013",
    "codigoLocal": "990013",
    "codigoModular": "9910013",
    "nombre": "TIERRA FÉRTIL",
    "nombreCorto": "Tierra Fértil",
    "fechaVisita": "14/10/2026",
    "ugel": "San Aurelio",
    "rei": "6",
    "horaVisita": "18:30",
    "director": {
      "nombres": "PABLO RENATA FARO GIRASOL",
      "condicion": "DESIGNADA",
      "dni": "99000187",
      "celular": "900000212",
      "correo": "ceba13@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 2,
      "avanzado": 14,
      "total": 16
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 40,
        "asistentes": 37
      },
      "avanzado": {
        "matriculados": 286,
        "asistentes": 274
      },
      "total": {
        "matriculados": 326,
        "asistentes": 311,
        "porcentajeAsistencia": 95.4
      }
    },
    "monitor": {
      "nombres": "LAURA SOFÍA MEDINA PRADO",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "Sí",
      "item_04": "No",
      "item_05": "Sí",
      "item_06": "Sí",
      "item_07": "Sí",
      "item_08": "Sí",
      "item_09": "Sí",
      "item_10a": "Sí",
      "item_10b": "No",
      "item_11": "Sí",
      "item_12": "No corresponde",
      "item_13": "Sí",
      "item_14": "No",
      "item_15": "Sí",
      "item_16": "No corresponde",
      "item_17": "Sí",
      "item_18": "Sí",
      "item_19": "No",
      "item_20": "No",
      "item_21": "Sí",
      "item_22": "Sí",
      "item_23": "Sí",
      "item_24": "No",
      "item_25": "Sí",
      "item_26": "No",
      "item_27": "No",
      "item_28": "Sí",
      "item_29": "Sí",
      "item_30": "Sí",
      "item_31": "No corresponde",
      "item_32": "No",
      "item_33": "No corresponde",
      "item_34": "Sí",
      "item_35": "Sí",
      "item_36": "Sí",
      "item_37": "Sí",
      "item_38": "Sí",
      "item_39a": "Sí",
      "item_39b": "Sí",
      "item_40": "Sí",
      "item_41": "Sí",
      "item_42": "Sí"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 29,
      "no": 9,
      "noCorresponde": 4,
      "sinMarcar": 0,
      "aplicables": 38,
      "porcentajeCumplimiento": 76.3
    }
  },
  {
    "id": "9910014",
    "codigoLocal": "990014",
    "codigoModular": "9910014",
    "nombre": "MAR DE LETRAS",
    "nombreCorto": "Mar de Letras",
    "fechaVisita": "05/10/2026",
    "ugel": "San Aurelio",
    "rei": "2",
    "horaVisita": "18:30",
    "director": {
      "nombres": "HUGO XIMENA FARO GIRASOL",
      "condicion": "DESIGNADA",
      "dni": "99000188",
      "celular": "900000213",
      "correo": "ceba14@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 4,
      "avanzado": 9,
      "total": 13
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 57,
        "asistentes": 47
      },
      "avanzado": {
        "matriculados": 213,
        "asistentes": 181
      },
      "total": {
        "matriculados": 270,
        "asistentes": 228,
        "porcentajeAsistencia": 84.44
      }
    },
    "monitor": {
      "nombres": "ELENA CAMPOS REY",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "Sí",
      "item_04": "Sí",
      "item_05": "Sí",
      "item_06": "Sí",
      "item_07": "No",
      "item_08": "Sí",
      "item_09": "Sí",
      "item_10a": "Sí",
      "item_10b": "Sí",
      "item_11": "No",
      "item_12": "No corresponde",
      "item_13": "No",
      "item_14": "Sí",
      "item_15": "Sí",
      "item_16": "Sí",
      "item_17": "Sí",
      "item_18": "Sí",
      "item_19": "No",
      "item_20": "Sí",
      "item_21": "Sí",
      "item_22": "Sí",
      "item_23": "Sí",
      "item_24": "No",
      "item_25": "Sí",
      "item_26": "No corresponde",
      "item_27": "Sí",
      "item_28": "Sí",
      "item_29": "Sí",
      "item_30": "Sí",
      "item_31": "Sí",
      "item_32": "Sí",
      "item_33": "No corresponde",
      "item_34": "Sí",
      "item_35": "Sí",
      "item_36": "Sí",
      "item_37": "Sí",
      "item_38": "Sí",
      "item_39a": "Sí",
      "item_39b": "Sí",
      "item_40": "Sí",
      "item_41": "No",
      "item_42": "Sí"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 33,
      "no": 6,
      "noCorresponde": 3,
      "sinMarcar": 0,
      "aplicables": 39,
      "porcentajeCumplimiento": 84.6
    }
  },
  {
    "id": "9910015",
    "codigoLocal": "990015",
    "codigoModular": "9910015",
    "nombre": "CIELO ANDINO",
    "nombreCorto": "Cielo Andino",
    "fechaVisita": "13/10/2026",
    "ugel": "San Aurelio",
    "rei": "1",
    "horaVisita": "18:30",
    "director": {
      "nombres": "YAGO BRUNO HUERTA VALLE",
      "condicion": "DESIGNADA",
      "dni": "99000189",
      "celular": "900000214",
      "correo": "ceba15@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 3,
      "avanzado": 6,
      "total": 9
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 58,
        "asistentes": 55
      },
      "avanzado": {
        "matriculados": 193,
        "asistentes": 186
      },
      "total": {
        "matriculados": 251,
        "asistentes": 241,
        "porcentajeAsistencia": 96.02
      }
    },
    "monitor": {
      "nombres": "LAURA SOFÍA MEDINA PRADO",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "Sí",
      "item_04": "Sí",
      "item_05": "Sí",
      "item_06": "Sí",
      "item_07": "Sí",
      "item_08": "No corresponde",
      "item_09": "No",
      "item_10a": "Sí",
      "item_10b": "Sí",
      "item_11": "No",
      "item_12": "No corresponde",
      "item_13": "No corresponde",
      "item_14": "Sí",
      "item_15": "No",
      "item_16": "Sí",
      "item_17": "No",
      "item_18": "Sí",
      "item_19": "No",
      "item_20": "Sí",
      "item_21": "Sí",
      "item_22": "No",
      "item_23": "Sí",
      "item_24": "Sí",
      "item_25": "Sí",
      "item_26": "Sí",
      "item_27": "Sí",
      "item_28": "Sí",
      "item_29": "Sí",
      "item_30": "Sí",
      "item_31": "Sí",
      "item_32": "Sí",
      "item_33": "No",
      "item_34": "Sí",
      "item_35": "Sí",
      "item_36": "Sí",
      "item_37": "Sí",
      "item_38": "No",
      "item_39a": "No",
      "item_39b": "Sí",
      "item_40": "Sí",
      "item_41": "Sí",
      "item_42": "Sí"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 30,
      "no": 9,
      "noCorresponde": 3,
      "sinMarcar": 0,
      "aplicables": 39,
      "porcentajeCumplimiento": 76.9
    }
  },
  {
    "id": "9910016",
    "codigoLocal": "990016",
    "codigoModular": "9910016",
    "nombre": "VENTANA AL MUNDO",
    "nombreCorto": "Ventana al Mundo",
    "fechaVisita": "07/10/2026",
    "ugel": "San Aurelio",
    "rei": "5",
    "horaVisita": "18:30",
    "director": {
      "nombres": "MARA OLGA MAREA NOGAL",
      "condicion": "ENCARGADO",
      "dni": "99000190",
      "celular": "900000215",
      "correo": "ceba16@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 5,
      "avanzado": 7,
      "total": 12
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 55,
        "asistentes": 47
      },
      "avanzado": {
        "matriculados": 159,
        "asistentes": 146
      },
      "total": {
        "matriculados": 214,
        "asistentes": 193,
        "porcentajeAsistencia": 90.19
      }
    },
    "monitor": {
      "nombres": "LAURA SOFÍA MEDINA PRADO",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "Sí",
      "item_04": "Sí",
      "item_05": "No corresponde",
      "item_06": "Sí",
      "item_07": "Sí",
      "item_08": "Sí",
      "item_09": "Sí",
      "item_10a": "Sí",
      "item_10b": "No",
      "item_11": "Sí",
      "item_12": "Sí",
      "item_13": "Sí",
      "item_14": "Sí",
      "item_15": "Sí",
      "item_16": "No corresponde",
      "item_17": "No",
      "item_18": "Sí",
      "item_19": "Sí",
      "item_20": "Sí",
      "item_21": "No",
      "item_22": "Sí",
      "item_23": "Sí",
      "item_24": "Sí",
      "item_25": "Sí",
      "item_26": "Sí",
      "item_27": "No",
      "item_28": "No",
      "item_29": "Sí",
      "item_30": "Sí",
      "item_31": "Sí",
      "item_32": "Sí",
      "item_33": "Sí",
      "item_34": "Sí",
      "item_35": "No",
      "item_36": "Sí",
      "item_37": "Sí",
      "item_38": "Sí",
      "item_39a": "Sí",
      "item_39b": "Sí",
      "item_40": "Sí",
      "item_41": "No",
      "item_42": "Sí"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 33,
      "no": 7,
      "noCorresponde": 2,
      "sinMarcar": 0,
      "aplicables": 40,
      "porcentajeCumplimiento": 82.5
    }
  },
  {
    "id": "9910017",
    "codigoLocal": "990017",
    "codigoModular": "9910017",
    "nombre": "ALBA NUEVA",
    "nombreCorto": "Alba Nueva",
    "fechaVisita": "10/10/2026",
    "ugel": "San Aurelio",
    "rei": "3",
    "horaVisita": "18:30",
    "director": {
      "nombres": "ZOE FABIÁN BOSQUE LAGUNA",
      "condicion": "ENCARGADO",
      "dni": "99000191",
      "celular": "900000216",
      "correo": "ceba17@ugel-sanaurelio.example"
    },
    "secciones": {
      "inicialIntermedio": 3,
      "avanzado": 13,
      "total": 16
    },
    "alumnos": {
      "inicialIntermedio": {
        "matriculados": 29,
        "asistentes": 22
      },
      "avanzado": {
        "matriculados": 209,
        "asistentes": 183
      },
      "total": {
        "matriculados": 238,
        "asistentes": 205,
        "porcentajeAsistencia": 86.13
      }
    },
    "monitor": {
      "nombres": "IRENE LUCÍA VEGA MOLINA",
      "cargo": "Especialista AGEBATP / UGEL San Aurelio"
    },
    "respuestas": {
      "item_03": "Sí",
      "item_04": "Sí",
      "item_05": "No",
      "item_06": "Sí",
      "item_07": "No",
      "item_08": "Sí",
      "item_09": "Sí",
      "item_10a": "No",
      "item_10b": "Sí",
      "item_11": "Sí",
      "item_12": "Sí",
      "item_13": "Sí",
      "item_14": "Sí",
      "item_15": "Sí",
      "item_16": "Sí",
      "item_17": "No",
      "item_18": "Sí",
      "item_19": "No",
      "item_20": "Sí",
      "item_21": "No",
      "item_22": "Sí",
      "item_23": "Sí",
      "item_24": "Sí",
      "item_25": "Sí",
      "item_26": "No",
      "item_27": "Sí",
      "item_28": "No",
      "item_29": "Sí",
      "item_30": "Sí",
      "item_31": "Sí",
      "item_32": "Sí",
      "item_33": "No corresponde",
      "item_34": "No corresponde",
      "item_35": "Sí",
      "item_36": "No",
      "item_37": "Sí",
      "item_38": "Sí",
      "item_39a": "No corresponde",
      "item_39b": "Sí",
      "item_40": "Sí",
      "item_41": "Sí",
      "item_42": "Sí"
    },
    "estadisticas": {
      "totalPreguntas": 42,
      "si": 30,
      "no": 9,
      "noCorresponde": 3,
      "sinMarcar": 0,
      "aplicables": 39,
      "porcentajeCumplimiento": 76.9
    }
  }
];

export const METRICAS_CONSOLIDADAS_2026 = {
  "totalCebas": 17,
  "totalSeccionesInicialIntermedio": 69,
  "totalSeccionesAvanzado": 148,
  "totalSecciones": 217,
  "totalMatriculadosInicialIntermedio": 789,
  "totalAsistentesInicialIntermedio": 688,
  "totalMatriculadosAvanzado": 3548,
  "totalAsistentesAvanzado": 3092,
  "totalMatriculados": 4337,
  "totalAsistentes": 3780,
  "porcentajeAsistenciaGlobal": 87.16,
  "totalRespuestasSi": 526,
  "totalRespuestasNo": 152,
  "totalRespuestasNoCorresponde": 36,
  "totalRespuestasAplicables": 678,
  "porcentajeCumplimientoGlobal": 77.6
};

export const RESUMEN_DIMENSIONES_2026 = [
  {
    "id": "dim_a",
    "letra": "A",
    "nombre": "Conformación de la Comisión de Racionalización",
    "cge": "CGE 3",
    "totalItems": 1,
    "si": 14,
    "no": 2,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 87.5
  },
  {
    "id": "dim_b",
    "letra": "B",
    "nombre": "Planificación Curricular y Textos EBA",
    "cge": "CGE 1",
    "totalItems": 1,
    "si": 13,
    "no": 3,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 81.3
  },
  {
    "id": "dim_c",
    "letra": "C",
    "nombre": "Trabajo Colegiado y Comunidades Profesionales",
    "cge": "CGE 1",
    "totalItems": 1,
    "si": 15,
    "no": 1,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 93.8
  },
  {
    "id": "dim_d",
    "letra": "D",
    "nombre": "Uso y Conservación de Materiales Educativos",
    "cge": "CGE 3",
    "totalItems": 1,
    "si": 12,
    "no": 5,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 70.6
  },
  {
    "id": "dim_e",
    "letra": "E",
    "nombre": "Gestión Escolar y Comisiones (CGE 1 y CGE 2)",
    "cge": "CGE 2",
    "totalItems": 6,
    "si": 74,
    "no": 23,
    "noCorresponde": 5,
    "aplicables": 97,
    "porcentajeCumplimiento": 76.3
  },
  {
    "id": "dim_f",
    "letra": "F",
    "nombre": "CGE 3 - Gestión de Condiciones Operativas y Seguridad",
    "cge": "CGE 3",
    "totalItems": 6,
    "si": 68,
    "no": 24,
    "noCorresponde": 10,
    "aplicables": 92,
    "porcentajeCumplimiento": 73.9
  },
  {
    "id": "dim_g",
    "letra": "G",
    "nombre": "Infraestructura y Espacios Educativos",
    "cge": "CGE 3",
    "totalItems": 7,
    "si": 93,
    "no": 26,
    "noCorresponde": 0,
    "aplicables": 119,
    "porcentajeCumplimiento": 78.2
  },
  {
    "id": "dim_h",
    "letra": "H",
    "nombre": "Espacios Institucionales y Bienes Inmuebles",
    "cge": "CGE 3",
    "totalItems": 3,
    "si": 39,
    "no": 10,
    "noCorresponde": 2,
    "aplicables": 49,
    "porcentajeCumplimiento": 79.6
  },
  {
    "id": "dim_i",
    "letra": "I",
    "nombre": "Servicios Complementarios (Quiosco Escolar)",
    "cge": "CGE 3",
    "totalItems": 1,
    "si": 11,
    "no": 5,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 68.8
  },
  {
    "id": "dim_j",
    "letra": "J",
    "nombre": "Inclusión y Accesibilidad",
    "cge": "CGE 3",
    "totalItems": 1,
    "si": 12,
    "no": 4,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 75
  },
  {
    "id": "dim_k",
    "letra": "K",
    "nombre": "CGE 5 - Gestión de la Convivencia Escolar",
    "cge": "CGE 5",
    "totalItems": 4,
    "si": 49,
    "no": 14,
    "noCorresponde": 5,
    "aplicables": 63,
    "porcentajeCumplimiento": 77.8
  },
  {
    "id": "dim_l",
    "letra": "L",
    "nombre": "Gestión Patrimonial",
    "cge": "CGE 3",
    "totalItems": 2,
    "si": 29,
    "no": 3,
    "noCorresponde": 2,
    "aplicables": 32,
    "porcentajeCumplimiento": 90.6
  },
  {
    "id": "dim_m",
    "letra": "M",
    "nombre": "Gestión de Recursos Propios y Actividades Productivas",
    "cge": "CGE 3",
    "totalItems": 4,
    "si": 45,
    "no": 16,
    "noCorresponde": 7,
    "aplicables": 61,
    "porcentajeCumplimiento": 73.8
  },
  {
    "id": "dim_n",
    "letra": "N",
    "nombre": "Asistencia y Permanencia del Personal",
    "cge": "CGE 3",
    "totalItems": 2,
    "si": 28,
    "no": 6,
    "noCorresponde": 0,
    "aplicables": 34,
    "porcentajeCumplimiento": 82.4
  },
  {
    "id": "dim_o",
    "letra": "O",
    "nombre": "Administración de Personal y Legajos",
    "cge": "CGE 3",
    "totalItems": 2,
    "si": 24,
    "no": 10,
    "noCorresponde": 0,
    "aplicables": 34,
    "porcentajeCumplimiento": 70.6
  }
];

export const RANKING_ITEMS_CRITICOS_2026 = [
  {
    "id": "item_17",
    "numero": "17",
    "dimension": "F. CGE 3 - Gestión de Condiciones Operativas y Seguridad",
    "texto": "¿El CEBA cuenta con el Informe Técnico de Inspección de Seguridad en Edificaciones (ITSE) o reporte de la Municipalidad del año 2026?",
    "si": 10,
    "no": 7,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 58.8
  },
  {
    "id": "item_41",
    "numero": "41",
    "dimension": "O. Administración de Personal y Legajos",
    "texto": "¿El CEBA mantiene actualizada la base de datos con los legajos personales y datos de contacto de todo el personal?",
    "si": 10,
    "no": 7,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 58.8
  },
  {
    "id": "item_39a",
    "numero": "39a",
    "dimension": "M. Gestión de Recursos Propios y Actividades Productivas",
    "texto": "¿El CEBA cuenta con el Libro Caja y Bancos al día con rendición de cuentas trimestral ante el CONEI y la UGEL San Aurelio?",
    "si": 9,
    "no": 6,
    "noCorresponde": 2,
    "aplicables": 15,
    "porcentajeCumplimiento": 60
  },
  {
    "id": "item_13",
    "numero": "13",
    "dimension": "F. CGE 3 - Gestión de Condiciones Operativas y Seguridad",
    "texto": "¿El CEBA cuenta con el Plan de Gestión del Riesgo de Desastres aprobado mediante RD?",
    "si": 11,
    "no": 5,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 68.8
  },
  {
    "id": "item_07",
    "numero": "7",
    "dimension": "E. Gestión Escolar y Comisiones (CGE 1 y CGE 2)",
    "texto": "¿El CEBA tiene conformado y reconocido el Consejo Educativo Institucional (CONEI) mediante Resolución Directoral con vigencia?",
    "si": 11,
    "no": 5,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 68.8
  },
  {
    "id": "item_28",
    "numero": "28",
    "dimension": "I. Servicios Complementarios (Quiosco Escolar)",
    "texto": "¿El quiosco, cafetería o comedor escolar se encuentra operativo y cumple con los estándares de Quiosco Escolar Saludable?",
    "si": 11,
    "no": 5,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 68.8
  },
  {
    "id": "item_19",
    "numero": "19",
    "dimension": "G. Infraestructura y Espacios Educativos",
    "texto": "¿Las estructuras de aulas y ambientes (muros, techos, columnas, vigas) se encuentran sin fisuras ni riesgo de colapso?",
    "si": 12,
    "no": 5,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 70.6
  },
  {
    "id": "item_10b",
    "numero": "10b",
    "dimension": "E. Gestión Escolar y Comisiones (CGE 1 y CGE 2)",
    "texto": "¿El CEBA cuenta con las Nóminas Oficiales y nóminas adicionales de matrícula registradas en el SIAGIE (Ciclo Avanzado)?",
    "si": 12,
    "no": 5,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 70.6
  },
  {
    "id": "item_30",
    "numero": "30",
    "dimension": "K. CGE 5 - Gestión de la Convivencia Escolar",
    "texto": "¿El Reglamento Interno contiene las Normas de Convivencia Escolar actualizadas y difundidas?",
    "si": 12,
    "no": 5,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 70.6
  },
  {
    "id": "item_06",
    "numero": "6",
    "dimension": "D. Uso y Conservación de Materiales Educativos",
    "texto": "¿El CEBA cuenta con un plan de uso y conservación de textos escolares de EBA distribuidos por el MINEDU?",
    "si": 12,
    "no": 5,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 70.6
  },
  {
    "id": "item_11",
    "numero": "11",
    "dimension": "E. Gestión Escolar y Comisiones (CGE 1 y CGE 2)",
    "texto": "¿El CEBA cuenta con el Libro de Reclamaciones físico o virtual y su aviso visible para la comunidad educativa?",
    "si": 12,
    "no": 5,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 70.6
  },
  {
    "id": "item_12",
    "numero": "12",
    "dimension": "F. CGE 3 - Gestión de Condiciones Operativas y Seguridad",
    "texto": "¿El local escolar presenta condiciones que ponen en riesgo la seguridad física de los estudiantes y el personal?",
    "si": 10,
    "no": 4,
    "noCorresponde": 3,
    "aplicables": 14,
    "porcentajeCumplimiento": 71.4
  },
  {
    "id": "item_26",
    "numero": "26",
    "dimension": "H. Espacios Institucionales y Bienes Inmuebles",
    "texto": "¿El CEBA cuenta con espacios o ambientes en litigio o situación judicial informados a la UGEL San Aurelio?",
    "si": 11,
    "no": 4,
    "noCorresponde": 2,
    "aplicables": 15,
    "porcentajeCumplimiento": 73.3
  },
  {
    "id": "item_36",
    "numero": "36",
    "dimension": "M. Gestión de Recursos Propios y Actividades Productivas",
    "texto": "¿El CEBA cuenta con contratos de concesión o cesión en uso de espacios aprobados y visados por la UGEL San Aurelio?",
    "si": 12,
    "no": 4,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 75
  },
  {
    "id": "item_09",
    "numero": "9",
    "dimension": "E. Gestión Escolar y Comisiones (CGE 1 y CGE 2)",
    "texto": "¿El CEBA cuenta con los Instrumentos de Gestión Escolar aprobados mediante Resolución Directoral (PEI, PCI, PAT, RI)?",
    "si": 12,
    "no": 4,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 75
  },
  {
    "id": "item_15",
    "numero": "15",
    "dimension": "F. CGE 3 - Gestión de Condiciones Operativas y Seguridad",
    "texto": "¿El CEBA ha ejecutado los Simulacros Nacionales Escolares programados por el MINEDU con reporte en la plataforma?",
    "si": 12,
    "no": 4,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 75
  },
  {
    "id": "item_29",
    "numero": "29",
    "dimension": "J. Inclusión y Accesibilidad",
    "texto": "¿El local escolar cuenta con rampas y condiciones de accesibilidad para personas con discapacidad o movilidad reducida?",
    "si": 12,
    "no": 4,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 75
  },
  {
    "id": "item_18",
    "numero": "18",
    "dimension": "G. Infraestructura y Espacios Educativos",
    "texto": "¿El local escolar cuenta con cerco perimétrico en buen estado de conservación que garantice la seguridad?",
    "si": 13,
    "no": 4,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 76.5
  },
  {
    "id": "item_32",
    "numero": "32",
    "dimension": "K. CGE 5 - Gestión de la Convivencia Escolar",
    "texto": "¿El CEBA aplica medidas correctivas formativas basadas en el respeto y la disciplina positiva sin violencia?",
    "si": 13,
    "no": 4,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 76.5
  },
  {
    "id": "item_40",
    "numero": "40",
    "dimension": "N. Asistencia y Permanencia del Personal",
    "texto": "¿El CEBA cuenta con el Rol de Vacaciones del personal docente y administrativo aprobado mediante RD y remitido a la UGEL San Aurelio?",
    "si": 13,
    "no": 4,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 76.5
  },
  {
    "id": "item_24",
    "numero": "24",
    "dimension": "G. Infraestructura y Espacios Educativos",
    "texto": "¿El CEBA cuenta con mobiliario escolar suficiente, ergonómico y en buen estado de conservación?",
    "si": 13,
    "no": 4,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 76.5
  },
  {
    "id": "item_21",
    "numero": "21",
    "dimension": "G. Infraestructura y Espacios Educativos",
    "texto": "¿Las aulas y ambientes presentan protección contra lluvias y filtraciones de agua en techos?",
    "si": 13,
    "no": 4,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 76.5
  },
  {
    "id": "item_22",
    "numero": "22",
    "dimension": "G. Infraestructura y Espacios Educativos",
    "texto": "¿El CEBA cuenta con servicios básicos operativos (energía eléctrica, agua potable y desagüe)?",
    "si": 13,
    "no": 4,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 76.5
  },
  {
    "id": "item_33",
    "numero": "33",
    "dimension": "K. CGE 5 - Gestión de la Convivencia Escolar",
    "texto": "¿El CEBA cuenta con el Libro de Registro de Incidencias y el reporte oportuno de casos en el portal SíseVe?",
    "si": 10,
    "no": 3,
    "noCorresponde": 4,
    "aplicables": 13,
    "porcentajeCumplimiento": 76.9
  },
  {
    "id": "item_38",
    "numero": "38",
    "dimension": "M. Gestión de Recursos Propios y Actividades Productivas",
    "texto": "¿Se aplican y cobran las penalidades correspondientes en caso de incumplimiento de contratos de concesión?",
    "si": 11,
    "no": 3,
    "noCorresponde": 3,
    "aplicables": 14,
    "porcentajeCumplimiento": 78.6
  },
  {
    "id": "item_37",
    "numero": "37",
    "dimension": "M. Gestión de Recursos Propios y Actividades Productivas",
    "texto": "¿El CEBA cuenta con número de RUC institucional activo y cumple con las declaraciones tributarias ante SUNAT?",
    "si": 13,
    "no": 3,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 81.3
  },
  {
    "id": "item_04",
    "numero": "4",
    "dimension": "B. Planificación Curricular y Textos EBA",
    "texto": "¿El CEBA cuenta con la planificación curricular y el uso del texto de EBA se encuentra contextualizado y orientado al logro del propósito de la sesión de aprendizaje?",
    "si": 13,
    "no": 3,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 81.3
  },
  {
    "id": "item_25",
    "numero": "25",
    "dimension": "H. Espacios Institucionales y Bienes Inmuebles",
    "texto": "¿El local escolar cuenta con espacios arrendados a terceros con copia del contrato remitido a la UGEL San Aurelio?",
    "si": 14,
    "no": 3,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 82.4
  },
  {
    "id": "item_35",
    "numero": "35",
    "dimension": "L. Gestión Patrimonial",
    "texto": "¿El CEBA ha solicitado y gestionado la baja de textos escolares y material bibliográfico en desuso o deteriorado?",
    "si": 14,
    "no": 3,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 82.4
  },
  {
    "id": "item_42",
    "numero": "42",
    "dimension": "O. Administración de Personal y Legajos",
    "texto": "¿El CEBA cuenta con el Kardex de control de licencias, permisos y justificaciones debidamente documentado?",
    "si": 14,
    "no": 3,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 82.4
  },
  {
    "id": "item_20",
    "numero": "20",
    "dimension": "G. Infraestructura y Espacios Educativos",
    "texto": "¿El CEBA cuenta con almacén o ambiente adecuado para insumos y materiales educativos (Ciencia y Tecnología)?",
    "si": 14,
    "no": 3,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 82.4
  },
  {
    "id": "item_27",
    "numero": "27",
    "dimension": "H. Espacios Institucionales y Bienes Inmuebles",
    "texto": "¿El CEBA cuenta con almacén o espacio adecuado para materiales fungibles clasificados e inventariados?",
    "si": 14,
    "no": 3,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 82.4
  },
  {
    "id": "item_08",
    "numero": "8",
    "dimension": "E. Gestión Escolar y Comisiones (CGE 1 y CGE 2)",
    "texto": "¿El CEBA cuenta con los 3 Comités de Gestión Escolar conformados y reconocidos mediante Resolución Directoral (RVM N° 189-2021-MINEDU)?",
    "si": 12,
    "no": 2,
    "noCorresponde": 3,
    "aplicables": 14,
    "porcentajeCumplimiento": 85.7
  },
  {
    "id": "item_16",
    "numero": "16",
    "dimension": "F. CGE 3 - Gestión de Condiciones Operativas y Seguridad",
    "texto": "¿El local escolar cuenta con señalética de seguridad, evacuación y zonas seguras debidamente identificadas?",
    "si": 12,
    "no": 2,
    "noCorresponde": 3,
    "aplicables": 14,
    "porcentajeCumplimiento": 85.7
  },
  {
    "id": "item_14",
    "numero": "14",
    "dimension": "F. CGE 3 - Gestión de Condiciones Operativas y Seguridad",
    "texto": "¿El CEBA cuenta con la Comisión de Educación Ambiental y Gestión del Riesgo de Desastres y Brigadas conformadas con RD?",
    "si": 13,
    "no": 2,
    "noCorresponde": 2,
    "aplicables": 15,
    "porcentajeCumplimiento": 86.7
  },
  {
    "id": "item_03",
    "numero": "3",
    "dimension": "A. Conformación de la Comisión de Racionalización",
    "texto": "¿La cantidad de secciones por grado y/o ciclo cumplen con el aforo reglamentario para EBA?",
    "si": 14,
    "no": 2,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 87.5
  },
  {
    "id": "item_31",
    "numero": "31",
    "dimension": "K. CGE 5 - Gestión de la Convivencia Escolar",
    "texto": "¿El CEBA cuenta con el Plan de Tutoría, Orientación Educativa y Convivencia Escolar (TOECE) aprobado con RD?",
    "si": 14,
    "no": 2,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 87.5
  },
  {
    "id": "item_23",
    "numero": "23",
    "dimension": "G. Infraestructura y Espacios Educativos",
    "texto": "¿Los servicios higiénicos se encuentran operativos, limpios y diferenciados por sexo?",
    "si": 15,
    "no": 2,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 88.2
  },
  {
    "id": "item_10a",
    "numero": "10a",
    "dimension": "E. Gestión Escolar y Comisiones (CGE 1 y CGE 2)",
    "texto": "¿El CEBA cuenta con las Nóminas Oficiales y nóminas adicionales de matrícula registradas en el SIAGIE (Ciclo Inicial e Intermedio)?",
    "si": 15,
    "no": 2,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 88.2
  },
  {
    "id": "item_39b",
    "numero": "39b",
    "dimension": "N. Asistencia y Permanencia del Personal",
    "texto": "¿El control de asistencia, tardanzas y permisos del personal se registra y remite mensualmente a través de mesa de partes virtual?",
    "si": 15,
    "no": 2,
    "noCorresponde": 0,
    "aplicables": 17,
    "porcentajeCumplimiento": 88.2
  },
  {
    "id": "item_05",
    "numero": "5",
    "dimension": "C. Trabajo Colegiado y Comunidades Profesionales",
    "texto": "¿El CEBA promueve el trabajo colegiado (GIA - CPA) para la mejora de los aprendizajes y horas efectivas?",
    "si": 15,
    "no": 1,
    "noCorresponde": 1,
    "aplicables": 16,
    "porcentajeCumplimiento": 93.8
  },
  {
    "id": "item_34",
    "numero": "34",
    "dimension": "L. Gestión Patrimonial",
    "texto": "¿El CEBA cuenta con el inventario físico y la constancia de registro de bienes muebles patrimoniales ante la UGEL San Aurelio?",
    "si": 15,
    "no": 0,
    "noCorresponde": 2,
    "aplicables": 15,
    "porcentajeCumplimiento": 100
  }
];
