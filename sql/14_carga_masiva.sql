-- Carga masiva: la que usa sql/22_carga_masiva.sql (un millón de derechohabientes, decenas de millones de filas).
--
-- Insertar fila por fila con las llaves foráneas y los disparadores de 11_reglas.sql activos (como hace la carga
-- básica, sql/21) tomaría horas a este volumen. La masiva hace lo que pg_restore, sin dejar de revisar nada:
--   1. fn_carga_masiva_inicio: quita las llaves foráneas y los índices secundarios de las tablas que va a llenar y
--      apaga sus disparadores. Las llaves primarias, los UNIQUE (por ejemplo, un expediente por derechohabiente) y
--      los CHECK siguen activos durante toda la carga: una fila que los viole detiene el \copy.
--   2. \copy de los CSV y ajuste de las secuencias.
--   3. fn_carga_masiva_fin: recrea los índices (los únicos parciales vuelven a revisar todas las filas), actualiza
--      estadísticas, recrea las llaves foráneas (PostgreSQL revisa cada llave contra todas las filas), vuelve a
--      encender los disparadores y llama a fn_exigir_reglas (13_revision.sql): las reglas de los disparadores, las
--      cardinalidades del E-R y la coherencia entre módulos, en bloque. Si algo falla, la transacción no guarda nada.

CREATE FUNCTION fn_carga_masiva_inicio(tablas regclass[]) RETURNS void LANGUAGE plpgsql AS $$
DECLARE r record;
BEGIN
    CREATE TEMP TABLE carga_masiva (orden serial, clase text, tabla regclass, esquema name, nombre name, definicion text)
        ON COMMIT DROP;
    INSERT INTO carga_masiva (clase, tabla) SELECT 'tabla', t FROM unnest(tablas) t;
    INSERT INTO carga_masiva (clase, tabla, esquema, nombre, definicion)
    SELECT 'llave', c.conrelid::regclass, n.nspname, c.conname, pg_get_constraintdef(c.oid)
      FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace
     WHERE c.contype = 'f' AND c.conrelid = ANY (tablas)
     ORDER BY c.conrelid::regclass::text, c.conname;
    INSERT INTO carga_masiva (clase, tabla, esquema, nombre, definicion)
    SELECT 'indice', i.indrelid::regclass, n.nspname, x.relname, pg_get_indexdef(i.indexrelid)
      FROM pg_index i JOIN pg_class x ON x.oid = i.indexrelid JOIN pg_namespace n ON n.oid = x.relnamespace
     WHERE i.indrelid = ANY (tablas)
       AND NOT EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conindid = i.indexrelid AND k.conrelid = i.indrelid)
     ORDER BY i.indrelid::regclass::text, x.relname;
    FOR r IN SELECT * FROM carga_masiva WHERE clase = 'llave' ORDER BY orden LOOP
        EXECUTE format('ALTER TABLE %s DROP CONSTRAINT %I', r.tabla, r.nombre);
    END LOOP;
    FOR r IN SELECT * FROM carga_masiva WHERE clase = 'indice' ORDER BY orden LOOP
        EXECUTE format('DROP INDEX %I.%I', r.esquema, r.nombre);
    END LOOP;
    FOR r IN SELECT * FROM carga_masiva WHERE clase = 'tabla' ORDER BY orden LOOP
        EXECUTE format('ALTER TABLE %s DISABLE TRIGGER USER', r.tabla);
    END LOOP;
END $$;
COMMENT ON FUNCTION fn_carga_masiva_inicio(regclass[]) IS
    'Quita llaves foráneas e índices secundarios y apaga disparadores de las tablas, para cargarlas con \copy';

CREATE FUNCTION fn_carga_masiva_fin() RETURNS void LANGUAGE plpgsql AS $$
DECLARE r record; quitadas integer; repuestas integer;
BEGIN
    FOR r IN SELECT * FROM carga_masiva WHERE clase = 'indice' ORDER BY orden LOOP
        EXECUTE r.definicion;
    END LOOP;
    FOR r IN SELECT * FROM carga_masiva WHERE clase = 'tabla' ORDER BY orden LOOP
        EXECUTE format('ANALYZE %s', r.tabla);           -- sin estadísticas, las revisiones de abajo planean mal
    END LOOP;
    FOR r IN SELECT * FROM carga_masiva WHERE clase = 'llave' ORDER BY orden LOOP
        EXECUTE format('ALTER TABLE %s ADD CONSTRAINT %I %s', r.tabla, r.nombre, r.definicion);
    END LOOP;
    FOR r IN SELECT * FROM carga_masiva WHERE clase = 'tabla' ORDER BY orden LOOP
        EXECUTE format('ALTER TABLE %s ENABLE TRIGGER USER', r.tabla);
    END LOOP;
    -- que se haya repuesto exactamente lo que se quitó
    SELECT count(*) FILTER (WHERE clase IN ('llave', 'indice')) INTO quitadas FROM carga_masiva;
    SELECT (SELECT count(*) FROM pg_constraint k JOIN carga_masiva m ON m.clase = 'llave' AND k.conrelid = m.tabla
                                                AND k.conname = m.nombre AND k.contype = 'f' AND k.convalidated)
         + (SELECT count(*) FROM pg_class x JOIN pg_index i ON i.indexrelid = x.oid
              JOIN carga_masiva m ON m.clase = 'indice' AND i.indrelid = m.tabla AND x.relname = m.nombre AND i.indisvalid)
      INTO repuestas;
    IF repuestas <> quitadas THEN
        RAISE EXCEPTION 'Se quitaron % llaves foráneas e índices y solo se repusieron %', quitadas, repuestas;
    END IF;
    DROP TABLE carga_masiva;
    PERFORM fn_exigir_reglas();
END $$;
COMMENT ON FUNCTION fn_carga_masiva_fin() IS
    'Repone índices y llaves foráneas (validándolas), enciende disparadores y exige todas las reglas del modelo';
