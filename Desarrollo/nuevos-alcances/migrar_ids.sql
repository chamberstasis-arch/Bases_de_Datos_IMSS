-- Migración en sitio de una base ya construida a las llaves tabla_id (Desarrollo/nuevos-alcances/cambio_ids.md).
-- Se corre desde la raíz del repositorio:  psql -d <base> -f Desarrollo/nuevos-alcances/migrar_ids.sql
-- Todo en una transacción: si algo falla, la base queda como estaba. Los datos no cambian: la matrícula 'F0000123'
-- pasa a 123, la modalidad 'PE' a 45 y las demás a su número, el tipo de unidad a su número del catálogo; los folios
-- se quitan porque eran el prefijo más el ID.
\set ON_ERROR_STOP on
SET lock_timeout = '60s';
BEGIN;

-- 0. Vistas (solo sirven para validar; se recrean después con sql/12_vistas.sql y se quitan con sql/39)
DO $$ DECLARE v record; BEGIN
    FOR v IN SELECT viewname FROM pg_views WHERE schemaname = 'public' LOOP
        EXECUTE format('DROP VIEW IF EXISTS public.%I CASCADE', v.viewname);
    END LOOP;
END $$;

-- 1. Funciones y disparadores: se reinstalan con los nombres nuevos (las de 00_extensiones las usan los CHECK y un índice)
DO $$ DECLARE f record; BEGIN
    FOR f IN SELECT p.oid::regprocedure AS firma FROM pg_proc p
              WHERE p.pronamespace = 'public'::regnamespace AND p.proname LIKE 'fn\_%'
                AND p.proname NOT IN ('fn_curp_digito', 'fn_nss_digito', 'fn_es_asegurado') LOOP
        EXECUTE format('DROP FUNCTION IF EXISTS %s CASCADE', f.firma);
    END LOOP;
END $$;

-- 2. Llaves foráneas hacia las llaves que cambian de tipo
ALTER TABLE cita DROP CONSTRAINT fk_cita_empleado;
ALTER TABLE nota_medica DROP CONSTRAINT fk_nota_medica_empleado;
ALTER TABLE medico_trata DROP CONSTRAINT fk_medico_trata_empleado;
ALTER TABLE detalle_solicitud DROP CONSTRAINT fk_detalle_solicitud_empleado_realiza,
                              DROP CONSTRAINT fk_detalle_solicitud_empleado_libera;
ALTER TABLE afiliacion DROP CONSTRAINT fk_afiliacion_modalidad;
ALTER TABLE unidad_medica DROP CONSTRAINT fk_unidad_medica_tipo_unidad_medica;

-- 3. empleado: matrícula 'F0000123' -> empleado_id 123
ALTER TABLE empleado ALTER COLUMN matricula TYPE integer USING substr(matricula, 2)::integer;
ALTER TABLE empleado RENAME COLUMN matricula TO empleado_id;
CREATE SEQUENCE empleado_empleado_id_seq AS integer OWNED BY empleado.empleado_id;
ALTER TABLE empleado ALTER COLUMN empleado_id SET DEFAULT nextval('empleado_empleado_id_seq');
SELECT setval('empleado_empleado_id_seq', (SELECT max(empleado_id) FROM empleado));
ALTER TABLE cita ALTER COLUMN empleado_matricula TYPE integer USING substr(empleado_matricula, 2)::integer;
ALTER TABLE cita RENAME COLUMN empleado_matricula TO empleado_id;
ALTER INDEX ix_cita_empleado_matricula RENAME TO ix_cita_empleado_id;
ALTER TABLE nota_medica ALTER COLUMN empleado_matricula TYPE integer USING substr(empleado_matricula, 2)::integer;
ALTER TABLE nota_medica RENAME COLUMN empleado_matricula TO empleado_id;
ALTER INDEX ix_nota_medica_empleado_matricula RENAME TO ix_nota_medica_empleado_id;
ALTER TABLE medico_trata ALTER COLUMN empleado_matricula TYPE integer USING substr(empleado_matricula, 2)::integer;
ALTER TABLE medico_trata RENAME COLUMN empleado_matricula TO empleado_id;
ALTER INDEX ix_medico_trata_empleado_matricula RENAME TO ix_medico_trata_empleado_id;
ALTER TABLE detalle_solicitud
    ALTER COLUMN empleado_realiza_matricula TYPE integer USING substr(empleado_realiza_matricula, 2)::integer,
    ALTER COLUMN empleado_libera_matricula TYPE integer USING substr(empleado_libera_matricula, 2)::integer;
ALTER TABLE detalle_solicitud RENAME COLUMN empleado_realiza_matricula TO empleado_realiza_id;
ALTER TABLE detalle_solicitud RENAME COLUMN empleado_libera_matricula TO empleado_libera_id;
ALTER INDEX ix_detalle_solicitud_empleado_realiza_matricula RENAME TO ix_detalle_solicitud_empleado_realiza_id;
ALTER INDEX ix_detalle_solicitud_empleado_libera_matricula RENAME TO ix_detalle_solicitud_empleado_libera_id;

-- 4. modalidad: clave '10' -> modalidad_id 10; 'PE' (pensionados) -> 45
ALTER TABLE modalidad ALTER COLUMN clave TYPE integer USING CASE clave WHEN 'PE' THEN 45 ELSE clave::integer END;
ALTER TABLE modalidad RENAME COLUMN clave TO modalidad_id;
CREATE SEQUENCE modalidad_modalidad_id_seq AS integer OWNED BY modalidad.modalidad_id;
ALTER TABLE modalidad ALTER COLUMN modalidad_id SET DEFAULT nextval('modalidad_modalidad_id_seq');
SELECT setval('modalidad_modalidad_id_seq', (SELECT max(modalidad_id) FROM modalidad));
ALTER TABLE afiliacion ALTER COLUMN modalidad_clave TYPE integer
    USING CASE modalidad_clave WHEN 'PE' THEN 45 ELSE modalidad_clave::integer END;
ALTER TABLE afiliacion RENAME COLUMN modalidad_clave TO modalidad_id;
ALTER INDEX ix_afiliacion_modalidad_clave RENAME TO ix_afiliacion_modalidad_id;

-- 5. tipo_unidad_medica: sigla -> número en el orden del catálogo
ALTER TABLE tipo_unidad_medica ALTER COLUMN clave TYPE integer USING CASE clave
        WHEN 'BS' THEN 1
        WHEN 'CCSM' THEN 2
        WHEN 'CEXT' THEN 3
        WHEN 'HCARD' THEN 4
        WHEN 'HESP' THEN 5
        WHEN 'HGO' THEN 6
        WHEN 'HGOMF' THEN 7
        WHEN 'HGO_UMAE' THEN 8
        WHEN 'HGP' THEN 9
        WHEN 'HGPMF' THEN 10
        WHEN 'HGP_UMAE' THEN 11
        WHEN 'HGR' THEN 12
        WHEN 'HGRMF' THEN 13
        WHEN 'HGS' THEN 14
        WHEN 'HGSMF' THEN 15
        WHEN 'HGZ' THEN 16
        WHEN 'HGZMF' THEN 17
        WHEN 'HG_UMAE' THEN 18
        WHEN 'HINF' THEN 19
        WHEN 'HONCO' THEN 20
        WHEN 'HORTO' THEN 21
        WHEN 'HPED' THEN 22
        WHEN 'HPSIQ' THEN 23
        WHEN 'HPSIQMF' THEN 24
        WHEN 'HTO' THEN 25
        WHEN 'LRCE' THEN 26
        WHEN 'UCMA' THEN 27
        WHEN 'UDDX' THEN 28
        WHEN 'UMAA' THEN 29
        WHEN 'UMF' THEN 30
        WHEN 'UMF/UMAA' THEN 31
        WHEN 'UMFH' THEN 32
        WHEN 'UMFR' THEN 33
    END;
ALTER TABLE tipo_unidad_medica RENAME COLUMN clave TO tipo_unidad_medica_id;
CREATE SEQUENCE tipo_unidad_medica_tipo_unidad_medica_id_seq AS integer OWNED BY tipo_unidad_medica.tipo_unidad_medica_id;
ALTER TABLE tipo_unidad_medica ALTER COLUMN tipo_unidad_medica_id SET DEFAULT nextval('tipo_unidad_medica_tipo_unidad_medica_id_seq');
SELECT setval('tipo_unidad_medica_tipo_unidad_medica_id_seq', (SELECT max(tipo_unidad_medica_id) FROM tipo_unidad_medica));
ALTER TABLE unidad_medica ALTER COLUMN tipo_unidad_medica_clave TYPE integer USING CASE tipo_unidad_medica_clave
        WHEN 'BS' THEN 1
        WHEN 'CCSM' THEN 2
        WHEN 'CEXT' THEN 3
        WHEN 'HCARD' THEN 4
        WHEN 'HESP' THEN 5
        WHEN 'HGO' THEN 6
        WHEN 'HGOMF' THEN 7
        WHEN 'HGO_UMAE' THEN 8
        WHEN 'HGP' THEN 9
        WHEN 'HGPMF' THEN 10
        WHEN 'HGP_UMAE' THEN 11
        WHEN 'HGR' THEN 12
        WHEN 'HGRMF' THEN 13
        WHEN 'HGS' THEN 14
        WHEN 'HGSMF' THEN 15
        WHEN 'HGZ' THEN 16
        WHEN 'HGZMF' THEN 17
        WHEN 'HG_UMAE' THEN 18
        WHEN 'HINF' THEN 19
        WHEN 'HONCO' THEN 20
        WHEN 'HORTO' THEN 21
        WHEN 'HPED' THEN 22
        WHEN 'HPSIQ' THEN 23
        WHEN 'HPSIQMF' THEN 24
        WHEN 'HTO' THEN 25
        WHEN 'LRCE' THEN 26
        WHEN 'UCMA' THEN 27
        WHEN 'UDDX' THEN 28
        WHEN 'UMAA' THEN 29
        WHEN 'UMF' THEN 30
        WHEN 'UMF/UMAA' THEN 31
        WHEN 'UMFH' THEN 32
        WHEN 'UMFR' THEN 33
    END;
ALTER TABLE unidad_medica RENAME COLUMN tipo_unidad_medica_clave TO tipo_unidad_medica_id;
ALTER INDEX ix_unidad_medica_tipo_unidad_medica_clave RENAME TO ix_unidad_medica_tipo_unidad_medica_id;

-- 6. organo_desconcentrado: organo_id -> organo_desconcentrado_id (mismo valor); ooad_id y organo_id de las FK igual
ALTER TABLE organo_desconcentrado RENAME COLUMN organo_id TO organo_desconcentrado_id;
ALTER SEQUENCE organo_desconcentrado_organo_id_seq RENAME TO organo_desconcentrado_organo_desconcentrado_id_seq;
ALTER TABLE subdelegacion RENAME COLUMN ooad_id TO organo_desconcentrado_id;
ALTER INDEX ix_subdelegacion_ooad_id RENAME TO ix_subdelegacion_organo_desconcentrado_id;
ALTER TABLE unidad_medica RENAME COLUMN organo_id TO organo_desconcentrado_id;
ALTER INDEX ix_unidad_medica_organo_id RENAME TO ix_unidad_medica_organo_desconcentrado_id;

-- 7. Folios: eran el prefijo FIC- más el ID; el folio es el ID
ALTER TABLE receta DROP COLUMN folio;
ALTER TABLE solicitud_estudio DROP COLUMN folio;
ALTER TABLE incapacidad DROP COLUMN serie_folio;

-- 8. Llaves foráneas de vuelta, sobre las columnas nuevas
ALTER TABLE cita ADD CONSTRAINT fk_cita_empleado FOREIGN KEY (empleado_id) REFERENCES empleado;
ALTER TABLE nota_medica ADD CONSTRAINT fk_nota_medica_empleado FOREIGN KEY (empleado_id) REFERENCES empleado;
ALTER TABLE medico_trata ADD CONSTRAINT fk_medico_trata_empleado FOREIGN KEY (empleado_id) REFERENCES empleado;
ALTER TABLE detalle_solicitud
    ADD CONSTRAINT fk_detalle_solicitud_empleado_realiza FOREIGN KEY (empleado_realiza_id) REFERENCES empleado,
    ADD CONSTRAINT fk_detalle_solicitud_empleado_libera FOREIGN KEY (empleado_libera_id) REFERENCES empleado;
ALTER TABLE afiliacion ADD CONSTRAINT fk_afiliacion_modalidad FOREIGN KEY (modalidad_id) REFERENCES modalidad;
ALTER TABLE unidad_medica ADD CONSTRAINT fk_unidad_medica_tipo_unidad_medica FOREIGN KEY (tipo_unidad_medica_id) REFERENCES tipo_unidad_medica;

-- 9. Restricciones NOT NULL con nombre de columna viejo (PostgreSQL 18 las nombra tabla_columna_not_null)
DO $$ DECLARE c record; BEGIN
    FOR c IN SELECT n.conrelid::regclass AS tabla, n.conname, a.attname
               FROM pg_constraint n JOIN pg_attribute a ON a.attrelid = n.conrelid AND a.attnum = n.conkey[1]
              WHERE n.contype = 'n' AND n.connamespace = 'public'::regnamespace
                AND n.conname <> n.conrelid::regclass::text || '_' || a.attname || '_not_null' LOOP
        EXECUTE format('ALTER TABLE %s RENAME CONSTRAINT %I TO %I', c.tabla, c.conname, c.tabla::text || '_' || c.attname || '_not_null');
    END LOOP;
END $$;

-- 10. Funciones, disparadores y vistas con los nombres nuevos, en el orden de sql/instalar_esquema.sql. Las vistas y
-- las funciones de revisión sirven para validar; al final se quitan con sql/39_quitar_vistas.sql
\i sql/11_constantes.sql
\i sql/11_reglas.sql
\i sql/12_vistas.sql
\i sql/12_reglas_datos.sql
\i sql/13_revision.sql
\i sql/14_carga_masiva.sql

COMMIT;
ANALYZE;
