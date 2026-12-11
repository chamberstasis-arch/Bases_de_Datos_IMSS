-- Consultas de ejemplo que cruzan módulos. SQL puro: funciona en psql y en cualquier cliente (ejecuta cada una aparte).
-- Los datos van de 2000 a la fecha de corte (2 de diciembre de 2026), más citas programadas hasta mayo de 2027.
-- Solo leen; requieren la base cargada (sql/20 y una carga ficticia: sql/21 básica o sql/22 masiva).
-- Los valores marcados con «← cámbialo» son de ejemplo; donde va una subconsulta, puedes poner un número.
-- Con un millón de derechohabientes las consultas que recorren todo (por estado, por año) tardan algunos segundos.
-- Los estados usan el nombre oficial: 'Veracruz de Ignacio de la Llave', 'Michoacán de Ocampo', 'Coahuila de Zaragoza'.

-- 1. Del expediente al derechohabiente, y todos los estudios que se ha hecho, con sus resultados.
--    expediente → derechohabiente → cita → solicitud_estudio → detalle_solicitud → estudio (→ resultado → parámetro)
SELECT x.expediente_id, d.derechohabiente_id, d.nombres || ' ' || d.primer_apellido AS paciente,
       s.folio, s.fecha_orden, s.estatus AS estatus_solicitud, e.nombre AS estudio, e.tipo,
       u.nombre AS unidad_que_procesa, ds.fecha_hora_realizacion, ds.fecha_hora_liberacion, ds.fecha_hora_entrega,
       p.nombre AS parametro, coalesce(r.valor_numerico::text, r.valor_texto) AS valor, p.unidad_medida
  FROM expediente x
  JOIN derechohabiente d USING (derechohabiente_id)
  JOIN cita c ON c.derechohabiente_id = d.derechohabiente_id
  JOIN (SELECT s.*, d.tipo_solicitud, CASE WHEN s.fecha_hora_cancelacion IS NOT NULL THEN 'cancelada' WHEN s.fecha_hora_admision IS NULL AND d.agendados = d.n THEN 'agendada' WHEN s.fecha_hora_admision IS NULL THEN 'solicitada' WHEN d.realizados = 0 THEN 'recibida' WHEN d.entregados = d.n THEN 'completada' ELSE 'en_proceso' END AS estatus FROM solicitud_estudio s CROSS JOIN LATERAL (SELECT string_agg(DISTINCT e.tipo, ', ') AS tipo_solicitud, count(*) AS n, count(x.cita_id) AS agendados, count(x.fecha_hora_realizacion) AS realizados, count(x.fecha_hora_entrega) AS entregados FROM detalle_solicitud x JOIN (SELECT e.*, CASE WHEN EXISTS (SELECT 1 FROM estudio_gabinete g WHERE g.estudio_id = e.estudio_id) THEN 'gabinete' ELSE 'laboratorio' END AS tipo FROM estudio e) e USING (estudio_id) WHERE x.solicitud_estudio_id = s.solicitud_estudio_id) d) s ON s.cita_id = c.cita_id
  JOIN detalle_solicitud ds ON ds.solicitud_estudio_id = s.solicitud_estudio_id
  JOIN (SELECT e.*, CASE WHEN EXISTS (SELECT 1 FROM estudio_gabinete g WHERE g.estudio_id = e.estudio_id) THEN 'gabinete' ELSE 'laboratorio' END AS tipo FROM estudio e) e ON e.estudio_id = ds.estudio_id
  LEFT JOIN (SELECT e.*, k.area_unidad_id, a.unidad_medica_id FROM empleado e LEFT JOIN consultorio k USING (consultorio_id) LEFT JOIN area_unidad a ON a.area_unidad_id = k.area_unidad_id) t ON t.matricula = ds.empleado_realiza_matricula
  LEFT JOIN area_unidad au ON au.area_unidad_id = t.area_unidad_id
  LEFT JOIN unidad_medica u ON u.unidad_medica_id = au.unidad_medica_id
  LEFT JOIN resultado r ON r.detalle_solicitud_id = ds.detalle_solicitud_id
  LEFT JOIN parametro p ON p.parametro_id = r.parametro_id
 WHERE x.expediente_id = (SELECT x2.expediente_id FROM expediente x2       -- ← cámbialo: el que tiene más
                            JOIN cita c2 USING (derechohabiente_id)            --   estudios de los primeros 2,000
                            JOIN solicitud_estudio s2 USING (cita_id)
                           WHERE x2.derechohabiente_id <= 2000
                           GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1)
 ORDER BY s.fecha_orden, e.nombre, p.nombre;

-- 2. Estudios realizados en Veracruz (por personal de unidades del estado), del más frecuente al menos frecuente.
SELECT e.nombre AS estudio, e.tipo, count(*) AS veces,
       count(*) FILTER (WHERE ds.fecha_hora_entrega IS NOT NULL) AS entregados,
       count(DISTINCT c.derechohabiente_id) AS pacientes
  FROM detalle_solicitud ds
  JOIN (SELECT e.*, CASE WHEN EXISTS (SELECT 1 FROM estudio_gabinete g WHERE g.estudio_id = e.estudio_id) THEN 'gabinete' ELSE 'laboratorio' END AS tipo FROM estudio e) e USING (estudio_id)
  JOIN (SELECT e.*, k.area_unidad_id, a.unidad_medica_id FROM empleado e LEFT JOIN consultorio k USING (consultorio_id) LEFT JOIN area_unidad a ON a.area_unidad_id = k.area_unidad_id) t ON t.matricula = ds.empleado_realiza_matricula
  JOIN area_unidad au ON au.area_unidad_id = t.area_unidad_id
  JOIN unidad_medica u ON u.unidad_medica_id = au.unidad_medica_id
  JOIN solicitud_estudio s ON s.solicitud_estudio_id = ds.solicitud_estudio_id
  JOIN cita c ON c.cita_id = s.cita_id
 WHERE u.estado = 'Veracruz de Ignacio de la Llave'                       -- ← cámbialo
 GROUP BY e.nombre, e.tipo
 ORDER BY veces DESC, e.nombre;

-- 3. Estudios por estado y por unidad (la del personal que los realizó).
SELECT u.estado, u.nombre AS unidad, count(*) AS estudios,
       count(*) FILTER (WHERE e.tipo = 'laboratorio') AS laboratorio, count(*) FILTER (WHERE e.tipo = 'gabinete') AS gabinete
  FROM detalle_solicitud ds
  JOIN (SELECT e.*, CASE WHEN EXISTS (SELECT 1 FROM estudio_gabinete g WHERE g.estudio_id = e.estudio_id) THEN 'gabinete' ELSE 'laboratorio' END AS tipo FROM estudio e) e USING (estudio_id)
  JOIN (SELECT e.*, k.area_unidad_id, a.unidad_medica_id FROM empleado e LEFT JOIN consultorio k USING (consultorio_id) LEFT JOIN area_unidad a ON a.area_unidad_id = k.area_unidad_id) t ON t.matricula = ds.empleado_realiza_matricula
  JOIN area_unidad au ON au.area_unidad_id = t.area_unidad_id
  JOIN unidad_medica u ON u.unidad_medica_id = au.unidad_medica_id
 GROUP BY u.estado, u.nombre
 ORDER BY u.estado, estudios DESC;

-- 4. Historial de un paciente: cada cita con su unidad, médico, diagnóstico de la nota y medicamentos recetados.
SELECT c.fecha_hora, c.tipo, c.estatus, u.nombre AS unidad, am.nombre AS area,
       m.nombres || ' ' || m.primer_apellido AS medico, n.diagnostico,
       string_agg(med.nombre || ' (' || coalesce((SELECT sum(s.cantidad) FROM surtido s WHERE s.detalle_receta_id = dr.detalle_receta_id), 0) || '/' || dr.cantidad || ')', '; ') AS medicamentos_surtidos_de_recetados
  FROM (SELECT c.*, CASE m.categoria WHEN 'urgencias' THEN 'urgencia' WHEN 'medicina_familiar' THEN 'medicina_familiar' WHEN 'laboratorio' THEN 'estudio' WHEN 'gabinete' THEN 'estudio' ELSE 'especialidad' END AS tipo, a.unidad_medica_id FROM cita c JOIN area_unidad a USING (area_unidad_id) JOIN area_medica m USING (area_medica_id)) c
  JOIN area_unidad au USING (area_unidad_id)
  JOIN unidad_medica u ON u.unidad_medica_id = au.unidad_medica_id
  JOIN area_medica am USING (area_medica_id)
  LEFT JOIN empleado m ON m.matricula = c.empleado_matricula
  LEFT JOIN LATERAL (SELECT x.diagnostico FROM nota_medica x WHERE x.cita_id = c.cita_id
                      ORDER BY x.fecha_hora LIMIT 1) n ON true
  LEFT JOIN receta rc ON rc.cita_id = c.cita_id
  LEFT JOIN detalle_receta dr ON dr.receta_id = rc.receta_id
  LEFT JOIN medicamento med ON med.medicamento_id = dr.medicamento_id
 WHERE c.derechohabiente_id = (SELECT derechohabiente_id FROM cita                  -- ← cámbialo: el que tiene más citas
                                WHERE derechohabiente_id <= 2000                    --   de los primeros 2,000
                                GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1)
 GROUP BY c.cita_id, c.fecha_hora, c.tipo, c.estatus, u.nombre, am.nombre, m.nombres, m.primer_apellido, n.diagnostico
 ORDER BY c.fecha_hora;

-- 5. Un asegurado: sus empleos (patrón, registro patronal, subdelegación y OOAD) y sus beneficiarios.
SELECT 'empleo' AS que, p.razon_social AS detalle, rp.numero_registro AS clave, s.nombre || ' / ' || o.nombre AS lugar,
       a.fecha_alta AS desde, a.situacion
  FROM (SELECT a.*, CASE WHEN a.fecha_baja IS NOT NULL THEN 'baja' WHEN a.fecha_fin_vigencia < CURRENT_DATE THEN 'vencida' ELSE 'vigente' END AS situacion FROM afiliacion a) a
  JOIN registro_patronal rp ON rp.registro_patronal_id = a.registro_patronal_id
  JOIN patron p ON p.patron_id = rp.patron_id
  JOIN subdelegacion s ON s.subdelegacion_id = rp.subdelegacion_id
  JOIN organo_desconcentrado o ON o.organo_id = s.ooad_id
 WHERE a.derechohabiente_id = (SELECT titular_id FROM beneficiario                  -- ← cámbialo: el que tiene
                                WHERE titular_id <= 2000 GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1)   -- más beneficiarios
UNION ALL
SELECT 'beneficiario', b.nombres || ' ' || b.primer_apellido,
       CASE r.parentesco WHEN 'CONY' THEN 'Cónyuge' WHEN 'CONC' THEN 'Concubina(o)' WHEN 'UCIV' THEN 'Unión civil'
                         WHEN 'HIJO' THEN 'Hijo(a) menor de 16' WHEN 'HEST' THEN 'Hijo(a) estudiante'
                         WHEN 'HINC' THEN 'Hijo(a) con incapacidad' WHEN 'PADR' THEN 'Padre' ELSE 'Madre' END,
       NULL, r.fecha_alta, CASE WHEN b.con_derecho_servicio_medico THEN 'con derecho' ELSE 'sin derecho' END
  FROM beneficiario r
  JOIN (WITH cubre AS NOT MATERIALIZED ( SELECT derechohabiente_id FROM afiliacion a WHERE a.modalidad_clave NOT IN ('40', '17') AND (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= CURRENT_DATE) AND (fecha_baja IS NULL OR fecha_baja >= CURRENT_DATE - 56)), con_derecho AS ( SELECT derechohabiente_id FROM cubre UNION SELECT b.familiar_id FROM beneficiario b JOIN cubre x ON x.derechohabiente_id = b.titular_id WHERE b.fecha_baja IS NULL OR b.fecha_baja >= CURRENT_DATE) SELECT d.*, date_part('year', age(coalesce(d.fecha_defuncion, CURRENT_DATE), d.fecha_nacimiento))::int AS edad, d.fecha_defuncion IS NULL AND s.derechohabiente_id IS NOT NULL AS con_derecho_servicio_medico FROM derechohabiente d LEFT JOIN con_derecho s ON s.derechohabiente_id = d.derechohabiente_id) b ON b.derechohabiente_id = r.familiar_id
 WHERE r.titular_id = (SELECT titular_id FROM beneficiario                          -- ← cámbialo (el mismo)
                        WHERE titular_id <= 2000 GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1)
 ORDER BY 1, 5;

-- 6. Derechohabientes por estado, cuántos tienen hoy derecho a servicio médico y cuántos han fallecido.
SELECT estado, count(*) AS derechohabientes, count(*) FILTER (WHERE con_derecho_servicio_medico) AS con_derecho,
       count(*) FILTER (WHERE NOT con_derecho_servicio_medico AND fecha_defuncion IS NULL) AS sin_derecho,
       count(*) FILTER (WHERE fecha_defuncion IS NOT NULL) AS fallecidos
  FROM (WITH cubre AS NOT MATERIALIZED ( SELECT derechohabiente_id FROM afiliacion a WHERE a.modalidad_clave NOT IN ('40', '17') AND (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= CURRENT_DATE) AND (fecha_baja IS NULL OR fecha_baja >= CURRENT_DATE - 56)), con_derecho AS ( SELECT derechohabiente_id FROM cubre UNION SELECT b.familiar_id FROM beneficiario b JOIN cubre x ON x.derechohabiente_id = b.titular_id WHERE b.fecha_baja IS NULL OR b.fecha_baja >= CURRENT_DATE) SELECT d.*, date_part('year', age(coalesce(d.fecha_defuncion, CURRENT_DATE), d.fecha_nacimiento))::int AS edad, d.fecha_defuncion IS NULL AND s.derechohabiente_id IS NOT NULL AS con_derecho_servicio_medico FROM derechohabiente d LEFT JOIN con_derecho s ON s.derechohabiente_id = d.derechohabiente_id) v_derechohabiente GROUP BY estado
 ORDER BY derechohabientes DESC;

-- 7. Asegurados vigentes por patrón, con la OOAD donde está su registro patronal.
SELECT p.rfc, p.razon_social, o.nombre AS ooad, count(DISTINCT a.derechohabiente_id) AS asegurados_vigentes
  FROM afiliacion a
  JOIN registro_patronal rp USING (registro_patronal_id)
  JOIN patron p USING (patron_id)
  JOIN subdelegacion s ON s.subdelegacion_id = rp.subdelegacion_id
  JOIN organo_desconcentrado o ON o.organo_id = s.ooad_id
 WHERE a.fecha_baja IS NULL
 GROUP BY p.rfc, p.razon_social, o.nombre
 ORDER BY asegurados_vigentes DESC
 LIMIT 20;

-- 8. Medicamentos más recetados en un estado, y qué parte se surtió.
SELECT med.nombre, med.presentacion, count(*) AS recetas, sum(dr.cantidad) AS piezas_recetadas,
       sum(coalesce((SELECT sum(s.cantidad) FROM surtido s WHERE s.detalle_receta_id = dr.detalle_receta_id), 0)) AS piezas_surtidas
  FROM detalle_receta dr
  JOIN medicamento med USING (medicamento_id)
  JOIN receta rc ON rc.receta_id = dr.receta_id
  JOIN cita c USING (cita_id)
  JOIN area_unidad au USING (area_unidad_id)
  JOIN unidad_medica u USING (unidad_medica_id)
 WHERE u.estado = 'Jalisco'                                               -- ← cámbialo
 GROUP BY med.nombre, med.presentacion
 ORDER BY recetas DESC
 LIMIT 15;

-- 9. Pacientes hospitalizados ahora: cama, área, hospital, días de estancia y médico tratante.
SELECT i.ingreso_id, d.nombres || ' ' || d.primer_apellido AS paciente, u.nombre AS hospital, am.nombre AS area,
       k.numero AS cama, v.dias_estancia, m.nombres || ' ' || m.primer_apellido AS medico_tratante
  FROM (SELECT i.*, e.fecha_hora_egreso, greatest(coalesce(e.fecha_hora_egreso::date, CURRENT_DATE) - i.fecha_hora_ingreso::date, 0) AS dias_estancia FROM ingreso i LEFT JOIN egreso e USING (ingreso_id)) v
  JOIN ingreso i USING (ingreso_id)
  JOIN cita c ON c.cita_id = i.cita_id
  JOIN derechohabiente d ON d.derechohabiente_id = c.derechohabiente_id
  JOIN asigna a ON a.ingreso_id = i.ingreso_id AND a.fecha_hora_fin IS NULL
  JOIN cama k ON k.cama_id = a.cama_id
  JOIN area_unidad au ON au.area_unidad_id = k.area_unidad_id
  JOIN area_medica am ON am.area_medica_id = au.area_medica_id
  JOIN unidad_medica u ON u.unidad_medica_id = au.unidad_medica_id
  LEFT JOIN medico_trata t ON t.ingreso_id = i.ingreso_id AND t.rol = 'tratante'
  LEFT JOIN empleado m ON m.matricula = t.empleado_matricula
 WHERE v.fecha_hora_egreso IS NULL
 ORDER BY v.dias_estancia DESC;

-- 10. Egresos hospitalarios por hospital y tipo (curación, mejoría, traslado, fuga, defunción…) y estancia promedio.
SELECT u.estado, u.nombre AS hospital, e.tipo_egreso, count(*) AS egresos, round(avg(v.dias_estancia), 1) AS estancia_promedio
  FROM egreso e
  JOIN (SELECT i.*, e.fecha_hora_egreso, greatest(coalesce(e.fecha_hora_egreso::date, CURRENT_DATE) - i.fecha_hora_ingreso::date, 0) AS dias_estancia FROM ingreso i LEFT JOIN egreso e USING (ingreso_id)) v USING (ingreso_id)
  JOIN cita c ON c.cita_id = v.cita_id                           -- el hospital es la unidad de la cita
  JOIN area_unidad au ON au.area_unidad_id = c.area_unidad_id
  JOIN unidad_medica u ON u.unidad_medica_id = au.unidad_medica_id
 GROUP BY u.estado, u.nombre, e.tipo_egreso
 ORDER BY u.estado, u.nombre, egresos DESC;

-- 11. Urgencias: color del primer triage contra el destino del paciente.
SELECT t.color, coalesce(u.destino_urgencias, '(sigue en urgencias)') AS destino, count(*) AS urgencias
  FROM (SELECT c.*, CASE m.categoria WHEN 'urgencias' THEN 'urgencia' WHEN 'medicina_familiar' THEN 'medicina_familiar' WHEN 'laboratorio' THEN 'estudio' WHEN 'gabinete' THEN 'estudio' ELSE 'especialidad' END AS tipo, a.unidad_medica_id FROM cita c JOIN area_unidad a USING (area_unidad_id) JOIN area_medica m USING (area_medica_id)) u
  JOIN LATERAL (SELECT color FROM triage x WHERE x.cita_id = u.cita_id ORDER BY x.fecha_hora_inicio LIMIT 1) t ON true
 WHERE u.tipo = 'urgencia'
 GROUP BY t.color, u.destino_urgencias
 ORDER BY array_position(ARRAY['rojo', 'naranja', 'amarillo', 'verde', 'azul'], t.color), urgencias DESC;

-- 12. Incapacidades por ramo y patrón (los empleos vigentes al iniciar): certificados y días autorizados.
SELECT i.ramo_seguro AS ramo, p.razon_social AS patron,
       count(DISTINCT i.incapacidad_id) AS certificados, sum(i.dias_autorizados) AS dias
  FROM incapacidad i
  JOIN (SELECT i.incapacidad_id, a.afiliacion_id, a.registro_patronal_id, a.modalidad_clave FROM incapacidad i JOIN cita c USING (cita_id) JOIN afiliacion a ON a.derechohabiente_id = c.derechohabiente_id JOIN modalidad m ON m.clave = a.modalidad_clave WHERE m.clave NOT IN ('PE', '40', '32', '33') AND a.fecha_alta <= i.fecha_inicio AND (a.fecha_baja IS NULL OR a.fecha_baja > i.fecha_inicio) AND (a.fecha_fin_vigencia IS NULL OR a.fecha_fin_vigencia >= i.fecha_inicio)) e USING (incapacidad_id)
  JOIN registro_patronal rp ON rp.registro_patronal_id = e.registro_patronal_id
  JOIN patron p ON p.patron_id = rp.patron_id
 GROUP BY i.ramo_seguro, p.razon_social
 ORDER BY dias DESC
 LIMIT 20;

-- 13. Resultados de laboratorio fuera de rango, por estudio y parámetro.
SELECT estudio, parametro, count(*) AS resultados, count(*) FILTER (WHERE fuera_de_rango) AS fuera_de_rango,
       round(100.0 * count(*) FILTER (WHERE fuera_de_rango) / count(*), 1) AS porcentaje
  FROM (SELECT r.resultado_id, r.detalle_solicitud_id, e.nombre AS estudio, p.nombre AS parametro, r.valor_numerico, r.valor_texto, p.unidad_medida, p.sexo, p.edad_min, p.edad_max, p.valor_ref_min, p.valor_ref_max, p.valor_ref_texto, r.valor_numerico < p.valor_ref_min OR r.valor_numerico > p.valor_ref_max AS fuera_de_rango FROM resultado r JOIN detalle_solicitud d USING (detalle_solicitud_id) JOIN estudio e USING (estudio_id) JOIN parametro p USING (parametro_id)) v_resultado WHERE valor_numerico IS NOT NULL
 GROUP BY estudio, parametro
 HAVING count(*) FILTER (WHERE fuera_de_rango) > 0
 ORDER BY fuera_de_rango DESC;

-- 14. Médicos con más consultas atendidas, con su unidad y especialidad.
SELECT m.matricula, m.nombres || ' ' || m.primer_apellido AS medico, coalesce(es.nombre, 'Medicina general') AS especialidad,
       u.nombre AS unidad, count(*) AS consultas_atendidas
  FROM cita c
  JOIN (SELECT e.*, k.area_unidad_id, a.unidad_medica_id FROM empleado e LEFT JOIN consultorio k USING (consultorio_id) LEFT JOIN area_unidad a ON a.area_unidad_id = k.area_unidad_id) m ON m.matricula = c.empleado_matricula
  LEFT JOIN especialidad es ON es.especialidad_id = m.especialidad_id
  JOIN area_unidad au ON au.area_unidad_id = m.area_unidad_id
  JOIN unidad_medica u ON u.unidad_medica_id = au.unidad_medica_id
 WHERE c.estatus = 'atendida'
 GROUP BY m.matricula, m.nombres, m.primer_apellido, es.nombre, u.nombre
 ORDER BY consultas_atendidas DESC
 LIMIT 20;

-- 15. Pacientes adscritos a una UMF, por consultorio y turno, y cuántos tienen hoy derecho.
SELECT u.nombre AS umf, k.numero AS consultorio, a.turno, count(*) AS adscritos,
       count(*) FILTER (WHERE d.con_derecho_servicio_medico) AS con_derecho
  FROM adscripcion a
  JOIN consultorio k USING (consultorio_id)
  JOIN area_unidad ak ON ak.area_unidad_id = k.area_unidad_id
  JOIN unidad_medica u ON u.unidad_medica_id = ak.unidad_medica_id
  JOIN (WITH cubre AS NOT MATERIALIZED ( SELECT derechohabiente_id FROM afiliacion a WHERE a.modalidad_clave NOT IN ('40', '17') AND (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= CURRENT_DATE) AND (fecha_baja IS NULL OR fecha_baja >= CURRENT_DATE - 56)), con_derecho AS ( SELECT derechohabiente_id FROM cubre UNION SELECT b.familiar_id FROM beneficiario b JOIN cubre x ON x.derechohabiente_id = b.titular_id WHERE b.fecha_baja IS NULL OR b.fecha_baja >= CURRENT_DATE) SELECT d.*, date_part('year', age(coalesce(d.fecha_defuncion, CURRENT_DATE), d.fecha_nacimiento))::int AS edad, d.fecha_defuncion IS NULL AND s.derechohabiente_id IS NOT NULL AS con_derecho_servicio_medico FROM derechohabiente d LEFT JOIN con_derecho s ON s.derechohabiente_id = d.derechohabiente_id) d ON d.derechohabiente_id = a.derechohabiente_id
 WHERE a.fecha_fin IS NULL
   AND u.unidad_medica_id = (SELECT ak2.unidad_medica_id FROM adscripcion a2  -- ← cámbialo: la UMF con
                               JOIN consultorio k2 USING (consultorio_id)        --   más adscritos vigentes
                               JOIN area_unidad ak2 ON ak2.area_unidad_id = k2.area_unidad_id
                              WHERE a2.fecha_fin IS NULL GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1)
 GROUP BY u.nombre, k.numero, a.turno
 ORDER BY k.numero, a.turno;

-- 16. Próximas citas programadas por unidad (a partir de hoy).
SELECT u.estado, u.nombre AS unidad, c.tipo, count(*) AS programadas, min(c.fecha_hora) AS proxima
  FROM (SELECT c.*, CASE m.categoria WHEN 'urgencias' THEN 'urgencia' WHEN 'medicina_familiar' THEN 'medicina_familiar' WHEN 'laboratorio' THEN 'estudio' WHEN 'gabinete' THEN 'estudio' ELSE 'especialidad' END AS tipo, a.unidad_medica_id FROM cita c JOIN area_unidad a USING (area_unidad_id) JOIN area_medica m USING (area_medica_id)) c
  JOIN unidad_medica u USING (unidad_medica_id)
 WHERE c.estatus = 'programada' AND c.fecha_hora >= CURRENT_DATE
 GROUP BY u.estado, u.nombre, c.tipo
 ORDER BY programadas DESC
 LIMIT 20;

-- 17. Pacientes con diagnóstico de diabetes tipo 2 y su última glucosa registrada.
SELECT d.derechohabiente_id, d.nombres || ' ' || d.primer_apellido AS paciente, ult.fecha_hora, ult.glucosa
  FROM derechohabiente d
  JOIN LATERAL (SELECT sv.fecha_hora, sv.glucosa FROM signos_vitales sv JOIN cita c USING (cita_id)
                 WHERE c.derechohabiente_id = d.derechohabiente_id AND sv.glucosa IS NOT NULL
                 ORDER BY sv.fecha_hora DESC LIMIT 1) ult ON true
 WHERE EXISTS (SELECT 1 FROM nota_medica n JOIN cita c USING (cita_id)
                WHERE c.derechohabiente_id = d.derechohabiente_id AND n.diagnostico LIKE 'E11%')
 ORDER BY ult.glucosa DESC
 LIMIT 50;

-- 18. Citas por año y tipo (consulta, urgencia o estudios de laboratorio y gabinete), de 2000 a hoy.
SELECT extract(year FROM fecha_hora)::int AS anio, count(*) AS citas,
       count(*) FILTER (WHERE tipo = 'medicina_familiar') AS medicina_familiar,
       count(*) FILTER (WHERE tipo = 'especialidad') AS especialidad, count(*) FILTER (WHERE tipo = 'urgencia') AS urgencias,
       count(*) FILTER (WHERE tipo = 'estudio') AS estudios, count(DISTINCT derechohabiente_id) AS pacientes
  FROM (SELECT c.*, CASE m.categoria WHEN 'urgencias' THEN 'urgencia' WHEN 'medicina_familiar' THEN 'medicina_familiar' WHEN 'laboratorio' THEN 'estudio' WHEN 'gabinete' THEN 'estudio' ELSE 'especialidad' END AS tipo, a.unidad_medica_id FROM cita c JOIN area_unidad a USING (area_unidad_id) JOIN area_medica m USING (area_medica_id)) v_cita WHERE estatus <> 'programada'
 GROUP BY 1
 ORDER BY 1;

-- 19. Estudios realizados en Veracruz en 2007, con cuántos salieron fuera de rango.
SELECT e.nombre AS estudio, count(DISTINCT ds.detalle_solicitud_id) AS veces,
       count(r.resultado_id) FILTER (WHERE vr.fuera_de_rango) AS resultados_fuera_de_rango
  FROM detalle_solicitud ds
  JOIN solicitud_estudio s ON s.solicitud_estudio_id = ds.solicitud_estudio_id
  JOIN (SELECT e.*, CASE WHEN EXISTS (SELECT 1 FROM estudio_gabinete g WHERE g.estudio_id = e.estudio_id) THEN 'gabinete' ELSE 'laboratorio' END AS tipo FROM estudio e) e USING (estudio_id)
  JOIN (SELECT e.*, k.area_unidad_id, a.unidad_medica_id FROM empleado e LEFT JOIN consultorio k USING (consultorio_id) LEFT JOIN area_unidad a ON a.area_unidad_id = k.area_unidad_id) t ON t.matricula = ds.empleado_realiza_matricula
  JOIN area_unidad au ON au.area_unidad_id = t.area_unidad_id
  JOIN unidad_medica u ON u.unidad_medica_id = au.unidad_medica_id
  LEFT JOIN resultado r ON r.detalle_solicitud_id = ds.detalle_solicitud_id
  LEFT JOIN (SELECT r.resultado_id, r.detalle_solicitud_id, e.nombre AS estudio, p.nombre AS parametro, r.valor_numerico, r.valor_texto, p.unidad_medida, p.sexo, p.edad_min, p.edad_max, p.valor_ref_min, p.valor_ref_max, p.valor_ref_texto, r.valor_numerico < p.valor_ref_min OR r.valor_numerico > p.valor_ref_max AS fuera_de_rango FROM resultado r JOIN detalle_solicitud d USING (detalle_solicitud_id) JOIN estudio e USING (estudio_id) JOIN parametro p USING (parametro_id)) vr ON vr.resultado_id = r.resultado_id
 WHERE u.estado = 'Veracruz de Ignacio de la Llave'                       -- ← cámbialo
   AND s.fecha_orden BETWEEN DATE '2007-01-01' AND DATE '2007-12-31'      -- ← cámbialo
 GROUP BY e.nombre
 ORDER BY veces DESC;

-- 20. ¿Quién tenía derecho a servicio médico en una fecha pasada? Por estado y calidad.
--     Asegurado: afiliación vigente ese día. Beneficiario: de un asegurado vigente y sin baja a esa fecha.
WITH f AS (SELECT DATE '2007-06-30' AS dia),                              -- ← cámbialo
     asegurados AS (SELECT DISTINCT a.derechohabiente_id AS id FROM afiliacion a, f
                     WHERE a.fecha_alta <= f.dia AND a.modalidad_clave NOT IN ('40', '17')       -- la 40 y la 17 no dan servicio médico AND (a.fecha_baja IS NULL OR a.fecha_baja > f.dia)
                       AND (a.fecha_fin_vigencia IS NULL OR a.fecha_fin_vigencia >= f.dia)),
     beneficiarios AS (SELECT DISTINCT r.familiar_id AS id
                         FROM beneficiario r JOIN asegurados s ON s.id = r.titular_id
                         JOIN derechohabiente d ON d.derechohabiente_id = r.familiar_id, f
                        WHERE d.fecha_alta <= f.dia AND (r.fecha_baja IS NULL OR r.fecha_baja >= f.dia)),
     con_derecho AS (SELECT id, bool_or(propio) AS propio
                       FROM (SELECT id, true AS propio FROM asegurados UNION ALL SELECT id, false FROM beneficiarios) x
                      GROUP BY id)
SELECT d.estado, count(*) FILTER (WHERE c.propio) AS asegurados, count(*) FILTER (WHERE NOT c.propio) AS solo_beneficiarios,
       count(*) AS con_derecho
  FROM con_derecho c JOIN derechohabiente d ON d.derechohabiente_id = c.id
 GROUP BY d.estado
 ORDER BY con_derecho DESC;

-- 21. Defunciones registradas en urgencias y en hospitalización, por año.
SELECT anio, sum(urgencias) AS en_urgencias, sum(hospital) AS en_hospital
  FROM (SELECT extract(year FROM u.fecha_hora_egreso_urgencias)::int AS anio, 1 AS urgencias, 0 AS hospital
          FROM cita u WHERE u.destino_urgencias = 'defuncion'
        UNION ALL
        SELECT extract(year FROM e.fecha_hora_egreso)::int, 0, 1 FROM egreso e WHERE e.tipo_egreso = 'defuncion') x
 GROUP BY anio
 ORDER BY anio;

-- 22. Los médicos que más han atendido a las personas adscritas a un consultorio (el consultorio no se guarda en la cita).
SELECT k.consultorio_id, u.nombre AS unidad, m.matricula, m.nombres || ' ' || m.primer_apellido AS medico,
       min(c.fecha_hora)::date AS desde, max(c.fecha_hora)::date AS hasta, count(*) AS consultas
  FROM adscripcion a
  JOIN consultorio k USING (consultorio_id)
  JOIN area_unidad ak ON ak.area_unidad_id = k.area_unidad_id
  JOIN unidad_medica u ON u.unidad_medica_id = ak.unidad_medica_id
  JOIN cita c ON c.derechohabiente_id = a.derechohabiente_id AND c.area_unidad_id = k.area_unidad_id
             AND c.fecha_hora::date BETWEEN a.fecha_inicio AND coalesce(a.fecha_fin, DATE 'infinity')
  JOIN empleado m ON m.matricula = c.empleado_matricula
 WHERE k.consultorio_id = (SELECT consultorio_id FROM adscripcion                  -- ← cámbialo: el consultorio
                             GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1)          --   con más adscritos
 GROUP BY k.consultorio_id, u.nombre, m.matricula
 ORDER BY consultas DESC;

-- 23. ¿Dónde me toca? Unidad, consultorio y turno de la adscripción vigente, el médico de ese consultorio y turno
--     (empleado.consultorio_id y turno; si la plaza cambió de titular, el que atendió más recientemente) y el último
--     médico familiar que me atendió.
SELECT d.derechohabiente_id, d.nombres || ' ' || d.primer_apellido AS paciente, u.nombre AS unidad,
       k.numero AS consultorio, a.turno, med.medico AS medico_del_consultorio, ult.medico AS ultimo_medico_familiar
  FROM adscripcion a
  JOIN derechohabiente d USING (derechohabiente_id)
  JOIN consultorio k ON k.consultorio_id = a.consultorio_id
  JOIN area_unidad ak ON ak.area_unidad_id = k.area_unidad_id
  JOIN unidad_medica u ON u.unidad_medica_id = ak.unidad_medica_id
  LEFT JOIN LATERAL (SELECT m.nombres || ' ' || m.primer_apellido AS medico FROM (SELECT c.*, CASE m.categoria WHEN 'urgencias' THEN 'urgencia' WHEN 'medicina_familiar' THEN 'medicina_familiar' WHEN 'laboratorio' THEN 'estudio' WHEN 'gabinete' THEN 'estudio' ELSE 'especialidad' END AS tipo, a.unidad_medica_id FROM cita c JOIN area_unidad a USING (area_unidad_id) JOIN area_medica m USING (area_medica_id)) c JOIN empleado m ON m.matricula = c.empleado_matricula
                      WHERE c.derechohabiente_id = a.derechohabiente_id AND c.tipo = 'medicina_familiar'
                        AND c.estatus = 'atendida'
                      ORDER BY c.fecha_hora DESC LIMIT 1) ult ON true
  LEFT JOIN LATERAL (SELECT m.nombres || ' ' || m.primer_apellido AS medico FROM empleado m
                      WHERE m.consultorio_id = a.consultorio_id AND m.turno = a.turno AND m.puesto = 'medico'
                      ORDER BY (SELECT max(c.fecha_hora) FROM cita c WHERE c.empleado_matricula = m.matricula) DESC NULLS LAST,
                               m.matricula DESC
                      LIMIT 1) med ON true
 WHERE a.fecha_fin IS NULL
 ORDER BY d.derechohabiente_id
 LIMIT 20;

-- 24. Signos vitales de un paciente a lo largo del tiempo, con su índice de masa corporal.
SELECT sv.fecha_hora, sv.peso, sv.talla, sv.imc, sv.presion_sistolica || '/' || sv.presion_diastolica AS presion,
       sv.frecuencia_cardiaca, sv.temperatura, sv.glucosa, sv.saturacion_oxigeno
  FROM signos_vitales sv
  JOIN cita c USING (cita_id)
 WHERE c.derechohabiente_id = (SELECT c2.derechohabiente_id FROM signos_vitales JOIN cita c2 USING (cita_id)
                                WHERE c2.derechohabiente_id <= 2000          -- ← cámbialo: el que tiene más tomas
                                GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1)
 ORDER BY sv.fecha_hora;

-- 25. Incapacidades de quienes más certificados tienen: las subsecuentes y recaídas van tras la inicial de su ramo.
SELECT i.derechohabiente_id, i.serie_folio, i.tipo, i.ramo_seguro AS ramo, i.fecha_inicio, i.fecha_fin, i.dias_autorizados
  FROM (SELECT i.*, c.derechohabiente_id, c.empleado_matricula AS empleado_autoriza_matricula FROM incapacidad i JOIN cita c USING (cita_id)) i
 WHERE i.derechohabiente_id IN (SELECT derechohabiente_id FROM (SELECT i.*, c.derechohabiente_id, c.empleado_matricula AS empleado_autoriza_matricula FROM incapacidad i JOIN cita c USING (cita_id)) v_incapacidad GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 3)
 ORDER BY i.derechohabiente_id, i.fecha_inicio;

-- 26. Qué farmacia ha surtido más medicamentos (M7). Se agrupa por farmacia_id y no por nombre: hay un nombre repetido.
SELECT f.farmacia_id, f.nombre,
       sum(s.cantidad)                     AS piezas_surtidas,
       count(*)                            AS surtidos,
       count(DISTINCT s.detalle_receta_id) AS renglones_surtidos,
       count(DISTINCT d.medicamento_id)    AS medicamentos_distintos
  FROM surtido s
  JOIN farmacia f       ON f.farmacia_id = s.farmacia_id
  JOIN detalle_receta d ON d.detalle_receta_id = s.detalle_receta_id
 GROUP BY f.farmacia_id, f.nombre
 ORDER BY piezas_surtidas DESC
 LIMIT 1;
