-- Capa semántica: una definición por concepto, quién la aprobó y si sus datos cumplen las reglas.

CREATE EXTENSION IF NOT EXISTS unaccent;

-- Fecha de la última copia terminada, aunque no haya encontrado cambios.
CREATE TABLE sincronizaciones (
    origen       text PRIMARY KEY,
    terminada_en timestamptz NOT NULL
);

-- Días que no cuentan en un plazo. Los sábados y domingos se excluyen en las funciones.
CREATE TABLE dias_inhabiles (
    fecha  date PRIMARY KEY,
    motivo text NOT NULL,
    norma  text NOT NULL
);

INSERT INTO dias_inhabiles (fecha, motivo, norma)
SELECT make_date(anio, mes, dia), motivo, 'Decreto Legislativo 713 y sus modificatorias'
FROM generate_series(2025, 2027) AS anio
CROSS JOIN (VALUES
    (1, 1, 'Año Nuevo'),
    (5, 1, 'Día del Trabajo'),
    (6, 7, 'Batalla de Arica y Día de la Bandera'),
    (6, 29, 'San Pedro y San Pablo'),
    (7, 23, 'Día de la Fuerza Aérea del Perú'),
    (7, 28, 'Fiestas Patrias'),
    (7, 29, 'Fiestas Patrias'),
    (8, 6, 'Batalla de Junín'),
    (8, 30, 'Santa Rosa de Lima'),
    (10, 8, 'Combate de Angamos'),
    (11, 1, 'Día de Todos los Santos'),
    (12, 8, 'Inmaculada Concepción'),
    (12, 9, 'Batalla de Ayacucho'),
    (12, 25, 'Navidad')
) AS feriado (mes, dia, motivo);

INSERT INTO dias_inhabiles (fecha, motivo, norma) VALUES
    ('2025-04-17', 'Jueves Santo', 'Decreto Legislativo 713 y sus modificatorias'),
    ('2025-04-18', 'Viernes Santo', 'Decreto Legislativo 713 y sus modificatorias'),
    ('2026-04-02', 'Jueves Santo', 'Decreto Legislativo 713 y sus modificatorias'),
    ('2026-04-03', 'Viernes Santo', 'Decreto Legislativo 713 y sus modificatorias'),
    ('2027-03-25', 'Jueves Santo', 'Decreto Legislativo 713 y sus modificatorias'),
    ('2027-03-26', 'Viernes Santo', 'Decreto Legislativo 713 y sus modificatorias'),
    ('2025-05-02', 'Día no laborable del sector público', 'Decreto Supremo 042-2025-PCM'),
    ('2025-12-26', 'Día no laborable del sector público', 'Decreto Supremo 042-2025-PCM'),
    ('2026-01-02', 'Día no laborable del sector público', 'Decreto Supremo 042-2025-PCM'),
    ('2026-07-27', 'Día no laborable del sector público', 'Decreto Supremo 075-2026-PCM'),
    ('2026-11-16', 'Día no laborable en Lima y Callao', 'Decreto Supremo 020-2026-TR');

-- Funciones que usan las reglas de los contratos.
CREATE FUNCTION hoy_lima() RETURNS date LANGUAGE sql STABLE PARALLEL SAFE
    RETURN (now() AT TIME ZONE 'America/Lima')::date;

CREATE FUNCTION fecha_lima(momento timestamptz) RETURNS date LANGUAGE sql STABLE PARALLEL SAFE
    RETURN (momento AT TIME ZONE 'America/Lima')::date;

CREATE FUNCTION semana_iso(dia date) RETURNS text LANGUAGE sql STABLE PARALLEL SAFE
    RETURN to_char(dia, 'IYYY"-W"IW');

CREATE FUNCTION texto_simple(texto text) RETURNS text LANGUAGE sql STABLE PARALLEL SAFE
    RETURN lower(public.unaccent(btrim(regexp_replace(texto, '\s+', ' ', 'g'))));

CREATE FUNCTION en_periodo(dia date, inicio date, fin date) RETURNS boolean LANGUAGE sql IMMUTABLE PARALLEL SAFE
    RETURN (inicio IS NULL AND fin IS NULL) OR COALESCE(dia >= COALESCE(inicio, dia) AND dia <= COALESCE(fin, dia), false);

CREATE FUNCTION es_dia_habil(dia date) RETURNS boolean LANGUAGE sql STABLE PARALLEL SAFE
    RETURN extract(isodow FROM dia) < 6 AND NOT EXISTS (SELECT FROM dias_inhabiles i WHERE i.fecha = dia);

-- Último día de un plazo, que empieza a contar el día hábil siguiente a `inicio`. Avanza primero por días de semana
-- y luego agrega uno por cada feriado que quedó dentro, hasta que ya no haya más.
CREATE FUNCTION sumar_dias_habiles(inicio date, dias integer) RETURNS date LANGUAGE plpgsql STABLE PARALLEL SAFE STRICT
AS $$
DECLARE
    laborable date := inicio - greatest(extract(isodow FROM inicio)::integer - 5, 0);
    dia_semana integer := extract(isodow FROM laborable);
    avance integer := dias;
    feriados integer;
    fin date;
BEGIN
    IF dias <= 0 THEN
        RETURN inicio;
    END IF;
    LOOP
        fin := laborable + (avance / 5) * 7 + avance % 5 + CASE WHEN dia_semana + avance % 5 > 5 THEN 2 ELSE 0 END;
        SELECT count(*) INTO feriados FROM public.dias_inhabiles i
        WHERE i.fecha > inicio AND i.fecha <= fin AND extract(isodow FROM i.fecha) < 6;
        EXIT WHEN dias + feriados = avance;
        avance := dias + feriados;
    END LOOP;
    RETURN fin;
END
$$;

-- Sin feriados registrados para un año, un plazo que lo toca saldría mal sin avisar.
CREATE FUNCTION calendario_cubre(inicio date, dias integer) RETURNS boolean LANGUAGE sql STABLE PARALLEL SAFE
    RETURN NOT EXISTS (
        SELECT FROM generate_series(extract(year FROM inicio)::integer,
                                    extract(year FROM sumar_dias_habiles(inicio, dias))::integer) AS anio
        WHERE NOT EXISTS (SELECT FROM dias_inhabiles i WHERE extract(year FROM i.fecha) = anio)
    );

-- Definiciones publicadas desde el repositorio. Una versión ya decidida no cambia.
CREATE TABLE conceptos (
    concepto     text NOT NULL CHECK (concepto ~ '^[a-z][a-z0-9_]{2,59}$'),
    version      integer NOT NULL CHECK (version > 0),
    huella       text NOT NULL,
    contrato     jsonb NOT NULL,
    estado       text NOT NULL DEFAULT 'propuesto' CHECK (estado IN ('propuesto', 'aprobado', 'rechazado')),
    publicado_en timestamptz NOT NULL DEFAULT now(),
    retirado_en  timestamptz,
    decidido_por uuid REFERENCES personas,
    decidido_en  timestamptz,
    comentario   text,
    PRIMARY KEY (concepto, version),
    CHECK ((estado = 'propuesto') = (decidido_por IS NULL)),
    CHECK ((decidido_por IS NULL) = (decidido_en IS NULL))
);

CREATE TABLE verificaciones (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    concepto     text NOT NULL,
    version      integer NOT NULL,
    ocurrida_en  timestamptz NOT NULL DEFAULT now(),
    correcta     boolean NOT NULL,
    valor        numeric,
    evaluados    integer,
    validaciones jsonb NOT NULL DEFAULT '[]',
    error        text,
    FOREIGN KEY (concepto, version) REFERENCES conceptos
);
CREATE INDEX verificaciones_concepto ON verificaciones (concepto, ocurrida_en DESC);

-- Medición mensual del uso, a partir de la auditoría.
CREATE VIEW uso_semantico AS
SELECT date_trunc('month', ocurrido_en AT TIME ZONE 'America/Lima')::date AS mes,
       count(*) FILTER (WHERE operacion = 'consultar_indicador') AS consultas_de_indicadores,
       count(*) FILTER (WHERE operacion = 'consultar_indicador' AND (detalle ->> 'oficial')::boolean) AS con_definicion_oficial,
       count(*) FILTER (WHERE operacion = 'consultar_conceptos' AND (detalle ->> 'encontrados')::integer = 0) AS conceptos_no_encontrados,
       count(*) FILTER (WHERE operacion = 'buscar_documentos') AS busquedas_en_documentos,
       count(*) FILTER (WHERE operacion = 'buscar_documentos' AND (detalle ->> 'fragmentos')::integer = 0) AS busquedas_sin_evidencia
FROM auditoria
WHERE etapa = 'completada'
GROUP BY 1;

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'agebatp_conocimiento') THEN
        CREATE ROLE agebatp_conocimiento NOLOGIN;
    END IF;
END
$$;

GRANT USAGE ON SCHEMA public TO agebatp_conocimiento;
GRANT SELECT ON sincronizaciones, dias_inhabiles, conceptos, verificaciones, uso_semantico
    TO agebatp_mcp, agebatp_conocimiento;
GRANT UPDATE (estado, decidido_por, decidido_en, comentario) ON conceptos TO agebatp_mcp;
GRANT INSERT ON verificaciones TO agebatp_conocimiento;
GRANT SELECT ON semanas_esinad, expedientes, movimientos, documentos_emitidos, expedientes_actuales
    TO agebatp_conocimiento;
GRANT SELECT (id, especialista_id, nombre, rol, activo) ON personas TO agebatp_conocimiento;
GRANT SELECT, INSERT, UPDATE ON sincronizaciones TO agebatp_sincronizador;
