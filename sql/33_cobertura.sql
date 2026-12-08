-- Cobertura de los catálogos en la carga completa (masiva): todo dato de catálogo se usa al menos una vez.
-- Solo lee. construir.py lo ejecuta después de la carga masiva; con la básica (5,000 derechohabientes) no aplica.
--   psql -v ON_ERROR_STOP=1 -d imss -f sql/33_cobertura.sql
-- «Usado» quiere decir que algún dato ficticio lo referencia:
--   unidad y servicio (area_unidad): personal en uno de sus consultorios o cuartos de trabajo, citas o camas ocupadas
--   área médica, tipo de unidad, órgano desconcentrado: los de un servicio o una unidad usados
--   especialidad: algún empleado · modalidad, registro patronal, patrón, subdelegación: alguna afiliación
--   medicamento: alguna receta · estudio: alguna solicitud · parámetro y renglón de estudio: algún resultado
--   bloque: algún renglón de estudio usado

CREATE TEMP VIEW cobertura AS
WITH servicio_usado AS (
         SELECT DISTINCT k.area_unidad_id FROM consultorio k JOIN empleado e USING (consultorio_id)
         UNION SELECT DISTINCT area_unidad_id FROM cita
         UNION SELECT DISTINCT k.area_unidad_id FROM cama k JOIN asigna x USING (cama_id)),
     unidad_usada AS (SELECT DISTINCT a.unidad_medica_id FROM area_unidad a JOIN servicio_usado USING (area_unidad_id)),
     renglon_usado AS (SELECT DISTINCT d.estudio_id, r.parametro_id
                         FROM resultado r JOIN detalle_solicitud d USING (detalle_solicitud_id)),
     registro_usado AS (SELECT DISTINCT registro_patronal_id FROM afiliacion)
SELECT 'unidad_medica' AS catalogo, count(*) AS filas,
       count(*) FILTER (WHERE unidad_medica_id NOT IN (SELECT unidad_medica_id FROM unidad_usada)) AS sin_uso
  FROM unidad_medica
UNION ALL
SELECT 'area_unidad', count(*), count(*) FILTER (WHERE area_unidad_id NOT IN (SELECT area_unidad_id FROM servicio_usado))
  FROM area_unidad
UNION ALL
SELECT 'area_medica', count(*),
       count(*) FILTER (WHERE area_medica_id NOT IN (SELECT a.area_medica_id FROM area_unidad a JOIN servicio_usado USING (area_unidad_id)))
  FROM area_medica
UNION ALL
SELECT 'tipo_unidad_medica', count(*),
       count(*) FILTER (WHERE tipo_unidad_medica_id NOT IN (SELECT u.tipo_unidad_medica_id FROM unidad_medica u JOIN unidad_usada USING (unidad_medica_id)))
  FROM tipo_unidad_medica
UNION ALL
SELECT 'organo_desconcentrado', count(*),
       count(*) FILTER (WHERE organo_id NOT IN (SELECT u.organo_id FROM unidad_medica u JOIN unidad_usada USING (unidad_medica_id)
                                               UNION SELECT s.ooad_id FROM subdelegacion s JOIN registro_patronal r USING (subdelegacion_id)
                                                 JOIN registro_usado USING (registro_patronal_id)))
  FROM organo_desconcentrado
UNION ALL
SELECT 'subdelegacion', count(*),
       count(*) FILTER (WHERE subdelegacion_id NOT IN (SELECT r.subdelegacion_id FROM registro_patronal r JOIN registro_usado USING (registro_patronal_id)))
  FROM subdelegacion
UNION ALL
SELECT 'especialidad', count(*), count(*) FILTER (WHERE especialidad_id NOT IN (SELECT especialidad_id FROM empleado WHERE especialidad_id IS NOT NULL))
  FROM especialidad
UNION ALL
SELECT 'modalidad', count(*), count(*) FILTER (WHERE modalidad_id NOT IN (SELECT modalidad_id FROM afiliacion))
  FROM modalidad
UNION ALL
SELECT 'registro_patronal', count(*), count(*) FILTER (WHERE registro_patronal_id NOT IN (SELECT registro_patronal_id FROM registro_usado))
  FROM registro_patronal
UNION ALL
SELECT 'patron', count(*),
       count(*) FILTER (WHERE patron_id NOT IN (SELECT r.patron_id FROM registro_patronal r JOIN registro_usado USING (registro_patronal_id)))
  FROM patron
UNION ALL
SELECT 'medicamento', count(*), count(*) FILTER (WHERE medicamento_id NOT IN (SELECT medicamento_id FROM detalle_receta))
  FROM medicamento
UNION ALL
SELECT 'estudio', count(*), count(*) FILTER (WHERE estudio_id NOT IN (SELECT estudio_id FROM detalle_solicitud))
  FROM estudio
UNION ALL
SELECT 'parametro', count(*), count(*) FILTER (WHERE parametro_id NOT IN (SELECT parametro_id FROM resultado))
  FROM parametro
UNION ALL
SELECT 'detalle_estudio', count(*),
       count(*) FILTER (WHERE (estudio_id, parametro_id) NOT IN (SELECT estudio_id, parametro_id FROM renglon_usado))
  FROM detalle_estudio
UNION ALL
SELECT 'bloque', count(*),
       count(*) FILTER (WHERE bloque_id NOT IN (SELECT de.bloque_id FROM detalle_estudio de JOIN renglon_usado USING (estudio_id, parametro_id)
                                                 WHERE de.bloque_id IS NOT NULL))
  FROM bloque;

SELECT * FROM cobertura;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM cobertura WHERE sin_uso > 0) THEN
        RAISE EXCEPTION 'Datos de catálogo sin usar en la carga completa: %',
              (SELECT string_agg(format('%s (%s de %s)', catalogo, sin_uso, filas), '; ') FROM cobertura WHERE sin_uso > 0);
    END IF;
END $$;
