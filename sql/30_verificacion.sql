-- Verificación posterior a la carga. SQL puro: funciona en psql y en el editor de cualquier cliente.

-- 1. Filas por tabla. Si la llave primaria es un ID con secuencia: su rango, cuántos números faltan dentro del rango
--    (huecos) y el siguiente valor que dará la secuencia (debe ser mayor que el último ID). En los datos ficticios los
--    IDs van de 1 al total sin huecos; en los catálogos del zip se conservan los IDs del archivo.
CREATE TEMP TABLE filas_por_tabla AS
SELECT t.table_schema AS modulo, t.table_name AS tabla,
       (xpath('/row/f/text()', x))[1]::text::bigint AS filas, k.llave,
       (xpath('/row/p/text()', x))[1]::text::bigint AS primer_id,
       (xpath('/row/u/text()', x))[1]::text::bigint AS ultimo_id,
       (xpath('/row/h/text()', x))[1]::text::bigint AS huecos,
       k.siguiente AS siguiente_id
  FROM information_schema.tables t
  LEFT JOIN (SELECT d.refobjid AS tabla, a.attname AS llave,
                    CASE WHEN q.last_value IS NULL THEN q.start_value ELSE q.last_value + q.increment_by END AS siguiente
               FROM pg_depend d
               JOIN pg_class s ON s.oid = d.objid AND s.relkind = 'S'
               JOIN pg_namespace n ON n.oid = s.relnamespace
               JOIN pg_sequences q ON q.schemaname = n.nspname AND q.sequencename = s.relname
               JOIN pg_attribute a ON a.attrelid = d.refobjid AND a.attnum = d.refobjsubid
              WHERE d.classid = 'pg_class'::regclass AND d.refclassid = 'pg_class'::regclass AND d.deptype = 'a') k
         ON k.tabla = format('%I.%I', t.table_schema, t.table_name)::regclass
  CROSS JOIN LATERAL query_to_xml(format('SELECT count(*) AS f%s FROM %I.%I',
         CASE WHEN k.llave IS NULL THEN ''
              ELSE format(', min(%1$I) AS p, max(%1$I) AS u, max(%1$I) - min(%1$I) + 1 - count(*) AS h', k.llave) END,
         t.table_schema, t.table_name), false, true, '') x
 WHERE t.table_type = 'BASE TABLE' AND t.table_schema NOT IN ('pg_catalog', 'information_schema', 'public');

SELECT * FROM filas_por_tabla ORDER BY modulo, tabla;

-- 2. Reglas sobre los datos cargados (todas deben dar 0). Con un millón de derechohabientes tarda un minuto.
--    Las tres funciones de 13_revision.sql son las que las cargas exigen antes del COMMIT; aquí se agregan las que
--    dependen de la fecha actual y las de los catálogos del zip. Se guardan en una tabla temporal para calcularlas
--    una sola vez (mostrarlas y decidir si hay violaciones).
CREATE TEMP TABLE verificacion AS
SELECT 'Órgano sin subtipo' AS regla, count(*) AS violaciones
  FROM organizacion.organo_desconcentrado o
 WHERE NOT EXISTS (SELECT 1 FROM organizacion.ooad x WHERE x.organo_id = o.organo_id)
   AND NOT EXISTS (SELECT 1 FROM organizacion.umae x WHERE x.organo_id = o.organo_id)
UNION ALL
SELECT 'Estatus del derechohabiente distinto de su derecho calculado', count(*)   -- usa CURRENT_DATE (ver docs/guia-avanzada.md)
  FROM derechohabiencia.v_derechohabiente
 WHERE (estatus = 'vigente') <> con_derecho_servicio_medico
UNION ALL
-- ---- Reglas de los disparadores (11_reglas.sql) sobre todas las filas
SELECT regla, violaciones FROM public.fn_revisar_reglas()
UNION ALL
-- ---- Llaves y cardinalidades del E-R: mínimos y máximos que una llave foránea o un UNIQUE no exigen
SELECT regla, violaciones FROM public.fn_revisar_cardinalidad()
UNION ALL
-- ---- Coherencia entre módulos: derecho a servicio, defunciones, bajas, misma unidad, orden de las fechas
SELECT regla, violaciones FROM public.fn_revisar_coherencia()
UNION ALL
SELECT 'Tabla vacía', count(*) FROM filas_por_tabla WHERE filas = 0;

SELECT * FROM verificacion;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM verificacion WHERE violaciones > 0) THEN
        RAISE EXCEPTION 'La verificación encontró violaciones: %',
              (SELECT string_agg(format('%s (%s)', regla, violaciones), '; ') FROM verificacion WHERE violaciones > 0);
    END IF;
END $$;

-- 3. Muestras de atributos derivados
SELECT 'con derecho a servicio médico' AS medida, count(*) FILTER (WHERE con_derecho_servicio_medico)::text AS valor
  FROM derechohabiencia.v_derechohabiente
UNION ALL SELECT 'afiliaciones vigentes', count(*)::text FROM afiliacion.v_afiliacion WHERE estado = 'vigente'
UNION ALL SELECT 'resultados fuera de rango', count(*)::text FROM laboratorio.v_resultado WHERE fuera_de_rango
UNION ALL SELECT 'estancia promedio (días)', round(avg(dias_estancia), 2)::text FROM hospitalizacion.v_ingreso
UNION ALL SELECT 'máximo de días acumulados', max(dias_acumulados)::text FROM incapacidad.v_incapacidad;

DROP TABLE verificacion, filas_por_tabla;
