-- Carga de los catálogos depurados (datos/catalogos, según su manifiesto.csv)
-- ARCHIVO GENERADO por datos/depurar_catalogos.py. Ejecutar desde la carpeta raíz del proyecto:
--   psql -v ON_ERROR_STOP=1 -d imss -f sql/20_carga_catalogos.sql
\set ON_ERROR_STOP on
SET client_encoding = 'UTF8';
BEGIN;

\copy organo_desconcentrado (organo_desconcentrado_id, tipo, nombre, nombre_director, telefono, estado, especialidad_principal) FROM 'datos/catalogos/organizacion/organo_desconcentrado.csv' WITH (FORMAT csv, HEADER true)
\copy tipo_unidad_medica (tipo_unidad_medica_id, nombre, nivel_atencion) FROM 'datos/catalogos/organizacion/tipo_unidad_medica.csv' WITH (FORMAT csv, HEADER true)
\copy area_medica (area_medica_id, nombre, descripcion, categoria, admite_camas) FROM 'datos/catalogos/organizacion/area_medica.csv' WITH (FORMAT csv, HEADER true)
\copy especialidad (especialidad_id, nombre) FROM 'datos/catalogos/clinica/especialidad.csv' WITH (FORMAT csv, HEADER true)
\copy parametro (parametro_id, nombre, unidad_medida, sexo, edad_min, edad_max, valor_ref_min, valor_ref_max, valor_ref_texto) FROM 'datos/catalogos/laboratorio/parametro.csv' WITH (FORMAT csv, HEADER true)
\copy modalidad (modalidad_id, regimen, descripcion, permite_beneficiarios) FROM 'datos/catalogos/afiliacion/modalidad.csv' WITH (FORMAT csv, HEADER true)
\copy medicamento (medicamento_id, nombre, presentacion, via_administracion) FROM 'datos/catalogos/clinica/medicamento.csv' WITH (FORMAT csv, HEADER true)
\copy patron (patron_id, rfc, razon_social, calle, numero_exterior, colonia, codigo_postal, ciudad, municipio, estado, telefono, correo_electronico) FROM 'datos/catalogos/afiliacion/patron.csv' WITH (FORMAT csv, HEADER true)
\copy subdelegacion (subdelegacion_id, organo_desconcentrado_id, nombre, municipio, telefono) FROM 'datos/catalogos/organizacion/subdelegacion.csv' WITH (FORMAT csv, HEADER true)
\copy unidad_medica (unidad_medica_id, tipo_unidad_medica_id, organo_desconcentrado_id, numero_unidad, nombre, hora_apertura, hora_cierre, calle, numero_exterior, colonia, codigo_postal, ciudad, municipio, estado, telefono) FROM 'datos/catalogos/organizacion/unidad_medica.csv' WITH (FORMAT csv, HEADER true)
\copy estudio (estudio_id, clave, nombre, nivel_atencion_minimo, preparacion) FROM 'datos/catalogos/laboratorio/estudio.csv' WITH (FORMAT csv, HEADER true)
\copy estudio_laboratorio (estudio_id, grupo, muestra) FROM 'datos/catalogos/laboratorio/estudio_laboratorio.csv' WITH (FORMAT csv, HEADER true)
\copy estudio_gabinete (estudio_id, modalidad, medio_contraste) FROM 'datos/catalogos/laboratorio/estudio_gabinete.csv' WITH (FORMAT csv, HEADER true)
\copy area_unidad (area_unidad_id, unidad_medica_id, area_medica_id, piso_ala, estatus) FROM 'datos/catalogos/organizacion/area_unidad.csv' WITH (FORMAT csv, HEADER true)
\copy detalle_estudio (detalle_estudio_id, estudio_id, parametro_id) FROM 'datos/catalogos/laboratorio/detalle_estudio.csv' WITH (FORMAT csv, HEADER true)
\copy registro_patronal (registro_patronal_id, patron_id, subdelegacion_id, numero_registro, clase, fraccion, prima, estatus) FROM 'datos/catalogos/afiliacion/registro_patronal.csv' WITH (FORMAT csv, HEADER true)
\copy farmacia (farmacia_id, area_unidad_id, nombre) FROM 'datos/catalogos/clinica/farmacia.csv' WITH (FORMAT csv, HEADER true)

-- Los IDs se insertaron explícitos: avanzar las secuencias.
SELECT setval(pg_get_serial_sequence('organo_desconcentrado', 'organo_desconcentrado_id'), (SELECT max(organo_desconcentrado_id) FROM organo_desconcentrado)) \g /dev/null
SELECT setval(pg_get_serial_sequence('tipo_unidad_medica', 'tipo_unidad_medica_id'), (SELECT max(tipo_unidad_medica_id) FROM tipo_unidad_medica)) \g /dev/null
SELECT setval(pg_get_serial_sequence('area_medica', 'area_medica_id'), (SELECT max(area_medica_id) FROM area_medica)) \g /dev/null
SELECT setval(pg_get_serial_sequence('especialidad', 'especialidad_id'), (SELECT max(especialidad_id) FROM especialidad)) \g /dev/null
SELECT setval(pg_get_serial_sequence('parametro', 'parametro_id'), (SELECT max(parametro_id) FROM parametro)) \g /dev/null
SELECT setval(pg_get_serial_sequence('modalidad', 'modalidad_id'), (SELECT max(modalidad_id) FROM modalidad)) \g /dev/null
SELECT setval(pg_get_serial_sequence('medicamento', 'medicamento_id'), (SELECT max(medicamento_id) FROM medicamento)) \g /dev/null
SELECT setval(pg_get_serial_sequence('patron', 'patron_id'), (SELECT max(patron_id) FROM patron)) \g /dev/null
SELECT setval(pg_get_serial_sequence('subdelegacion', 'subdelegacion_id'), (SELECT max(subdelegacion_id) FROM subdelegacion)) \g /dev/null
SELECT setval(pg_get_serial_sequence('unidad_medica', 'unidad_medica_id'), (SELECT max(unidad_medica_id) FROM unidad_medica)) \g /dev/null
SELECT setval(pg_get_serial_sequence('estudio', 'estudio_id'), (SELECT max(estudio_id) FROM estudio)) \g /dev/null
SELECT setval(pg_get_serial_sequence('estudio_laboratorio', 'estudio_id'), (SELECT max(estudio_id) FROM estudio_laboratorio)) \g /dev/null
SELECT setval(pg_get_serial_sequence('estudio_gabinete', 'estudio_id'), (SELECT max(estudio_id) FROM estudio_gabinete)) \g /dev/null
SELECT setval(pg_get_serial_sequence('area_unidad', 'area_unidad_id'), (SELECT max(area_unidad_id) FROM area_unidad)) \g /dev/null
SELECT setval(pg_get_serial_sequence('detalle_estudio', 'detalle_estudio_id'), (SELECT max(detalle_estudio_id) FROM detalle_estudio)) \g /dev/null
SELECT setval(pg_get_serial_sequence('registro_patronal', 'registro_patronal_id'), (SELECT max(registro_patronal_id) FROM registro_patronal)) \g /dev/null
SELECT setval(pg_get_serial_sequence('farmacia', 'farmacia_id'), (SELECT max(farmacia_id) FROM farmacia)) \g /dev/null

COMMIT;
ANALYZE;
