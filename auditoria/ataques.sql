-- Ataques a las reglas de la base IMSS v15 (auditorías del 3 y 4 de diciembre de 2026).
-- Cada caso DEBERÍA rechazarse; «ACEPTADO» marca una regla que se puede burlar. Todo se revierte (ROLLBACK).
-- De cada caso aceptado se dice si la revisión en bloque (fn_revisar_*, las reglas que las cargas exigen y que
-- sql/30 vuelve a correr) lo detecta después, o si pasa inadvertido.
-- Requiere la base cargada (sql/20 y sql/21). SQL puro; probado solo con psql.
--   psql -X -d imss -f auditoria/ataques.sql
-- t(caso, sentencias...): '!' dispara las reglas diferidas a mitad del caso; '#' ejecuta sin exigir filas.
BEGIN;
CREATE TEMP TABLE r (n serial, caso text, res text) ON COMMIT DROP;
CREATE TEMP TABLE k (n text PRIMARY KEY, v bigint) ON COMMIT DROP;
CREATE FUNCTION pg_temp.k(nombre text) RETURNS bigint LANGUAGE sql STABLE AS $$ SELECT v FROM k WHERE n = nombre $$;
CREATE FUNCTION pg_temp.t(caso text, VARIADIC s text[]) RETURNS void LANGUAGE plpgsql AS $$
DECLARE x text; c bigint; detectadas text;
BEGIN
  BEGIN
    SET CONSTRAINTS ALL DEFERRED;
    FOREACH x IN ARRAY s LOOP
      IF x = '!' THEN SET CONSTRAINTS ALL IMMEDIATE; SET CONSTRAINTS ALL DEFERRED; CONTINUE; END IF;
      IF left(x, 1) = '#' THEN EXECUTE substr(x, 2); CONTINUE; END IF;
      EXECUTE x; GET DIAGNOSTICS c = ROW_COUNT;
      IF c = 0 THEN RAISE EXCEPTION '%', left(x, 70) USING ERRCODE = 'P0098'; END IF;
    END LOOP;
    SET CONSTRAINTS ALL IMMEDIATE;
    SELECT string_agg(v.regla, '; ') INTO detectadas
      FROM (SELECT * FROM public.fn_revisar_reglas() UNION ALL SELECT * FROM public.fn_revisar_cardinalidad()
            UNION ALL SELECT * FROM public.fn_revisar_coherencia()) v
     WHERE v.violaciones > 0 AND v.regla NOT LIKE 'Llaves: secuencia%';   -- los IDs altos de prueba no cuentan
    RAISE EXCEPTION '%', coalesce(detectadas, '') USING ERRCODE = 'P0099';
  EXCEPTION
    WHEN SQLSTATE 'P0099' THEN INSERT INTO r (caso, res) VALUES (caso, CASE WHEN SQLERRM = '' THEN 'ACEPTADO; la revisión NO lo detecta'
                                                                        ELSE 'ACEPTADO; la revisión lo detecta: ' || left(SQLERRM, 90) END);
    WHEN SQLSTATE 'P0098' THEN INSERT INTO r (caso, res) VALUES (caso, 'sin caso: ' || SQLERRM);
    WHEN OTHERS THEN INSERT INTO r (caso, res) VALUES (caso, 'rechazado [' || SQLSTATE || ']: ' || left(SQLERRM, 70));
  END;
END $$;

-- Identificadores fijos para los casos de varios pasos
INSERT INTO k
SELECT 'P', c.derechohabiente_id FROM hospitalizacion.ingreso i JOIN consulta.cita c USING (cita_id) JOIN hospitalizacion.egreso e USING (ingreso_id)
 WHERE NOT EXISTS (SELECT 1 FROM hospitalizacion.ingreso i2 JOIN consulta.cita c2 USING (cita_id)
                    WHERE c2.derechohabiente_id = c.derechohabiente_id AND NOT EXISTS (SELECT 1 FROM hospitalizacion.egreso e2 WHERE e2.ingreso_id = i2.ingreso_id))
 ORDER BY i.ingreso_id LIMIT 1;
INSERT INTO k SELECT 'Iviejo', min(i.ingreso_id) FROM hospitalizacion.ingreso i JOIN consulta.cita c USING (cita_id) WHERE c.derechohabiente_id = pg_temp.k('P');
INSERT INTO k SELECT 'Pcita', max(cita_id) FROM consulta.cita WHERE derechohabiente_id = pg_temp.k('P') AND estado = 'atendida';
INSERT INTO k SELECT 'Iabierto', min(i.ingreso_id) FROM hospitalizacion.ingreso i WHERE NOT EXISTS (SELECT 1 FROM hospitalizacion.egreso e WHERE e.ingreso_id = i.ingreso_id);
INSERT INTO k SELECT 'Uabierto', au.unidad_medica_id FROM hospitalizacion.ingreso i JOIN consulta.cita c USING (cita_id)
  JOIN organizacion.area_unidad au USING (area_unidad_id) WHERE i.ingreso_id = pg_temp.k('Iabierto');
CREATE TEMP VIEW libre AS
SELECT k.cama_id, au.unidad_medica_id, k.estado_operativo FROM hospitalizacion.cama k JOIN organizacion.area_unidad au USING (area_unidad_id)
 WHERE k.censable AND NOT EXISTS (SELECT 1 FROM hospitalizacion.asigna a WHERE a.cama_id = k.cama_id
                                   AND (a.fecha_hora_fin IS NULL OR a.fecha_hora_fin > localtimestamp - interval '1 day'));
INSERT INTO k SELECT 'camaLibre', min(cama_id) FROM libre WHERE estado_operativo = 'disponible';
INSERT INTO k SELECT 'camaOtraUnidad', min(cama_id) FROM libre WHERE estado_operativo = 'disponible' AND unidad_medica_id <> pg_temp.k('Uabierto');
INSERT INTO k SELECT 'camaMant', min(cama_id) FROM libre WHERE estado_operativo IN ('mantenimiento', 'bloqueada');
INSERT INTO k SELECT 'citaCanc', min(c.cita_id) FROM consulta.cita c JOIN derechohabiencia.asegurado a USING (derechohabiente_id)
 WHERE c.estado = 'cancelada' AND c.fecha_hora < localtimestamp - interval '1 day' AND c.empleado_id IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM hospitalizacion.ingreso i JOIN consulta.cita c2 USING (cita_id) WHERE c2.derechohabiente_id = c.derechohabiente_id
                    AND NOT EXISTS (SELECT 1 FROM hospitalizacion.egreso e WHERE e.ingreso_id = i.ingreso_id));
INSERT INTO k SELECT 'soloBenef', min(b.derechohabiente_id) FROM derechohabiencia.beneficiario b
 WHERE NOT EXISTS (SELECT 1 FROM derechohabiencia.asegurado a WHERE a.derechohabiente_id = b.derechohabiente_id);
INSERT INTO k SELECT 'citaIncap', min(cita_id) FROM incapacidad.incapacidad i WHERE EXISTS (SELECT 1 FROM expediente.nota_consulta n WHERE n.cita_id = i.cita_id);
INSERT INTO k SELECT 'medOtraUnidad', min(e.empleado_id) FROM personal.empleado e JOIN organizacion.area_unidad au USING (area_unidad_id)
 WHERE e.puesto = 'medico' AND au.unidad_medica_id <> (SELECT au2.unidad_medica_id FROM consulta.cita c JOIN organizacion.area_unidad au2 USING (area_unidad_id)
                                                        WHERE c.cita_id = (SELECT min(cita_id) FROM consulta.cita WHERE estado = 'programada'));

DO $d$ BEGIN
-- ======================= A. Hallazgos de la auditoría anterior (A1–A4)
PERFORM pg_temp.t('A2 borrar subtipo de nota (queda sin subtipo)', 'DELETE FROM expediente.nota_consulta WHERE nota_medica_id=(SELECT min(nota_medica_id) FROM expediente.nota_consulta)');
PERFORM pg_temp.t('A2 borrar el unico empleo cubierto de una incapacidad', 'DELETE FROM incapacidad.cubre_empleo WHERE incapacidad_id=(SELECT incapacidad_id FROM incapacidad.cubre_empleo GROUP BY 1 HAVING count(*)=1 LIMIT 1)');
PERFORM pg_temp.t('A2 borrar la unica cama de un ingreso', 'DELETE FROM hospitalizacion.asigna WHERE ingreso_id=(SELECT ingreso_id FROM hospitalizacion.asigna GROUP BY 1 HAVING count(*)=1 LIMIT 1)');
PERFORM pg_temp.t('A2 borrar subtipo de detalle de gabinete', 'DELETE FROM laboratorio.detalle_gabinete WHERE detalle_solicitud_id=(SELECT min(detalle_solicitud_id) FROM laboratorio.detalle_gabinete)');
PERFORM pg_temp.t('A2 igual, tras borrar su registro', $q$WITH v AS (SELECT derechohabiente_id id FROM derechohabiencia.beneficiario x WHERE NOT EXISTS(SELECT 1 FROM derechohabiencia.asegurado a WHERE a.derechohabiente_id=x.derechohabiente_id) LIMIT 1), q AS (DELETE FROM derechohabiencia.registro_beneficiario WHERE beneficiario_id=(SELECT id FROM v) RETURNING beneficiario_id) DELETE FROM derechohabiencia.beneficiario WHERE derechohabiente_id IN (SELECT beneficiario_id FROM q)$q$);
PERFORM pg_temp.t('A3 cambiar nota de consulta a tipo de urgencias', 'UPDATE expediente.nota_medica SET tipo_nota_id=5 WHERE nota_medica_id=(SELECT min(nota_medica_id) FROM expediente.nota_consulta)');
PERFORM pg_temp.t('A3 mover nota al expediente de otro paciente', 'UPDATE expediente.nota_medica m SET expediente_id=(SELECT expediente_id FROM expediente.expediente WHERE expediente_id<>m.expediente_id LIMIT 1) WHERE nota_medica_id=(SELECT min(nota_medica_id) FROM expediente.nota_consulta)');
PERFORM pg_temp.t('A1 beneficiario con fin FUTURO y modalidad que no los permite', $q$INSERT INTO derechohabiencia.registro_beneficiario (registro_beneficiario_id,asegurado_id,beneficiario_id,parentesco_id,fecha_alta,fecha_fin_vigencia)
 SELECT 999999,a.asegurado_id,b.derechohabiente_id,9,CURRENT_DATE,CURRENT_DATE+3650 FROM afiliacion.afiliacion a JOIN afiliacion.modalidad m USING(modalidad_id), derechohabiencia.beneficiario b
 WHERE NOT m.permite_beneficiarios AND a.fecha_baja IS NULL AND a.asegurado_id<>b.derechohabiente_id AND NOT EXISTS(SELECT 1 FROM afiliacion.afiliacion x JOIN afiliacion.modalidad y USING(modalidad_id) WHERE x.asegurado_id=a.asegurado_id AND x.fecha_baja IS NULL AND y.permite_beneficiarios) LIMIT 1$q$);
PERFORM pg_temp.t('A3 cambiar afiliacion a modalidad sin beneficiarios teniendolos', 'UPDATE afiliacion.afiliacion SET modalidad_id=(SELECT min(modalidad_id) FROM afiliacion.modalidad WHERE NOT permite_beneficiarios) WHERE asegurado_id=(SELECT r.asegurado_id FROM derechohabiencia.registro_beneficiario r WHERE fecha_fin_vigencia IS NULL LIMIT 1) AND fecha_baja IS NULL');
PERFORM pg_temp.t('A4 quitar puesto medico a quien atiende citas', $q$UPDATE personal.empleado SET puesto='enfermeria' WHERE empleado_id=(SELECT empleado_id FROM consulta.cita WHERE empleado_id IS NOT NULL LIMIT 1)$q$);
PERFORM pg_temp.t('A3 mover consultorio de area dejando citas', 'UPDATE organizacion.consultorio c SET area_unidad_id=(SELECT a.area_unidad_id FROM organizacion.area_unidad a JOIN organizacion.area_unidad ac ON ac.unidad_medica_id=a.unidad_medica_id WHERE ac.area_unidad_id=c.area_unidad_id AND a.area_unidad_id<>c.area_unidad_id LIMIT 1) WHERE consultorio_id=(SELECT consultorio_id FROM consulta.cita WHERE consultorio_id IS NOT NULL LIMIT 1)');
PERFORM pg_temp.t('A3 mover cita despues del egreso de urgencias', 'UPDATE consulta.cita SET fecha_hora=fecha_hora+interval ''30 days'' WHERE cita_id=(SELECT min(cita_id) FROM consulta.urgencia WHERE fecha_hora_egreso IS NOT NULL)');
PERFORM pg_temp.t('A3 mover ingreso despues de su egreso', 'UPDATE hospitalizacion.ingreso i SET fecha_hora_ingreso=(SELECT fecha_hora+interval ''1 day'' FROM hospitalizacion.egreso e WHERE e.ingreso_id=i.ingreso_id) WHERE ingreso_id=(SELECT min(ingreso_id) FROM hospitalizacion.egreso)');
PERFORM pg_temp.t('A3 cambiar categoria de un area con estudios', $q$UPDATE organizacion.area_medica SET categoria='administrativa' WHERE area_medica_id=45$q$);
PERFORM pg_temp.t('A3 cambiar estudio de un detalle ya con resultados', 'UPDATE laboratorio.detalle_solicitud d SET estudio_id=(SELECT estudio_id FROM laboratorio.estudio e WHERE e.area_medica_id=(SELECT area_medica_id FROM laboratorio.estudio x WHERE x.estudio_id=d.estudio_id) AND e.estudio_id<>d.estudio_id LIMIT 1) WHERE detalle_solicitud_id=(SELECT min(detalle_solicitud_id) FROM laboratorio.resultado)');
PERFORM pg_temp.t('A4 farmacia deja de almacenar un medicamento ya surtido', 'DELETE FROM farmacia.almacena a WHERE (farmacia_id,medicamento_id)=(SELECT r.farmacia_id,d.medicamento_id FROM farmacia.receta r JOIN farmacia.detalle_receta d USING(receta_id) WHERE r.farmacia_id IS NOT NULL LIMIT 1)');
PERFORM pg_temp.t('A3 cama ocupada pasa a no censable', 'UPDATE hospitalizacion.cama SET censable=false WHERE cama_id=(SELECT cama_id FROM hospitalizacion.asigna WHERE fecha_hora_fin IS NULL LIMIT 1)');
PERFORM pg_temp.t('A3 mover inicio de incapacidad fuera de la afiliacion cubierta', 'UPDATE incapacidad.incapacidad SET fecha_inicio=DATE ''1950-01-01'' WHERE incapacidad_id=1');

-- ======================= R. Reglas de la página 2 que se pueden burlar (además de A1–A5)
PERFORM pg_temp.t('R1 cambiar una solicitud de laboratorio (con detalles) a gabinete',
 $q$UPDATE laboratorio.solicitud_estudio s SET tipo_solicitud = 'gabinete', area_unidad_id = x.g
    FROM (SELECT s2.solicitud_estudio_id id, g.area_unidad_id g FROM laboratorio.solicitud_estudio s2
            JOIN organizacion.area_unidad au ON au.area_unidad_id = s2.area_unidad_id
            JOIN organizacion.area_unidad g ON g.unidad_medica_id = au.unidad_medica_id
            JOIN organizacion.area_medica m ON m.area_medica_id = g.area_medica_id
           WHERE s2.tipo_solicitud = 'laboratorio' AND m.categoria = 'gabinete'
             AND EXISTS (SELECT 1 FROM laboratorio.detalle_solicitud d WHERE d.solicitud_estudio_id = s2.solicitud_estudio_id) LIMIT 1) x
   WHERE s.solicitud_estudio_id = x.id$q$);
PERFORM pg_temp.t('R2 dos ingresos abiertos: reingreso válido y luego borrar el egreso anterior',
 $q$INSERT INTO hospitalizacion.ingreso VALUES (999101, pg_temp.k('Pcita'), localtimestamp, 'consulta_externa', 'x', 'x')$q$,
 $q$INSERT INTO hospitalizacion.asigna (asigna_id, ingreso_id, cama_id, fecha_hora_inicio) VALUES (999101, 999101, pg_temp.k('camaLibre'), localtimestamp)$q$,
 '!',
 $q$DELETE FROM hospitalizacion.egreso WHERE ingreso_id = pg_temp.k('Iviejo')$q$);
PERFORM pg_temp.t('R3 cambiar el paciente de una cita con nota e incapacidad (pasa a un no asegurado)',
 $q$UPDATE consulta.cita SET derechohabiente_id = pg_temp.k('soloBenef') WHERE cita_id = pg_temp.k('citaIncap')$q$);
PERFORM pg_temp.t('R4 mover una incapacidad a la cita de otro asegurado (cubre un empleo ajeno)',
 $q$UPDATE incapacidad.incapacidad i SET cita_id = (SELECT c.cita_id FROM consulta.cita c JOIN derechohabiencia.asegurado a USING (derechohabiente_id)
      WHERE c.derechohabiente_id <> (SELECT derechohabiente_id FROM consulta.cita WHERE cita_id = i.cita_id) LIMIT 1)
   WHERE incapacidad_id = (SELECT min(incapacidad_id) FROM incapacidad.incapacidad)$q$);
PERFORM pg_temp.t('R5 mover un parámetro con resultados a otro estudio (catálogo)',
 $q$UPDATE laboratorio.detalle_estudio d SET estudio_id = (SELECT min(estudio_id) FROM laboratorio.estudio e WHERE e.estudio_id <> d.estudio_id
      AND NOT EXISTS (SELECT 1 FROM laboratorio.detalle_estudio x WHERE x.estudio_id = e.estudio_id AND x.parametro_id = d.parametro_id))
   WHERE detalle_estudio_id = (SELECT min(detalle_estudio_id) FROM laboratorio.resultado)$q$);
PERFORM pg_temp.t('R6 el área deja de admitir camas teniendo camas ocupadas',
 $q$UPDATE organizacion.area_medica SET admite_camas = false WHERE area_medica_id = (SELECT min(au.area_medica_id) FROM hospitalizacion.cama k
      JOIN organizacion.area_unidad au USING (area_unidad_id) WHERE k.estado_operativo = 'ocupada')$q$);
PERFORM pg_temp.t('R7 TRUNCATE de un subtipo: todas las notas de consulta quedan sin subtipo',
 '#TRUNCATE expediente.nota_consulta');
PERFORM pg_temp.t('R8 TRUNCATE de asigna: todos los ingresos quedan sin cama',
 '#TRUNCATE hospitalizacion.asigna');
PERFORM pg_temp.t('R9 mover un área médica (con consultorios) a otra unidad',
 $q$UPDATE organizacion.area_unidad SET unidad_medica_id = (SELECT min(unidad_medica_id) FROM organizacion.unidad_medica u
      WHERE NOT EXISTS (SELECT 1 FROM organizacion.area_unidad x WHERE x.unidad_medica_id = u.unidad_medica_id AND x.area_medica_id = area_unidad.area_medica_id))
   WHERE area_unidad_id = (SELECT min(area_unidad_id) FROM organizacion.consultorio)$q$);

-- ======================= L. Lógica que nada revisa (la página 2 no la pide)
PERFORM pg_temp.t('L1 cita en un área de laboratorio',
 $q$UPDATE consulta.cita c SET area_unidad_id = x.lab, consultorio_id = NULL
    FROM (SELECT c2.cita_id id, l.area_unidad_id lab FROM consulta.cita c2 JOIN organizacion.area_unidad au ON au.area_unidad_id = c2.area_unidad_id
            JOIN organizacion.area_unidad l ON l.unidad_medica_id = au.unidad_medica_id JOIN organizacion.area_medica m ON m.area_medica_id = l.area_medica_id
           WHERE m.categoria = 'laboratorio' AND c2.estado = 'programada' LIMIT 1) x WHERE c.cita_id = x.id$q$);
PERFORM pg_temp.t('L2 cita antes de que nazca el paciente',
 $q$UPDATE consulta.cita c SET fecha_hora = d.fecha_nacimiento - 400 FROM derechohabiencia.derechohabiente d
   WHERE d.derechohabiente_id = c.derechohabiente_id AND c.cita_id = (SELECT min(cita_id) FROM consulta.cita WHERE estado = 'programada')$q$);
PERFORM pg_temp.t('L3 cita con un médico adscrito a otra unidad',
 $q$UPDATE consulta.cita SET empleado_id = pg_temp.k('medOtraUnidad') WHERE cita_id = (SELECT min(cita_id) FROM consulta.cita WHERE estado = 'programada')$q$);
PERFORM pg_temp.t('L4 dos citas del mismo médico a la misma hora',
 $q$INSERT INTO consulta.cita (cita_id, derechohabiente_id, area_unidad_id, consultorio_id, empleado_id, fecha_hora, tipo, motivo, estado)
    SELECT 999201, (SELECT min(derechohabiente_id) FROM derechohabiencia.derechohabiente WHERE derechohabiente_id <> c.derechohabiente_id),
           area_unidad_id, consultorio_id, empleado_id, fecha_hora, tipo, 'x', estado FROM consulta.cita c WHERE estado = 'atendida' AND tipo <> 'urgencia' LIMIT 1$q$);
PERFORM pg_temp.t('L5 cita nueva para un derechohabiente dado de baja',
 $q$INSERT INTO consulta.cita (cita_id, derechohabiente_id, area_unidad_id, consultorio_id, empleado_id, fecha_hora, tipo, motivo, estado)
    SELECT 999202, d.derechohabiente_id, c.area_unidad_id, NULL, NULL, localtimestamp + interval '3 days', 'medicina_familiar', 'x', 'programada'
      FROM derechohabiencia.derechohabiente d, consulta.cita c WHERE d.estatus = 'baja' AND c.tipo = 'medicina_familiar' LIMIT 1$q$);
PERFORM pg_temp.t('L6 nota médica sobre una cita cancelada',
 $q$INSERT INTO expediente.nota_medica (nota_medica_id, expediente_id, tipo_nota_id, empleado_id, fecha_hora, diagnostico)
    SELECT 999301, x.expediente_id, 1, c.empleado_id, c.fecha_hora, 'x' FROM consulta.cita c JOIN expediente.expediente x USING (derechohabiente_id)
     WHERE c.cita_id = pg_temp.k('citaCanc')$q$,
 $q$INSERT INTO expediente.nota_consulta (nota_medica_id, cita_id) VALUES (999301, pg_temp.k('citaCanc'))$q$);
PERFORM pg_temp.t('L7 receta sin ningún medicamento, de una cita cancelada',
 $q$INSERT INTO farmacia.receta (receta_id, cita_id, folio, fecha_expedicion, horas_limite) SELECT 999401, cita_id, 'ADV-1', fecha_hora, 72
      FROM consulta.cita WHERE cita_id = pg_temp.k('citaCanc')$q$);
PERFORM pg_temp.t('L8 receta expedida un año antes de su cita',
 $q$UPDATE farmacia.receta SET fecha_expedicion = fecha_expedicion - interval '1 year', fecha_surtido = NULL, farmacia_id = NULL
   WHERE receta_id = (SELECT min(receta_id) FROM farmacia.receta r WHERE NOT EXISTS (SELECT 1 FROM farmacia.detalle_receta d WHERE d.receta_id = r.receta_id AND d.cantidad_surtida > 0))$q$);
PERFORM pg_temp.t('L9 piezas surtidas en una receta que no se surtió',
 $q$UPDATE farmacia.detalle_receta SET cantidad_surtida = cantidad
   WHERE detalle_receta_id = (SELECT min(d.detalle_receta_id) FROM farmacia.detalle_receta d JOIN farmacia.receta r USING (receta_id) WHERE r.farmacia_id IS NULL)$q$);
PERFORM pg_temp.t('L10 ingreso con una cita cancelada',
 $q$INSERT INTO hospitalizacion.ingreso VALUES (999102, pg_temp.k('citaCanc'), localtimestamp, 'programado', 'x', 'x')$q$,
 $q$INSERT INTO hospitalizacion.asigna (asigna_id, ingreso_id, cama_id, fecha_hora_inicio) VALUES (999102, 999102, pg_temp.k('camaLibre'), localtimestamp)$q$);
PERFORM pg_temp.t('L11 alta (egreso) sin liberar la cama',
 $q$INSERT INTO hospitalizacion.egreso (egreso_id, ingreso_id, fecha_hora, tipo_egreso, diagnostico_egreso, condicion_clinica)
    VALUES (999101, pg_temp.k('Iabierto'), localtimestamp, 'mejoria', 'x', 'mejorado')$q$);
PERFORM pg_temp.t('L12 cambiar al paciente a una cama de otra unidad',
 $q$UPDATE hospitalizacion.asigna SET fecha_hora_fin = localtimestamp WHERE ingreso_id = pg_temp.k('Iabierto') AND fecha_hora_fin IS NULL$q$,
 $q$INSERT INTO hospitalizacion.asigna (asigna_id, ingreso_id, cama_id, fecha_hora_inicio) VALUES (999103, pg_temp.k('Iabierto'), pg_temp.k('camaOtraUnidad'), localtimestamp)$q$);
PERFORM pg_temp.t('L13 asignar una cama en mantenimiento o bloqueada',
 $q$UPDATE hospitalizacion.asigna SET fecha_hora_fin = localtimestamp WHERE ingreso_id = pg_temp.k('Iabierto') AND fecha_hora_fin IS NULL$q$,
 $q$INSERT INTO hospitalizacion.asigna (asigna_id, ingreso_id, cama_id, fecha_hora_inicio) VALUES (999104, pg_temp.k('Iabierto'), pg_temp.k('camaMant'), localtimestamp)$q$);
PERFORM pg_temp.t('L14 un ingreso en dos camas a la vez (asignaciones cerradas traslapadas)',
 $q$INSERT INTO hospitalizacion.asigna (asigna_id, ingreso_id, cama_id, fecha_hora_inicio, fecha_hora_fin)
    SELECT 999105, ingreso_id, pg_temp.k('camaLibre'), fecha_hora_inicio, least(fecha_hora_fin, localtimestamp - interval '2 days')
      FROM hospitalizacion.asigna WHERE fecha_hora_fin IS NOT NULL AND fecha_hora_inicio < localtimestamp - interval '3 days' ORDER BY asigna_id DESC LIMIT 1$q$);
PERFORM pg_temp.t('L15 cama asignada un día antes del ingreso',
 $q$UPDATE hospitalizacion.asigna a SET fecha_hora_inicio = a.fecha_hora_inicio - interval '1 day'
   WHERE asigna_id = (SELECT min(a2.asigna_id) FROM hospitalizacion.asigna a2 WHERE NOT EXISTS (SELECT 1 FROM hospitalizacion.asigna b
      WHERE b.cama_id = a2.cama_id AND b.asigna_id <> a2.asigna_id AND b.fecha_hora_inicio < a2.fecha_hora_inicio AND b.fecha_hora_fin > a2.fecha_hora_inicio - interval '2 days'))$q$);
PERFORM pg_temp.t('L16 incapacidad por maternidad a un hombre',
 $q$UPDATE incapacidad.incapacidad SET ramo_seguro_id = 3 WHERE incapacidad_id = (SELECT min(i.incapacidad_id) FROM incapacidad.incapacidad i
      JOIN consulta.cita c USING (cita_id) JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id) WHERE d.sexo = 'H')$q$);
PERFORM pg_temp.t('L17 incapacidad de 30 000 días (fecha_fin en el siglo XXII)',
 $q$UPDATE incapacidad.incapacidad SET dias_autorizados = 30000 WHERE incapacidad_id = (SELECT min(incapacidad_id) FROM incapacidad.incapacidad)$q$);
PERFORM pg_temp.t('L18 subsecuente sin incapacidad inicial',
 $q$UPDATE incapacidad.incapacidad i SET tipo_incapacidad_id = 2 WHERE incapacidad_id = (SELECT min(x.incapacidad_id) FROM incapacidad.incapacidad x
      JOIN consulta.cita c USING (cita_id) WHERE x.tipo_incapacidad_id = 1 AND NOT EXISTS (SELECT 1 FROM incapacidad.incapacidad y JOIN consulta.cita c2 USING (cita_id)
      WHERE c2.derechohabiente_id = c.derechohabiente_id AND y.incapacidad_id <> x.incapacidad_id))$q$);
PERFORM pg_temp.t('L19 estudios entregados sin admisión de la solicitud',
 $q$UPDATE laboratorio.solicitud_estudio SET fecha_hora_admision = NULL WHERE solicitud_estudio_id = (SELECT min(solicitud_estudio_id) FROM laboratorio.detalle_solicitud WHERE fecha_hora_entrega IS NOT NULL)$q$);
PERFORM pg_temp.t('L20 solicitud cancelada que ya tiene resultados',
 $q$UPDATE laboratorio.solicitud_estudio SET estado = 'cancelada' WHERE solicitud_estudio_id = (SELECT min(d.solicitud_estudio_id) FROM laboratorio.resultado r JOIN laboratorio.detalle_solicitud d USING (detalle_solicitud_id))$q$);
PERFORM pg_temp.t('L21 unidad con hora de cierre y sin hora de apertura (CHECK con NULL)',
 $q$UPDATE organizacion.unidad_medica SET hora_apertura = NULL WHERE unidad_medica_id = (SELECT min(unidad_medica_id) FROM organizacion.unidad_medica WHERE hora_cierre IS NOT NULL)$q$);
PERFORM pg_temp.t('L22 CURP con mes 13, que además dice H para una mujer',
 $q$INSERT INTO derechohabiencia.derechohabiente SELECT 999501, 'ZZZZ991399HXXZZZ09', 'x', 'x', NULL, 'M', DATE '1990-01-01', NULL, 'vigente', calle, numero_exterior, NULL, colonia, codigo_postal, ciudad, municipio, estado
      FROM derechohabiencia.derechohabiente LIMIT 1$q$,
 $q$INSERT INTO derechohabiencia.asegurado VALUES (999501, 1, '00999999999')$q$);
PERFORM pg_temp.t('L23 nombre vacío y apellido de puros espacios',
 $q$UPDATE derechohabiencia.derechohabiente SET nombres = '', primer_apellido = '   ' WHERE derechohabiente_id = (SELECT min(derechohabiente_id) FROM derechohabiencia.derechohabiente)$q$);
PERFORM pg_temp.t('L24 presión arterial 60/120 (diastólica mayor que sistólica)',
 $q$UPDATE consulta.triage SET presion_arterial = '60/120' WHERE triage_id = (SELECT min(triage_id) FROM consulta.triage)$q$);
PERFORM pg_temp.t('L25 peso y talla dentro de rango: el IMC calculado desborda',
 $q$UPDATE expediente.nota_consulta SET peso = 400, talla = 0.30 WHERE nota_medica_id = (SELECT min(nota_medica_id) FROM expediente.nota_consulta)$q$);
PERFORM pg_temp.t('L26 beneficiario registrado con parentesco de titular (OR)',
 $q$INSERT INTO derechohabiencia.registro_beneficiario (registro_beneficiario_id, asegurado_id, beneficiario_id, parentesco_id, fecha_alta)
    SELECT 999601, r.asegurado_id, b.derechohabiente_id, 1, CURRENT_DATE FROM derechohabiencia.registro_beneficiario r, derechohabiencia.beneficiario b
     WHERE r.fecha_fin_vigencia IS NULL AND b.derechohabiente_id <> r.asegurado_id
       AND NOT EXISTS (SELECT 1 FROM derechohabiencia.registro_beneficiario x WHERE x.asegurado_id = r.asegurado_id AND x.beneficiario_id = b.derechohabiente_id) LIMIT 1$q$);
PERFORM pg_temp.t('L27 hijo(a) menor de 16 que es 30 años mayor que el asegurado',
 $q$INSERT INTO derechohabiencia.registro_beneficiario (registro_beneficiario_id, asegurado_id, beneficiario_id, parentesco_id, fecha_alta)
    SELECT 999602, r.asegurado_id, b.derechohabiente_id, 9, CURRENT_DATE FROM derechohabiencia.registro_beneficiario r
      JOIN derechohabiencia.derechohabiente t ON t.derechohabiente_id = r.asegurado_id, derechohabiencia.beneficiario b
      JOIN derechohabiencia.derechohabiente d ON d.derechohabiente_id = b.derechohabiente_id
     WHERE r.fecha_fin_vigencia IS NULL AND d.fecha_nacimiento < t.fecha_nacimiento - interval '30 years'
       AND NOT EXISTS (SELECT 1 FROM derechohabiencia.registro_beneficiario x WHERE x.asegurado_id = r.asegurado_id AND x.beneficiario_id = b.derechohabiente_id) LIMIT 1$q$);
PERFORM pg_temp.t('L28 asegurado con parentesco «Hijo(a) menor de 16»',
 $q$UPDATE derechohabiencia.asegurado SET parentesco_id = 9 WHERE derechohabiente_id = (SELECT min(derechohabiente_id) FROM derechohabiencia.asegurado)$q$);
PERFORM pg_temp.t('L29 afiliación nueva con un registro patronal suspendido',
 $q$INSERT INTO afiliacion.afiliacion (afiliacion_id, asegurado_id, registro_patronal_id, modalidad_id, fecha_inicio_vigencia)
    SELECT 999701, (SELECT min(derechohabiente_id) FROM derechohabiencia.asegurado), registro_patronal_id, 1, CURRENT_DATE
      FROM afiliacion.registro_patronal WHERE estado = 'suspendido' LIMIT 1$q$);
PERFORM pg_temp.t('L30 afiliación que empieza antes de nacer el asegurado',
 $q$UPDATE afiliacion.afiliacion a SET fecha_inicio_vigencia = d.fecha_nacimiento - 365 FROM derechohabiencia.derechohabiente d
   WHERE d.derechohabiente_id = a.asegurado_id AND a.afiliacion_id = (SELECT min(afiliacion_id) FROM afiliacion.afiliacion)$q$);
PERFORM pg_temp.t('L31 triage un día antes de la llegada a urgencias',
 $q$UPDATE consulta.triage SET fecha_hora_inicio = fecha_hora_inicio - interval '1 day' WHERE triage_id = (SELECT min(triage_id) FROM consulta.triage)$q$);
PERFORM pg_temp.t('L32 urgencia con destino y sin hora de egreso',
 $q$UPDATE consulta.urgencia SET fecha_hora_egreso = NULL WHERE cita_id = (SELECT min(cita_id) FROM consulta.urgencia WHERE destino = 'alta_domicilio')$q$);
PERFORM pg_temp.t('L33 defunción y después citas atendidas del mismo paciente',
 $q$UPDATE hospitalizacion.egreso e SET tipo_egreso = 'defuncion', condicion_clinica = 'fallecido' WHERE egreso_id = (SELECT min(e2.egreso_id)
      FROM hospitalizacion.egreso e2 JOIN hospitalizacion.ingreso i USING (ingreso_id) JOIN consulta.cita c USING (cita_id)
     WHERE EXISTS (SELECT 1 FROM consulta.cita c2 WHERE c2.derechohabiente_id = c.derechohabiente_id AND c2.fecha_hora > e2.fecha_hora AND c2.estado = 'atendida'))$q$);
PERFORM pg_temp.t('L34 consultorio en un área de laboratorio',
 $q$INSERT INTO organizacion.consultorio (consultorio_id, area_unidad_id, numero)
    SELECT 999801, au.area_unidad_id, 'ADV' FROM organizacion.area_unidad au JOIN organizacion.area_medica m USING (area_medica_id)
     WHERE m.categoria = 'laboratorio' LIMIT 1$q$);
PERFORM pg_temp.t('L35 empleado con especialidad médica que no es médico',
 $q$UPDATE personal.empleado SET especialidad_id = 1, cedula_especialidad = 'ADV0000001' WHERE empleado_id = (SELECT min(empleado_id) FROM personal.empleado WHERE puesto = 'enfermeria')$q$);
END $d$;
SELECT caso, res FROM r ORDER BY n;
ROLLBACK;
