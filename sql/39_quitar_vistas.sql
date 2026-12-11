-- R13: las vistas solo sirven para validar. Al terminar las validaciones se quitan las vistas v_* y regla_* y las funciones
-- que solo las leen; la base queda con tablas, disparadores (que no usan vistas) y las funciones de reglas fn_regla_*.
\set ON_ERROR_STOP on
DO $$
DECLARE o record;
BEGIN
    FOR o IN SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
              WHERE n.nspname = 'public' AND c.relkind = 'v' AND (c.relname LIKE 'v\_%' OR c.relname LIKE 'regla\_%') LOOP
        EXECUTE format('DROP VIEW IF EXISTS public.%I CASCADE', o.relname);
    END LOOP;
    -- funciones de revisión (leen las vistas) y de apoyo a ellas
    FOR o IN SELECT p.oid::regprocedure AS f FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
              WHERE n.nspname = 'public' AND p.proname IN ('fn_revisar_clinica', 'fn_revisar_reglas', 'fn_revisar_cardinalidad',
                    'fn_revisar_coherencia', 'fn_exigir_reglas',
                    'fn_carga_masiva_inicio', 'fn_carga_masiva_fin') LOOP
        EXECUTE format('DROP FUNCTION IF EXISTS %s CASCADE', o.f);
    END LOOP;
END $$;
