-- Esquema inicial: personas, expedientes de E-SINAD y controles del servidor MCP.

CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Personas con acceso. El rol se decide aquí y nunca se lee de Firestore.
CREATE TABLE personas (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    correo           text NOT NULL UNIQUE CHECK (correo = lower(correo) AND correo LIKE '%_@_%'),
    nombre           text NOT NULL CHECK (nombre <> ''),
    rol              text NOT NULL CHECK (rol IN ('admin', 'jefatura', 'personal', 'director')),
    activo           boolean NOT NULL DEFAULT true,
    uid_firebase     text UNIQUE,
    especialista_id  integer UNIQUE,
    institucion_tipo text CHECK (institucion_tipo IN ('CEBA', 'CETPRO')),
    institucion_id   text,
    emisor           text,
    sujeto           text,
    creado_en        timestamptz NOT NULL DEFAULT now(),
    actualizado_en   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (emisor, sujeto),
    CHECK ((emisor IS NULL) = (sujeto IS NULL)),
    CHECK ((institucion_tipo IS NULL) = (institucion_id IS NULL)),
    CHECK (rol <> 'director' OR institucion_id IS NOT NULL)
);

-- Expedientes. Los movimientos y documentos se copian desde E-SINAD; el seguimiento es propio del área.
CREATE TABLE semanas_esinad (
    semana          text PRIMARY KEY CHECK (semana ~ '^\d{4}-W\d{2}$'),
    huella          text NOT NULL,
    movimientos     integer NOT NULL,
    documentos      integer NOT NULL,
    rechazados      integer NOT NULL,
    sincronizado_en timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE expedientes (
    numero         text PRIMARY KEY CHECK (numero <> '' AND numero = upper(numero)),
    asunto         text,
    remitente      text,
    fecha_ingreso  date,
    texto_busqueda text NOT NULL,
    actualizado_en timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX expedientes_texto ON expedientes USING gin (texto_busqueda gin_trgm_ops);
CREATE INDEX expedientes_ingreso ON expedientes (fecha_ingreso);

CREATE TABLE movimientos (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    semana            text NOT NULL REFERENCES semanas_esinad ON DELETE CASCADE,
    clave             text NOT NULL,
    numero            text NOT NULL REFERENCES expedientes,
    especialista_id   integer NOT NULL,
    etapa             text,
    tipo_documento    text,
    fecha_ingreso     date,
    fecha_derivacion  date,
    destino           text,
    oficina_remitente text,
    UNIQUE (semana, clave)
);
CREATE INDEX movimientos_numero ON movimientos (numero, fecha_derivacion DESC NULLS LAST);

CREATE TABLE documentos_emitidos (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    semana           text NOT NULL REFERENCES semanas_esinad ON DELETE CASCADE,
    documento        text NOT NULL,
    categoria        text NOT NULL,
    numero           text REFERENCES expedientes,
    especialista_id  integer NOT NULL,
    asunto           text,
    fecha_derivacion date,
    destino          text,
    UNIQUE (semana, documento)
);
CREATE INDEX documentos_numero ON documentos_emitidos (numero);

CREATE TABLE seguimientos (
    numero          text PRIMARY KEY REFERENCES expedientes,
    estado          text NOT NULL CHECK (estado IN ('pendiente', 'en_atencion', 'atendido')),
    responsable_id  uuid REFERENCES personas,
    nota            text,
    actualizado_por uuid NOT NULL REFERENCES personas,
    actualizado_en  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX seguimientos_responsable ON seguimientos (responsable_id);

-- Situación actual: el último movimiento de E-SINAD más el seguimiento del área.
CREATE VIEW expedientes_actuales AS
SELECT e.numero,
       e.asunto,
       e.remitente,
       e.fecha_ingreso,
       e.texto_busqueda,
       u.semana            AS ultima_semana,
       u.fecha_derivacion  AS ultima_derivacion,
       u.destino           AS ultimo_destino,
       u.especialista_id   AS ultimo_especialista_id,
       CASE WHEN u.destino ILIKE '%ARCHIVO%' THEN 'archivado' ELSE 'en_tramite' END AS situacion,
       s.estado            AS seguimiento,
       s.responsable_id,
       s.nota,
       s.actualizado_en    AS seguimiento_en
FROM expedientes e
LEFT JOIN LATERAL (
    SELECT m.semana, m.fecha_derivacion, m.destino, m.especialista_id
    FROM movimientos m
    WHERE m.numero = e.numero
    ORDER BY m.fecha_derivacion DESC NULLS LAST, m.semana DESC, m.id DESC
    LIMIT 1
) u ON true
LEFT JOIN seguimientos s ON s.numero = e.numero;

-- Controles del servidor. Están en la base para que cualquier instancia atienda a cualquier persona.
CREATE TABLE auditoria (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ocurrido_en  timestamptz NOT NULL DEFAULT now(),
    operacion_id uuid NOT NULL,
    persona_id   uuid NOT NULL REFERENCES personas,
    rol          text NOT NULL,
    canal        text NOT NULL,
    cliente      text,
    operacion    text NOT NULL,
    etapa        text NOT NULL CHECK (etapa IN ('iniciada', 'completada', 'rechazada', 'fallida')),
    recurso_tipo text,
    recurso_id   text,
    detalle      jsonb NOT NULL DEFAULT '{}',
    duracion_ms  integer
);
CREATE INDEX auditoria_fecha ON auditoria (ocurrido_en DESC);
CREATE INDEX auditoria_persona ON auditoria (persona_id, ocurrido_en DESC);
CREATE INDEX auditoria_operacion ON auditoria (operacion_id);

CREATE TABLE confirmaciones (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    persona_id uuid NOT NULL REFERENCES personas,
    accion     text NOT NULL,
    datos      jsonb NOT NULL,
    creada_en  timestamptz NOT NULL DEFAULT now(),
    vence_en   timestamptz NOT NULL,
    usada_en   timestamptz
);

CREATE TABLE cuotas (
    persona_id uuid NOT NULL REFERENCES personas,
    minuto     timestamptz NOT NULL,
    cantidad   integer NOT NULL,
    PRIMARY KEY (persona_id, minuto)
);

-- Roles de los servicios. Cada uno recibe solo lo que usa.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'agebatp_mcp') THEN
        CREATE ROLE agebatp_mcp NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'agebatp_sincronizador') THEN
        CREATE ROLE agebatp_sincronizador NOLOGIN;
    END IF;
END
$$;

GRANT USAGE ON SCHEMA public TO agebatp_mcp, agebatp_sincronizador;

GRANT SELECT ON personas, semanas_esinad, expedientes, movimientos, documentos_emitidos, seguimientos,
    expedientes_actuales, auditoria, confirmaciones, cuotas TO agebatp_mcp;
GRANT UPDATE (emisor, sujeto, actualizado_en) ON personas TO agebatp_mcp;
GRANT INSERT, UPDATE ON seguimientos, cuotas TO agebatp_mcp;
GRANT INSERT, UPDATE (usada_en) ON confirmaciones TO agebatp_mcp;
GRANT INSERT ON auditoria TO agebatp_mcp;

GRANT SELECT, INSERT, UPDATE, DELETE ON semanas_esinad, expedientes, movimientos, documentos_emitidos
    TO agebatp_sincronizador;
GRANT SELECT ON seguimientos TO agebatp_sincronizador;
GRANT SELECT, DELETE ON cuotas, confirmaciones TO agebatp_sincronizador;
