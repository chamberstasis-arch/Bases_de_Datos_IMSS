-- Revisión en bloque de los datos. Cada función devuelve (regla, violaciones); todo debe dar 0.
--
--   fn_revisar_reglas()        reglas de los disparadores de 11_reglas.sql que no tienen ya su revisión en las
--                              otras dos funciones, sobre todas las filas a la vez
--   fn_revisar_cardinalidad()  llaves y cardinalidades del E-R: los mínimos y máximos que una llave foránea o un
--                              UNIQUE no alcanzan a exigir (un expediente por derechohabiente, toda receta con
--                              medicamentos, toda estancia cubierta por camas sin huecos…)
--   fn_revisar_coherencia()    reglas de negocio entre módulos: derecho a servicio, defunciones, quién puede hacer
--                              qué, el orden de las fechas… La mayoría también la impide un disparador al capturar
--                              (docs/disparadores.md); aquí se revisan en bloque, como hace la carga masiva.
--   fn_exigir_reglas()         lanza un error si alguna encuentra algo. Las dos cargas de datos ficticios (sql/21
--                              básica y sql/22 masiva) la llaman antes del COMMIT: si no cumplen, no se guarda nada.
-- Ninguna depende de la fecha actual (la fecha de corte se toma de los datos: la última cita ya ocurrida), así que
-- siguen dando 0 aunque pase el tiempo y la base se puede construir en cualquier fecha.

CREATE FUNCTION fn_revisar_reglas() RETURNS TABLE (regla text, violaciones bigint) LANGUAGE sql STABLE AS $$
SELECT 'Resultado de un parámetro que no es del estudio', count(*)
  FROM resultado r JOIN detalle_solicitud d USING (detalle_solicitud_id)
 WHERE NOT EXISTS (SELECT 1 FROM detalle_estudio e WHERE e.estudio_id = d.estudio_id AND e.parametro_id = r.parametro_id)
UNION ALL
SELECT 'Paciente con más de un ingreso sin egreso', count(*)
  FROM (SELECT d.curp FROM ingreso i JOIN cita c USING (cita_id) JOIN derechohabiente d USING (derechohabiente_id)
         WHERE NOT EXISTS (SELECT 1 FROM egreso e WHERE e.ingreso_id = i.ingreso_id)
         GROUP BY d.curp HAVING count(*) > 1) x                         -- por persona: cualquiera de sus registros
UNION ALL
SELECT 'Egreso anterior al ingreso', count(*)
  FROM egreso e JOIN ingreso i USING (ingreso_id) WHERE e.fecha_hora_egreso < i.fecha_hora_ingreso
UNION ALL
SELECT 'Cita en atención o atendida sin médico (salvo las de laboratorio o gabinete)', count(*)
  FROM v_cita WHERE estatus IN ('en_atencion', 'atendida') AND empleado_matricula IS NULL AND tipo <> 'estudio'
UNION ALL
SELECT 'Cita posterior a la fecha de defunción del paciente', count(*)
  FROM cita c JOIN derechohabiente d USING (derechohabiente_id) WHERE c.fecha_hora::date > d.fecha_defuncion
UNION ALL
SELECT 'Cita atendida con una nota médica sin diagnóstico', count(*)
  FROM nota_medica n JOIN cita c USING (cita_id)
 WHERE c.estatus = 'atendida' AND n.diagnostico = fn_diagnostico_pendiente()
UNION ALL
SELECT 'Cama en mantenimiento o bloqueada ocupada', count(*)
  FROM asigna a JOIN cama k USING (cama_id) WHERE a.fecha_hora_fin IS NULL AND k.estatus <> 'disponible'
$$;
COMMENT ON FUNCTION fn_revisar_reglas() IS
    'Reglas de los disparadores de 11_reglas.sql que no están ya en _cardinalidad o _coherencia (todas deben dar 0)';

CREATE FUNCTION fn_revisar_cardinalidad() RETURNS TABLE (regla text, violaciones bigint) LANGUAGE sql STABLE AS $$
-- ---- Llaves: que la base las tenga todas activas y que las secuencias no vayan detrás de los datos
SELECT 'Llaves: llave foránea, UNIQUE o CHECK sin validar, o índice inválido', count(*)
  FROM (SELECT 1 FROM pg_constraint k JOIN pg_namespace n ON n.oid = k.connamespace
         WHERE NOT k.convalidated AND n.nspname = 'public'
        UNION ALL
        SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid JOIN pg_namespace n ON n.oid = c.relnamespace
         WHERE NOT (i.indisvalid AND i.indisready) AND n.nspname = 'public') x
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
  FROM (SELECT a.unidad_medica_id, k.numero FROM consultorio k JOIN area_unidad a USING (area_unidad_id)
         GROUP BY a.unidad_medica_id, k.numero HAVING count(*) > 1) x
-- ---- Derechohabiencia
UNION ALL
SELECT 'Abre (1:1): derechohabiente sin expediente', count(*)
  FROM derechohabiente d
 WHERE NOT EXISTS (SELECT 1 FROM expediente x WHERE x.derechohabiente_id = d.derechohabiente_id)
UNION ALL
SELECT 'Derechohabiente que no cotiza ni es beneficiario de nadie', count(*)
  FROM derechohabiente d
 WHERE NOT EXISTS (SELECT 1 FROM afiliacion f WHERE f.derechohabiente_id = d.derechohabiente_id)
   AND NOT EXISTS (SELECT 1 FROM beneficiario b WHERE b.familiar_id = d.derechohabiente_id)
UNION ALL
SELECT 'Califica: parentesco que no corresponde a la edad o al sexo del beneficiario', count(*)
  FROM beneficiario r
  JOIN derechohabiente b ON b.derechohabiente_id = r.familiar_id
  JOIN derechohabiente t ON t.derechohabiente_id = r.titular_id
 WHERE (r.parentesco IN ('HIJO', 'HEST', 'HINC') AND b.fecha_nacimiento < t.fecha_nacimiento + INTERVAL '12 years')
    OR (r.parentesco = 'HIJO' AND coalesce(r.fecha_baja, 'infinity') >= b.fecha_nacimiento + INTERVAL '16 years')
    OR (r.parentesco = 'HEST' AND (coalesce(r.fecha_baja, 'infinity') < b.fecha_nacimiento + INTERVAL '16 years'
                                   OR coalesce(r.fecha_baja, 'infinity') > b.fecha_nacimiento + INTERVAL '25 years'))
    OR (r.parentesco IN ('PADR', 'MADR') AND (b.fecha_nacimiento > t.fecha_nacimiento - INTERVAL '12 years'
                                              OR b.sexo <> CASE r.parentesco WHEN 'PADR' THEN 'H' ELSE 'M' END))
    OR (r.parentesco IN ('CONY', 'CONC', 'UCIV') AND b.fecha_nacimiento > r.fecha_alta - INTERVAL '18 years')
UNION ALL
SELECT 'Se adscribe: dos adscripciones del mismo derechohabiente en el mismo periodo', count(*)
  FROM adscripcion a
  JOIN adscripcion b ON b.derechohabiente_id = a.derechohabiente_id AND b.adscripcion_id > a.adscripcion_id
 WHERE a.fecha_inicio <= coalesce(b.fecha_fin, 'infinity') AND b.fecha_inicio <= coalesce(a.fecha_fin, 'infinity')
UNION ALL
SELECT 'Se adscribe (1:N): derechohabiente sin adscripción', count(*)
  FROM derechohabiente d
 WHERE NOT EXISTS (SELECT 1 FROM adscripcion a WHERE a.derechohabiente_id = d.derechohabiente_id)
-- ---- Consulta y expediente
UNION ALL
SELECT 'Clasificada (1:N): cita de urgencias sin triage', count(*)
  FROM v_cita c
 WHERE c.tipo = 'urgencia' AND NOT EXISTS (SELECT 1 FROM triage t WHERE t.cita_id = c.cita_id)
UNION ALL
SELECT 'Genera / Describe: cita atendida (o en atención) sin nota médica', count(*)
  FROM v_cita c
 WHERE c.estatus IN ('atendida', 'en_atencion') AND c.tipo <> 'estudio'
   AND NOT EXISTS (SELECT 1 FROM nota_medica n WHERE n.cita_id = c.cita_id)
UNION ALL
-- una cita de laboratorio o gabinete existe para realizar estudios: los que se agendaron en ella. Si el paciente falta
-- (no_asistio) o se cancela, el estudio se reprograma a otra cita y la anterior se queda sin estudios: no es error
SELECT 'Realiza (1:N): cita de laboratorio o gabinete sin estudios agendados', count(*)
  FROM v_cita c
 WHERE c.tipo = 'estudio' AND c.estatus NOT IN ('cancelada', 'no_asistio')
   AND NOT EXISTS (SELECT 1 FROM detalle_solicitud d WHERE d.cita_id = c.cita_id)
-- ---- Farmacia y laboratorio
UNION ALL
SELECT 'Detalla (1:N): receta sin medicamentos', count(*)
  FROM receta r
 WHERE NOT EXISTS (SELECT 1 FROM detalle_receta d WHERE d.receta_id = r.receta_id)
UNION ALL
SELECT 'Desglosa (1:N): solicitud de estudios sin estudios', count(*)
  FROM solicitud_estudio s
 WHERE NOT EXISTS (SELECT 1 FROM detalle_solicitud d WHERE d.solicitud_estudio_id = s.solicitud_estudio_id)
UNION ALL
-- de cada parámetro, el renglón que corresponde al sexo y a la edad del paciente el día de la orden
SELECT 'Arroja: estudio de laboratorio liberado al que le faltan resultados de sus parámetros', count(DISTINCT d.detalle_solicitud_id)
  FROM detalle_solicitud d
  JOIN v_estudio es ON es.estudio_id = d.estudio_id AND es.tipo = 'laboratorio'
  JOIN solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id
  JOIN cita c ON c.cita_id = s.cita_id
  JOIN derechohabiente h ON h.derechohabiente_id = c.derechohabiente_id
  JOIN detalle_estudio de ON de.estudio_id = d.estudio_id
  JOIN parametro p ON p.parametro_id = de.parametro_id
 WHERE d.fecha_hora_liberacion IS NOT NULL
   AND fn_parametro_aplica(p.sexo, p.edad_min, p.edad_max, h.sexo, h.fecha_nacimiento, s.fecha_orden)
   AND NOT EXISTS (SELECT 1 FROM resultado r
                    WHERE r.detalle_solicitud_id = d.detalle_solicitud_id AND r.parametro_id = de.parametro_id)
   -- quien no tiene grupo sanguíneo registrado no puede tener resultado de grupo ni de Rh que coincida con su expediente
   AND NOT (h.tipo_sangre IS NULL AND EXISTS (SELECT 1 FROM regla_resultados x WHERE x.parametro = p.nombre
                                               AND x.regla IN ('grupo_sanguineo', 'factor_rh')))
UNION ALL
SELECT 'Arroja: estudio de laboratorio liberado sin ningún resultado (todo estudio de laboratorio lleva parámetros)', count(*)
  FROM detalle_solicitud d JOIN estudio_laboratorio l ON l.estudio_id = d.estudio_id
  JOIN solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id
  JOIN cita c ON c.cita_id = s.cita_id JOIN derechohabiente h ON h.derechohabiente_id = c.derechohabiente_id
 WHERE d.fecha_hora_liberacion IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM resultado r WHERE r.detalle_solicitud_id = d.detalle_solicitud_id)
   -- quien no tiene grupo sanguíneo registrado no lleva resultado de grupo ni de Rh (misma excepción de arriba)
   AND NOT (h.tipo_sangre IS NULL AND NOT EXISTS (
              SELECT 1 FROM detalle_estudio de JOIN parametro p ON p.parametro_id = de.parametro_id
               WHERE de.estudio_id = d.estudio_id
                 AND NOT EXISTS (SELECT 1 FROM regla_resultados x WHERE x.parametro = p.nombre
                                  AND x.regla IN ('grupo_sanguineo', 'factor_rh'))))
UNION ALL
SELECT 'Arroja: resultado de un estudio que no se ha liberado', count(*)
  FROM detalle_solicitud d
 WHERE d.fecha_hora_liberacion IS NULL
   AND EXISTS (SELECT 1 FROM resultado r WHERE r.detalle_solicitud_id = d.detalle_solicitud_id)
-- ---- Hospitalización
UNION ALL
SELECT 'Es atendido por (1:N): ingreso sin médico tratante', count(*)
  FROM ingreso i
 WHERE NOT EXISTS (SELECT 1 FROM medico_trata t WHERE t.ingreso_id = i.ingreso_id AND t.rol = 'tratante')
UNION ALL
SELECT 'Asigna: estancia con huecos o traslapes de cama (las camas cubren del ingreso al egreso)', count(*)
  FROM (SELECT a.ingreso_id, a.fecha_hora_inicio, a.fecha_hora_fin,
               lag(a.fecha_hora_fin) OVER w AS fin_anterior, row_number() OVER w AS n,
               lead(a.asigna_id) OVER w IS NULL AS ultima
          FROM asigna a
        WINDOW w AS (PARTITION BY a.ingreso_id ORDER BY a.fecha_hora_inicio)) a
  JOIN ingreso i USING (ingreso_id)
  LEFT JOIN egreso e USING (ingreso_id)
 WHERE (a.n = 1 AND a.fecha_hora_inicio <> i.fecha_hora_ingreso)
    OR (a.n > 1 AND a.fecha_hora_inicio IS DISTINCT FROM a.fin_anterior)
    OR (a.ultima AND a.fecha_hora_fin IS DISTINCT FROM e.fecha_hora_egreso)
UNION ALL
SELECT 'Deriva: urgencia con destino hospitalización sin ingreso, o ingreso por urgencias sin ese destino', count(*)
  FROM (SELECT u.cita_id FROM cita u
         WHERE u.destino_urgencias = 'hospitalizacion'
           AND NOT EXISTS (SELECT 1 FROM ingreso i WHERE i.cita_id = u.cita_id)
        UNION ALL
        SELECT i.cita_id FROM ingreso i
         WHERE (i.via_procedencia = 'urgencias')
               <> EXISTS (SELECT 1 FROM cita u WHERE u.cita_id = i.cita_id AND u.destino_urgencias = 'hospitalizacion')) x
UNION ALL
SELECT 'Defunción registrada más de una vez para la misma persona (en urgencias y en hospitalización)', count(*)
  FROM (SELECT m.derechohabiente_id
          FROM (SELECT c.derechohabiente_id FROM cita c
                 WHERE c.destino_urgencias = 'defuncion'
                UNION ALL
                SELECT c.derechohabiente_id FROM egreso e JOIN ingreso i USING (ingreso_id)
                  JOIN cita c USING (cita_id) WHERE e.tipo_egreso = 'defuncion') m
         GROUP BY m.derechohabiente_id
        HAVING count(*) > 1) x
$$;
COMMENT ON FUNCTION fn_revisar_cardinalidad() IS
    'Llaves y cardinalidades del E-R que una llave foránea o un UNIQUE no exigen (todas deben dar 0)';

CREATE FUNCTION fn_revisar_coherencia() RETURNS TABLE (regla text, violaciones bigint) LANGUAGE sql STABLE AS $$
WITH corte AS (SELECT max(fecha_hora) AS t FROM cita WHERE estatus <> 'programada'),   -- fecha de corte de los datos
     muertes AS (SELECT c.derechohabiente_id, c.fecha_hora_egreso_urgencias AS cuando
                   FROM cita c WHERE c.destino_urgencias = 'defuncion'
                 UNION ALL
                 SELECT c.derechohabiente_id, e.fecha_hora_egreso FROM egreso e
                   JOIN ingreso i USING (ingreso_id) JOIN cita c USING (cita_id)
                  WHERE e.tipo_egreso = 'defuncion'),
     -- el personal que puede procesar un estudio
     tecnico AS (SELECT matricula FROM empleado WHERE puesto IN ('laboratorista', 'tecnico_radiologo', 'quimico'))
-- ---- Organización
SELECT 'Subdelegación que depende de un órgano que no es OOAD', count(*)
  FROM subdelegacion s JOIN organo_desconcentrado o ON o.organo_id = s.ooad_id WHERE o.tipo <> 'OOAD'
-- ---- Derechohabiencia y afiliación
UNION ALL
SELECT 'NSS compartido por dos personas que cotizan', count(*)
  FROM (SELECT d.nss FROM derechohabiente d
         WHERE EXISTS (SELECT 1 FROM afiliacion a WHERE a.derechohabiente_id = d.derechohabiente_id)
         GROUP BY d.nss HAVING count(*) > 1) x
UNION ALL
SELECT 'Registro de beneficiario sin el NSS del titular o el parentesco de su registro más reciente', count(*)
  FROM derechohabiente d
  LEFT JOIN LATERAL (SELECT t.nss, b.parentesco FROM beneficiario b JOIN derechohabiente t ON t.derechohabiente_id = b.titular_id
                      WHERE b.familiar_id = d.derechohabiente_id
                      ORDER BY b.fecha_alta DESC, b.beneficiario_id DESC LIMIT 1) u ON true
 WHERE NOT fn_es_asegurado(d.agregado_medico)
   AND (u.nss IS NULL OR u.nss <> d.nss OR right(d.agregado_medico, 4) <> u.parentesco)
UNION ALL
SELECT 'Agregado médico que no corresponde al sexo, al año de nacimiento o al tipo de registro', count(*)
  FROM derechohabiente d
 WHERE d.agregado_medico !~ '^[0-9][MF][0-9]{4}(OR|ES|PE|FA|VO|CONY|CONC|UCIV|HIJO|HEST|HINC|PADR|MADR)$'
    OR substr(d.agregado_medico, 2, 1) <> CASE d.sexo WHEN 'H' THEN 'M' ELSE 'F' END
    OR substr(d.agregado_medico, 3, 4) <> to_char(d.fecha_nacimiento, 'YYYY')
UNION ALL
SELECT 'Afiliación de un registro de beneficiario', count(*)
  FROM afiliacion a JOIN derechohabiente d USING (derechohabiente_id) WHERE NOT fn_es_asegurado(d.agregado_medico)
UNION ALL
SELECT 'Titular que no es un registro de asegurado', count(*)
  FROM beneficiario b JOIN derechohabiente t ON t.derechohabiente_id = b.titular_id WHERE NOT fn_es_asegurado(t.agregado_medico)
UNION ALL
SELECT 'Derechohabiente con afiliación vigente a la fecha de corte y sin adscripción vigente', count(*)
  FROM derechohabiente d, corte
 WHERE d.fecha_defuncion IS NULL
   AND EXISTS (SELECT 1 FROM afiliacion a WHERE a.derechohabiente_id = d.derechohabiente_id AND a.modalidad_clave NOT IN ('40', '17')
                  AND a.fecha_baja IS NULL AND coalesce(a.fecha_fin_vigencia, 'infinity') >= corte.t::date)
   AND NOT EXISTS (SELECT 1 FROM adscripcion a WHERE a.derechohabiente_id = d.derechohabiente_id AND a.fecha_fin IS NULL)
UNION ALL
SELECT 'Beneficiario sin baja de un titular cuya modalidad no admite beneficiarios', count(*)
  FROM beneficiario r
  JOIN (SELECT a.derechohabiente_id FROM afiliacion a JOIN modalidad m ON m.clave = a.modalidad_clave
         WHERE a.fecha_baja IS NULL GROUP BY a.derechohabiente_id
        HAVING count(*) FILTER (WHERE m.permite_beneficiarios) = 0) s ON s.derechohabiente_id = r.titular_id
 WHERE r.fecha_baja IS NULL
UNION ALL
SELECT 'Afiliación vigente en un registro patronal no vigente', count(*)
  FROM afiliacion a JOIN registro_patronal r USING (registro_patronal_id)
 WHERE a.fecha_baja IS NULL AND r.estatus <> 'vigente'
UNION ALL
SELECT 'Afiliación antes de los 15 años del asegurado', count(*)
  FROM afiliacion a JOIN derechohabiente d USING (derechohabiente_id)
 WHERE a.fecha_alta < d.fecha_nacimiento + INTERVAL '15 years'
UNION ALL
SELECT 'Registro patronal con un número que no es del formato del IMSS o una fracción que no es de tres dígitos', count(*)
  FROM registro_patronal r
 WHERE r.numero_registro !~ '^[A-Z][0-9]{10}$' OR r.fraccion !~ '^[0-9]{3}$'
    OR fn_modalidad_registro(r.numero_registro) NOT IN (SELECT clave FROM modalidad)
UNION ALL
SELECT 'Fracción con registros patronales de distinta clase de riesgo', count(*)
  FROM (SELECT fraccion FROM registro_patronal GROUP BY fraccion HAVING count(DISTINCT clase) > 1) x
UNION ALL
SELECT 'Prefijo de registro patronal (municipio) en más de una subdelegación', count(*)
  FROM (SELECT left(numero_registro, 3) FROM registro_patronal GROUP BY 1 HAVING count(DISTINCT subdelegacion_id) > 1) x
UNION ALL
SELECT 'Registro patronal de una modalidad que no corresponde a su patrón (institución educativa, IMSS, gobierno o empresa)', count(*)
  FROM registro_patronal r JOIN patron p USING (patron_id)
 WHERE NOT fn_registro_del_grupo(fn_grupo_patron(p.rfc, p.razon_social), fn_modalidad_registro(r.numero_registro))
UNION ALL
SELECT 'Afiliación con una modalidad que no corresponde a su registro patronal', count(*)
  FROM afiliacion a JOIN registro_patronal r USING (registro_patronal_id)
 WHERE NOT EXISTS (SELECT 1 FROM regla_modalidad_registro x
                    WHERE x.modalidad = a.modalidad_clave AND x.registro = fn_modalidad_registro(r.numero_registro))
UNION ALL
SELECT 'Seguro facultativo sin fin de vigencia, o a la vez que otra afiliación de la persona', count(*)
  FROM afiliacion a
 WHERE a.modalidad_clave = '32'
   AND (a.fecha_fin_vigencia IS NULL
        OR EXISTS (SELECT 1 FROM afiliacion b
                    WHERE b.derechohabiente_id = a.derechohabiente_id AND b.afiliacion_id <> a.afiliacion_id
                      AND b.modalidad_clave <> '40'
                      AND b.fecha_alta < fn_fin_afiliacion(a.fecha_baja, a.fecha_fin_vigencia)
                      AND a.fecha_alta < fn_fin_afiliacion(b.fecha_baja, b.fecha_fin_vigencia)))
UNION ALL
SELECT 'Continuación voluntaria (40) sin 52 semanas cotizadas en los 5 años previos a la baja, o junto con un empleo o pensión', count(*)
  FROM afiliacion a
 WHERE a.modalidad_clave = '40'
   AND (NOT fn_continuacion_permitida(a.derechohabiente_id, a.fecha_alta)
        OR EXISTS (SELECT 1 FROM afiliacion b JOIN modalidad m ON m.clave = b.modalidad_clave
                    WHERE b.derechohabiente_id = a.derechohabiente_id AND m.regimen = 'obligatorio'
                      AND b.fecha_alta < fn_fin_afiliacion(a.fecha_baja, a.fecha_fin_vigencia)
                      AND a.fecha_alta < fn_fin_afiliacion(b.fecha_baja, b.fecha_fin_vigencia)))
-- ---- Defunciones
UNION ALL
SELECT 'Defunción en urgencias o en el egreso distinta de la fecha de defunción de la persona', count(*)
  FROM muertes m JOIN derechohabiente d USING (derechohabiente_id)
 WHERE d.fecha_defuncion IS DISTINCT FROM m.cuando::date
UNION ALL
SELECT 'Persona fallecida con afiliación, beneficiario, adscripción o incapacidad posteriores', count(*)
  FROM derechohabiente d
 WHERE d.fecha_defuncion IS NOT NULL
   AND (EXISTS (SELECT 1 FROM afiliacion a
                 WHERE a.derechohabiente_id = d.derechohabiente_id AND coalesce(a.fecha_baja, 'infinity') > d.fecha_defuncion)
     OR EXISTS (SELECT 1 FROM beneficiario r
                 WHERE d.derechohabiente_id IN (r.familiar_id, r.titular_id)
                   AND coalesce(r.fecha_baja, 'infinity') > d.fecha_defuncion)
     OR EXISTS (SELECT 1 FROM adscripcion a
                 WHERE a.derechohabiente_id = d.derechohabiente_id AND coalesce(a.fecha_fin, 'infinity') > d.fecha_defuncion)
     OR EXISTS (SELECT 1 FROM incapacidad i JOIN cita c USING (cita_id)
                 WHERE c.derechohabiente_id = d.derechohabiente_id AND i.fecha_inicio > d.fecha_defuncion))
UNION ALL
SELECT 'Cita posterior a la defunción del paciente', count(*)
  FROM cita c JOIN muertes m USING (derechohabiente_id)
 WHERE c.fecha_hora > m.cuando
-- ---- Citas
UNION ALL
SELECT 'Cita, o apertura del expediente, anterior al nacimiento del paciente', count(*)
  FROM (SELECT derechohabiente_id, fecha_hora::date AS fecha FROM cita
        UNION ALL SELECT derechohabiente_id, fecha_apertura FROM expediente) x
  JOIN derechohabiente d USING (derechohabiente_id)
 WHERE x.fecha < d.fecha_nacimiento
UNION ALL
SELECT 'Expediente abierto después de su primera nota médica', count(*)
  FROM expediente x
  JOIN (SELECT expediente_id, min(fecha_hora) AS primera FROM nota_medica GROUP BY expediente_id) n USING (expediente_id)
 WHERE x.fecha_apertura > n.primera::date
UNION ALL
SELECT 'Cita programada en el pasado, o en atención desde antes de la víspera del corte', count(*)
  FROM cita c, corte
 WHERE (c.estatus = 'programada' AND c.fecha_hora < corte.t)
    OR (c.estatus = 'en_atencion' AND c.fecha_hora < corte.t - INTERVAL '1 day')
UNION ALL
SELECT 'Cita en una unidad de otro estado que el domicilio del paciente', count(*)
  FROM cita c JOIN derechohabiente d USING (derechohabiente_id)
  JOIN area_unidad au USING (area_unidad_id) JOIN unidad_medica u USING (unidad_medica_id)
 WHERE u.estado <> d.estado
UNION ALL
-- con las ocho semanas de conservación de derechos posteriores a la baja
SELECT 'Cita en una fecha sin derecho a servicio médico', count(*)
  FROM cita c
 WHERE NOT EXISTS (SELECT 1 FROM afiliacion a                       -- afiliación propia ese día (la 40 y la 17 no dan servicio)
                    WHERE a.derechohabiente_id = c.derechohabiente_id AND a.fecha_alta <= c.fecha_hora::date
                      AND a.modalidad_clave NOT IN ('40', '17')
                      AND (a.fecha_baja IS NULL OR a.fecha_baja + 56 >= c.fecha_hora::date)
                      AND (a.fecha_fin_vigencia IS NULL OR a.fecha_fin_vigencia >= c.fecha_hora::date))
   AND NOT EXISTS (SELECT 1 FROM beneficiario r                     -- o beneficiario de un asegurado
                     JOIN afiliacion a ON a.derechohabiente_id = r.titular_id
                    WHERE r.familiar_id = c.derechohabiente_id
                      AND (r.fecha_baja IS NULL OR r.fecha_baja >= c.fecha_hora::date)
                      AND a.fecha_alta <= c.fecha_hora::date AND a.modalidad_clave NOT IN ('40', '17')
                      AND (a.fecha_baja IS NULL OR a.fecha_baja + 56 >= c.fecha_hora::date)
                      AND (a.fecha_fin_vigencia IS NULL OR a.fecha_fin_vigencia >= c.fecha_hora::date))
UNION ALL
SELECT 'Médico o paciente con dos citas a la misma hora', count(*)
  FROM (SELECT 1 FROM cita WHERE empleado_matricula IS NOT NULL GROUP BY empleado_matricula, fecha_hora HAVING count(*) > 1
        UNION ALL
        SELECT 1 FROM cita c JOIN derechohabiente d USING (derechohabiente_id)       -- por persona (CURP)
         GROUP BY d.curp, c.fecha_hora HAVING count(*) > 1) x
UNION ALL
SELECT 'Cita atendida por alguien que no es médico', count(*)
  FROM cita c JOIN empleado e ON e.matricula = c.empleado_matricula WHERE e.puesto <> 'medico'
UNION ALL
-- horas de cada turno en datos/reglas/turnos.csv; la hospitalización no entra (su cita es el ingreso, no una consulta)
SELECT 'Cita de consulta o de urgencias fuera del turno de su médico', count(*)
  FROM cita c JOIN empleado e ON e.matricula = c.empleado_matricula
  JOIN area_unidad au USING (area_unidad_id) JOIN area_medica m USING (area_medica_id)
  JOIN regla_turnos t ON t.turno = e.turno
 WHERE m.categoria IN ('medicina_familiar', 'consulta_externa', 'urgencias')
   AND NOT (CASE WHEN t.hora_inicio < t.hora_fin
                 THEN extract(hour FROM c.fecha_hora) >= t.hora_inicio AND extract(hour FROM c.fecha_hora) < t.hora_fin
                 ELSE extract(hour FROM c.fecha_hora) >= t.hora_inicio OR extract(hour FROM c.fecha_hora) < t.hora_fin END)
UNION ALL
SELECT 'Consulta de medicina familiar o de especialidad en sábado o domingo', count(*)
  FROM cita c JOIN area_unidad au USING (area_unidad_id) JOIN area_medica m USING (area_medica_id)
 WHERE m.categoria IN ('medicina_familiar', 'consulta_externa')
   AND extract(isodow FROM c.fecha_hora) > (SELECT valor FROM regla_parametros WHERE nombre = 'consulta_ultimo_dia_semana')
UNION ALL
SELECT 'Otra cita del paciente durante su hospitalización', count(*)
  FROM ingreso i JOIN cita o USING (cita_id)
  LEFT JOIN egreso e USING (ingreso_id)
  JOIN cita c ON c.derechohabiente_id = o.derechohabiente_id AND c.cita_id <> o.cita_id
 WHERE c.fecha_hora >= i.fecha_hora_ingreso
   AND (c.fecha_hora <= e.fecha_hora_egreso OR e.fecha_hora_egreso IS NULL AND c.estatus <> 'programada')   -- sigue internado
UNION ALL
SELECT 'Nota, receta, estudio, ingreso o incapacidad de una cita que no está en atención ni atendida', count(*)
  FROM (SELECT cita_id FROM nota_medica
        UNION ALL SELECT cita_id FROM receta UNION ALL SELECT cita_id FROM solicitud_estudio
        UNION ALL SELECT cita_id FROM ingreso UNION ALL SELECT cita_id FROM incapacidad) x
  JOIN cita c USING (cita_id)
 WHERE c.estatus NOT IN ('en_atencion', 'atendida')
UNION ALL
SELECT 'Nota, signos, receta, estudio, ingreso o incapacidad anterior a su cita', count(*)
  FROM (SELECT cita_id, fecha_hora AS cuando FROM nota_medica
        UNION ALL SELECT cita_id, fecha_hora FROM signos_vitales
        UNION ALL SELECT cita_id, fecha_expedicion FROM receta
        UNION ALL SELECT cita_id, fecha_orden + INTERVAL '1 day' - INTERVAL '1 second' FROM solicitud_estudio
        UNION ALL SELECT cita_id, fecha_hora_ingreso FROM ingreso
        UNION ALL SELECT cita_id, fecha_expedicion + INTERVAL '1 day' - INTERVAL '1 second' FROM incapacidad) x
  JOIN cita c USING (cita_id)
 WHERE x.cuando < c.fecha_hora
UNION ALL
SELECT 'Nota de consulta en otro día que su cita', count(*)
  FROM nota_medica n JOIN v_cita c USING (cita_id)
 WHERE c.tipo <> 'urgencia' AND n.fecha_hora::date <> c.fecha_hora::date
UNION ALL
SELECT 'Tipo de nota que no corresponde a una consulta o a una urgencia', count(*)
  FROM nota_medica n JOIN v_cita c USING (cita_id)
 WHERE (c.tipo = 'urgencia' AND n.tipo NOT IN ('inicial', 'evolucion', 'referencia_traslado', 'choque_reanimacion',
                                               'observacion', 'egreso'))
    OR (c.tipo <> 'urgencia' AND n.tipo IN ('choque_reanimacion', 'observacion', 'egreso'))
UNION ALL
SELECT 'Nota médica redactada por alguien que no es médico', count(*)
  FROM nota_medica n JOIN empleado e ON e.matricula = n.empleado_matricula WHERE e.puesto <> 'medico'
UNION ALL
SELECT 'Nota médica en el expediente de otra persona que la de su cita', count(*)
  FROM nota_medica n JOIN expediente x USING (expediente_id) JOIN cita c USING (cita_id)
 WHERE x.derechohabiente_id <> c.derechohabiente_id
-- ---- Urgencias
UNION ALL
SELECT 'Egreso o destino de urgencias en una cita que no es de urgencias', count(*)
  FROM v_cita c
 WHERE c.tipo <> 'urgencia' AND (c.fecha_hora_egreso_urgencias IS NOT NULL OR c.destino_urgencias IS NOT NULL)
UNION ALL
SELECT 'Triage en una cita que no es de urgencias', count(*)
  FROM triage t JOIN v_cita c USING (cita_id) WHERE c.tipo <> 'urgencia'
UNION ALL
SELECT 'Cita de urgencias: sin egreso solo mientras sigue en atención', count(*)
  FROM v_cita c
 WHERE c.tipo = 'urgencia' AND (c.fecha_hora_egreso_urgencias IS NULL) <> (c.estatus = 'en_atencion')
UNION ALL
SELECT 'Triage o nota de urgencias fuera del periodo de la urgencia', count(*)
  FROM (SELECT cita_id, fecha_hora_inicio AS cuando FROM triage
        UNION ALL SELECT cita_id, fecha_hora FROM nota_medica) t
  JOIN v_cita c USING (cita_id)
 WHERE c.tipo = 'urgencia' AND (t.cuando < c.fecha_hora OR t.cuando > c.fecha_hora_egreso_urgencias)
-- ---- Farmacia y laboratorio
UNION ALL
SELECT 'Renglón de receta con más piezas surtidas que recetadas', count(*)
  FROM detalle_receta d
 WHERE (SELECT sum(s.cantidad) FROM surtido s WHERE s.detalle_receta_id = d.detalle_receta_id) > d.cantidad
UNION ALL
SELECT 'Surtido anterior a la expedición de su receta, posterior a su vencimiento o a la defunción del paciente, o de una cita no atendida', count(*)
  FROM surtido s JOIN detalle_receta d USING (detalle_receta_id) JOIN receta r USING (receta_id) JOIN cita c USING (cita_id)
  JOIN derechohabiente p ON p.derechohabiente_id = c.derechohabiente_id
 WHERE s.fecha_hora < r.fecha_expedicion OR s.fecha_hora::date > r.fecha_vencimiento OR s.fecha_hora::date > p.fecha_defuncion
    OR c.estatus <> 'atendida'
UNION ALL
SELECT 'Surtido en una farmacia que no es la de la unidad de la cita ni la de la UMF de adscripción del paciente', count(*)
  FROM surtido s JOIN detalle_receta d USING (detalle_receta_id) JOIN receta r USING (receta_id) JOIN cita c USING (cita_id)
  JOIN area_unidad ac ON ac.area_unidad_id = c.area_unidad_id
  JOIN farmacia f ON f.farmacia_id = s.farmacia_id JOIN area_unidad af ON af.area_unidad_id = f.area_unidad_id
 WHERE af.unidad_medica_id <> ac.unidad_medica_id
   AND NOT EXISTS (SELECT 1 FROM adscripcion a JOIN consultorio k USING (consultorio_id) JOIN area_unidad a2 ON a2.area_unidad_id = k.area_unidad_id
                    WHERE a.derechohabiente_id = c.derechohabiente_id AND a2.unidad_medica_id = af.unidad_medica_id
                      AND a.fecha_inicio <= s.fecha_hora::date AND coalesce(a.fecha_fin, 'infinity') >= s.fecha_hora::date)
UNION ALL
SELECT 'Surtido fuera del horario de la unidad de su farmacia', count(*)
  FROM surtido s JOIN farmacia f USING (farmacia_id) JOIN area_unidad af ON af.area_unidad_id = f.area_unidad_id
  JOIN unidad_medica u ON u.unidad_medica_id = af.unidad_medica_id
 WHERE s.fecha_hora::time < u.hora_apertura OR s.fecha_hora::time > u.hora_cierre
UNION ALL
SELECT 'Estudio realizado o liberado por quien no puede', count(*)
  FROM detalle_solicitud d
 WHERE d.empleado_realiza_matricula NOT IN (SELECT matricula FROM tecnico)
    OR d.empleado_libera_matricula NOT IN (SELECT matricula FROM tecnico)
UNION ALL
SELECT 'Estudio realizado y liberado por personal de distintas unidades', count(*)
  FROM detalle_solicitud d
  JOIN v_empleado r ON r.matricula = d.empleado_realiza_matricula
  JOIN v_empleado l ON l.matricula = d.empleado_libera_matricula
 WHERE r.unidad_medica_id <> l.unidad_medica_id
UNION ALL
SELECT 'Estudio de gabinete liberado sin interpretación, o interpretación en un estudio que no la lleva', count(*)
  FROM detalle_solicitud d JOIN v_estudio e USING (estudio_id)
 WHERE (e.tipo = 'gabinete' AND (d.fecha_hora_liberacion IS NULL) <> (d.interpretacion IS NULL))
    OR (e.tipo <> 'gabinete' AND (d.interpretacion IS NOT NULL OR d.archivo IS NOT NULL))
UNION ALL
SELECT 'Estudio que no es de laboratorio ni de gabinete, o que es de los dos', count(*)
  FROM estudio e
 WHERE (EXISTS (SELECT 1 FROM estudio_laboratorio l WHERE l.estudio_id = e.estudio_id))
       = (EXISTS (SELECT 1 FROM estudio_gabinete g WHERE g.estudio_id = e.estudio_id))
UNION ALL
SELECT 'Estudio realizado en una unidad de menor nivel de atención que el que pide el estudio', count(*)
  FROM detalle_solicitud d JOIN estudio e USING (estudio_id) JOIN v_cita r ON r.cita_id = d.cita_id
  JOIN unidad_medica u ON u.unidad_medica_id = r.unidad_medica_id
  JOIN tipo_unidad_medica t ON t.clave = u.tipo_unidad_medica_clave
 WHERE d.fecha_hora_realizacion IS NOT NULL AND t.nivel_atencion < e.nivel_atencion_minimo
UNION ALL
SELECT 'Estudio realizado antes de que se admitiera su solicitud', count(*)
  FROM detalle_solicitud d JOIN solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id
 WHERE d.fecha_hora_realizacion < s.fecha_hora_admision
UNION ALL
SELECT 'Estudio realizado en una solicitud cancelada', count(*)
  FROM detalle_solicitud d JOIN solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id
 WHERE d.fecha_hora_realizacion IS NOT NULL AND s.fecha_hora_cancelacion IS NOT NULL
-- ---- La cita en que se realiza un estudio (detalle_solicitud.cita_id)
UNION ALL
SELECT 'Estudio agendado en una cita de otro paciente que el de su solicitud', count(*)
  FROM detalle_solicitud d
  JOIN solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id JOIN cita o ON o.cita_id = s.cita_id
  JOIN cita r ON r.cita_id = d.cita_id
  JOIN derechohabiente po ON po.derechohabiente_id = o.derechohabiente_id
  JOIN derechohabiente pr ON pr.derechohabiente_id = r.derechohabiente_id
 WHERE pr.curp <> po.curp
UNION ALL
SELECT 'Estudio agendado en una cita que no es de su tipo (laboratorio o gabinete) ni la que lo pidió', count(*)
  FROM detalle_solicitud d
  JOIN solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id
  JOIN v_estudio e ON e.estudio_id = d.estudio_id
  JOIN cita r ON r.cita_id = d.cita_id
  JOIN area_unidad a ON a.area_unidad_id = r.area_unidad_id JOIN area_medica m ON m.area_medica_id = a.area_medica_id
 WHERE r.cita_id <> s.cita_id AND m.categoria <> e.tipo
UNION ALL
SELECT 'Estudio agendado en otra cita anterior a su orden', count(*)
  FROM detalle_solicitud d
  JOIN solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id JOIN cita r ON r.cita_id = d.cita_id
 WHERE r.cita_id <> s.cita_id AND r.fecha_hora::date < s.fecha_orden
UNION ALL
SELECT 'Estudio realizado antes de su cita, o en una cita que no está en atención ni atendida', count(*)
  FROM detalle_solicitud d JOIN cita r ON r.cita_id = d.cita_id
 WHERE d.fecha_hora_realizacion IS NOT NULL
   AND (d.fecha_hora_realizacion < r.fecha_hora OR r.estatus NOT IN ('en_atencion', 'atendida'))
UNION ALL
SELECT 'Estudio realizado por personal de otra unidad que la de su cita', count(*)
  FROM detalle_solicitud d JOIN v_cita r ON r.cita_id = d.cita_id
  JOIN v_empleado x ON x.matricula = d.empleado_realiza_matricula
 WHERE x.unidad_medica_id <> r.unidad_medica_id
UNION ALL
SELECT 'Cita de laboratorio o gabinete con médico, nota, receta, solicitud, ingreso o incapacidad', count(*)
  FROM v_cita c
 WHERE c.tipo = 'estudio'
   AND (c.empleado_matricula IS NOT NULL
        OR EXISTS (SELECT 1 FROM nota_medica n WHERE n.cita_id = c.cita_id)
        OR EXISTS (SELECT 1 FROM receta x WHERE x.cita_id = c.cita_id)
        OR EXISTS (SELECT 1 FROM solicitud_estudio x WHERE x.cita_id = c.cita_id)
        OR EXISTS (SELECT 1 FROM ingreso x WHERE x.cita_id = c.cita_id)
        OR EXISTS (SELECT 1 FROM incapacidad x WHERE x.cita_id = c.cita_id))
UNION ALL
SELECT 'Parámetro con dos rangos de referencia para el mismo sexo y edad', count(*)
  FROM parametro a
  JOIN parametro b ON b.nombre = a.nombre AND b.parametro_id > a.parametro_id
 WHERE (a.sexo = b.sexo OR 'A' IN (a.sexo, b.sexo))
   AND a.edad_min <= coalesce(b.edad_max, 32767) AND b.edad_min <= coalesce(a.edad_max, 32767)
UNION ALL
SELECT 'Resultado con un parámetro que no corresponde al sexo o a la edad del paciente', count(*)
  FROM resultado r
  JOIN parametro p USING (parametro_id)
  JOIN detalle_solicitud d USING (detalle_solicitud_id)
  JOIN solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id
  JOIN cita c ON c.cita_id = s.cita_id
  JOIN derechohabiente h USING (derechohabiente_id)
 WHERE NOT fn_parametro_aplica(p.sexo, p.edad_min, p.edad_max, h.sexo, h.fecha_nacimiento, s.fecha_orden)
-- ---- Hospitalización
UNION ALL
SELECT 'Ingreso sin cama', count(*)
  FROM ingreso i WHERE NOT EXISTS (SELECT 1 FROM asigna a WHERE a.ingreso_id = i.ingreso_id)
UNION ALL
SELECT 'Cama en un área que no admite camas', count(*)
  FROM cama c JOIN area_unidad a USING (area_unidad_id) JOIN area_medica m USING (area_medica_id)
 WHERE NOT m.admite_camas
UNION ALL
SELECT 'Asignación de una cama no censable', count(*)
  FROM asigna a JOIN cama c USING (cama_id) WHERE NOT c.censable
UNION ALL
SELECT 'Médico tratante que no es médico', count(*)
  FROM medico_trata t JOIN empleado e ON e.matricula = t.empleado_matricula WHERE e.puesto <> 'medico'
UNION ALL
SELECT 'Médico tratante fuera del periodo de la estancia', count(*)
  FROM medico_trata t JOIN ingreso i USING (ingreso_id)
  LEFT JOIN egreso e USING (ingreso_id)
 WHERE t.fecha_hora_inicio < i.fecha_hora_ingreso OR t.fecha_hora_fin > e.fecha_hora_egreso
    OR (e.ingreso_id IS NOT NULL AND t.fecha_hora_fin IS NULL)
-- ---- La misma unidad: el personal trabaja en la unidad donde atiende
UNION ALL
SELECT 'Cita atendida por un médico de otra unidad', count(*)
  FROM v_cita c JOIN v_empleado m ON m.matricula = c.empleado_matricula
 WHERE m.unidad_medica_id <> c.unidad_medica_id
UNION ALL
SELECT 'Nota de consulta firmada por otro médico que el que atendió la cita', count(*)
  FROM nota_medica n JOIN v_cita c USING (cita_id)
 WHERE c.tipo <> 'urgencia' AND n.empleado_matricula IS DISTINCT FROM c.empleado_matricula
UNION ALL
SELECT 'Nota de urgencias firmada por un médico de otra unidad', count(*)
  FROM nota_medica n JOIN v_cita c USING (cita_id)
  JOIN v_empleado m ON m.matricula = n.empleado_matricula
 WHERE c.tipo = 'urgencia' AND m.unidad_medica_id <> c.unidad_medica_id
UNION ALL
SELECT 'Cama o médico tratante de otra unidad que la del ingreso', count(*)
  FROM ingreso i JOIN v_cita c USING (cita_id)
  JOIN (SELECT a.ingreso_id, k.area_unidad_id FROM asigna a JOIN cama k USING (cama_id)
        UNION ALL
        SELECT t.ingreso_id, m.area_unidad_id FROM medico_trata t JOIN v_empleado m ON m.matricula = t.empleado_matricula) x
       USING (ingreso_id)
  JOIN area_unidad ax ON ax.area_unidad_id = x.area_unidad_id
 WHERE ax.unidad_medica_id <> c.unidad_medica_id
-- ---- Incapacidades
UNION ALL
SELECT 'Incapacidad sin un empleo vigente al iniciar', count(*)
  FROM incapacidad i
 WHERE NOT EXISTS (SELECT 1 FROM v_incapacidad_empleo e WHERE e.incapacidad_id = i.incapacidad_id)
UNION ALL
SELECT 'Incapacidad por maternidad de quien no es mujer', count(*)
  FROM v_incapacidad i JOIN derechohabiente d USING (derechohabiente_id)
 WHERE i.ramo_seguro = 'MAT' AND d.sexo <> 'M'
UNION ALL
-- sin interrupción: si pasan días sin cubrir, la siguiente ya es una inicial
SELECT 'Subsecuente que no empieza al día siguiente de que termina otra incapacidad de su ramo', count(*)
  FROM v_incapacidad i
 WHERE i.tipo = 'SUB'
   AND NOT EXISTS (SELECT 1 FROM v_incapacidad x WHERE x.derechohabiente_id = i.derechohabiente_id
                      AND x.ramo_seguro = i.ramo_seguro AND x.fecha_fin = i.fecha_inicio - 1)
UNION ALL
SELECT 'Recaída sin una incapacidad anterior de su ramo', count(*)
  FROM v_incapacidad i
 WHERE i.tipo = 'REC'
   AND NOT EXISTS (SELECT 1 FROM v_incapacidad x WHERE x.derechohabiente_id = i.derechohabiente_id
                      AND x.ramo_seguro = i.ramo_seguro AND x.fecha_fin < i.fecha_inicio)
UNION ALL
-- una incapacidad no se alarga sola: otra exige otra cita, salvo durante una hospitalización
SELECT 'Cita sin ingreso hospitalario con más de una incapacidad', count(*)
  FROM (SELECT cita_id FROM incapacidad GROUP BY cita_id HAVING count(*) > 1) x
 WHERE NOT EXISTS (SELECT 1 FROM ingreso h WHERE h.cita_id = x.cita_id)
UNION ALL
SELECT 'Incapacidades traslapadas de la misma persona', count(*)
  FROM v_incapacidad a JOIN derechohabiente da ON da.derechohabiente_id = a.derechohabiente_id
  JOIN v_incapacidad b ON b.incapacidad_id > a.incapacidad_id
  JOIN derechohabiente db ON db.derechohabiente_id = b.derechohabiente_id AND db.curp = da.curp   -- misma persona
 WHERE a.fecha_inicio <= b.fecha_fin AND b.fecha_inicio <= a.fecha_fin
UNION ALL
SELECT 'Registros de la misma persona (CURP) con datos personales o defunción distintos', count(*)
  FROM derechohabiente a JOIN derechohabiente b ON b.curp = a.curp AND b.derechohabiente_id > a.derechohabiente_id
 WHERE (a.nombres, a.primer_apellido, a.segundo_apellido, a.sexo, a.fecha_nacimiento, a.tipo_sangre, a.fecha_defuncion)
       IS DISTINCT FROM (b.nombres, b.primer_apellido, b.segundo_apellido, b.sexo, b.fecha_nacimiento, b.tipo_sangre,
                         b.fecha_defuncion)
$$;
COMMENT ON FUNCTION fn_revisar_coherencia() IS
    'Reglas de negocio y políticas entre módulos que no dependen de la fecha actual (todas deben dar 0)';

-- Coherencia clínica y de contenido. Los criterios (edades, fármacos, signos, claves CIE-10…) no están aquí sino en
-- las vistas regla_* (12_reglas_datos.sql, que sale de datos/reglas/*.csv, los mismos que usa el generador).
-- Las expresiones se evalúan primero sobre los catálogos o los valores distintos: así la masiva no se alarga.
CREATE FUNCTION fn_revisar_clinica() RETURNS TABLE (regla text, violaciones bigint) LANGUAGE sql STABLE AS $$
WITH
umbral AS (SELECT nombre, valor FROM regla_parametros),
-- diagnóstico de cada cita atendida o en atención (una fila por nota)
dx_cita AS (SELECT cita_id, diagnostico FROM nota_medica),
-- cada renglón recetado con la edad del paciente
recetado AS (SELECT d.detalle_receta_id, d.receta_id, d.medicamento_id, d.dosis, d.frecuencia, d.duracion_dias,
                    r.cita_id, r.fecha_expedicion, c.derechohabiente_id,
                    date_part('year', age(r.fecha_expedicion, h.fecha_nacimiento)) AS edad
               FROM detalle_receta d JOIN receta r ON r.receta_id = d.receta_id
               JOIN cita c USING (cita_id) JOIN derechohabiente h USING (derechohabiente_id)),
-- las reglas de medicamentos.csv que le tocan a cada medicamento del catálogo
farmaco AS (SELECT m.medicamento_id, x.edad_min, x.frecuencias, x.requiere_dx, x.excluye_dx, x.familia, x.dosis,
                   x.dosis_nino, x.dias
              FROM medicamento m JOIN regla_medicamentos x
                ON lower(m.nombre) ~ x.patron AND (x.presentacion IS NULL OR lower(m.presentacion) ~ x.presentacion)),
activos AS (SELECT m.medicamento_id, string_to_array(lower(m.nombre), ' / ') ||
                   ARRAY(SELECT DISTINCT f.familia FROM farmaco f WHERE f.medicamento_id = m.medicamento_id AND f.familia IS NOT NULL) AS a
              FROM medicamento m),
-- para cada texto de diagnóstico distinto, el rango de edad que le toca: manda la regla por texto, luego la clave
dx_distinto AS (SELECT DISTINCT diagnostico FROM nota_medica),
dx_edad AS (SELECT DISTINCT ON (d.diagnostico) d.diagnostico, x.edad_min, x.edad_max
              FROM dx_distinto d JOIN regla_diagnosticos_edad x
                ON (x.texto IS NOT NULL AND lower(substr(d.diagnostico, strpos(d.diagnostico, ' ') + 1)) ~ x.texto)
                OR starts_with(d.diagnostico, x.clave)
             ORDER BY d.diagnostico, (x.texto IS NULL), length(x.clave) DESC NULLS LAST, x.n),
diagnosticado AS (SELECT c.derechohabiente_id, x.clave_a, x.clave_b, n.fecha_hora,
                         starts_with(n.diagnostico, x.clave_a) AS es_a, starts_with(n.diagnostico, x.clave_b) AS es_b
                    FROM nota_medica n JOIN cita c USING (cita_id) JOIN regla_excluyentes x
                      ON starts_with(n.diagnostico, x.clave_a) OR starts_with(n.diagnostico, x.clave_b)),
grave AS (SELECT (SELECT patron FROM regla_gravedad WHERE regla = 'causa_muerte') AS causa_muerte,
                 (SELECT patron FROM regla_gravedad WHERE regla = 'ambulatorio') AS ambulatorio,
                 (SELECT patron FROM regla_gravedad WHERE regla = 'sin_incapacidad') AS sin_incapacidad),
medido AS (SELECT s.cita_id, c.derechohabiente_id, p.nombre, r.valor_texto, r.valor_numerico, s.diagnostico_presuntivo AS dx
             FROM resultado r JOIN parametro p USING (parametro_id)
             JOIN detalle_solicitud ds USING (detalle_solicitud_id)
             JOIN solicitud_estudio s ON s.solicitud_estudio_id = ds.solicitud_estudio_id JOIN cita c ON c.cita_id = s.cita_id
            WHERE p.nombre IN (SELECT parametro FROM regla_resultados)),
indicacion AS (SELECT c.derechohabiente_id, n.recomendaciones AS texto, n.diagnostico AS dx, n.fecha_hora
                 FROM nota_medica n JOIN cita c USING (cita_id)
               UNION ALL
               SELECT c.derechohabiente_id, e.indicaciones, i.diagnostico_ingreso, e.fecha_hora_egreso
                 FROM egreso e JOIN ingreso i USING (ingreso_id) JOIN cita c USING (cita_id)),
indicacion_distinta AS (SELECT DISTINCT texto FROM indicacion),
indicacion_regla AS (SELECT t.texto, x.edad_max, x.requiere_dx
                       FROM indicacion_distinta t JOIN regla_textos x ON t.texto ~ x.texto),
-- hijos de cada asegurado
hijo AS (SELECT r.titular_id, h.derechohabiente_id, h.fecha_nacimiento
           FROM beneficiario r JOIN derechohabiente h ON h.derechohabiente_id = r.familiar_id
          WHERE r.parentesco IN ('HIJO', 'HEST', 'HINC'))
-- ---- Recetas
SELECT 'Receta que repite un principio activo o junta dos antiinflamatorios', count(*)
  FROM detalle_receta a JOIN detalle_receta b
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
-- Se justifica con cualquiera de tres: el diagnóstico de la nota de su cita; un diagnóstico de la misma persona (CURP) en una nota
-- de su expediente de ese día o anterior (el crónico ya diagnosticado: el tratamiento de base de sus controles; NOM-004); o
-- ser coadyuvante (regla_medicamentos_coadyuvantes) de un medicamento que va en la misma receta
SELECT 'Medicamento recetado sin el diagnóstico que lo justifica', count(*)
  FROM recetado r JOIN farmaco f USING (medicamento_id)
 WHERE f.requiere_dx IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM dx_cita d WHERE d.cita_id = r.cita_id AND d.diagnostico ~ f.requiere_dx)
   AND NOT EXISTS (SELECT 1 FROM nota_medica n JOIN cita c2 USING (cita_id) JOIN derechohabiente h2 ON h2.derechohabiente_id = c2.derechohabiente_id
                    WHERE h2.curp = (SELECT curp FROM derechohabiente WHERE derechohabiente_id = r.derechohabiente_id)
                      AND n.fecha_hora::date <= r.fecha_expedicion::date AND n.diagnostico ~ f.requiere_dx)
   AND NOT EXISTS (SELECT 1 FROM regla_medicamentos_coadyuvantes k JOIN medicamento m ON m.medicamento_id = r.medicamento_id
                    WHERE lower(m.nombre) ~ split_part(k.medicamento, '@', 1)
                      AND (split_part(k.medicamento, '@', 2) = '' OR lower(m.presentacion) ~ split_part(k.medicamento, '@', 2))
                      AND EXISTS (SELECT 1 FROM detalle_receta d2 JOIN medicamento m2 USING (medicamento_id)
                                   WHERE d2.receta_id = r.receta_id AND d2.medicamento_id <> r.medicamento_id
                                     AND lower(m2.nombre) ~ k.con_medicamento))
UNION ALL
SELECT 'Medicamento recetado con un diagnóstico que lo contraindica', count(*)
  FROM recetado r JOIN farmaco f USING (medicamento_id)
 WHERE f.excluye_dx IS NOT NULL
   AND EXISTS (SELECT 1 FROM dx_cita d WHERE d.cita_id = r.cita_id AND d.diagnostico ~ f.excluye_dx)
UNION ALL
SELECT 'Medicamento con una dosis o una duración fuera de su posología', count(*)
  FROM recetado r JOIN farmaco f USING (medicamento_id)
 WHERE (f.dosis IS NOT NULL AND r.dosis <> ALL (string_to_array(concat_ws(';', f.dosis, f.dosis_nino), ';')))
    OR (f.dias IS NOT NULL AND r.duracion_dias::text <> ALL (string_to_array(f.dias, ';')))
-- ---- Mediciones
UNION ALL
SELECT 'Talla de un adulto que cambia más de lo admitido entre mediciones', count(*)
  FROM (SELECT c.derechohabiente_id
          FROM signos_vitales x JOIN cita c USING (cita_id) JOIN derechohabiente d USING (derechohabiente_id)
         WHERE c.fecha_hora >= d.fecha_nacimiento + INTERVAL '20 years'
         GROUP BY c.derechohabiente_id
        HAVING max(x.talla) - min(x.talla) > (SELECT valor FROM umbral WHERE nombre = 'talla_adulto_max_cambio_m')) q
UNION ALL
SELECT 'Menor con presión o frecuencia cardiaca fuera de lo normal para su edad en consulta', count(*)
  FROM signos_vitales x JOIN v_cita c USING (cita_id) JOIN derechohabiente d USING (derechohabiente_id)
  JOIN regla_signos_vitales s
    ON date_part('year', age(x.fecha_hora, d.fecha_nacimiento)) BETWEEN s.edad_min AND s.edad_max
 WHERE c.tipo <> 'urgencia'
   AND (x.presion_sistolica NOT BETWEEN s.sistolica_min AND s.sistolica_max
     OR x.presion_diastolica NOT BETWEEN s.diastolica_min AND s.diastolica_max
     OR x.frecuencia_cardiaca NOT BETWEEN s.fc_min AND s.fc_max)
-- ---- Diagnósticos
UNION ALL
SELECT 'Diagnóstico fuera de la edad en que se admite', count(*)
  FROM nota_medica n JOIN dx_edad x USING (diagnostico)
  JOIN cita c USING (cita_id) JOIN derechohabiente d USING (derechohabiente_id)
 -- un día de margen en el tope: una nota de urgencias puede escribirse pasada la medianoche del cumpleaños
 WHERE date_part('year', age(n.fecha_hora, d.fecha_nacimiento)) < x.edad_min
    OR date_part('year', age(n.fecha_hora - INTERVAL '1 day', d.fecha_nacimiento)) > x.edad_max
UNION ALL
SELECT 'Diagnóstico de un solo sexo en una persona del otro', count(*)
  FROM nota_medica n JOIN cita c USING (cita_id) JOIN derechohabiente d USING (derechohabiente_id)
  JOIN regla_diagnosticos_sexo x
    ON (x.clave IS NOT NULL AND n.diagnostico ~ ('^(' || x.clave || ')'))
    OR (x.texto IS NOT NULL AND n.diagnostico ~* x.texto)
 WHERE d.sexo <> x.sexo
UNION ALL
SELECT 'Consulta de especialidad en un área que no corresponde a la edad o al sexo', count(*)
  FROM v_cita c
  JOIN area_unidad a USING (area_unidad_id)
  JOIN area_medica m USING (area_medica_id)
  JOIN regla_areas x ON x.area = m.nombre
  JOIN derechohabiente d USING (derechohabiente_id)
 WHERE c.tipo = 'especialidad'
   AND (date_part('year', age(c.fecha_hora, d.fecha_nacimiento)) NOT BETWEEN x.edad_min AND x.edad_max OR d.sexo <> x.sexo)
UNION ALL
SELECT 'Estudio pedido para un paciente fuera del sexo o la edad del estudio', count(*)
  FROM detalle_solicitud ds
  JOIN estudio e USING (estudio_id)
  JOIN regla_estudios x ON x.estudio = e.nombre
  JOIN solicitud_estudio s ON s.solicitud_estudio_id = ds.solicitud_estudio_id
  JOIN cita c ON c.cita_id = s.cita_id
  JOIN derechohabiente d USING (derechohabiente_id)
 WHERE date_part('year', age(s.fecha_orden, d.fecha_nacimiento)) NOT BETWEEN x.edad_min AND x.edad_max
    OR d.sexo <> x.sexo
UNION ALL
-- claves distintas: no conviven. La misma clave dos veces: ocurre una sola vez (más de 60 días es otro episodio)
SELECT 'Persona con diagnósticos que se excluyen o repetidos cuando ocurren una sola vez', count(*)
  FROM (SELECT derechohabiente_id FROM diagnosticado GROUP BY derechohabiente_id, clave_a, clave_b
        HAVING CASE WHEN clave_a = clave_b THEN max(fecha_hora) - min(fecha_hora) > INTERVAL '60 days'
                    ELSE bool_or(es_a) AND bool_or(es_b) END) q
-- ---- Gravedad
UNION ALL
SELECT 'Defunción por un diagnóstico que no la explica', count(*)
  FROM (SELECT d.diagnostico FROM cita u JOIN dx_cita d USING (cita_id) WHERE u.destino_urgencias = 'defuncion'
        UNION ALL
        SELECT diagnostico_egreso FROM egreso WHERE tipo_egreso = 'defuncion') x, grave g
 WHERE x.diagnostico !~ g.causa_muerte
UNION ALL
SELECT 'Hospitalización o triage rojo por un padecimiento ambulatorio', count(*)
  FROM (SELECT diagnostico_ingreso AS diagnostico FROM ingreso
        UNION ALL
        SELECT d.diagnostico FROM triage t JOIN dx_cita d USING (cita_id) WHERE t.color = 'rojo') x, grave g
 WHERE x.diagnostico ~ g.ambulatorio
UNION ALL
SELECT 'Incapacidad por enfermedad general con un motivo que no incapacita', count(*)
  FROM incapacidad i JOIN dx_cita d USING (cita_id), grave g
 WHERE i.ramo_seguro = 'EG' AND d.diagnostico ~ g.sin_incapacidad
-- ---- Laboratorio
UNION ALL
SELECT 'Grupo sanguíneo o factor Rh distinto al registrado de la persona', count(*)
  FROM medido r JOIN regla_resultados x ON x.parametro = r.nombre
  JOIN derechohabiente h USING (derechohabiente_id)
 WHERE (x.regla = 'grupo_sanguineo' AND r.valor_texto IS DISTINCT FROM rtrim(h.tipo_sangre, '+-'))
    OR (x.regla = 'factor_rh' AND (r.valor_texto = 'Positivo') <> (right(h.tipo_sangre, 1) = '+'))
UNION ALL
SELECT 'Prueba de embarazo que contradice el diagnóstico', count(*)
  FROM medido r JOIN regla_resultados x ON x.parametro = r.nombre
 WHERE (x.regla = 'embarazo' AND (r.valor_texto = 'Positivo') <> (r.dx ~ x.patron))
    OR (x.regla = 'embarazo_hcg' AND (r.valor_numerico > 25) <> (r.dx ~ x.patron)
        AND NOT (x.marcador IS NOT NULL AND r.dx ~ x.marcador))      -- marcador de tumor (C62): puede salir alto
UNION ALL
SELECT 'Estudio de laboratorio con un método distinto al suyo', count(*)
  FROM detalle_solicitud d JOIN estudio e USING (estudio_id) JOIN regla_metodos x ON x.estudio = e.nombre
 WHERE d.metodo IS DISTINCT FROM x.metodo
-- ---- Indicaciones, familia, empleo y domicilio
UNION ALL
SELECT 'Indicación impropia de la edad o de lo que padece la persona', count(*)
  FROM indicacion i JOIN indicacion_regla x USING (texto) JOIN derechohabiente d USING (derechohabiente_id)
 WHERE date_part('year', age(i.fecha_hora, d.fecha_nacimiento)) > x.edad_max
    OR (x.requiere_dx IS NOT NULL AND i.dx !~ x.requiere_dx
        AND NOT EXISTS (SELECT 1 FROM nota_medica n JOIN cita c USING (cita_id)     -- lo que padece la persona (CURP),
                         JOIN derechohabiente o ON o.derechohabiente_id = c.derechohabiente_id   -- en sus dos registros
                         WHERE o.curp = d.curp AND n.diagnostico ~ x.requiere_dx))
UNION ALL
SELECT 'Hermanos nacidos con pocos meses de diferencia sin ser gemelos', count(*)
  FROM hijo a JOIN hijo b ON b.titular_id = a.titular_id AND b.derechohabiente_id > a.derechohabiente_id
 WHERE abs(a.fecha_nacimiento - b.fecha_nacimiento) > 1
   AND abs(a.fecha_nacimiento - b.fecha_nacimiento) < (SELECT valor FROM umbral WHERE nombre = 'intervalo_hermanos_dias')
UNION ALL
SELECT 'Puesto de trabajo que no corresponde a la modalidad o a la actividad del patrón', count(*)
  FROM afiliacion a JOIN registro_patronal r USING (registro_patronal_id)
  JOIN (SELECT x.modalidad_clave, x.fraccion, x.puesto_trabajo
          FROM (SELECT DISTINCT a2.modalidad_clave, r2.fraccion, a2.puesto_trabajo
                  FROM afiliacion a2 JOIN registro_patronal r2 USING (registro_patronal_id)) x
         WHERE NOT fn_puesto_valido(x.modalidad_clave, x.fraccion, x.puesto_trabajo)) malo
    ON malo.modalidad_clave = a.modalidad_clave AND malo.fraccion = r.fraccion
   AND malo.puesto_trabajo IS NOT DISTINCT FROM a.puesto_trabajo
UNION ALL
SELECT 'Código postal que no corresponde al estado del domicilio (derechohabiente, patrón o unidad médica)', count(*)
  FROM (SELECT codigo_postal, estado FROM derechohabiente
        UNION ALL SELECT codigo_postal, estado FROM patron
        UNION ALL SELECT codigo_postal, estado FROM unidad_medica) d
  LEFT JOIN regla_cp_estados x USING (estado)
 WHERE x.estado IS NULL OR left(d.codigo_postal, 2)::int NOT BETWEEN x.cp_min AND x.cp_max
UNION ALL
SELECT 'Triage con un Glasgow que no corresponde a su color', count(*)
  FROM triage t JOIN regla_triage_colores x ON x.color = t.color AND x.signo = 'glasgow'
 WHERE t.apertura_ocular + t.respuesta_verbal + t.respuesta_motora NOT BETWEEN x.minimo AND x.maximo
-- ---- Las reglas de datos/reglas contra los catálogos: se unen por nombre o clave, así que si un catálogo cambia (otro
-- nombre de área, estudio, parámetro o medicamento; otra clave de modalidad) la regla dejaría de aplicarse sin avisar
UNION ALL
SELECT 'Regla de áreas (areas.csv) con un área que no está en el catálogo', count(*)
  FROM regla_areas x WHERE NOT EXISTS (SELECT 1 FROM area_medica m WHERE m.nombre = x.area)
UNION ALL
SELECT 'Regla de estudios (estudios.csv) con un estudio que no está en el catálogo', count(*)
  FROM regla_estudios x WHERE NOT EXISTS (SELECT 1 FROM estudio e WHERE e.nombre = x.estudio)
UNION ALL
SELECT 'Regla de métodos (metodos.csv) con un estudio que no está en el catálogo', count(*)
  FROM regla_metodos x WHERE NOT EXISTS (SELECT 1 FROM estudio e WHERE e.nombre = x.estudio)
UNION ALL
SELECT 'Estudio de laboratorio sin método en metodos.csv', count(*)
  FROM estudio e WHERE EXISTS (SELECT 1 FROM detalle_estudio p WHERE p.estudio_id = e.estudio_id)
    AND NOT EXISTS (SELECT 1 FROM regla_metodos x WHERE x.estudio = e.nombre)
UNION ALL
SELECT 'Regla de resultados (resultados.csv) con un parámetro que no está en el catálogo', count(*)
  FROM regla_resultados x WHERE NOT EXISTS (SELECT 1 FROM parametro p WHERE p.nombre = x.parametro)
UNION ALL
SELECT 'Regla de medicamentos (medicamentos.csv) que no toca ningún medicamento del catálogo', count(*)
  FROM regla_medicamentos x
 WHERE NOT EXISTS (SELECT 1 FROM medicamento m
                    WHERE lower(m.nombre) ~ x.patron AND (x.presentacion IS NULL OR lower(m.presentacion) ~ x.presentacion))
UNION ALL
SELECT 'Regla de modalidad (modalidad_registro.csv o puestos.csv) con una modalidad que no está en el catálogo', count(*)
  FROM (SELECT modalidad FROM regla_modalidad_registro UNION ALL SELECT modalidad FROM regla_puestos) x
 WHERE x.modalidad IS NOT NULL AND NOT EXISTS (SELECT 1 FROM modalidad m WHERE m.clave = x.modalidad)
$$;
COMMENT ON FUNCTION fn_revisar_clinica() IS
    'Coherencia clínica y de contenido según las reglas de datos/reglas (todas deben dar 0)';

CREATE FUNCTION fn_exigir_reglas() RETURNS void LANGUAGE plpgsql AS $$
DECLARE malas text;
BEGIN
    SELECT string_agg(format('%s (%s)', regla, violaciones), '; ') INTO malas
      FROM (SELECT * FROM fn_revisar_reglas()
            UNION ALL SELECT * FROM fn_revisar_cardinalidad()
            UNION ALL SELECT * FROM fn_revisar_coherencia()
            UNION ALL SELECT * FROM fn_revisar_clinica()) x
     WHERE violaciones > 0;
    IF malas IS NOT NULL THEN
        RAISE EXCEPTION 'Los datos violan reglas del modelo: %', malas USING ERRCODE = 'check_violation';
    END IF;
END $$;
COMMENT ON FUNCTION fn_exigir_reglas() IS
    'Error si alguna regla de fn_revisar_reglas, _cardinalidad, _coherencia o _clinica no da 0';
