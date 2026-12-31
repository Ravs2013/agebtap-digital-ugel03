-- Documentos, sus fragmentos y los índices para buscarlos por significado, por palabras y por códigos.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TEXT SEARCH CONFIGURATION espanol (COPY = pg_catalog.spanish);
ALTER TEXT SEARCH CONFIGURATION espanol
    ALTER MAPPING FOR hword, hword_part, word WITH unaccent, spanish_stem;

CREATE TABLE documentos (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    origen         text NOT NULL UNIQUE,
    huella         text NOT NULL,
    nombre         text NOT NULL,
    titulo         text NOT NULL,
    tipo           text NOT NULL CHECK (tipo IN ('norma', 'guia', 'informe', 'oficio', 'acta', 'expediente', 'otro')),
    acceso         text NOT NULL CHECK (acceso IN ('todos', 'equipo', 'jefatura')),
    tipo_contenido text NOT NULL,
    fecha          date,
    expedientes    text[] NOT NULL DEFAULT '{}',
    paginas        integer,
    paginas_ocr    integer NOT NULL DEFAULT 0,
    estado         text NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente', 'listo', 'revision', 'error')),
    avisos         text[] NOT NULL DEFAULT '{}',
    intentos       integer NOT NULL DEFAULT 0,
    modelo         text,
    recibido_en    timestamptz NOT NULL DEFAULT now(),
    procesado_en   timestamptz
);
CREATE INDEX documentos_estado ON documentos (estado, recibido_en);
CREATE INDEX documentos_expedientes ON documentos USING gin (expedientes);

CREATE TABLE fragmentos (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    documento_id  uuid NOT NULL REFERENCES documentos ON DELETE CASCADE,
    orden         integer NOT NULL,
    seccion       text,
    pagina_inicio integer,
    pagina_fin    integer,
    texto         text NOT NULL,
    vector        vector(1536) NOT NULL,
    palabras      tsvector NOT NULL GENERATED ALWAYS AS (
        setweight(to_tsvector('public.espanol'::regconfig, COALESCE(seccion, '')), 'A')
        || setweight(to_tsvector('public.espanol'::regconfig, texto), 'B')
    ) STORED,
    UNIQUE (documento_id, orden)
);
CREATE INDEX fragmentos_vector ON fragmentos USING hnsw (vector vector_cosine_ops);
CREATE INDEX fragmentos_palabras ON fragmentos USING gin (palabras);
CREATE INDEX fragmentos_codigos ON fragmentos USING gin (upper(texto) gin_trgm_ops);

GRANT SELECT ON documentos, fragmentos TO agebatp_mcp;
GRANT SELECT, INSERT, UPDATE, DELETE ON documentos, fragmentos TO agebatp_conocimiento;
