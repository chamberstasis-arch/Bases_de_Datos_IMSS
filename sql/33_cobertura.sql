-- Cobertura de los catálogos en la carga completa (masiva): todo dato de catálogo se usa al menos una vez.
-- Solo lee. construir.py lo ejecuta después de la carga masiva; con la básica (5,000 derechohabientes) no aplica.
--   psql -v ON_ERROR_STOP=1 -d imss -f sql/33_cobertura.sql
-- «Usado» quiere decir que algún dato ficticio lo referencia:
--   unidad y servicio (area_unidad): personal en uno de sus consultorios o cuartos de trabajo, citas o camas ocupadas
--   Atención Médica Continua de una UMF: alguna cita (las 380 del criterio del equipo, docs/catalogos.md)
--   área médica, tipo de unidad, órgano desconcentrado: los de un servicio o una unidad usados
--   especialidad: algún empleado · modalidad, registro patronal, patrón, subdelegación: alguna afiliación
-- No cuentan los datos que el propio catálogo hace imposibles de usar:
--   renglones de estudio cuyo rango de sexo o edad no cabe en el del estudio (regla_estudios), y los parámetros que
--   solo están en renglones así (los 7 del Perfil Prenatal con rangos de hombres y de niños ya no se cargan:
--   comun.renglones_fuera_del_estudio; la exención queda por si otro catálogo los trae).
-- Las modalidades sin ningún registro patronal que las admita (regla_modalidad_registro) no pueden usarse sin romper
-- la regla de modalidad y registro: no cuentan.
-- Las áreas médicas que ninguna unidad tiene en area_unidad (hoy las 61 a 64) no pueden usarse: no cuentan. Queda
-- pendiente asignarlas a sus unidades con fuente (docs/catalogos.md).
--   medicamento: alguna receta · estudio: alguna solicitud · parámetro y renglón de estudio: algún resultado

CREATE TEMP VIEW cobertura AS
WITH servicio_usado AS (
         SELECT DISTINCT k.area_unidad_id FROM consultorio k JOIN empleado e USING (consultorio_id)
         UNION SELECT DISTINCT area_unidad_id FROM cita
         UNION SELECT DISTINCT k.area_unidad_id FROM cama k JOIN asigna x USING (cama_id)),
     unidad_usada AS (SELECT DISTINCT a.unidad_medica_id FROM area_unidad a JOIN servicio_usado USING (area_unidad_id)),
     renglon_usado AS (SELECT DISTINCT d.estudio_id, r.parametro_id
                         FROM resultado r JOIN detalle_solicitud d USING (detalle_solicitud_id)),
     registro_usado AS (SELECT DISTINCT registro_patronal_id FROM afiliacion),
     -- renglones que algún paciente admitido para el estudio puede usar (sexo y edad del parámetro dentro de los del estudio)
     renglon_posible AS (SELECT d.estudio_id, d.parametro_id
                           FROM detalle_estudio d JOIN estudio e USING (estudio_id) JOIN parametro p USING (parametro_id)
                           LEFT JOIN regla_estudios x ON x.estudio = e.nombre
                          WHERE x.estudio IS NULL
                             OR ((x.sexo IS NULL OR p.sexo IN ('A', x.sexo))
                                 AND p.edad_min <= x.edad_max AND coalesce(p.edad_max, 999) >= x.edad_min))
SELECT 'unidad_medica' AS catalogo, count(*) AS filas,
       count(*) FILTER (WHERE unidad_medica_id NOT IN (SELECT unidad_medica_id FROM unidad_usada)) AS sin_uso
  FROM unidad_medica
UNION ALL
SELECT 'area_unidad', count(*), count(*) FILTER (WHERE area_unidad_id NOT IN (SELECT area_unidad_id FROM servicio_usado))
  FROM area_unidad
UNION ALL
SELECT 'area_unidad: Atención Médica Continua de una UMF (con citas)', count(*),
       count(*) FILTER (WHERE NOT EXISTS (SELECT 1 FROM cita c WHERE c.area_unidad_id = a.area_unidad_id))
  FROM area_unidad a JOIN area_medica m USING (area_medica_id) JOIN unidad_medica u USING (unidad_medica_id)
 WHERE m.nombre = 'Atención Médica Continua' AND u.tipo_unidad_medica_id = 30  -- UMF
UNION ALL
SELECT 'area_medica (con alguna unidad)', count(*),
       count(*) FILTER (WHERE area_medica_id NOT IN (SELECT a.area_medica_id FROM area_unidad a JOIN servicio_usado USING (area_unidad_id)))
  FROM area_medica m
 WHERE EXISTS (SELECT 1 FROM area_unidad a WHERE a.area_medica_id = m.area_medica_id)
UNION ALL
SELECT 'tipo_unidad_medica (con unidades)', count(*),
       count(*) FILTER (WHERE tipo_unidad_medica_id NOT IN (SELECT u.tipo_unidad_medica_id FROM unidad_medica u JOIN unidad_usada USING (unidad_medica_id)))
  FROM tipo_unidad_medica t WHERE EXISTS (SELECT 1 FROM unidad_medica u WHERE u.tipo_unidad_medica_id = t.tipo_unidad_medica_id)
UNION ALL
SELECT 'organo_desconcentrado', count(*),
       count(*) FILTER (WHERE organo_desconcentrado_id NOT IN (SELECT u.organo_desconcentrado_id FROM unidad_medica u JOIN unidad_usada USING (unidad_medica_id)
                                               UNION SELECT s.organo_desconcentrado_id FROM subdelegacion s JOIN registro_patronal r USING (subdelegacion_id)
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
SELECT 'modalidad (con registro patronal)', count(*), count(*) FILTER (WHERE modalidad_id NOT IN (SELECT modalidad_id FROM afiliacion))
  FROM modalidad m
 WHERE EXISTS (SELECT 1 FROM regla_modalidad_registro x JOIN registro_patronal r ON fn_modalidad_registro(r.numero_registro) = x.registro
                WHERE x.modalidad = m.modalidad_id)
UNION ALL
SELECT 'registro_patronal', count(*), count(*) FILTER (WHERE registro_patronal_id NOT IN (SELECT registro_patronal_id FROM registro_usado))
  FROM registro_patronal
UNION ALL
SELECT 'patron', count(*),
       count(*) FILTER (WHERE patron_id NOT IN (SELECT r.patron_id FROM registro_patronal r JOIN registro_usado USING (registro_patronal_id)))
  FROM patron
UNION ALL
-- solo los que tienen su posología en datos/reglas/medicamentos.csv (vista regla_medicamentos): el catálogo ampliado (M5) trae
-- unas 1,700 claves más que no se recetan
SELECT 'medicamento (con regla)', count(*), count(*) FILTER (WHERE medicamento_id NOT IN (SELECT medicamento_id FROM detalle_receta))
  FROM medicamento m
 WHERE EXISTS (SELECT 1 FROM regla_medicamentos x WHERE x.dosis_maxima_dia IS NOT NULL AND lower(m.nombre) ~ x.patron
                  AND (x.presentacion IS NULL OR lower(m.presentacion) ~ x.presentacion))
   -- las exentas (datos/reglas/medicamentos_exencion*.csv: no se recetan en consulta externa) no cuentan
   AND NOT EXISTS (SELECT 1 FROM regla_medicamentos_exencion e WHERE lower(e.nombre) = lower(m.nombre) AND lower(e.presentacion) = lower(m.presentacion))
UNION ALL
SELECT 'estudio', count(*), count(*) FILTER (WHERE estudio_id NOT IN (SELECT estudio_id FROM detalle_solicitud))
  FROM estudio
UNION ALL
SELECT 'parametro (aplicable)', count(*), count(*) FILTER (WHERE parametro_id NOT IN (SELECT parametro_id FROM resultado))
  FROM parametro WHERE parametro_id IN (SELECT parametro_id FROM renglon_posible)
UNION ALL
SELECT 'detalle_estudio (aplicable)', count(*),
       count(*) FILTER (WHERE (estudio_id, parametro_id) NOT IN (SELECT estudio_id, parametro_id FROM renglon_usado))
  FROM detalle_estudio WHERE (estudio_id, parametro_id) IN (SELECT estudio_id, parametro_id FROM renglon_posible);

SELECT * FROM cobertura;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM cobertura WHERE sin_uso > 0) THEN
        RAISE EXCEPTION 'Datos de catálogo sin usar en la carga completa: %',
              (SELECT string_agg(format('%s (%s de %s)', catalogo, sin_uso, filas), '; ') FROM cobertura WHERE sin_uso > 0);
    END IF;
END $$;
