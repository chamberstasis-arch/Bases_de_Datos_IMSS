-- Incoherencias lógicas en los datos cargados que ninguna restricción ni sql/30 revisa (auditoría del 4 de diciembre de 2026).
-- Solo conteos; no imprime datos personales. Requiere la base cargada. SQL puro; probado solo con psql.
--   psql -X -d imss -f auditoria/incoherencias.sql
CREATE TEMP VIEW cu AS   -- unidad de cada cita
SELECT c.*, au.unidad_medica_id AS unidad, am.categoria AS cat_area, au.estatus AS estatus_area
  FROM consulta.cita c JOIN organizacion.area_unidad au USING (area_unidad_id) JOIN organizacion.area_medica am USING (area_medica_id);
CREATE TEMP VIEW eu AS   -- unidad de cada empleado
SELECT e.empleado_id, e.puesto, e.especialidad_id, au.unidad_medica_id AS unidad, e.curp
  FROM personal.empleado e LEFT JOIN organizacion.area_unidad au USING (area_unidad_id);
CREATE TEMP VIEW cur AS  -- fecha y sexo que dice la CURP
SELECT 'derechohabiente' AS quien, derechohabiente_id AS id, curp, sexo, fecha_nacimiento FROM derechohabiencia.derechohabiente;

SELECT * FROM (
-- ---------- identidad
SELECT 'I1 CURP con sexo distinto al registrado' AS hallazgo, count(*) AS casos, (SELECT count(*) FROM cur) AS de
  FROM cur WHERE substr(curp, 11, 1) <> sexo
UNION ALL
SELECT 'I2 CURP con fecha distinta a fecha_nacimiento', count(*), (SELECT count(*) FROM cur)
  FROM cur WHERE substr(curp, 5, 6) <> to_char(fecha_nacimiento, 'YYMMDD')
UNION ALL
SELECT 'I3 CURP de empleado con fecha imposible', count(*), (SELECT count(*) FROM personal.empleado)
  FROM personal.empleado WHERE substr(curp, 7, 2)::int NOT BETWEEN 1 AND 12 OR substr(curp, 9, 2)::int NOT BETWEEN 1 AND 31
UNION ALL
SELECT 'I4 Derechohabiente de más de 105 años', count(*), (SELECT count(*) FROM cur)
  FROM cur WHERE age(fecha_nacimiento) > interval '105 years'
-- ---------- parentesco
UNION ALL
SELECT 'P1 Asegurado con parentesco de beneficiario (cónyuge, hijo, padre...)', count(*), (SELECT count(*) FROM derechohabiencia.asegurado)
  FROM derechohabiencia.asegurado a JOIN derechohabiencia.parentesco p USING (parentesco_id)
 WHERE p.clave NOT IN ('OR', 'ES', 'PE', 'FA', 'VO')
UNION ALL
SELECT 'P2 Registro de beneficiario con parentesco de titular (OR, ES, PE...)', count(*), (SELECT count(*) FROM derechohabiencia.registro_beneficiario)
  FROM derechohabiencia.registro_beneficiario r JOIN derechohabiencia.parentesco p USING (parentesco_id)
 WHERE p.clave IN ('OR', 'ES', 'PE', 'FA', 'VO')
UNION ALL
SELECT 'P3 Hijo(a) mayor o de la misma edad que el asegurado', count(*), (SELECT count(*) FROM derechohabiencia.registro_beneficiario r JOIN derechohabiencia.parentesco p USING (parentesco_id) WHERE p.clave IN ('HIJO','HEST','HINC'))
  FROM derechohabiencia.registro_beneficiario r JOIN derechohabiencia.parentesco p USING (parentesco_id)
  JOIN derechohabiencia.derechohabiente b ON b.derechohabiente_id = r.beneficiario_id
  JOIN derechohabiencia.derechohabiente t ON t.derechohabiente_id = r.asegurado_id
 WHERE p.clave IN ('HIJO', 'HEST', 'HINC') AND b.fecha_nacimiento <= t.fecha_nacimiento + interval '12 years'
UNION ALL
SELECT 'P4 Padre o madre menor que el asegurado + 12 años', count(*), (SELECT count(*) FROM derechohabiencia.registro_beneficiario r JOIN derechohabiencia.parentesco p USING (parentesco_id) WHERE p.clave IN ('PADR','MADR'))
  FROM derechohabiencia.registro_beneficiario r JOIN derechohabiencia.parentesco p USING (parentesco_id)
  JOIN derechohabiencia.derechohabiente b ON b.derechohabiente_id = r.beneficiario_id
  JOIN derechohabiencia.derechohabiente t ON t.derechohabiente_id = r.asegurado_id
 WHERE p.clave IN ('PADR', 'MADR') AND b.fecha_nacimiento > t.fecha_nacimiento - interval '12 years'
UNION ALL
SELECT 'P5 «Padre» mujer o «Madre» hombre', count(*), NULL
  FROM derechohabiencia.registro_beneficiario r JOIN derechohabiencia.parentesco p USING (parentesco_id)
  JOIN derechohabiencia.derechohabiente b ON b.derechohabiente_id = r.beneficiario_id
 WHERE p.clave = 'PADR' AND b.sexo = 'M' OR p.clave = 'MADR' AND b.sexo = 'H'
UNION ALL
SELECT 'P6 «Hijo menor de 16» que hoy tiene 16 o más con registro vigente', count(*), NULL
  FROM derechohabiencia.registro_beneficiario r JOIN derechohabiencia.parentesco p USING (parentesco_id)
  JOIN derechohabiencia.derechohabiente b ON b.derechohabiente_id = r.beneficiario_id
 WHERE p.clave = 'HIJO' AND age(b.fecha_nacimiento) >= interval '16 years' AND r.fecha_fin_vigencia IS NULL
UNION ALL
SELECT 'P7 «Hijo estudiante 16-25» fuera de ese rango con registro vigente', count(*), NULL
  FROM derechohabiencia.registro_beneficiario r JOIN derechohabiencia.parentesco p USING (parentesco_id)
  JOIN derechohabiencia.derechohabiente b ON b.derechohabiente_id = r.beneficiario_id
 WHERE p.clave = 'HEST' AND (age(b.fecha_nacimiento) < interval '16 years' OR age(b.fecha_nacimiento) >= interval '26 years') AND r.fecha_fin_vigencia IS NULL
UNION ALL
SELECT 'P8 Beneficiario con dos cónyuges/concubinos vigentes', count(*), NULL
  FROM (SELECT asegurado_id FROM derechohabiencia.registro_beneficiario r JOIN derechohabiencia.parentesco p USING (parentesco_id)
         WHERE p.clave IN ('CONY', 'CONC', 'UCIV') AND r.fecha_fin_vigencia IS NULL GROUP BY 1 HAVING count(*) > 1) x
UNION ALL
SELECT 'P9 Registro de beneficiario anterior al nacimiento del beneficiario', count(*), NULL
  FROM derechohabiencia.registro_beneficiario r JOIN derechohabiencia.derechohabiente b ON b.derechohabiente_id = r.beneficiario_id
 WHERE r.fecha_alta < b.fecha_nacimiento
-- ---------- estatus guardado contra lo derivado
UNION ALL
SELECT 'S1 estatus «vigente» pero la vista dice sin derecho', count(*), (SELECT count(*) FROM derechohabiencia.derechohabiente WHERE estatus = 'vigente')
  FROM derechohabiencia.v_derechohabiente WHERE estatus = 'vigente' AND NOT con_derecho_servicio_medico
UNION ALL
SELECT 'S2 estatus «no_vigente» pero la vista dice con derecho', count(*), (SELECT count(*) FROM derechohabiencia.derechohabiente WHERE estatus = 'no_vigente')
  FROM derechohabiencia.v_derechohabiente WHERE estatus = 'no_vigente' AND con_derecho_servicio_medico
UNION ALL
SELECT 'S3 Cita «programada» con fecha ya pasada (hoy)', count(*), (SELECT count(*) FROM consulta.cita WHERE estado = 'programada')
  FROM consulta.cita WHERE estado = 'programada' AND fecha_hora < localtimestamp
UNION ALL
SELECT 'S4 Cita atendida/cancelada/no_asistio con fecha futura', count(*), NULL
  FROM consulta.cita WHERE estado IN ('atendida', 'no_asistio') AND fecha_hora > localtimestamp

-- ---------- dónde ocurre la cita
UNION ALL
SELECT 'U1 Cita en área que no es de consulta ni urgencias', count(*), (SELECT count(*) FROM consulta.cita)
  FROM cu WHERE cat_area NOT IN ('consulta_externa', 'urgencias')
UNION ALL
SELECT 'U2 Cita de urgencia fuera de un área de urgencias', count(*), (SELECT count(*) FROM consulta.cita WHERE tipo = 'urgencia')
  FROM cu WHERE tipo = 'urgencia' AND cat_area <> 'urgencias'
UNION ALL
SELECT 'U3 Cita no urgente en área de urgencias', count(*), NULL
  FROM cu WHERE tipo <> 'urgencia' AND cat_area = 'urgencias'
UNION ALL
SELECT 'U4 Cita en área inactiva o en remodelación', count(*), NULL
  FROM cu WHERE estatus_area <> 'activa'
UNION ALL
SELECT 'U5 Médico de la cita adscrito a otra unidad', count(*), (SELECT count(*) FROM consulta.cita WHERE empleado_id IS NOT NULL)
  FROM cu JOIN eu USING (empleado_id) WHERE eu.unidad <> cu.unidad
UNION ALL
SELECT 'U6 Cita de especialidad atendida por médico sin especialidad', count(*), (SELECT count(*) FROM consulta.cita WHERE tipo = 'especialidad' AND empleado_id IS NOT NULL)
  FROM cu JOIN eu USING (empleado_id) WHERE cu.tipo = 'especialidad' AND eu.especialidad_id IS NULL
UNION ALL
SELECT 'U7 Medicina familiar fuera de la unidad de adscripción vigente', count(*), (SELECT count(*) FROM consulta.cita WHERE tipo = 'medicina_familiar')
  FROM cu JOIN derechohabiencia.adscripcion a ON a.derechohabiente_id = cu.derechohabiente_id
       AND cu.fecha_hora::date >= a.fecha_inicio AND (a.fecha_fin IS NULL OR cu.fecha_hora::date <= a.fecha_fin)
  JOIN organizacion.consultorio k ON k.consultorio_id = a.consultorio_id
  JOIN organizacion.area_unidad ak ON ak.area_unidad_id = k.area_unidad_id
 WHERE cu.tipo = 'medicina_familiar' AND ak.unidad_medica_id <> cu.unidad
UNION ALL
SELECT 'U8 Cita antes de nacer el paciente', count(*), NULL
  FROM consulta.cita c JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id) WHERE c.fecha_hora::date < d.fecha_nacimiento
UNION ALL
SELECT 'U9 Cita de urgencia sin registro en urgencia', count(*), NULL
  FROM consulta.cita c WHERE tipo = 'urgencia' AND NOT EXISTS (SELECT 1 FROM consulta.urgencia u WHERE u.cita_id = c.cita_id)
UNION ALL
SELECT 'U10 Adscripción a consultorio que no es de consulta externa', count(*), (SELECT count(*) FROM derechohabiencia.adscripcion)
  FROM derechohabiencia.adscripcion a JOIN organizacion.consultorio k USING (consultorio_id)
  JOIN organizacion.area_unidad au ON au.area_unidad_id = k.area_unidad_id JOIN organizacion.area_medica m USING (area_medica_id)
 WHERE m.categoria <> 'consulta_externa'
UNION ALL
SELECT 'U11 Adscripción que empieza antes de nacer', count(*), NULL
  FROM derechohabiencia.adscripcion a JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id) WHERE a.fecha_inicio < d.fecha_nacimiento
-- ---------- lo que cuelga de una cita que no se atendió
UNION ALL
SELECT 'C1 Nota médica de una cita no atendida', count(*), (SELECT count(*) FROM expediente.nota_consulta)
  FROM expediente.nota_consulta n JOIN consulta.cita c USING (cita_id) WHERE c.estado <> 'atendida'
UNION ALL
SELECT 'C2 Receta de una cita no atendida', count(*), (SELECT count(*) FROM farmacia.receta)
  FROM farmacia.receta r JOIN consulta.cita c USING (cita_id) WHERE c.estado <> 'atendida'
UNION ALL
SELECT 'C3 Solicitud de estudios de una cita no atendida', count(*), (SELECT count(*) FROM laboratorio.solicitud_estudio)
  FROM laboratorio.solicitud_estudio s JOIN consulta.cita c USING (cita_id) WHERE c.estado <> 'atendida'
UNION ALL
SELECT 'C4 Incapacidad de una cita no atendida', count(*), (SELECT count(*) FROM incapacidad.incapacidad)
  FROM incapacidad.incapacidad i JOIN consulta.cita c USING (cita_id) WHERE c.estado <> 'atendida'
UNION ALL
SELECT 'C5 Ingreso de una cita no atendida', count(*), (SELECT count(*) FROM hospitalizacion.ingreso)
  FROM hospitalizacion.ingreso i JOIN consulta.cita c USING (cita_id) WHERE c.estado <> 'atendida'
UNION ALL
SELECT 'C6 Nota de consulta colgada de una cita de urgencia', count(*), NULL
  FROM expediente.nota_consulta n JOIN consulta.cita c USING (cita_id) WHERE c.tipo = 'urgencia'
-- ---------- orden en el tiempo
UNION ALL
SELECT 'T1 Nota anterior a su cita', count(*), (SELECT count(*) FROM expediente.nota_medica)
  FROM (SELECT nota_medica_id, cita_id FROM expediente.nota_consulta UNION ALL SELECT nota_medica_id, cita_id FROM expediente.nota_urgencia) s
  JOIN expediente.nota_medica n USING (nota_medica_id) JOIN consulta.cita c USING (cita_id) WHERE n.fecha_hora < c.fecha_hora
UNION ALL
SELECT 'T2 Receta expedida antes de su cita', count(*), NULL
  FROM farmacia.receta r JOIN consulta.cita c USING (cita_id) WHERE r.fecha_expedicion < c.fecha_hora
UNION ALL
SELECT 'T3 Solicitud ordenada antes del día de su cita', count(*), NULL
  FROM laboratorio.solicitud_estudio s JOIN consulta.cita c USING (cita_id) WHERE s.fecha_orden < c.fecha_hora::date
UNION ALL
SELECT 'T4 Estudio validado antes de la admisión de la muestra', count(*), NULL
  FROM laboratorio.detalle_solicitud d JOIN laboratorio.solicitud_estudio s USING (solicitud_estudio_id)
 WHERE d.fecha_hora_validacion < s.fecha_hora_admision
UNION ALL
SELECT 'T5 Estudio entregado sin admisión de su solicitud', count(*), NULL
  FROM laboratorio.detalle_solicitud d JOIN laboratorio.solicitud_estudio s USING (solicitud_estudio_id)
 WHERE d.fecha_hora_entrega IS NOT NULL AND s.fecha_hora_admision IS NULL
UNION ALL
SELECT 'T6 Ingreso antes de su cita', count(*), NULL
  FROM hospitalizacion.ingreso i JOIN consulta.cita c USING (cita_id) WHERE i.fecha_hora_ingreso < c.fecha_hora
UNION ALL
SELECT 'T7 Cama asignada antes del ingreso o después del egreso', count(*), (SELECT count(*) FROM hospitalizacion.asigna)
  FROM hospitalizacion.asigna a JOIN hospitalizacion.ingreso i USING (ingreso_id) LEFT JOIN hospitalizacion.egreso e USING (ingreso_id)
 WHERE a.fecha_hora_inicio < i.fecha_hora_ingreso OR a.fecha_hora_inicio > e.fecha_hora OR a.fecha_hora_fin > e.fecha_hora
UNION ALL
SELECT 'T8 Médico tratante fuera del periodo del ingreso', count(*), (SELECT count(*) FROM hospitalizacion.medico_trata)
  FROM hospitalizacion.medico_trata m JOIN hospitalizacion.ingreso i USING (ingreso_id) LEFT JOIN hospitalizacion.egreso e USING (ingreso_id)
 WHERE m.fecha_hora_inicio < i.fecha_hora_ingreso OR m.fecha_hora_inicio > e.fecha_hora OR m.fecha_hora_fin > e.fecha_hora
UNION ALL
SELECT 'T9 Incapacidad expedida antes de su cita', count(*), NULL
  FROM incapacidad.incapacidad i JOIN consulta.cita c USING (cita_id) WHERE i.fecha_expedicion < c.fecha_hora::date
UNION ALL
SELECT 'T10 Triage antes de la cita o después del egreso de urgencias', count(*), (SELECT count(*) FROM consulta.triage)
  FROM consulta.triage t JOIN consulta.urgencia u USING (cita_id) JOIN consulta.cita c USING (cita_id)
 WHERE t.fecha_hora_inicio < c.fecha_hora OR t.fecha_hora_inicio > u.fecha_hora_egreso
UNION ALL
SELECT 'T11 Expediente abierto después de su primera nota', count(*), (SELECT count(*) FROM expediente.expediente)
  FROM expediente.expediente x WHERE fecha_apertura > (SELECT min(fecha_hora)::date FROM expediente.nota_medica n WHERE n.expediente_id = x.expediente_id)
UNION ALL
SELECT 'T12 Afiliación que empieza antes de nacer el asegurado', count(*), NULL
  FROM afiliacion.afiliacion a JOIN derechohabiencia.derechohabiente d ON d.derechohabiente_id = a.asegurado_id WHERE a.fecha_inicio_vigencia < d.fecha_nacimiento
UNION ALL
SELECT 'T13 Afiliación que empieza en el futuro (la vista la llama vigente)', count(*), NULL
  FROM afiliacion.v_afiliacion WHERE fecha_inicio_vigencia > CURRENT_DATE AND estado = 'vigente'
-- ---------- unidad distinta en una misma atención
UNION ALL
SELECT 'X1 Cama de otra unidad distinta a la de la cita del ingreso', count(*), (SELECT count(*) FROM hospitalizacion.asigna)
  FROM hospitalizacion.asigna a JOIN hospitalizacion.cama k USING (cama_id) JOIN organizacion.area_unidad au ON au.area_unidad_id = k.area_unidad_id
  JOIN hospitalizacion.ingreso i USING (ingreso_id) JOIN cu ON cu.cita_id = i.cita_id WHERE au.unidad_medica_id <> cu.unidad
UNION ALL
SELECT 'X2 Médico tratante de otra unidad', count(*), NULL
  FROM hospitalizacion.medico_trata m JOIN eu USING (empleado_id) JOIN hospitalizacion.ingreso i USING (ingreso_id) JOIN cu ON cu.cita_id = i.cita_id
 WHERE eu.unidad <> cu.unidad
UNION ALL
SELECT 'X3 Receta surtida en la farmacia de otra unidad', count(*), (SELECT count(*) FROM farmacia.receta WHERE farmacia_id IS NOT NULL)
  FROM farmacia.receta r JOIN farmacia.farmacia f USING (farmacia_id) JOIN cu USING (cita_id) WHERE f.unidad_medica_id <> cu.unidad
UNION ALL
SELECT 'X4 Nota escrita por médico distinto al de la cita', count(*), NULL
  FROM expediente.nota_consulta n JOIN expediente.nota_medica m USING (nota_medica_id) JOIN consulta.cita c USING (cita_id)
 WHERE c.empleado_id IS NOT NULL AND c.empleado_id <> m.empleado_id
UNION ALL
SELECT 'X5 Liberador del estudio de otra unidad', count(*), (SELECT count(*) FROM laboratorio.detalle_solicitud WHERE empleado_libera_id IS NOT NULL)
  FROM laboratorio.detalle_solicitud d JOIN eu ON eu.empleado_id = d.empleado_libera_id JOIN organizacion.area_unidad au ON au.area_unidad_id = d.area_unidad_id
 WHERE eu.unidad <> au.unidad_medica_id
UNION ALL
SELECT 'X6 Incapacidad autorizada por médico distinto al de la cita', count(*), NULL
  FROM incapacidad.incapacidad i JOIN consulta.cita c USING (cita_id) WHERE c.empleado_id <> i.empleado_autoriza_id
-- ---------- estados contradictorios
UNION ALL
SELECT 'E1 Receta NO surtida con piezas surtidas', count(*), (SELECT count(*) FROM farmacia.receta WHERE farmacia_id IS NULL)
  FROM farmacia.receta r WHERE r.farmacia_id IS NULL AND EXISTS (SELECT 1 FROM farmacia.detalle_receta d WHERE d.receta_id = r.receta_id AND d.cantidad_surtida > 0)
UNION ALL
SELECT 'E2 Receta sin ningún medicamento', count(*), NULL
  FROM farmacia.receta r WHERE NOT EXISTS (SELECT 1 FROM farmacia.detalle_receta d WHERE d.receta_id = r.receta_id)
UNION ALL
SELECT 'E3 Solicitud sin ningún estudio', count(*), (SELECT count(*) FROM laboratorio.solicitud_estudio)
  FROM laboratorio.solicitud_estudio s WHERE NOT EXISTS (SELECT 1 FROM laboratorio.detalle_solicitud d WHERE d.solicitud_estudio_id = s.solicitud_estudio_id)
UNION ALL
SELECT 'E4 Solicitud cancelada o sin recibir con resultados', count(*), NULL
  FROM laboratorio.solicitud_estudio s WHERE s.estado IN ('cancelada', 'solicitada')
   AND EXISTS (SELECT 1 FROM laboratorio.detalle_solicitud d JOIN laboratorio.resultado r USING (detalle_solicitud_id) WHERE d.solicitud_estudio_id = s.solicitud_estudio_id)
UNION ALL
SELECT 'E5 Solicitud completada con algún detalle sin resultado', count(*), (SELECT count(*) FROM laboratorio.solicitud_estudio WHERE estado = 'completada')
  FROM laboratorio.solicitud_estudio s WHERE s.estado = 'completada' AND EXISTS (
        SELECT 1 FROM laboratorio.detalle_solicitud d WHERE d.solicitud_estudio_id = s.solicitud_estudio_id AND d.fecha_hora_validacion IS NULL)
UNION ALL
SELECT 'E6 Detalle de laboratorio validado pero sin resultados', count(*), NULL
  FROM laboratorio.detalle_laboratorio l JOIN laboratorio.detalle_solicitud d USING (detalle_solicitud_id)
 WHERE d.fecha_hora_validacion IS NOT NULL AND NOT EXISTS (SELECT 1 FROM laboratorio.resultado r WHERE r.detalle_solicitud_id = l.detalle_solicitud_id)
UNION ALL
SELECT 'E7 Urgencia con destino «hospitalizacion» sin ingreso', count(*), (SELECT count(*) FROM consulta.urgencia WHERE destino = 'hospitalizacion')
  FROM consulta.urgencia u WHERE destino = 'hospitalizacion' AND NOT EXISTS (SELECT 1 FROM hospitalizacion.ingreso i WHERE i.cita_id = u.cita_id)
UNION ALL
SELECT 'E8 Ingreso «vía urgencias» que no viene de una cita de urgencia', count(*), (SELECT count(*) FROM hospitalizacion.ingreso WHERE via_procedencia = 'urgencias')
  FROM hospitalizacion.ingreso i JOIN consulta.cita c USING (cita_id) WHERE i.via_procedencia = 'urgencias' AND c.tipo <> 'urgencia'
UNION ALL
SELECT 'E9 Ingreso desde una urgencia cuyo destino no es hospitalización', count(*), NULL
  FROM hospitalizacion.ingreso i JOIN consulta.urgencia u USING (cita_id) WHERE u.destino IS DISTINCT FROM 'hospitalizacion'
UNION ALL
SELECT 'E10 Urgencia con destino pero sin hora de egreso (o al revés)', count(*), NULL
  FROM consulta.urgencia WHERE (destino IS NULL) <> (fecha_hora_egreso IS NULL)
UNION ALL
SELECT 'E11 Ingreso sin médico tratante', count(*), (SELECT count(*) FROM hospitalizacion.ingreso)
  FROM hospitalizacion.ingreso i WHERE NOT EXISTS (SELECT 1 FROM hospitalizacion.medico_trata m WHERE m.ingreso_id = i.ingreso_id)
UNION ALL
SELECT 'E12 Maternidad para un hombre', count(*), (SELECT count(*) FROM incapacidad.incapacidad i JOIN incapacidad.ramo_seguro r USING (ramo_seguro_id) WHERE r.clave = 'MAT')
  FROM incapacidad.incapacidad i JOIN incapacidad.ramo_seguro r USING (ramo_seguro_id) JOIN consulta.cita c USING (cita_id)
  JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id) WHERE r.clave = 'MAT' AND d.sexo = 'H'
UNION ALL
SELECT 'E13 Incapacidad a derechohabiente dado de baja', count(*), NULL
  FROM incapacidad.incapacidad i JOIN consulta.cita c USING (cita_id) JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id) WHERE d.estatus = 'baja'
UNION ALL
SELECT 'E14 Incapacidad de riesgo de trabajo sin afiliación obligatoria', count(*), NULL
  FROM incapacidad.incapacidad i JOIN incapacidad.ramo_seguro r USING (ramo_seguro_id)
 WHERE r.clave = 'RT' AND NOT EXISTS (SELECT 1 FROM incapacidad.cubre_empleo ce JOIN afiliacion.afiliacion a USING (afiliacion_id)
        JOIN afiliacion.modalidad m USING (modalidad_id) WHERE ce.incapacidad_id = i.incapacidad_id AND m.regimen = 'obligatorio')
UNION ALL
SELECT 'E15 Afiliación vigente de un derechohabiente con estatus baja', count(*), NULL
  FROM afiliacion.v_afiliacion a JOIN derechohabiencia.derechohabiente d ON d.derechohabiente_id = a.asegurado_id
 WHERE a.estado = 'vigente' AND d.estatus = 'baja'
UNION ALL
SELECT 'E16 dias_acumulados que suman series distintas (más de un INI en el mismo ramo)', count(*), NULL
  FROM (SELECT c.derechohabiente_id, i.ramo_seguro_id FROM incapacidad.incapacidad i JOIN consulta.cita c USING (cita_id)
         WHERE i.tipo_incapacidad_id = 1 GROUP BY 1, 2 HAVING count(*) > 1) x
UNION ALL
SELECT 'E17 Personal con especialidad médica sin ser médico', count(*), NULL
  FROM personal.empleado WHERE especialidad_id IS NOT NULL AND puesto <> 'medico'
UNION ALL
SELECT 'E18 Empleado sin área (no se sabe su unidad)', count(*), (SELECT count(*) FROM personal.empleado)
  FROM personal.empleado WHERE area_unidad_id IS NULL
) z ORDER BY hallazgo;
