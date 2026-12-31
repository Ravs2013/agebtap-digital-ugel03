-- El MCP y el agente leen los plazos de los reclamos. El documento con los datos de quien reclama queda fuera.
GRANT SELECT (codigo, tipo, registrado_el, vence_el, cerrado_en, responsable_id) ON atenciones_reclamo TO agebatp_mcp;

-- Documentos que también puede consultar quien escribe por WhatsApp sin tener una cuenta.
ALTER TABLE documentos DROP CONSTRAINT documentos_acceso_check;
ALTER TABLE documentos ADD CONSTRAINT documentos_acceso_check
    CHECK (acceso IN ('publico', 'todos', 'equipo', 'jefatura'));
