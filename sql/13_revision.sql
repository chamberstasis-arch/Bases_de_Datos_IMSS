-- Revisión en bloque de todas las reglas del modelo. Cada función devuelve (regla, violaciones); todo debe dar 0.
--
--   fn_revisar_reglas()        las reglas de los disparadores de 11_reglas.sql, sobre todas las filas a la vez
--   fn_revisar_cardinalidad()  llaves y cardinalidades del E-R: los mínimos y máximos que una llave foránea o un
--                              UNIQUE no alcanzan a exigir (un expediente por derechohabiente, toda receta con
--                              medicamentos, toda estancia cubierta por camas sin huecos…)
--   fn_revisar_coherencia()    reglas de negocio entre módulos: derecho a servicio, defunciones, bajas, la misma
--                              unidad para la cita, su médico, su cama y su farmacia, el orden de las fechas…
--   fn_exigir_reglas()         lanza un error si cualquiera de las tres encuentra algo. Las dos cargas de datos
--                              ficticios (sql/21 básica y sql/22 masiva) la llaman antes del COMMIT: si los datos
--                              no cumplen, no se guarda nada.
-- Ninguna depende de la fecha actual (la fecha de corte se toma de los datos: la última cita ya ocurrida), así que
-- siguen dando 0 aunque pase el tiempo y la base se puede construir en cualquier fecha.

CREATE FUNCTION public.fn_revisar_reglas() RETURNS TABLE (regla text, violaciones bigint) LANGUAGE sql STABLE AS $$
SELECT 'Órgano OOAD y UMAE a la vez', count(*)
  FROM organizacion.ooad o JOIN organizacion.umae u USING (organo_id)
UNION ALL
SELECT 'Derechohabiente identificado sin subtipo', count(*)
  FROM derechohabiencia.derechohabiente d
 WHERE d.identificado
   AND NOT EXISTS (SELECT 1 FROM derechohabiencia.asegurado x WHERE x.derechohabiente_id = d.derechohabiente_id)
   AND NOT EXISTS (SELECT 1 FROM derechohabiencia.beneficiario x WHERE x.derechohabiente_id = d.derechohabiente_id)
UNION ALL
SELECT 'Beneficiario vigente de un asegurado cuya modalidad no admite beneficiarios', count(*)
  FROM derechohabiencia.registro_beneficiario r
  JOIN (SELECT a.asegurado_id FROM afiliacion.afiliacion a JOIN afiliacion.modalidad m USING (modalidad_id)
         WHERE a.fecha_baja IS NULL GROUP BY a.asegurado_id
        HAVING count(*) FILTER (WHERE m.permite_beneficiarios) = 0) s USING (asegurado_id)
 WHERE r.fecha_fin_vigencia IS NULL
UNION ALL
SELECT 'Cita atendida por alguien que no es médico', count(*)
  FROM consulta.cita c JOIN personal.empleado e ON e.empleado_id = c.empleado_id
 WHERE e.puesto <> 'medico'
UNION ALL
SELECT 'Cita en un consultorio de otra área', count(*)
  FROM consulta.cita c JOIN organizacion.consultorio k ON k.consultorio_id = c.consultorio_id
 WHERE k.area_unidad_id <> c.area_unidad_id
UNION ALL
SELECT 'Médico asignado a un consultorio de otra área', count(*)
  FROM personal.empleado e JOIN organizacion.consultorio k ON k.consultorio_id = e.consultorio_id
 WHERE k.area_unidad_id IS DISTINCT FROM e.area_unidad_id
UNION ALL
SELECT 'Urgencia de una cita que no es de urgencia, o con egreso antes de la cita', count(*)
  FROM consulta.urgencia u JOIN consulta.cita c ON c.cita_id = u.cita_id
 WHERE c.tipo <> 'urgencia' OR u.fecha_hora_egreso < c.fecha_hora
UNION ALL
SELECT 'Receta surtida con un medicamento que la farmacia no almacena', count(*)
  FROM farmacia.receta r JOIN farmacia.detalle_receta d ON d.receta_id = r.receta_id
 WHERE r.farmacia_id IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM farmacia.almacena a WHERE a.farmacia_id = r.farmacia_id AND a.medicamento_id = d.medicamento_id)
UNION ALL
SELECT 'Estudio cuyo tipo no es la categoría de su área', count(*)
  FROM laboratorio.estudio e JOIN organizacion.area_medica m ON m.area_medica_id = e.area_medica_id
 WHERE m.categoria <> e.tipo
UNION ALL
SELECT 'Solicitud recibida en un área de otra categoría', count(*)
  FROM laboratorio.solicitud_estudio s JOIN organizacion.area_unidad a ON a.area_unidad_id = s.area_unidad_id
  JOIN organizacion.area_medica m ON m.area_medica_id = a.area_medica_id
 WHERE m.categoria <> s.tipo_solicitud
UNION ALL
SELECT 'Detalle de solicitud de otro tipo, área o unidad, o realizado o liberado por quien no puede', count(*)
  FROM laboratorio.detalle_solicitud d
  JOIN laboratorio.estudio e ON e.estudio_id = d.estudio_id
  JOIN laboratorio.solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id
  JOIN organizacion.area_unidad ar ON ar.area_unidad_id = s.area_unidad_id
  JOIN organizacion.area_unidad ad ON ad.area_unidad_id = d.area_unidad_id
  LEFT JOIN personal.empleado l ON l.empleado_id = d.empleado_libera_id
  LEFT JOIN personal.empleado z ON z.empleado_id = d.empleado_realiza_id
 WHERE e.tipo <> s.tipo_solicitud OR ad.area_medica_id <> e.area_medica_id OR ad.unidad_medica_id <> ar.unidad_medica_id
    OR (d.empleado_libera_id IS NOT NULL AND l.puesto NOT IN ('laboratorista', 'tecnico_radiologo', 'quimico'))
    OR (d.empleado_realiza_id IS NOT NULL AND z.puesto NOT IN ('laboratorista', 'tecnico_radiologo', 'quimico'))
UNION ALL
SELECT 'Subtipo de detalle que no corresponde al tipo del estudio', count(*)
  FROM (SELECT detalle_solicitud_id, 'laboratorio' AS esperado FROM laboratorio.detalle_laboratorio
        UNION ALL SELECT detalle_solicitud_id, 'gabinete' FROM laboratorio.detalle_gabinete) x
  JOIN laboratorio.detalle_solicitud d ON d.detalle_solicitud_id = x.detalle_solicitud_id
  JOIN laboratorio.estudio e ON e.estudio_id = d.estudio_id
 WHERE e.tipo <> x.esperado
UNION ALL
SELECT 'Detalle de solicitud sin subtipo', count(*)
  FROM laboratorio.detalle_solicitud d
 WHERE NOT EXISTS (SELECT 1 FROM laboratorio.detalle_laboratorio x WHERE x.detalle_solicitud_id = d.detalle_solicitud_id)
   AND NOT EXISTS (SELECT 1 FROM laboratorio.detalle_gabinete x WHERE x.detalle_solicitud_id = d.detalle_solicitud_id)
UNION ALL
SELECT 'Parámetro con dos rangos de referencia para el mismo sexo y edad', count(*)
  FROM laboratorio.parametro a
  JOIN laboratorio.parametro b ON b.nombre = a.nombre AND b.parametro_id > a.parametro_id
 WHERE (a.sexo = b.sexo OR 'A' IN (a.sexo, b.sexo))
   AND a.edad_min <= coalesce(b.edad_max, 32767) AND b.edad_min <= coalesce(a.edad_max, 32767)
UNION ALL
SELECT 'Resultado con un parámetro que no corresponde al sexo o a la edad del paciente', count(*)
  FROM laboratorio.resultado r
  JOIN laboratorio.detalle_estudio de ON de.detalle_estudio_id = r.detalle_estudio_id
  JOIN laboratorio.parametro p ON p.parametro_id = de.parametro_id
  JOIN laboratorio.detalle_solicitud d ON d.detalle_solicitud_id = r.detalle_solicitud_id
  JOIN laboratorio.solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id
  JOIN consulta.cita c ON c.cita_id = s.cita_id
  JOIN derechohabiencia.derechohabiente h ON h.derechohabiente_id = c.derechohabiente_id
 WHERE NOT laboratorio.fn_parametro_aplica(p.sexo, p.edad_min, p.edad_max, h.sexo, h.fecha_nacimiento, s.fecha_orden)
UNION ALL
SELECT 'Resultado de un parámetro que no es del estudio', count(*)
  FROM laboratorio.resultado r JOIN laboratorio.detalle_solicitud d ON d.detalle_solicitud_id = r.detalle_solicitud_id
  JOIN laboratorio.detalle_estudio de ON de.detalle_estudio_id = r.detalle_estudio_id
 WHERE de.estudio_id <> d.estudio_id
UNION ALL
SELECT 'Paciente con más de un ingreso sin egreso', count(*)
  FROM (SELECT c.derechohabiente_id FROM hospitalizacion.ingreso i JOIN consulta.cita c ON c.cita_id = i.cita_id
         WHERE NOT EXISTS (SELECT 1 FROM hospitalizacion.egreso e WHERE e.ingreso_id = i.ingreso_id)
         GROUP BY c.derechohabiente_id HAVING count(*) > 1) x
UNION ALL
SELECT 'Ingreso sin cama', count(*)
  FROM hospitalizacion.ingreso i
 WHERE NOT EXISTS (SELECT 1 FROM hospitalizacion.asigna a WHERE a.ingreso_id = i.ingreso_id)
UNION ALL
SELECT 'Egreso anterior al ingreso', count(*)
  FROM hospitalizacion.egreso e JOIN hospitalizacion.ingreso i ON i.ingreso_id = e.ingreso_id
 WHERE e.fecha_hora < i.fecha_hora_ingreso
UNION ALL
SELECT 'Cama en un área que no admite camas', count(*)
  FROM hospitalizacion.cama c JOIN organizacion.area_unidad a ON a.area_unidad_id = c.area_unidad_id
  JOIN organizacion.area_medica m ON m.area_medica_id = a.area_medica_id
 WHERE NOT m.admite_camas
UNION ALL
SELECT 'Asignación de una cama no censable', count(*)
  FROM hospitalizacion.asigna a JOIN hospitalizacion.cama c ON c.cama_id = a.cama_id
 WHERE NOT c.censable
UNION ALL
SELECT 'Médico tratante que no es médico', count(*)
  FROM hospitalizacion.medico_trata t JOIN personal.empleado e ON e.empleado_id = t.empleado_id
 WHERE e.puesto <> 'medico'
UNION ALL
SELECT 'Nota médica redactada por alguien que no es médico', count(*)
  FROM expediente.nota_medica n JOIN personal.empleado e ON e.empleado_id = n.empleado_id
 WHERE e.puesto <> 'medico'
UNION ALL
SELECT 'Nota médica con los dos subtipos', count(*)
  FROM expediente.nota_consulta a JOIN expediente.nota_urgencia b ON b.nota_medica_id = a.nota_medica_id
UNION ALL
SELECT 'Nota de otro contexto que su subtipo, o de otro paciente que el de su cita', count(*)
  FROM (SELECT nota_medica_id, cita_id, 'consulta' AS esperado FROM expediente.nota_consulta
        UNION ALL SELECT nota_medica_id, cita_id, 'urgencias' FROM expediente.nota_urgencia) x
  JOIN expediente.nota_medica n ON n.nota_medica_id = x.nota_medica_id
  JOIN expediente.tipo_nota t ON t.tipo_nota_id = n.tipo_nota_id
  JOIN expediente.expediente e ON e.expediente_id = n.expediente_id
  JOIN consulta.cita c ON c.cita_id = x.cita_id
 WHERE t.contexto <> x.esperado OR c.derechohabiente_id <> e.derechohabiente_id
UNION ALL
SELECT 'Nota médica sin subtipo', count(*)
  FROM expediente.nota_medica n
 WHERE NOT EXISTS (SELECT 1 FROM expediente.nota_consulta x WHERE x.nota_medica_id = n.nota_medica_id)
   AND NOT EXISTS (SELECT 1 FROM expediente.nota_urgencia x WHERE x.nota_medica_id = n.nota_medica_id)
UNION ALL
SELECT 'Incapacidad de quien no es asegurado, o autorizada por quien no es médico', count(*)
  FROM incapacidad.incapacidad i JOIN consulta.cita c ON c.cita_id = i.cita_id
  LEFT JOIN derechohabiencia.asegurado a ON a.derechohabiente_id = c.derechohabiente_id
  LEFT JOIN personal.empleado e ON e.empleado_id = i.empleado_autoriza_id
 WHERE a.derechohabiente_id IS NULL OR (i.empleado_autoriza_id IS NOT NULL AND e.puesto <> 'medico')
UNION ALL
SELECT 'Incapacidad que cubre un empleo ajeno o no vigente al iniciar', count(*)
  FROM incapacidad.cubre_empleo x JOIN incapacidad.incapacidad i ON i.incapacidad_id = x.incapacidad_id
  JOIN consulta.cita c ON c.cita_id = i.cita_id JOIN afiliacion.afiliacion a ON a.afiliacion_id = x.afiliacion_id
 WHERE a.asegurado_id <> c.derechohabiente_id OR i.fecha_inicio < a.fecha_inicio_vigencia
    OR i.fecha_inicio > a.fecha_baja OR i.fecha_inicio > a.fecha_fin_vigencia
UNION ALL
SELECT 'Incapacidad que no cubre empleo', count(*)
  FROM incapacidad.incapacidad i
 WHERE NOT EXISTS (SELECT 1 FROM incapacidad.cubre_empleo x WHERE x.incapacidad_id = i.incapacidad_id)
$$;
COMMENT ON FUNCTION public.fn_revisar_reglas() IS
    'Las reglas de los disparadores de 11_reglas.sql, revisadas sobre todas las filas a la vez (todas deben dar 0)';

CREATE FUNCTION public.fn_revisar_cardinalidad() RETURNS TABLE (regla text, violaciones bigint) LANGUAGE sql STABLE AS $$
-- ---- Llaves: que la base las tenga todas activas y que las secuencias no vayan detrás de los datos
SELECT 'Llaves: llave foránea, UNIQUE o CHECK sin validar, o índice inválido', count(*)
  FROM (SELECT 1 FROM pg_constraint k JOIN pg_namespace n ON n.oid = k.connamespace
         WHERE NOT k.convalidated AND n.nspname NOT IN ('pg_catalog', 'information_schema')
        UNION ALL
        SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid JOIN pg_namespace n ON n.oid = c.relnamespace
         WHERE NOT (i.indisvalid AND i.indisready) AND n.nspname NOT IN ('pg_catalog', 'information_schema')) x
UNION ALL
SELECT 'Llaves: secuencia por debajo del mayor ID de su tabla (el siguiente INSERT chocaría)', count(*)
  FROM pg_depend d
  JOIN pg_class s ON s.oid = d.objid AND s.relkind = 'S'
  JOIN pg_namespace n ON n.oid = s.relnamespace
  JOIN pg_sequences q ON q.schemaname = n.nspname AND q.sequencename = s.relname
  JOIN pg_attribute a ON a.attrelid = d.refobjid AND a.attnum = d.refobjsubid
 WHERE d.classid = 'pg_class'::regclass AND d.refclassid = 'pg_class'::regclass AND d.deptype = 'a'
   AND (xpath('/row/m/text()', query_to_xml(format('SELECT max(%I) AS m FROM %s', a.attname, d.refobjid::regclass),
                                            false, true, '')))[1]::text::bigint > coalesce(q.last_value, 0)
UNION ALL
SELECT 'Llaves: número de consultorio repetido en la misma unidad médica', count(*)
  FROM (SELECT a.unidad_medica_id, k.numero FROM organizacion.consultorio k JOIN organizacion.area_unidad a USING (area_unidad_id)
         GROUP BY a.unidad_medica_id, k.numero HAVING count(*) > 1) x
-- ---- Derechohabiencia
UNION ALL
SELECT 'Abre (1:1): derechohabiente sin expediente', count(*)
  FROM derechohabiencia.derechohabiente d
 WHERE NOT EXISTS (SELECT 1 FROM expediente.expediente x WHERE x.derechohabiente_id = d.derechohabiente_id)
UNION ALL
SELECT 'Abre (1:1): derechohabiente con más de un expediente', count(*)
  FROM (SELECT derechohabiente_id FROM expediente.expediente GROUP BY derechohabiente_id HAVING count(*) > 1) x
UNION ALL
SELECT 'Cotiza (1:N): asegurado sin ninguna afiliación', count(*)
  FROM derechohabiencia.asegurado a
 WHERE NOT EXISTS (SELECT 1 FROM afiliacion.afiliacion f WHERE f.asegurado_id = a.derechohabiente_id)
UNION ALL
SELECT 'Es inscrito (1:N): beneficiario sin registro con un asegurado', count(*)
  FROM derechohabiencia.beneficiario b
 WHERE NOT EXISTS (SELECT 1 FROM derechohabiencia.registro_beneficiario r WHERE r.beneficiario_id = b.derechohabiente_id)
UNION ALL
SELECT 'Registra: el mismo beneficiario registrado dos veces a la vez con el mismo asegurado', count(*)
  FROM derechohabiencia.registro_beneficiario a
  JOIN derechohabiencia.registro_beneficiario b
    ON b.asegurado_id = a.asegurado_id AND b.beneficiario_id = a.beneficiario_id
   AND b.registro_beneficiario_id > a.registro_beneficiario_id
 WHERE a.fecha_alta <= coalesce(b.fecha_fin_vigencia, 'infinity') AND b.fecha_alta <= coalesce(a.fecha_fin_vigencia, 'infinity')
UNION ALL
SELECT 'Califica: parentesco que no corresponde a la edad o al sexo del beneficiario', count(*)
  FROM derechohabiencia.registro_beneficiario r
  JOIN derechohabiencia.derechohabiente b ON b.derechohabiente_id = r.beneficiario_id
  JOIN derechohabiencia.derechohabiente t ON t.derechohabiente_id = r.asegurado_id
 WHERE r.fecha_alta < b.fecha_nacimiento
    OR (r.parentesco IN ('HIJO', 'HEST', 'HINC') AND b.fecha_nacimiento < t.fecha_nacimiento + INTERVAL '12 years')
    OR (r.parentesco = 'HIJO' AND coalesce(r.fecha_fin_vigencia, 'infinity') >= b.fecha_nacimiento + INTERVAL '16 years')
    OR (r.parentesco = 'HEST' AND (r.fecha_alta < b.fecha_nacimiento + INTERVAL '16 years'
                                   OR coalesce(r.fecha_fin_vigencia, 'infinity') > b.fecha_nacimiento + INTERVAL '25 years'))
    OR (r.parentesco IN ('PADR', 'MADR') AND (b.fecha_nacimiento > t.fecha_nacimiento - INTERVAL '12 years'
                                              OR b.sexo <> CASE r.parentesco WHEN 'PADR' THEN 'H' ELSE 'M' END))
    OR (r.parentesco IN ('CONY', 'CONC', 'UCIV') AND r.fecha_alta < b.fecha_nacimiento + INTERVAL '18 years')
UNION ALL
SELECT 'Se adscribe (1:N): derechohabiente identificado sin adscripción', count(*)
  FROM derechohabiencia.derechohabiente d
 WHERE d.identificado
   AND NOT EXISTS (SELECT 1 FROM derechohabiencia.adscripcion a WHERE a.derechohabiente_id = d.derechohabiente_id)
UNION ALL
SELECT 'Se adscribe: dos adscripciones del mismo derechohabiente en el mismo periodo', count(*)
  FROM derechohabiencia.adscripcion a
  JOIN derechohabiencia.adscripcion b ON b.derechohabiente_id = a.derechohabiente_id AND b.adscripcion_id > a.adscripcion_id
 WHERE a.fecha_inicio <= coalesce(b.fecha_fin, 'infinity') AND b.fecha_inicio <= coalesce(a.fecha_fin, 'infinity')
-- ---- Consulta y expediente
UNION ALL
SELECT 'Cita ES urgencia: cita de tipo urgencia sin su registro de urgencia', count(*)
  FROM consulta.cita c
 WHERE c.tipo = 'urgencia' AND NOT EXISTS (SELECT 1 FROM consulta.urgencia u WHERE u.cita_id = c.cita_id)
UNION ALL
SELECT 'Clasificada (1:N): urgencia sin triage', count(*)
  FROM consulta.urgencia u
 WHERE NOT EXISTS (SELECT 1 FROM consulta.triage t WHERE t.cita_id = u.cita_id)
UNION ALL
SELECT 'Genera / Describe: cita atendida (o en atención) sin nota médica', count(*)
  FROM consulta.cita c
 WHERE c.estado IN ('atendida', 'en_atencion')
   AND NOT EXISTS (SELECT 1 FROM expediente.nota_consulta n WHERE n.cita_id = c.cita_id)
   AND NOT EXISTS (SELECT 1 FROM expediente.nota_urgencia n WHERE n.cita_id = c.cita_id)
-- ---- Farmacia y laboratorio
UNION ALL
SELECT 'Detalla (1:N): receta sin medicamentos', count(*)
  FROM farmacia.receta r
 WHERE NOT EXISTS (SELECT 1 FROM farmacia.detalle_receta d WHERE d.receta_id = r.receta_id)
UNION ALL
SELECT 'Desglosa (1:N): solicitud de estudios sin estudios', count(*)
  FROM laboratorio.solicitud_estudio s
 WHERE NOT EXISTS (SELECT 1 FROM laboratorio.detalle_solicitud d WHERE d.solicitud_estudio_id = s.solicitud_estudio_id)
UNION ALL
-- de cada parámetro, el renglón que corresponde al sexo y a la edad del paciente el día de la orden
SELECT 'Arroja: estudio de laboratorio liberado al que le faltan resultados de sus parámetros', count(DISTINCT d.detalle_solicitud_id)
  FROM laboratorio.detalle_laboratorio l
  JOIN laboratorio.detalle_solicitud d ON d.detalle_solicitud_id = l.detalle_solicitud_id
  JOIN laboratorio.solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id
  JOIN consulta.cita c ON c.cita_id = s.cita_id
  JOIN derechohabiencia.derechohabiente h ON h.derechohabiente_id = c.derechohabiente_id
  JOIN laboratorio.detalle_estudio de ON de.estudio_id = d.estudio_id
  JOIN laboratorio.parametro p ON p.parametro_id = de.parametro_id
 WHERE d.fecha_hora_validacion IS NOT NULL
   AND laboratorio.fn_parametro_aplica(p.sexo, p.edad_min, p.edad_max, h.sexo, h.fecha_nacimiento, s.fecha_orden)
   AND NOT EXISTS (SELECT 1 FROM laboratorio.resultado r
                    WHERE r.detalle_solicitud_id = d.detalle_solicitud_id AND r.detalle_estudio_id = de.detalle_estudio_id)
UNION ALL
SELECT 'Arroja: resultado de un estudio que no se ha liberado', count(*)
  FROM laboratorio.detalle_solicitud d
 WHERE d.fecha_hora_validacion IS NULL
   AND EXISTS (SELECT 1 FROM laboratorio.resultado r WHERE r.detalle_solicitud_id = d.detalle_solicitud_id)
-- ---- Hospitalización
UNION ALL
SELECT 'Es atendido por (1:N): ingreso sin médico tratante', count(*)
  FROM hospitalizacion.ingreso i
 WHERE NOT EXISTS (SELECT 1 FROM hospitalizacion.medico_trata t WHERE t.ingreso_id = i.ingreso_id AND t.rol = 'tratante')
UNION ALL
SELECT 'Asigna: estancia con huecos o traslapes de cama (las camas cubren del ingreso al egreso)', count(*)
  FROM (SELECT a.ingreso_id, a.fecha_hora_inicio, a.fecha_hora_fin,
               lag(a.fecha_hora_fin) OVER w AS fin_anterior, row_number() OVER w AS n,
               lead(a.asigna_id) OVER w IS NULL AS ultima
          FROM hospitalizacion.asigna a
        WINDOW w AS (PARTITION BY a.ingreso_id ORDER BY a.fecha_hora_inicio)) a
  JOIN hospitalizacion.ingreso i USING (ingreso_id)
  LEFT JOIN hospitalizacion.egreso e USING (ingreso_id)
 WHERE (a.n = 1 AND a.fecha_hora_inicio <> i.fecha_hora_ingreso)
    OR (a.n > 1 AND a.fecha_hora_inicio IS DISTINCT FROM a.fin_anterior)
    OR (a.ultima AND a.fecha_hora_fin IS DISTINCT FROM e.fecha_hora)
UNION ALL
SELECT 'Deriva: urgencia con destino hospitalización sin ingreso, o ingreso por urgencias sin ese destino', count(*)
  FROM (SELECT u.cita_id FROM consulta.urgencia u
         WHERE u.destino = 'hospitalizacion'
           AND NOT EXISTS (SELECT 1 FROM hospitalizacion.ingreso i WHERE i.cita_id = u.cita_id)
        UNION ALL
        SELECT i.cita_id FROM hospitalizacion.ingreso i
         WHERE (i.via_procedencia = 'urgencias')
               <> EXISTS (SELECT 1 FROM consulta.urgencia u WHERE u.cita_id = i.cita_id AND u.destino = 'hospitalizacion')) x
UNION ALL
SELECT 'Defunción registrada más de una vez para la misma persona (en urgencias y en hospitalización)', count(*)
  FROM (SELECT m.derechohabiente_id
          FROM (SELECT c.derechohabiente_id FROM consulta.urgencia u JOIN consulta.cita c USING (cita_id)
                 WHERE u.destino = 'defuncion'
                UNION ALL
                SELECT c.derechohabiente_id FROM hospitalizacion.egreso e JOIN hospitalizacion.ingreso i USING (ingreso_id)
                  JOIN consulta.cita c USING (cita_id) WHERE e.tipo_egreso = 'defuncion') m
         GROUP BY m.derechohabiente_id
        HAVING count(*) > 1) x
$$;
COMMENT ON FUNCTION public.fn_revisar_cardinalidad() IS
    'Llaves y cardinalidades del E-R que una llave foránea o un UNIQUE no exigen (todas deben dar 0)';

CREATE FUNCTION public.fn_revisar_coherencia() RETURNS TABLE (regla text, violaciones bigint) LANGUAGE sql STABLE AS $$
WITH corte AS (SELECT max(fecha_hora) AS t FROM consulta.cita WHERE estado <> 'programada'),   -- fecha de corte de los datos
     muertes AS (SELECT c.derechohabiente_id, u.fecha_hora_egreso AS cuando
                   FROM consulta.urgencia u JOIN consulta.cita c USING (cita_id) WHERE u.destino = 'defuncion'
                 UNION ALL
                 SELECT c.derechohabiente_id, e.fecha_hora FROM hospitalizacion.egreso e
                   JOIN hospitalizacion.ingreso i USING (ingreso_id) JOIN consulta.cita c USING (cita_id)
                  WHERE e.tipo_egreso = 'defuncion')
-- ---- Derechohabiencia y afiliación
-- El estatus guardado vale a la fecha de corte (el día siguiente a la última cita ocurrida), no a la de hoy
SELECT 'Estatus del derechohabiente distinto de su derecho a la fecha de corte', count(*)
  FROM derechohabiencia.derechohabiente d, (SELECT t::date + 1 AS dia FROM corte) h
 WHERE (d.estatus = 'vigente') <> (d.estatus <> 'baja' AND (
       EXISTS (SELECT 1 FROM afiliacion.afiliacion a WHERE a.asegurado_id = d.derechohabiente_id
                  AND a.fecha_baja IS NULL AND coalesce(a.fecha_fin_vigencia, 'infinity') >= h.dia)
    OR EXISTS (SELECT 1 FROM derechohabiencia.registro_beneficiario r
                 JOIN afiliacion.afiliacion a ON a.asegurado_id = r.asegurado_id
                      AND a.fecha_baja IS NULL AND coalesce(a.fecha_fin_vigencia, 'infinity') >= h.dia
                WHERE r.beneficiario_id = d.derechohabiente_id AND coalesce(r.fecha_fin_vigencia, 'infinity') >= h.dia)))
UNION ALL
SELECT 'Derechohabiente dado de baja con afiliación, registro de beneficiario o adscripción abiertos', count(*)
  FROM derechohabiencia.derechohabiente d, corte
 WHERE d.estatus = 'baja'
   AND (EXISTS (SELECT 1 FROM afiliacion.afiliacion a WHERE a.asegurado_id = d.derechohabiente_id AND a.fecha_baja IS NULL)
     OR EXISTS (SELECT 1 FROM derechohabiencia.adscripcion a WHERE a.derechohabiente_id = d.derechohabiente_id AND a.fecha_fin IS NULL)
     OR EXISTS (SELECT 1 FROM derechohabiencia.registro_beneficiario r WHERE r.beneficiario_id = d.derechohabiente_id
                   AND coalesce(r.fecha_fin_vigencia, 'infinity') > corte.t::date)
     OR EXISTS (SELECT 1 FROM derechohabiencia.registro_beneficiario r WHERE r.asegurado_id = d.derechohabiente_id
                   AND coalesce(r.fecha_fin_vigencia, 'infinity') > corte.t::date))
UNION ALL
SELECT 'Derechohabiente identificado, no dado de baja, sin adscripción vigente', count(*)
  FROM derechohabiencia.derechohabiente d
 WHERE d.estatus <> 'baja' AND d.identificado
   AND NOT EXISTS (SELECT 1 FROM derechohabiencia.adscripcion a WHERE a.derechohabiente_id = d.derechohabiente_id AND a.fecha_fin IS NULL)
UNION ALL
SELECT 'Afiliación vigente en un registro patronal no vigente', count(*)
  FROM afiliacion.afiliacion a JOIN afiliacion.registro_patronal r USING (registro_patronal_id)
 WHERE a.fecha_baja IS NULL AND r.estado <> 'vigente'
UNION ALL
SELECT 'Afiliación antes de los 15 años del asegurado', count(*)
  FROM afiliacion.afiliacion a JOIN derechohabiencia.derechohabiente d ON d.derechohabiente_id = a.asegurado_id
 WHERE a.fecha_inicio_vigencia < d.fecha_nacimiento + INTERVAL '15 years'
-- ---- Defunciones
UNION ALL
SELECT 'Defunción de alguien no dado de baja, o con afiliación, registro, adscripción o incapacidad posteriores', count(*)
  FROM muertes m JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
 WHERE d.estatus <> 'baja'
    OR EXISTS (SELECT 1 FROM afiliacion.afiliacion a
                WHERE a.asegurado_id = m.derechohabiente_id AND coalesce(a.fecha_baja, 'infinity') > m.cuando::date)
    OR EXISTS (SELECT 1 FROM derechohabiencia.registro_beneficiario r
                WHERE r.beneficiario_id = m.derechohabiente_id AND coalesce(r.fecha_fin_vigencia, 'infinity') > m.cuando::date)
    OR EXISTS (SELECT 1 FROM derechohabiencia.registro_beneficiario r
                WHERE r.asegurado_id = m.derechohabiente_id AND coalesce(r.fecha_fin_vigencia, 'infinity') > m.cuando::date)
    OR EXISTS (SELECT 1 FROM derechohabiencia.adscripcion a
                WHERE a.derechohabiente_id = m.derechohabiente_id AND coalesce(a.fecha_fin, 'infinity') > m.cuando::date)
    OR EXISTS (SELECT 1 FROM incapacidad.incapacidad i JOIN consulta.cita c USING (cita_id)
                WHERE c.derechohabiente_id = m.derechohabiente_id AND i.fecha_inicio > m.cuando::date)
UNION ALL
SELECT 'Cita posterior a la defunción del paciente', count(*)
  FROM consulta.cita c JOIN muertes m USING (derechohabiente_id)
 WHERE c.fecha_hora > m.cuando
-- ---- Citas
UNION ALL
SELECT 'Cita, o apertura del expediente, anterior al nacimiento del paciente', count(*)
  FROM (SELECT derechohabiente_id, fecha_hora::date AS fecha FROM consulta.cita
        UNION ALL SELECT derechohabiente_id, fecha_apertura FROM expediente.expediente) x
  JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
 WHERE x.fecha < d.fecha_nacimiento
UNION ALL
SELECT 'Expediente abierto después de su primera nota médica', count(*)
  FROM expediente.expediente x
  JOIN (SELECT expediente_id, min(fecha_hora) AS primera FROM expediente.nota_medica GROUP BY expediente_id) n USING (expediente_id)
 WHERE x.fecha_apertura > n.primera::date
UNION ALL
SELECT 'Cita programada en el pasado, o en atención desde antes de la víspera del corte', count(*)
  FROM consulta.cita c, corte
 WHERE (c.estado = 'programada' AND c.fecha_hora < corte.t)
    OR (c.estado = 'en_atencion' AND c.fecha_hora < corte.t - INTERVAL '1 day')
UNION ALL
SELECT 'Cita en una unidad de otro estado que el domicilio del paciente', count(*)
  FROM consulta.cita c JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
  JOIN organizacion.area_unidad au USING (area_unidad_id) JOIN organizacion.unidad_medica u USING (unidad_medica_id)
 WHERE u.estado <> d.estado
UNION ALL
-- a quien no está identificado se le atiende solo en urgencias, sin revisar derecho
SELECT 'Cita en una fecha sin derecho a servicio médico (o de alguien sin identificar fuera de urgencias)', count(*)
  FROM consulta.cita c JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
 WHERE NOT (NOT d.identificado AND c.tipo = 'urgencia')
   AND NOT EXISTS (SELECT 1 FROM afiliacion.afiliacion a                       -- afiliación propia vigente ese día
                    WHERE a.asegurado_id = c.derechohabiente_id AND a.fecha_inicio_vigencia <= c.fecha_hora::date
                      AND (a.fecha_baja IS NULL OR a.fecha_baja > c.fecha_hora::date)
                      AND (a.fecha_fin_vigencia IS NULL OR a.fecha_fin_vigencia >= c.fecha_hora::date))
   AND NOT EXISTS (SELECT 1 FROM derechohabiencia.registro_beneficiario r      -- o beneficiario de un asegurado vigente
                     JOIN afiliacion.afiliacion a ON a.asegurado_id = r.asegurado_id
                    WHERE r.beneficiario_id = c.derechohabiente_id
                      AND r.fecha_alta <= c.fecha_hora::date AND (r.fecha_fin_vigencia IS NULL OR r.fecha_fin_vigencia >= c.fecha_hora::date)
                      AND a.fecha_inicio_vigencia <= c.fecha_hora::date AND (a.fecha_baja IS NULL OR a.fecha_baja > c.fecha_hora::date)
                      AND (a.fecha_fin_vigencia IS NULL OR a.fecha_fin_vigencia >= c.fecha_hora::date))
UNION ALL
SELECT 'Cita originada por una cita de otro paciente, no anterior o no atendida', count(*)
  FROM consulta.cita c JOIN consulta.cita o ON o.cita_id = c.cita_origen_id
 WHERE o.derechohabiente_id <> c.derechohabiente_id OR o.fecha_hora >= c.fecha_hora OR o.estado <> 'atendida'
UNION ALL
SELECT 'Médico o paciente con dos citas a la misma hora', count(*)
  FROM (SELECT empleado_id FROM consulta.cita GROUP BY empleado_id, fecha_hora HAVING count(*) > 1
        UNION ALL
        SELECT derechohabiente_id FROM consulta.cita GROUP BY derechohabiente_id, fecha_hora HAVING count(*) > 1) x
UNION ALL
SELECT 'Otra cita del paciente durante su hospitalización', count(*)
  FROM hospitalizacion.ingreso i JOIN consulta.cita o USING (cita_id)
  LEFT JOIN hospitalizacion.egreso e USING (ingreso_id)
  JOIN consulta.cita c ON c.derechohabiente_id = o.derechohabiente_id AND c.cita_id <> o.cita_id
 WHERE c.fecha_hora >= i.fecha_hora_ingreso
   AND (c.fecha_hora <= e.fecha_hora OR e.fecha_hora IS NULL AND c.estado <> 'programada')   -- sigue internado
UNION ALL
SELECT 'Nota, receta, estudio, ingreso o incapacidad de una cita no atendida', count(*)
  FROM (SELECT cita_id, 'nota' AS que FROM expediente.nota_consulta UNION ALL SELECT cita_id, 'nota' FROM expediente.nota_urgencia
        UNION ALL SELECT cita_id, 'receta' FROM farmacia.receta UNION ALL SELECT cita_id, 'estudio' FROM laboratorio.solicitud_estudio
        UNION ALL SELECT cita_id, 'ingreso' FROM hospitalizacion.ingreso UNION ALL SELECT cita_id, 'incapacidad' FROM incapacidad.incapacidad) x
  JOIN consulta.cita c USING (cita_id)
 WHERE c.estado <> 'atendida' AND NOT (c.estado = 'en_atencion' AND x.que = 'nota')
UNION ALL
SELECT 'Nota, receta, estudio, ingreso o incapacidad anterior a su cita', count(*)
  FROM (SELECT n.cita_id, m.fecha_hora AS cuando FROM expediente.nota_consulta n JOIN expediente.nota_medica m USING (nota_medica_id)
        UNION ALL SELECT n.cita_id, m.fecha_hora FROM expediente.nota_urgencia n JOIN expediente.nota_medica m USING (nota_medica_id)
        UNION ALL SELECT cita_id, fecha_expedicion FROM farmacia.receta
        UNION ALL SELECT cita_id, fecha_orden + INTERVAL '1 day' - INTERVAL '1 second' FROM laboratorio.solicitud_estudio
        UNION ALL SELECT cita_id, fecha_hora_ingreso FROM hospitalizacion.ingreso
        UNION ALL SELECT cita_id, fecha_expedicion + INTERVAL '1 day' - INTERVAL '1 second' FROM incapacidad.incapacidad) x
  JOIN consulta.cita c USING (cita_id)
 WHERE x.cuando < c.fecha_hora
UNION ALL
SELECT 'Nota de consulta en otro día que su cita, o de una cita de urgencia', count(*)
  FROM expediente.nota_consulta x JOIN expediente.nota_medica n USING (nota_medica_id) JOIN consulta.cita c USING (cita_id)
 WHERE n.fecha_hora::date <> c.fecha_hora::date OR c.tipo = 'urgencia'
-- ---- Urgencias
UNION ALL
SELECT 'Urgencia: egreso y destino van juntos, y faltan solo si la cita sigue en atención', count(*)
  FROM consulta.urgencia u JOIN consulta.cita c USING (cita_id)
 WHERE (u.fecha_hora_egreso IS NULL) <> (u.destino IS NULL) OR (u.fecha_hora_egreso IS NULL) <> (c.estado = 'en_atencion')
UNION ALL
SELECT 'Triage o nota de urgencias fuera del periodo de la urgencia', count(*)
  FROM (SELECT cita_id, fecha_hora_inicio AS cuando FROM consulta.triage
        UNION ALL SELECT x.cita_id, n.fecha_hora FROM expediente.nota_urgencia x JOIN expediente.nota_medica n USING (nota_medica_id)) t
  JOIN consulta.urgencia u USING (cita_id) JOIN consulta.cita c USING (cita_id)
 WHERE t.cuando < c.fecha_hora OR t.cuando > u.fecha_hora_egreso
-- ---- Farmacia y laboratorio
UNION ALL
SELECT 'Receta surtida sin piezas entregadas, o no surtida con piezas', count(*)
  FROM farmacia.receta r
 WHERE (r.farmacia_id IS NOT NULL) <> EXISTS (SELECT 1 FROM farmacia.detalle_receta d WHERE d.receta_id = r.receta_id AND d.cantidad_surtida > 0)
UNION ALL
SELECT 'Estudio de gabinete validado sin interpretación, o interpretado sin validar', count(*)
  FROM laboratorio.detalle_solicitud d JOIN laboratorio.detalle_gabinete g USING (detalle_solicitud_id)
 WHERE (d.fecha_hora_validacion IS NULL) <> (g.interpretacion IS NULL)
UNION ALL
SELECT 'Estudio realizado antes de que se admitiera su solicitud', count(*)
  FROM laboratorio.detalle_solicitud d JOIN laboratorio.solicitud_estudio s USING (solicitud_estudio_id)
 WHERE d.fecha_hora_realizacion < s.fecha_hora_admision
UNION ALL
-- solicitada o cancelada: sin admitir y nada realizado · recibida: admitida, nada realizado
-- en_proceso: algo realizado y no todo entregado · completada: todos sus estudios entregados
SELECT 'Solicitud cuyo estado no corresponde a la admisión y al avance de sus estudios', count(*)
  FROM laboratorio.solicitud_estudio s
  JOIN (SELECT solicitud_estudio_id, count(*) AS n, count(fecha_hora_realizacion) AS realizados,
               count(fecha_hora_entrega) AS entregados
          FROM laboratorio.detalle_solicitud GROUP BY solicitud_estudio_id) d USING (solicitud_estudio_id)
 WHERE (s.fecha_hora_admision IS NULL) <> (s.estado IN ('solicitada', 'cancelada'))
    OR CASE s.estado WHEN 'completada' THEN d.entregados < d.n
                     WHEN 'en_proceso' THEN d.realizados = 0 OR d.entregados = d.n
                     ELSE d.realizados > 0 END
-- ---- Hospitalización
UNION ALL
SELECT 'Cama ocupada sin paciente (o al revés)', count(*)
  FROM hospitalizacion.cama c
 WHERE (c.estado_operativo = 'ocupada') <>
       EXISTS (SELECT 1 FROM hospitalizacion.asigna a WHERE a.cama_id = c.cama_id AND a.fecha_hora_fin IS NULL)
UNION ALL
SELECT 'Médico tratante fuera del periodo de la estancia', count(*)
  FROM hospitalizacion.medico_trata t JOIN hospitalizacion.ingreso i USING (ingreso_id)
  LEFT JOIN hospitalizacion.egreso e USING (ingreso_id)
 WHERE t.fecha_hora_inicio < i.fecha_hora_ingreso OR t.fecha_hora_fin > e.fecha_hora
    OR (e.ingreso_id IS NOT NULL AND t.fecha_hora_fin IS NULL)
-- ---- La misma unidad: el personal trabaja en la unidad donde atiende
UNION ALL
SELECT 'Cita atendida por un médico de otra unidad', count(*)
  FROM consulta.cita c
  JOIN organizacion.area_unidad ac ON ac.area_unidad_id = c.area_unidad_id
  JOIN personal.empleado m ON m.empleado_id = c.empleado_id
  JOIN organizacion.area_unidad am ON am.area_unidad_id = m.area_unidad_id
 WHERE am.unidad_medica_id <> ac.unidad_medica_id
UNION ALL
SELECT 'Nota de consulta o incapacidad firmada por otro médico que el que atendió la cita', count(*)
  FROM (SELECT x.cita_id, n.empleado_id FROM expediente.nota_consulta x JOIN expediente.nota_medica n USING (nota_medica_id)
        UNION ALL SELECT cita_id, empleado_autoriza_id FROM incapacidad.incapacidad) f
  JOIN consulta.cita c USING (cita_id)
 WHERE f.empleado_id <> c.empleado_id
UNION ALL
SELECT 'Nota de urgencias firmada por un médico de otra unidad', count(*)
  FROM expediente.nota_urgencia x JOIN expediente.nota_medica n USING (nota_medica_id) JOIN consulta.cita c USING (cita_id)
  JOIN organizacion.area_unidad ac ON ac.area_unidad_id = c.area_unidad_id
  JOIN personal.empleado m ON m.empleado_id = n.empleado_id
  JOIN organizacion.area_unidad am ON am.area_unidad_id = m.area_unidad_id
 WHERE am.unidad_medica_id <> ac.unidad_medica_id
UNION ALL
SELECT 'Cama o médico tratante de otra unidad que la del ingreso', count(*)
  FROM hospitalizacion.ingreso i JOIN consulta.cita c USING (cita_id)
  JOIN organizacion.area_unidad ai ON ai.area_unidad_id = c.area_unidad_id
  JOIN (SELECT a.ingreso_id, k.area_unidad_id FROM hospitalizacion.asigna a JOIN hospitalizacion.cama k USING (cama_id)
        UNION ALL
        SELECT t.ingreso_id, m.area_unidad_id FROM hospitalizacion.medico_trata t JOIN personal.empleado m USING (empleado_id)) x
       USING (ingreso_id)
  JOIN organizacion.area_unidad ax ON ax.area_unidad_id = x.area_unidad_id
 WHERE ax.unidad_medica_id <> ai.unidad_medica_id
UNION ALL
SELECT 'Receta surtida en la farmacia de otra unidad que la de su cita', count(*)
  FROM farmacia.receta r JOIN farmacia.farmacia f USING (farmacia_id) JOIN consulta.cita c USING (cita_id)
  JOIN organizacion.area_unidad a ON a.area_unidad_id = c.area_unidad_id
 WHERE f.unidad_medica_id <> a.unidad_medica_id
UNION ALL
SELECT 'Solicitud capturada, o estudio realizado o liberado, por personal de otra unidad', count(*)
  FROM laboratorio.solicitud_estudio s
  JOIN organizacion.area_unidad ar ON ar.area_unidad_id = s.area_unidad_id
  JOIN (SELECT solicitud_estudio_id, empleado_captura_id AS empleado_id FROM laboratorio.solicitud_estudio
         WHERE empleado_captura_id IS NOT NULL
        UNION ALL
        SELECT solicitud_estudio_id, empleado_libera_id FROM laboratorio.detalle_solicitud WHERE empleado_libera_id IS NOT NULL
        UNION ALL
        SELECT solicitud_estudio_id, empleado_realiza_id FROM laboratorio.detalle_solicitud WHERE empleado_realiza_id IS NOT NULL) x
       USING (solicitud_estudio_id)
  JOIN personal.empleado e ON e.empleado_id = x.empleado_id
  JOIN organizacion.area_unidad ae ON ae.area_unidad_id = e.area_unidad_id
 WHERE ae.unidad_medica_id <> ar.unidad_medica_id
-- ---- Incapacidades
UNION ALL
-- Cada serie empieza con una inicial (INI); sus subsecuentes (SUB) y recaídas (REC) apuntan a ella
SELECT 'Incapacidad inicial que apunta a otra, o subsecuente o recaída sin su inicial', count(*)
  FROM incapacidad.incapacidad i JOIN incapacidad.tipo_incapacidad t USING (tipo_incapacidad_id)
 WHERE (t.clave = 'INI') <> (i.incapacidad_inicial_id IS NULL)
UNION ALL
SELECT 'Incapacidad que continúa una que no es inicial, de otra persona, de otro ramo o que no terminó antes', count(*)
  FROM incapacidad.incapacidad i JOIN consulta.cita c ON c.cita_id = i.cita_id
  JOIN incapacidad.incapacidad x ON x.incapacidad_id = i.incapacidad_inicial_id
  JOIN incapacidad.tipo_incapacidad tx ON tx.tipo_incapacidad_id = x.tipo_incapacidad_id
  JOIN consulta.cita cx ON cx.cita_id = x.cita_id
 WHERE tx.clave <> 'INI' OR cx.derechohabiente_id <> c.derechohabiente_id OR x.ramo_seguro_id <> i.ramo_seguro_id
    OR x.fecha_fin >= i.fecha_inicio
UNION ALL
-- sin interrupción: si pasan días sin cubrir, la siguiente ya es una inicial
SELECT 'Subsecuente que no empieza al día siguiente de que termina otra incapacidad de su serie', count(*)
  FROM incapacidad.incapacidad i JOIN incapacidad.tipo_incapacidad t USING (tipo_incapacidad_id)
 WHERE t.clave = 'SUB'
   AND NOT EXISTS (SELECT 1 FROM incapacidad.incapacidad x
                    WHERE (x.incapacidad_id = i.incapacidad_inicial_id OR x.incapacidad_inicial_id = i.incapacidad_inicial_id)
                      AND x.fecha_fin = i.fecha_inicio - 1)
UNION ALL
-- una incapacidad no se alarga sola: otra exige otra cita, salvo durante una hospitalización
SELECT 'Cita sin ingreso hospitalario con más de una incapacidad', count(*)
  FROM (SELECT cita_id FROM incapacidad.incapacidad GROUP BY cita_id HAVING count(*) > 1) x
 WHERE NOT EXISTS (SELECT 1 FROM hospitalizacion.ingreso h WHERE h.cita_id = x.cita_id)
UNION ALL
SELECT 'Incapacidad que ampara una afiliación de pensionado', count(*)
  FROM incapacidad.cubre_empleo e JOIN afiliacion.afiliacion a USING (afiliacion_id) JOIN afiliacion.modalidad m USING (modalidad_id)
 WHERE m.clave = 'PE'
UNION ALL
SELECT 'Incapacidades traslapadas de la misma persona', count(*)
  FROM incapacidad.incapacidad a JOIN consulta.cita ca USING (cita_id)
  JOIN incapacidad.incapacidad b ON b.incapacidad_id > a.incapacidad_id
  JOIN consulta.cita cb ON cb.cita_id = b.cita_id AND cb.derechohabiente_id = ca.derechohabiente_id
 WHERE a.fecha_inicio <= b.fecha_fin AND b.fecha_inicio <= a.fecha_fin
$$;
COMMENT ON FUNCTION public.fn_revisar_coherencia() IS
    'Reglas de negocio entre módulos que no dependen de la fecha actual (todas deben dar 0)';

-- Coherencia clínica y de contenido. Los criterios (edades, fármacos, signos, claves CIE-10…) no están aquí sino en
-- las vistas public.regla_* (12_reglas_datos.sql, que sale de datos/reglas/*.csv, los mismos que usa el generador).
-- Las expresiones se evalúan primero sobre los catálogos o los valores distintos: así la masiva no se alarga.
CREATE FUNCTION public.fn_revisar_clinica() RETURNS TABLE (regla text, violaciones bigint) LANGUAGE sql STABLE AS $$
WITH
parametro AS (SELECT nombre, valor FROM public.regla_parametros),
-- diagnóstico de cada cita atendida o en atención (una fila por nota)
dx_cita AS (SELECT x.cita_id, n.diagnostico FROM expediente.nota_consulta x JOIN expediente.nota_medica n USING (nota_medica_id)
            UNION ALL
            SELECT x.cita_id, n.diagnostico FROM expediente.nota_urgencia x JOIN expediente.nota_medica n USING (nota_medica_id)),
-- cada renglón recetado con la edad del paciente
recetado AS (SELECT d.detalle_receta_id, d.receta_id, d.medicamento_id, d.frecuencia, r.cita_id, c.derechohabiente_id,
                    date_part('year', age(r.fecha_expedicion, h.fecha_nacimiento)) AS edad
               FROM farmacia.detalle_receta d JOIN farmacia.receta r USING (receta_id)
               JOIN consulta.cita c USING (cita_id) JOIN derechohabiencia.derechohabiente h USING (derechohabiente_id)),
-- las reglas de medicamentos.csv que le tocan a cada medicamento del catálogo
farmaco AS (SELECT m.medicamento_id, x.edad_min, x.frecuencias, x.requiere_dx, x.familia
              FROM farmacia.medicamento m JOIN public.regla_medicamentos x
                ON lower(m.nombre) ~ x.patron AND (x.presentacion IS NULL OR lower(m.presentacion) ~ x.presentacion)),
activos AS (SELECT m.medicamento_id, string_to_array(lower(m.nombre), ' / ') ||
                   ARRAY(SELECT DISTINCT f.familia FROM farmaco f WHERE f.medicamento_id = m.medicamento_id AND f.familia IS NOT NULL) AS a
              FROM farmacia.medicamento m),
-- para cada texto de diagnóstico distinto, el rango de edad que le toca: manda la regla por texto, luego la clave
dx_distinto AS (SELECT DISTINCT diagnostico FROM expediente.nota_medica),
dx_edad AS (SELECT DISTINCT ON (d.diagnostico) d.diagnostico, x.edad_min, x.edad_max
              FROM dx_distinto d JOIN public.regla_diagnosticos_edad x
                ON (x.texto IS NOT NULL AND lower(substr(d.diagnostico, strpos(d.diagnostico, ' ') + 1)) ~ x.texto)
                OR starts_with(d.diagnostico, x.clave)
             ORDER BY d.diagnostico, (x.texto IS NULL), length(x.clave) DESC NULLS LAST, x.n),
cronico AS (SELECT d.diagnostico, p.padecimiento
              FROM dx_distinto d JOIN public.regla_padecimientos p
                ON EXISTS (SELECT 1 FROM unnest(string_to_array(p.claves, ';')) k WHERE starts_with(d.diagnostico, k))),
diagnosticado AS (SELECT n.expediente_id, x.clave_a, x.clave_b, n.fecha_hora,
                         starts_with(n.diagnostico, x.clave_a) AS es_a, starts_with(n.diagnostico, x.clave_b) AS es_b
                    FROM expediente.nota_medica n JOIN public.regla_excluyentes x
                      ON starts_with(n.diagnostico, x.clave_a) OR starts_with(n.diagnostico, x.clave_b)),
grave AS (SELECT (SELECT patron FROM public.regla_gravedad WHERE regla = 'causa_muerte') AS causa_muerte,
                 (SELECT patron FROM public.regla_gravedad WHERE regla = 'ambulatorio') AS ambulatorio,
                 (SELECT patron FROM public.regla_gravedad WHERE regla = 'sin_incapacidad') AS sin_incapacidad),
estudio AS (SELECT s.cita_id, c.derechohabiente_id, p.nombre, r.valor_texto, r.valor_numerico, s.diagnostico_presuntivo AS dx
              FROM laboratorio.resultado r JOIN laboratorio.detalle_estudio de USING (detalle_estudio_id)
              JOIN laboratorio.parametro p USING (parametro_id)
              JOIN laboratorio.detalle_solicitud ds USING (detalle_solicitud_id)
              JOIN laboratorio.solicitud_estudio s USING (solicitud_estudio_id) JOIN consulta.cita c USING (cita_id)
             WHERE p.nombre IN (SELECT parametro FROM public.regla_resultados)),
indicacion AS (SELECT n.expediente_id, n.recomendaciones AS texto, n.diagnostico AS dx, n.fecha_hora FROM expediente.nota_medica n
               UNION ALL
               SELECT x.expediente_id, e.indicaciones, i.diagnostico_ingreso, e.fecha_hora
                 FROM hospitalizacion.egreso e JOIN hospitalizacion.ingreso i USING (ingreso_id)
                 JOIN consulta.cita c USING (cita_id) JOIN expediente.expediente x USING (derechohabiente_id)),
indicacion_distinta AS (SELECT DISTINCT texto FROM indicacion),
indicacion_regla AS (SELECT t.texto, x.edad_max, x.requiere_dx, x.requiere_padecimiento
                       FROM indicacion_distinta t JOIN public.regla_textos x ON t.texto ~ x.texto),
-- hijos de cada asegurado
hijo AS (SELECT DISTINCT r.asegurado_id, h.derechohabiente_id, h.fecha_nacimiento
           FROM derechohabiencia.registro_beneficiario r
           JOIN derechohabiencia.derechohabiente h ON h.derechohabiente_id = r.beneficiario_id
          WHERE r.parentesco IN ('HIJO', 'HEST', 'HINC'))
-- ---- Recetas
SELECT 'Receta con un medicamento al que el paciente es alérgico', count(*)
  FROM public.regla_alergias f
  JOIN farmacia.medicamento m ON lower(m.nombre) ~ f.patron
  JOIN expediente.alergia_expediente al USING (alergia)
  JOIN expediente.expediente e USING (expediente_id)
  JOIN recetado r ON r.derechohabiente_id = e.derechohabiente_id AND r.medicamento_id = m.medicamento_id
UNION ALL
SELECT 'Receta que repite un principio activo o junta dos antiinflamatorios', count(*)
  FROM farmacia.detalle_receta a JOIN farmacia.detalle_receta b
    ON b.receta_id = a.receta_id AND b.detalle_receta_id > a.detalle_receta_id
  JOIN activos x ON x.medicamento_id = a.medicamento_id JOIN activos y ON y.medicamento_id = b.medicamento_id
 WHERE x.a && y.a
UNION ALL
SELECT 'Medicamento recetado por debajo de su edad mínima', count(*)
  FROM recetado r JOIN farmaco f USING (medicamento_id) WHERE r.edad < f.edad_min
UNION ALL
SELECT 'Medicamento con una frecuencia que no le corresponde', count(*)
  FROM recetado r JOIN farmaco f USING (medicamento_id) WHERE r.frecuencia <> ALL (string_to_array(f.frecuencias, ';'))
UNION ALL
SELECT 'Medicamento recetado sin el diagnóstico que lo justifica', count(*)
  FROM recetado r JOIN farmaco f USING (medicamento_id)
 WHERE f.requiere_dx IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM dx_cita d WHERE d.cita_id = r.cita_id AND d.diagnostico ~ f.requiere_dx)
-- ---- Mediciones
UNION ALL
SELECT 'Talla de un adulto que cambia más de lo admitido entre mediciones', count(*)
  FROM (SELECT c.derechohabiente_id
          FROM (SELECT cita_id, talla FROM expediente.nota_consulta UNION ALL SELECT cita_id, talla FROM consulta.triage) x
          JOIN consulta.cita c USING (cita_id) JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
         WHERE c.fecha_hora >= d.fecha_nacimiento + INTERVAL '20 years'
         GROUP BY c.derechohabiente_id
        HAVING max(x.talla) - min(x.talla) > (SELECT valor FROM parametro WHERE nombre = 'talla_adulto_max_cambio_m')) q
UNION ALL
SELECT 'Adulto con obesidad en su expediente y un IMC bajo', count(*)
  FROM expediente.padecimiento_expediente p
  JOIN expediente.expediente e USING (expediente_id)
  JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
  JOIN expediente.nota_medica n USING (expediente_id)
  JOIN expediente.nota_consulta x USING (nota_medica_id)
 WHERE p.padecimiento = 'Obesidad' AND n.fecha_hora >= d.fecha_nacimiento + INTERVAL '20 years'
   AND x.imc < (SELECT valor FROM parametro WHERE nombre = 'imc_min_obesidad')
UNION ALL
SELECT 'Menor con presión o frecuencia cardiaca fuera de lo normal para su edad en consulta', count(*)
  FROM expediente.nota_consulta x JOIN expediente.nota_medica n USING (nota_medica_id)
  JOIN expediente.expediente e USING (expediente_id) JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
  JOIN public.regla_signos_vitales s
    ON date_part('year', age(n.fecha_hora, d.fecha_nacimiento)) BETWEEN s.edad_min AND s.edad_max
 WHERE split_part(x.presion_arterial, '/', 1)::int NOT BETWEEN s.sistolica_min AND s.sistolica_max
    OR split_part(x.presion_arterial, '/', 2)::int NOT BETWEEN s.diastolica_min AND s.diastolica_max
    OR x.frecuencia_cardiaca NOT BETWEEN s.fc_min AND s.fc_max
-- ---- Diagnósticos
UNION ALL
SELECT 'Diagnóstico fuera de la edad en que se admite', count(*)
  FROM expediente.nota_medica n JOIN dx_edad x USING (diagnostico)
  JOIN expediente.expediente e USING (expediente_id) JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
 -- un día de margen en el tope: una nota de urgencias puede escribirse pasada la medianoche del cumpleaños
 WHERE date_part('year', age(n.fecha_hora, d.fecha_nacimiento)) < x.edad_min
    OR date_part('year', age(n.fecha_hora - INTERVAL '1 day', d.fecha_nacimiento)) > x.edad_max
UNION ALL
SELECT 'Consulta de especialidad en un área que no corresponde a la edad o al sexo', count(*)
  FROM consulta.cita c
  JOIN organizacion.area_unidad a USING (area_unidad_id)
  JOIN organizacion.area_medica m USING (area_medica_id)
  JOIN public.regla_areas x ON x.area = m.nombre
  JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
 WHERE c.tipo = 'especialidad'
   AND (date_part('year', age(c.fecha_hora, d.fecha_nacimiento)) NOT BETWEEN x.edad_min AND x.edad_max OR d.sexo <> x.sexo)
UNION ALL
SELECT 'Diagnóstico crónico sin su padecimiento en el expediente', count(*)
  FROM expediente.nota_medica n JOIN cronico k USING (diagnostico)
 WHERE NOT EXISTS (SELECT 1 FROM expediente.padecimiento_expediente p
                    WHERE p.expediente_id = n.expediente_id AND p.padecimiento = k.padecimiento)
UNION ALL
-- claves distintas: no conviven. La misma clave dos veces: ocurre una sola vez (más de 60 días es otro episodio)
SELECT 'Persona con diagnósticos que se excluyen o repetidos cuando ocurren una sola vez', count(*)
  FROM (SELECT expediente_id FROM diagnosticado GROUP BY expediente_id, clave_a, clave_b
        HAVING CASE WHEN clave_a = clave_b THEN max(fecha_hora) - min(fecha_hora) > INTERVAL '60 days'
                    ELSE bool_or(es_a) AND bool_or(es_b) END) q
-- ---- Gravedad
UNION ALL
SELECT 'Defunción por un diagnóstico que no la explica', count(*)
  FROM (SELECT d.diagnostico FROM consulta.urgencia u JOIN dx_cita d USING (cita_id) WHERE u.destino = 'defuncion'
        UNION ALL
        SELECT diagnostico_egreso FROM hospitalizacion.egreso WHERE tipo_egreso = 'defuncion') x, grave g
 WHERE x.diagnostico !~ g.causa_muerte
UNION ALL
SELECT 'Hospitalización o triage rojo por un padecimiento ambulatorio', count(*)
  FROM (SELECT diagnostico_ingreso AS diagnostico FROM hospitalizacion.ingreso
        UNION ALL
        SELECT d.diagnostico FROM consulta.triage t JOIN dx_cita d USING (cita_id) WHERE t.color = 'rojo') x, grave g
 WHERE x.diagnostico ~ g.ambulatorio
UNION ALL
SELECT 'Incapacidad por enfermedad general con un motivo que no incapacita', count(*)
  FROM incapacidad.incapacidad i JOIN incapacidad.ramo_seguro s USING (ramo_seguro_id)
  JOIN dx_cita d USING (cita_id), grave g
 WHERE s.clave = 'EG' AND d.diagnostico ~ g.sin_incapacidad
-- ---- Laboratorio
UNION ALL
SELECT 'Grupo sanguíneo o factor Rh distinto al del expediente', count(*)
  FROM estudio r JOIN public.regla_resultados x ON x.parametro = r.nombre
  JOIN expediente.expediente e USING (derechohabiente_id)
 WHERE (x.regla = 'grupo_sanguineo' AND r.valor_texto IS DISTINCT FROM rtrim(e.tipo_sangre, '+-'))
    OR (x.regla = 'factor_rh' AND (r.valor_texto = 'Positivo') <> (right(e.tipo_sangre, 1) = '+'))
UNION ALL
SELECT 'Prueba de embarazo que contradice el diagnóstico', count(*)
  FROM estudio r JOIN public.regla_resultados x ON x.parametro = r.nombre
 WHERE (x.regla = 'embarazo' AND (r.valor_texto = 'Positivo') <> (r.dx ~ x.patron))
    OR (x.regla = 'embarazo_hcg' AND (r.valor_numerico > 25) <> (r.dx ~ x.patron))
-- ---- Indicaciones, familia, empleo y domicilio
UNION ALL
SELECT 'Indicación impropia de la edad o de lo que padece la persona', count(*)
  FROM indicacion i JOIN indicacion_regla x USING (texto)
  JOIN expediente.expediente e USING (expediente_id) JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
 WHERE date_part('year', age(i.fecha_hora, d.fecha_nacimiento)) > x.edad_max
    OR (x.requiere_dx IS NOT NULL AND i.dx !~ x.requiere_dx
        AND NOT EXISTS (SELECT 1 FROM expediente.padecimiento_expediente p
                         WHERE p.expediente_id = i.expediente_id AND p.padecimiento ~ x.requiere_padecimiento))
UNION ALL
SELECT 'Hermanos nacidos con pocos meses de diferencia sin ser gemelos', count(*)
  FROM hijo a JOIN hijo b ON b.asegurado_id = a.asegurado_id AND b.derechohabiente_id > a.derechohabiente_id
 WHERE abs(a.fecha_nacimiento - b.fecha_nacimiento) > 1
   AND abs(a.fecha_nacimiento - b.fecha_nacimiento) < (SELECT valor FROM parametro WHERE nombre = 'intervalo_hermanos_dias')
UNION ALL
SELECT 'Puesto de trabajo que no corresponde a la modalidad', count(*)
  FROM afiliacion.afiliacion a JOIN afiliacion.modalidad m USING (modalidad_id)
 WHERE m.clave IN (SELECT modalidad FROM public.regla_puestos)
   AND a.puesto_trabajo NOT IN (SELECT puesto FROM public.regla_puestos p WHERE p.modalidad = m.clave)
UNION ALL
SELECT 'Código postal que no corresponde al estado del domicilio', count(*)
  FROM derechohabiencia.derechohabiente d JOIN public.regla_cp_estados x USING (estado)
 WHERE left(d.codigo_postal, 2)::int NOT BETWEEN x.cp_min AND x.cp_max
$$;
COMMENT ON FUNCTION public.fn_revisar_clinica() IS
    'Coherencia clínica y de contenido según las reglas de datos/reglas (todas deben dar 0)';

CREATE FUNCTION public.fn_exigir_reglas() RETURNS void LANGUAGE plpgsql AS $$
DECLARE malas text;
BEGIN
    SELECT string_agg(format('%s (%s)', regla, violaciones), '; ') INTO malas
      FROM (SELECT * FROM public.fn_revisar_reglas()
            UNION ALL SELECT * FROM public.fn_revisar_cardinalidad()
            UNION ALL SELECT * FROM public.fn_revisar_coherencia()
            UNION ALL SELECT * FROM public.fn_revisar_clinica()) x
     WHERE violaciones > 0;
    IF malas IS NOT NULL THEN
        RAISE EXCEPTION 'Los datos violan reglas del modelo: %', malas USING ERRCODE = 'check_violation';
    END IF;
END $$;
COMMENT ON FUNCTION public.fn_exigir_reglas() IS
    'Error si alguna regla de fn_revisar_reglas, _cardinalidad, _coherencia o _clinica no da 0';
