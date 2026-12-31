-- Histórico completo de E-SINAD: lo que entrega el portal convive con lo que guarda la web.

-- Quien no está en el equipo conserva su nombre como lo escribe E-SINAD, sin especialista_id.
ALTER TABLE movimientos
    ADD COLUMN origen text NOT NULL DEFAULT 'web' CHECK (origen IN ('web', 'portal')),
    ADD COLUMN especialista text,
    ALTER COLUMN especialista_id DROP NOT NULL;
CREATE INDEX movimientos_fecha ON movimientos (fecha_derivacion);

ALTER TABLE documentos_emitidos
    ADD COLUMN origen text NOT NULL DEFAULT 'web' CHECK (origen IN ('web', 'portal')),
    ADD COLUMN especialista text,
    ALTER COLUMN especialista_id DROP NOT NULL;
CREATE INDEX documentos_fecha ON documentos_emitidos (fecha_derivacion);

-- Archivos del depósito que ya se leyeron. Los días de una entrega cargada se toman del portal y no de la web.
CREATE TABLE entregas_esinad (
    objeto     text PRIMARY KEY,
    desde      date,
    hasta      date,
    filas      integer NOT NULL DEFAULT 0,
    estado     text NOT NULL CHECK (estado IN ('cargada', 'parcial', 'rechazada')),
    cargada_en timestamptz NOT NULL DEFAULT now(),
    CHECK (estado = 'rechazada' OR desde <= hasta)
);
CREATE INDEX entregas_dias ON entregas_esinad (desde, hasta) WHERE estado = 'cargada';

CREATE TABLE carpetas_expediente (
    numero         text PRIMARY KEY REFERENCES expedientes ON DELETE CASCADE,
    url            text NOT NULL CHECK (url LIKE 'https://%'),
    actualizado_en timestamptz NOT NULL DEFAULT now()
);

-- `historico`: nadie del equipo lo movió desde 2026 y el área no le dio seguimiento. Se puede consultar, pero no cuenta
-- como pendiente. 2026 es el primer año con datos en la web.
CREATE OR REPLACE VIEW expedientes_actuales AS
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
       s.actualizado_en    AS seguimiento_en,
       u.especialista      AS ultimo_especialista,
       s.numero IS NULL AND NOT EXISTS (
           SELECT FROM movimientos v
           WHERE v.numero = e.numero AND v.especialista_id IS NOT NULL
             AND (v.fecha_derivacion IS NULL OR v.fecha_derivacion >= DATE '2026-01-01')
       ) AS historico
FROM expedientes e
LEFT JOIN LATERAL (
    SELECT m.semana, m.fecha_derivacion, m.destino, m.especialista_id, m.especialista
    FROM movimientos m
    WHERE m.numero = e.numero
    ORDER BY m.fecha_derivacion DESC NULLS LAST, m.semana DESC, m.id DESC
    LIMIT 1
) u ON true
LEFT JOIN seguimientos s ON s.numero = e.numero;

GRANT SELECT, INSERT, UPDATE, DELETE ON entregas_esinad, carpetas_expediente TO agebatp_sincronizador;
GRANT SELECT ON carpetas_expediente TO agebatp_mcp;
