-- Validación de los datos generados (carga básica o masiva). La corre construir.py (psql -v carga=basica|masiva) y hace
-- fallar la construcción si algo no se cumple. Dos partes:
--   · VIOLACIONES de las reglas nuevas del generador (fechas, calendario, horario, enrutamiento, recetas): deben dar 0.
--   · CASOS de la matriz del derechohabiente: cada situación debe tener al menos una fila (ninguno en 0).
-- Las reglas viejas las revisan sql/30_verificacion.sql y fn_exigir_reglas(): aquí no se repiten.
\set ON_ERROR_STOP on
\if :{?carga}
\else
  \set carga basica
\endif
SELECT :'carga' = 'masiva' AS masiva \gset

CREATE TEMP TABLE r (n serial, tipo text, regla text, cantidad bigint);

-- cada cita con su unidad, su área y su horario
CREATE TEMP VIEW vc AS
SELECT c.cita_id, c.derechohabiente_id AS pac, c.fecha_hora, c.fecha_hora::date AS dia, c.estatus, c.empleado_id,
       au.unidad_medica_id AS u, m.nombre AS area, m.categoria, u.tipo_unidad_medica_id AS tipo, u.estado,
       u.hora_apertura, u.hora_cierre
  FROM cita c JOIN area_unidad au USING (area_unidad_id) JOIN area_medica m USING (area_medica_id)
  JOIN unidad_medica u ON u.unidad_medica_id = au.unidad_medica_id;
CREATE TEMP VIEW habil AS SELECT fecha::date AS dia, es_dia_habil = 'si' AS habil FROM regla_calendario_laboral;

-- la UMF de adscripción del paciente el día de cada cita y el servicio que la cita usa: la AMC, o el área de
-- laboratorio o de gabinete de un estudio pedido en una UMF (lo que pide un hospital se hace en el mismo hospital). Solo
-- cuentan las citas cuyos estudios son todos de nivel 1: los de nivel 2 o 3 los hace un hospital, no la UMF
CREATE TEMP VIEW servicio AS
SELECT v.cita_id, v.u, a.umf, v.area, CASE WHEN v.area = 'Atención Médica Continua' THEN 'AMC' ELSE v.categoria END AS servicio
  FROM vc v
  JOIN LATERAL (SELECT au2.unidad_medica_id AS umf
                  FROM adscripcion s JOIN consultorio k ON k.consultorio_id = s.consultorio_id
                  JOIN area_unidad au2 ON au2.area_unidad_id = k.area_unidad_id
                 WHERE s.derechohabiente_id = v.pac AND v.dia >= s.fecha_inicio AND v.dia <= coalesce(s.fecha_fin, 'infinity')
                 LIMIT 1) a ON true
 WHERE v.area = 'Atención Médica Continua'
    OR (v.categoria IN ('laboratorio', 'gabinete')
        AND EXISTS (SELECT 1 FROM detalle_solicitud d JOIN solicitud_estudio so ON so.solicitud_estudio_id = d.solicitud_estudio_id
                      JOIN vc o ON o.cita_id = so.cita_id WHERE d.cita_id = v.cita_id AND o.tipo = 30  /* UMF */)
        AND NOT EXISTS (SELECT 1 FROM detalle_solicitud d JOIN estudio e USING (estudio_id)
                         WHERE d.cita_id = v.cita_id AND e.nivel_atencion_minimo > 1));

-- ===================================================================================================== violaciones
INSERT INTO r (tipo, regla, cantidad)
SELECT 'violación', x.regla, x.n FROM (
  -- fechas: la clínica va de enero de 2026 a febrero de 2027
  SELECT 'Cita fuera de enero de 2026 a febrero de 2027' AS regla, count(*) AS n
    FROM cita WHERE fecha_hora < '2026-01-01' OR fecha_hora >= '2027-03-01'
  UNION ALL
  SELECT 'Receta, solicitud de estudios, nota o signos vitales fuera de enero de 2026 a febrero de 2027', count(*) FROM (
         SELECT fecha_expedicion::date AS f FROM receta UNION ALL SELECT fecha_orden FROM solicitud_estudio
         UNION ALL SELECT fecha_hora::date FROM nota_medica UNION ALL SELECT fecha_hora::date FROM signos_vitales) t
   WHERE f < '2026-01-01' OR f >= '2027-03-01'
  -- calendario
  UNION ALL
  SELECT 'Jueves y Viernes Santo marcados como inhábiles en el calendario laboral', count(*)
    FROM regla_calendario_laboral WHERE festivo IN ('Jueves Santo', 'Viernes Santo') AND es_dia_habil <> 'si'
  UNION ALL
  SELECT 'Consulta, estudio con cita u otra cita que no es de urgencias, en sábado, domingo o festivo', count(*)
    FROM vc JOIN habil h USING (dia) WHERE NOT h.habil AND categoria <> 'urgencias'
  UNION ALL
  SELECT 'Atención Médica Continua en día inhábil fuera de 8:00 a 14:00', count(*)
    FROM vc JOIN habil h USING (dia)
   WHERE NOT h.habil AND area = 'Atención Médica Continua' AND NOT (fecha_hora::time >= '08:00' AND fecha_hora::time < '14:00')
  -- horario de la unidad y turnos
  UNION ALL
  SELECT 'Cita fuera del horario de apertura y cierre de su unidad', count(*)
    FROM vc WHERE date_trunc('minute', fecha_hora)::time < hora_apertura OR date_trunc('minute', fecha_hora)::time > hora_cierre
  UNION ALL
  SELECT 'Consulta de medicina familiar o de especialidad fuera de 8:00 a 20:00', count(*)
    FROM vc WHERE categoria IN ('medicina_familiar', 'consulta_externa') AND empleado_id IS NOT NULL
              AND NOT (extract(hour FROM fecha_hora) >= 8 AND extract(hour FROM fecha_hora) < 20)
  UNION ALL
  SELECT 'Empleado con un turno que no es matutino, vespertino ni nocturno', count(*)
    FROM empleado WHERE turno NOT IN ('matutino', 'vespertino', 'nocturno')
  -- enrutamiento: una sola unidad de referencia por UMF y área (AMC, laboratorio o gabinete); si la UMF la tiene, ahí
  UNION ALL
  SELECT 'UMF con una AMC o un área de laboratorio o de gabinete repartida en más de una unidad', count(*) FROM (
         SELECT umf, area FROM servicio GROUP BY 1, 2 HAVING count(DISTINCT u) > 1) t
  UNION ALL
  SELECT 'Cita de AMC, laboratorio o gabinete fuera de la UMF del paciente que tiene esa área', count(*)
    FROM servicio s
   WHERE s.u <> s.umf AND EXISTS (SELECT 1 FROM area_unidad au JOIN area_medica m USING (area_medica_id)
                                   WHERE au.unidad_medica_id = s.umf AND m.nombre = s.area AND au.estatus = 'activa')
  -- especialidad solo después de una consulta de medicina familiar (de la persona: en cualquiera de sus dos registros)
  UNION ALL
  SELECT 'Consulta de especialidad sin una consulta atendida de medicina familiar antes', count(*)
    FROM vc c JOIN derechohabiente dc ON dc.derechohabiente_id = c.pac
   WHERE c.categoria IN ('consulta_externa', 'hospitalizacion') AND c.empleado_id IS NOT NULL
     AND NOT EXISTS (SELECT 1 FROM vc o JOIN derechohabiente d2 ON d2.derechohabiente_id = o.pac
                      WHERE d2.curp = dc.curp AND o.categoria = 'medicina_familiar' AND o.estatus = 'atendida'
                        AND o.fecha_hora < c.fecha_hora)
  -- recetas: plazo de a lo más 30 días (M8) y sin recetas resurtibles (D12: ni una cita con dos recetas iguales)
  UNION ALL
  SELECT 'Receta con un plazo de más de 30 días', count(*)
    FROM receta r WHERE r.fecha_vencimiento - r.fecha_expedicion::date > 30
  UNION ALL
  SELECT 'Cita con más de una receta expedida a la misma hora (resurtible)', count(*) FROM (
         SELECT cita_id, fecha_expedicion FROM receta GROUP BY 1, 2 HAVING count(*) > 1) t
  -- medicamentos: nada de antibióticos ni AINE en dengue, exantemáticas y parotiditis; la tuberculosis sin receta;
  -- H. pylori con el esquema completo
  UNION ALL
  SELECT 'Antibiótico o AINE recetado en dengue, chikungunya, varicela, sarampión, rubéola, mano-pie-boca o parotiditis', count(*)
    FROM nota_medica n JOIN receta r ON r.cita_id = n.cita_id JOIN detalle_receta d ON d.receta_id = r.receta_id
    JOIN medicamento m ON m.medicamento_id = d.medicamento_id
   WHERE n.diagnostico ~ '^(A9[0-2]|B01|B05|B06|B08\.4|B26)'
     AND m.nombre ~* '(cilina|^cef|penem|micina|amikacina|floxacino|ciclina|trimetoprima|sulfametoxazol|metronidazol|nitrofuranto|linezolid|diclofenaco|naproxeno|ibuprofeno|ketorolaco|metamizol|acetilsalic|indometacina|meloxicam|piroxicam|celecoxib|ketoprofeno)'
  UNION ALL
  -- sin antifímicos con regla, la tuberculosis no lleva antibiótico; sí puede llevar el tratamiento de base de un crónico de la persona
  SELECT 'Antibiótico o antiviral recetado en una cita de tuberculosis (sus antifímicos no tienen regla)', count(*)
    FROM nota_medica n JOIN receta r ON r.cita_id = n.cita_id JOIN detalle_receta d ON d.receta_id = r.receta_id
    JOIN medicamento m USING (medicamento_id)
   WHERE n.diagnostico ~ '^A1[5-9]' AND m.nombre ~* 'cilina|cef|micina|floxacino|metronidazol|sulfametoxazol|nitrofurant|doxiciclina|clindamicina|penem|vir$'
     AND m.nombre !~* 'estreptomicina|kanamicina'   -- antifímicos del programa: ya tienen regla (R5)
  UNION ALL
  SELECT 'Úlcera o gastritis crónica (K25, K26, K29.5) con amoxicilina o claritromicina sin las dos y un inhibidor de la bomba de protones', count(*)
    FROM (SELECT r.receta_id, bool_or(m.nombre = 'Amoxicilina') AS amox, bool_or(m.nombre = 'Claritromicina') AS clari,
                 bool_or(m.nombre IN ('Omeprazol', 'Pantoprazol')) AS ibp
            FROM receta r JOIN detalle_receta d ON d.receta_id = r.receta_id JOIN medicamento m USING (medicamento_id)
           WHERE EXISTS (SELECT 1 FROM nota_medica n WHERE n.cita_id = r.cita_id AND n.diagnostico ~ '^(K25|K26|K29\.5)')
           GROUP BY r.receta_id) x
   WHERE (amox OR clari) AND NOT (amox AND clari AND ibp)
) x;

\if :masiva
INSERT INTO r (tipo, regla, cantidad)
SELECT 'violación', 'Área de consulta, urgencias u hospitalización de una unidad sin ningún consultorio', count(*)
  FROM area_unidad au JOIN area_medica m USING (area_medica_id)
 WHERE m.categoria IN ('medicina_familiar', 'consulta_externa', 'urgencias', 'hospitalizacion')
   AND NOT EXISTS (SELECT 1 FROM consultorio k WHERE k.area_unidad_id = au.area_unidad_id);
-- que cada AMC de UMF tenga citas es cobertura del millón: lo revisa sql/33_cobertura.sql
\endif

-- ======================================================================================================== casos
-- matriz del derechohabiente: cada situación debe aparecer al menos una vez
INSERT INTO r (tipo, regla, cantidad)
SELECT 'caso', x.regla, x.n FROM (
  SELECT 'Persona con dos registros (asegurada y beneficiaria, misma CURP)' AS regla,
         (SELECT count(*) FROM (SELECT curp FROM derechohabiente GROUP BY 1 HAVING count(*) = 2) t) AS n
  UNION ALL SELECT 'Asegurado en cada modalidad con servicio médico vigente: ' || m.modalidad_id,
         (SELECT count(*) FROM afiliacion a WHERE a.modalidad_id = m.modalidad_id AND a.fecha_baja IS NULL)
    FROM modalidad m WHERE m.modalidad_id IN (10, 32, 33, 45)
  UNION ALL SELECT 'Asegurado en continuación voluntaria (40) vigente, sin servicio médico',
         (SELECT count(*) FROM afiliacion WHERE modalidad_id = 40 AND fecha_baja IS NULL)
  UNION ALL SELECT 'Asegurado en las otras modalidades con registro (13, 14, 17, 30, 35, 36, 42, 43 o 44)',
         (SELECT count(*) FROM afiliacion WHERE modalidad_id NOT IN (10, 32, 33, 38, 40, 45))
  UNION ALL SELECT 'Consulta de fin de semana o festivo en la AMC de su propia UMF',
         (SELECT count(*) FROM servicio s JOIN habil h ON h.dia = (SELECT dia FROM vc WHERE cita_id = s.cita_id)
           WHERE s.servicio = 'AMC' AND NOT h.habil AND s.u = s.umf)
  UNION ALL SELECT 'Consulta de fin de semana o festivo enrutada a urgencias de un hospital de referencia',
         (SELECT count(*) FROM vc v JOIN habil h USING (dia) JOIN adscripcion s ON s.derechohabiente_id = v.pac
                                     AND v.dia >= s.fecha_inicio AND v.dia <= coalesce(s.fecha_fin, 'infinity')
                                     JOIN consultorio k ON k.consultorio_id = s.consultorio_id
                                     JOIN area_unidad au ON au.area_unidad_id = k.area_unidad_id
           WHERE NOT h.habil AND v.area LIKE 'Urgencias%' AND v.tipo BETWEEN 6 AND 18  /* HG*: hospitales generales */ AND v.u <> au.unidad_medica_id
             AND NOT EXISTS (SELECT 1 FROM area_unidad a8 JOIN area_medica m8 USING (area_medica_id)
                              WHERE a8.unidad_medica_id = au.unidad_medica_id AND m8.nombre = 'Atención Médica Continua'))
  UNION ALL SELECT 'Estudio de laboratorio hecho en otra unidad que la de la cita que lo pidió',
         (SELECT count(*) FROM detalle_solicitud d JOIN solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id
            JOIN vc a ON a.cita_id = s.cita_id JOIN vc b ON b.cita_id = d.cita_id
           WHERE a.u <> b.u AND b.categoria = 'laboratorio')
  UNION ALL SELECT 'Estudio de imagenología hecho en otra unidad que la de la cita que lo pidió',
         (SELECT count(*) FROM detalle_solicitud d JOIN solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id
            JOIN vc a ON a.cita_id = s.cita_id JOIN vc b ON b.cita_id = d.cita_id
           WHERE a.u <> b.u AND b.categoria = 'gabinete')
  UNION ALL SELECT 'Estudio de laboratorio hecho en la UMF del paciente',
         (SELECT count(*) FROM detalle_solicitud d JOIN solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id
            JOIN vc a ON a.cita_id = s.cita_id JOIN vc b ON b.cita_id = d.cita_id
           WHERE a.u = b.u AND a.tipo = 30  /* UMF */ AND b.categoria = 'laboratorio')
  UNION ALL SELECT 'Consulta de medicina familiar en Jueves o Viernes Santo',
         (SELECT count(*) FROM vc JOIN regla_calendario_laboral k ON k.fecha::date = vc.dia
           WHERE k.festivo IN ('Jueves Santo', 'Viernes Santo') AND vc.categoria = 'medicina_familiar')
  UNION ALL SELECT 'Cita de medicina familiar programada para febrero de 2027',
         (SELECT count(*) FROM vc WHERE categoria = 'medicina_familiar' AND estatus = 'programada'
                                    AND fecha_hora >= '2027-02-01' AND fecha_hora < '2027-03-01')
  UNION ALL SELECT 'Consulta de especialidad después de una consulta de medicina familiar',
         (SELECT count(*) FROM vc WHERE categoria IN ('consulta_externa', 'hospitalizacion') AND empleado_id IS NOT NULL)
  UNION ALL SELECT 'Receta con al menos un surtido', (SELECT count(DISTINCT d.receta_id) FROM surtido s JOIN detalle_receta d USING (detalle_receta_id))
  UNION ALL SELECT 'Dengue con receta de paracetamol',
         (SELECT count(*) FROM nota_medica n JOIN receta r ON r.cita_id = n.cita_id
            JOIN detalle_receta d ON d.receta_id = r.receta_id JOIN medicamento m USING (medicamento_id)
           WHERE n.diagnostico ~ '^A9[01]' AND m.nombre = 'Paracetamol')
  UNION ALL SELECT 'Exantemática (varicela, sarampión, rubéola o mano-pie-boca) con receta',
         (SELECT count(*) FROM nota_medica n JOIN receta r ON r.cita_id = n.cita_id WHERE n.diagnostico ~ '^(B01|B05|B06|B08\.4)')
  UNION ALL SELECT 'Erradicación de H. pylori con el esquema completo (inhibidor de la bomba, amoxicilina y claritromicina)',
         (SELECT count(*) FROM (SELECT r.receta_id FROM receta r JOIN detalle_receta d ON d.receta_id = r.receta_id
                                  JOIN medicamento m USING (medicamento_id)
                                 WHERE EXISTS (SELECT 1 FROM nota_medica n WHERE n.cita_id = r.cita_id
                                                 AND n.diagnostico ~ '^(K25|K26|K29\.5)')
                                 GROUP BY r.receta_id
                                HAVING bool_or(m.nombre = 'Amoxicilina') AND bool_or(m.nombre = 'Claritromicina')) t)
  UNION ALL SELECT 'Cita de tuberculosis atendida sin receta',
         (SELECT count(*) FROM nota_medica n JOIN cita c USING (cita_id)
           WHERE n.diagnostico ~ '^A1[5-9]' AND c.estatus = 'atendida' AND NOT EXISTS (SELECT 1 FROM receta r WHERE r.cita_id = n.cita_id))
  UNION ALL SELECT 'Cita de urgencias con triage', (SELECT count(*) FROM triage)
  UNION ALL SELECT 'Hospitalización iniciada en urgencias', (SELECT count(*) FROM ingreso)
  UNION ALL SELECT 'Incapacidad expedida', (SELECT count(*) FROM incapacidad)
  UNION ALL SELECT 'Consulta de especialidad en un área que no es de las doce de siempre (todas tienen consultorio)',
         (SELECT count(DISTINCT area) FROM vc WHERE categoria IN ('consulta_externa', 'hospitalizacion') AND empleado_id IS NOT NULL
                                                  AND area NOT IN ('Estomatología', 'Medicina Interna', 'Pediatría Médica', 'Ginecología y Obstetricia',
                                                                   'Traumatología y Ortopedia', 'Cardiología', 'Nefrología', 'Neumología',
                                                                   'Dermatología', 'Oftalmología'))
) x;
\if :masiva
INSERT INTO r (tipo, regla, cantidad)
SELECT 'caso', x.regla, x.n FROM (
  SELECT 'Persona fallecida con su último episodio en urgencias' AS regla,
         (SELECT count(*) FROM cita WHERE destino_urgencias = 'defuncion') AS n
  UNION ALL SELECT 'Cada OOAD con al menos una cita de AMC en fin de semana',
         (SELECT count(DISTINCT u.organo_desconcentrado_id) FROM vc v JOIN habil h USING (dia) JOIN unidad_medica u ON u.unidad_medica_id = v.u
           WHERE v.area = 'Atención Médica Continua' AND NOT h.habil)
) x;
\endif

-- =================================================================================================== resultado
SELECT n, tipo, regla, cantidad,
       CASE WHEN (tipo = 'violación' AND cantidad = 0) OR (tipo = 'caso' AND cantidad > 0) THEN 'OK' ELSE 'FALLA' END AS resultado
  FROM r ORDER BY n;
SELECT count(*) FILTER (WHERE tipo = 'violación') AS reglas, count(*) FILTER (WHERE tipo = 'violación' AND cantidad = 0) AS sin_violaciones,
       count(*) FILTER (WHERE tipo = 'caso') AS casos, count(*) FILTER (WHERE tipo = 'caso' AND cantidad > 0) AS casos_con_filas FROM r;
DO $$
DECLARE malas text;
BEGIN
    SELECT string_agg(regla || ' (' || cantidad || ')', '; ' ORDER BY n) INTO malas
      FROM r WHERE (tipo = 'violación' AND cantidad > 0) OR (tipo = 'caso' AND cantidad = 0);
    IF malas IS NOT NULL THEN
        RAISE EXCEPTION 'sql/35: fallan: %', malas;
    END IF;
END $$;
