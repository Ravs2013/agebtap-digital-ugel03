-- Conversaciones y memoria del agente, avisos, plazos de reclamos e informes automáticos.

-- Agente. Cada conversación y cada recuerdo es de una sola persona.
CREATE TABLE conversaciones (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    persona_id     uuid NOT NULL REFERENCES personas,
    titulo         text NOT NULL,
    resumen        text,
    resumido_hasta bigint NOT NULL DEFAULT 0,
    creada_en      timestamptz NOT NULL DEFAULT now(),
    actualizada_en timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX conversaciones_persona ON conversaciones (persona_id, actualizada_en DESC);

CREATE TABLE turnos (
    id              uuid PRIMARY KEY, -- lo elige quien pregunta: repetir el envío no repite la respuesta
    orden           bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
    conversacion_id uuid NOT NULL REFERENCES conversaciones ON DELETE CASCADE,
    persona_id      uuid NOT NULL REFERENCES personas,
    canal           text NOT NULL,
    estado          text NOT NULL DEFAULT 'en_curso' CHECK (estado IN ('en_curso', 'listo', 'bloqueado', 'fallido')),
    pregunta        text NOT NULL,
    respuesta       jsonb,
    modelo          text NOT NULL,
    tokens_entrada  integer NOT NULL DEFAULT 0,
    tokens_salida   integer NOT NULL DEFAULT 0,
    util            boolean,
    comentario      text,
    iniciado_en     timestamptz NOT NULL DEFAULT now(),
    terminado_en    timestamptz
);
CREATE INDEX turnos_conversacion ON turnos (conversacion_id, orden);
CREATE INDEX turnos_persona ON turnos (persona_id, iniciado_en DESC);
CREATE UNIQUE INDEX turnos_uno_a_la_vez ON turnos (conversacion_id) WHERE estado = 'en_curso';

CREATE TABLE recuerdos (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    persona_id uuid NOT NULL REFERENCES personas,
    texto      text NOT NULL CHECK (length(texto) BETWEEN 3 AND 300),
    creado_en  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (persona_id, texto)
);

-- Avisos. La clave describe el hecho: el mismo hecho nunca produce dos avisos a la misma persona.
CREATE TABLE avisos (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    persona_id uuid NOT NULL REFERENCES personas,
    clave      text NOT NULL,
    tipo       text NOT NULL,
    titulo     text NOT NULL,
    cuerpo     text NOT NULL,
    enlace     text,
    creado_en  timestamptz NOT NULL DEFAULT now(),
    leido_en   timestamptz,
    UNIQUE (persona_id, clave)
);
CREATE INDEX avisos_persona ON avisos (persona_id, creado_en DESC);

CREATE TABLE envios (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    aviso_id     uuid NOT NULL REFERENCES avisos ON DELETE CASCADE,
    canal        text NOT NULL CHECK (canal IN ('correo', 'whatsapp')),
    estado       text NOT NULL DEFAULT 'pendiente'
                 CHECK (estado IN ('pendiente', 'enviando', 'enviado', 'fallido', 'incierto')),
    intentos     integer NOT NULL DEFAULT 0,
    proximo_en   timestamptz NOT NULL DEFAULT now(),
    iniciado_en  timestamptz,
    terminado_en timestamptz,
    error        text,
    UNIQUE (aviso_id, canal)
);
CREATE INDEX envios_pendientes ON envios (proximo_en) WHERE estado IN ('pendiente', 'enviando');

-- El correo se envía salvo que la persona lo apague. WhatsApp solo se usa si ella misma lo activa con su número.
CREATE TABLE preferencias_avisos (
    persona_id     uuid PRIMARY KEY REFERENCES personas,
    correo         boolean NOT NULL DEFAULT true,
    whatsapp       boolean NOT NULL DEFAULT false,
    telefono       text CHECK (telefono ~ '^\d{9,15}$'),
    actualizado_en timestamptz NOT NULL DEFAULT now(),
    CHECK (NOT whatsapp OR telefono IS NOT NULL)
);

-- Último estado conocido de lo que se vigila. Un aviso sale de comparar este estado con el actual.
-- La primera revisión de una fuente solo anota lo que existe: no avisa de lo antiguo.
CREATE TABLE vigilancias (
    fuente      text PRIMARY KEY,
    iniciada_en timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE estados_vigilados (
    fuente         text NOT NULL REFERENCES vigilancias,
    clave          text NOT NULL,
    valor          jsonb NOT NULL,
    version        integer NOT NULL DEFAULT 1,
    actualizado_en timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (fuente, clave)
);

-- Control de plazo de los reclamos. Los datos de quien reclama siguen solo en Firestore.
CREATE TABLE atenciones_reclamo (
    codigo         text PRIMARY KEY,
    documento_id   text NOT NULL UNIQUE,
    tipo           text,
    registrado_el  date NOT NULL,
    vence_el       date,
    responsable_id uuid REFERENCES personas,
    asignado_por   uuid REFERENCES personas,
    asignado_en    timestamptz,
    cerrado_en     timestamptz,
    creado_en      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX atenciones_abiertas ON atenciones_reclamo (vence_el) WHERE cerrado_en IS NULL;

-- Informes de monitoreo que se preparan a partir de fichas en PDF o imagen.
CREATE TABLE preparaciones_informe (
    id             uuid PRIMARY KEY, -- lo elige quien envía las fichas
    persona_id     uuid NOT NULL REFERENCES personas,
    programa       text NOT NULL CHECK (programa IN ('EBA', 'ETP')),
    estado         text NOT NULL DEFAULT 'recibido' CHECK (estado IN ('recibido', 'en_proceso', 'listo', 'fallido')),
    archivos       jsonb NOT NULL,
    observaciones  jsonb NOT NULL DEFAULT '[]',
    informe_id     text,
    lecturas       jsonb, -- lo que se leyó de cada ficha, completo
    revisado       jsonb, -- lo que aprobó la persona
    fichas_en_drive jsonb, -- id y enlace de cada una, cuando Drive confirmó que las tiene completas
    fichas_borradas_en timestamptz,
    intentos       integer NOT NULL DEFAULT 0,
    error          text,
    creada_en      timestamptz NOT NULL DEFAULT now(),
    actualizada_en timestamptz NOT NULL DEFAULT now(),
    -- La copia temporal no se da por borrada sin los datos y sin la copia en Drive.
    CHECK (fichas_borradas_en IS NULL OR (lecturas IS NOT NULL AND revisado IS NOT NULL AND fichas_en_drive IS NOT NULL))
);
CREATE INDEX preparaciones_persona ON preparaciones_informe (persona_id, creada_en DESC);
CREATE INDEX preparaciones_informe_id ON preparaciones_informe (informe_id);

DO $$
DECLARE
    rol text;
BEGIN
    FOREACH rol IN ARRAY ARRAY['agebatp_api', 'agebatp_avisos', 'agebatp_informes'] LOOP
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = rol) THEN
            EXECUTE format('CREATE ROLE %I NOLOGIN', rol);
        END IF;
        EXECUTE format('GRANT USAGE ON SCHEMA public TO %I', rol);
    END LOOP;
END
$$;

-- El servicio de la web usa las mismas herramientas que el MCP.
GRANT agebatp_mcp TO agebatp_api;
GRANT SELECT, INSERT, UPDATE, DELETE ON conversaciones, recuerdos TO agebatp_api;
GRANT SELECT, INSERT, UPDATE ON turnos, preferencias_avisos TO agebatp_api;
GRANT SELECT, INSERT, UPDATE (leido_en) ON avisos TO agebatp_api;
GRANT SELECT, INSERT ON envios TO agebatp_api;
GRANT SELECT, UPDATE (responsable_id, asignado_por, asignado_en, cerrado_en) ON atenciones_reclamo TO agebatp_api;
GRANT SELECT, INSERT, UPDATE (estado, error, actualizada_en, revisado) ON preparaciones_informe TO agebatp_api;
GRANT INSERT, UPDATE ON personas TO agebatp_api;

GRANT SELECT ON personas, expedientes, movimientos, documentos_emitidos, seguimientos, expedientes_actuales,
    semanas_esinad, sincronizaciones, dias_inhabiles, conceptos, preferencias_avisos TO agebatp_avisos;
GRANT SELECT, INSERT ON avisos, vigilancias TO agebatp_avisos;
GRANT SELECT, INSERT, UPDATE ON estados_vigilados, envios, atenciones_reclamo TO agebatp_avisos;
GRANT SELECT (id, actualizada_en), DELETE ON conversaciones TO agebatp_avisos;

GRANT SELECT ON personas, preferencias_avisos TO agebatp_informes;
GRANT SELECT, UPDATE ON preparaciones_informe TO agebatp_informes;
GRANT SELECT, INSERT ON avisos, envios TO agebatp_informes;

-- La web da de alta al personal, pero la base no le deja crear ni tocar a quien administra o a una dirección.
ALTER TABLE personas ENABLE ROW LEVEL SECURITY;
CREATE POLICY leer ON personas FOR SELECT USING (true);
CREATE POLICY enlazar ON personas FOR UPDATE TO agebatp_mcp USING (true); -- solo las columnas que tiene permitidas
CREATE POLICY dar_de_alta ON personas FOR INSERT TO agebatp_api WITH CHECK (true);
CREATE POLICY alta_limitada ON personas AS RESTRICTIVE FOR INSERT TO agebatp_api
    WITH CHECK (rol IN ('personal', 'jefatura'));
CREATE POLICY cambio_limitado ON personas AS RESTRICTIVE FOR UPDATE TO agebatp_api
    USING (rol IN ('personal', 'jefatura')) WITH CHECK (rol IN ('personal', 'jefatura'));
