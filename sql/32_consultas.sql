-- Consultas de ejemplo que cruzan módulos. SQL puro: funciona en psql y en cualquier cliente (ejecuta cada una aparte).
-- Los datos van de 2000 a la fecha de corte (2 de diciembre de 2026), más citas programadas hasta mayo de 2027.
-- Solo leen; requieren la base cargada (sql/20 y una carga ficticia: sql/21 básica o sql/22 masiva).
-- Los valores marcados con «← cámbialo» son de ejemplo; donde va una subconsulta, puedes poner un número.
-- Con un millón de derechohabientes las consultas que recorren todo (por estado, por año) tardan algunos segundos.
-- Los estados usan el nombre oficial: 'Veracruz de Ignacio de la Llave', 'Michoacán de Ocampo', 'Coahuila de Zaragoza'.

-- 1. Del expediente al derechohabiente, y todos los estudios que se ha hecho, con sus resultados.
--    expediente → derechohabiente → cita → solicitud_estudio → detalle_solicitud → estudio (→ resultado → parámetro)
SELECT x.expediente_id, d.derechohabiente_id, d.nombres || ' ' || d.primer_apellido AS paciente,
       s.folio_solicitud, s.fecha_orden, s.estado AS estado_solicitud, e.nombre AS estudio, e.tipo,
       u.nombre AS unidad_que_procesa, ds.fecha_hora_realizacion, ds.fecha_hora_validacion, ds.fecha_hora_entrega,
       p.nombre AS parametro, coalesce(r.valor_numerico::text, r.valor_texto) AS valor, p.unidad_medida
  FROM expediente.expediente x
  JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
  JOIN consulta.cita c ON c.derechohabiente_id = d.derechohabiente_id
  JOIN laboratorio.solicitud_estudio s ON s.cita_id = c.cita_id
  JOIN laboratorio.detalle_solicitud ds ON ds.solicitud_estudio_id = s.solicitud_estudio_id
  JOIN laboratorio.estudio e ON e.estudio_id = ds.estudio_id
  JOIN organizacion.area_unidad au ON au.area_unidad_id = ds.area_unidad_id
  JOIN organizacion.unidad_medica u ON u.unidad_medica_id = au.unidad_medica_id
  LEFT JOIN laboratorio.resultado r ON r.detalle_solicitud_id = ds.detalle_solicitud_id
  LEFT JOIN laboratorio.detalle_estudio de ON de.detalle_estudio_id = r.detalle_estudio_id
  LEFT JOIN laboratorio.parametro p ON p.parametro_id = de.parametro_id
 WHERE x.expediente_id = (SELECT x2.expediente_id FROM expediente.expediente x2       -- ← cámbialo: el que tiene más
                            JOIN consulta.cita c2 USING (derechohabiente_id)            --   estudios de los primeros 2,000
                            JOIN laboratorio.solicitud_estudio s2 USING (cita_id)
                           WHERE x2.derechohabiente_id <= 2000
                           GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1)
 ORDER BY s.fecha_orden, e.nombre, p.nombre;

-- 2. Estudios realizados en Veracruz (en unidades del estado), del más frecuente al menos frecuente.
SELECT e.nombre AS estudio, e.tipo, count(*) AS veces,
       count(*) FILTER (WHERE ds.fecha_hora_entrega IS NOT NULL) AS entregados,
       count(DISTINCT c.derechohabiente_id) AS pacientes
  FROM laboratorio.detalle_solicitud ds
  JOIN laboratorio.estudio e USING (estudio_id)
  JOIN organizacion.area_unidad au ON au.area_unidad_id = ds.area_unidad_id
  JOIN organizacion.unidad_medica u ON u.unidad_medica_id = au.unidad_medica_id
  JOIN laboratorio.solicitud_estudio s USING (solicitud_estudio_id)
  JOIN consulta.cita c USING (cita_id)
 WHERE u.estado = 'Veracruz de Ignacio de la Llave'                       -- ← cámbialo
 GROUP BY e.nombre, e.tipo
 ORDER BY veces DESC, e.nombre;

-- 3. Estudios por estado y por unidad (dónde se procesan).
SELECT u.estado, u.nombre AS unidad, count(*) AS estudios,
       count(*) FILTER (WHERE e.tipo = 'laboratorio') AS laboratorio, count(*) FILTER (WHERE e.tipo = 'gabinete') AS gabinete
  FROM laboratorio.detalle_solicitud ds
  JOIN laboratorio.estudio e USING (estudio_id)
  JOIN organizacion.area_unidad au ON au.area_unidad_id = ds.area_unidad_id
  JOIN organizacion.unidad_medica u ON u.unidad_medica_id = au.unidad_medica_id
 GROUP BY u.estado, u.nombre
 ORDER BY u.estado, estudios DESC;

-- 4. Historial de un paciente: cada cita con su unidad, médico, diagnóstico de la nota y medicamentos recetados.
SELECT c.fecha_hora, c.tipo, c.estado, u.nombre AS unidad, am.nombre AS area,
       m.nombres || ' ' || m.primer_apellido AS medico, n.diagnostico,
       string_agg(med.nombre || ' (' || dr.cantidad_surtida || '/' || dr.cantidad || ')', '; ') AS medicamentos_surtidos_de_recetados
  FROM consulta.cita c
  JOIN organizacion.area_unidad au USING (area_unidad_id)
  JOIN organizacion.unidad_medica u USING (unidad_medica_id)
  JOIN organizacion.area_medica am USING (area_medica_id)
  JOIN personal.empleado m ON m.empleado_id = c.empleado_id
  LEFT JOIN (SELECT cita_id, nota_medica_id FROM expediente.nota_consulta
             UNION ALL SELECT cita_id, min(nota_medica_id) FROM expediente.nota_urgencia GROUP BY cita_id) nc ON nc.cita_id = c.cita_id
  LEFT JOIN expediente.nota_medica n ON n.nota_medica_id = nc.nota_medica_id
  LEFT JOIN farmacia.receta rc ON rc.cita_id = c.cita_id
  LEFT JOIN farmacia.detalle_receta dr ON dr.receta_id = rc.receta_id
  LEFT JOIN farmacia.medicamento med ON med.medicamento_id = dr.medicamento_id
 WHERE c.derechohabiente_id = (SELECT derechohabiente_id FROM consulta.cita        -- ← cámbialo: el que tiene más citas
                                WHERE derechohabiente_id <= 2000                    --   de los primeros 2,000
                                GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1)
 GROUP BY c.cita_id, u.nombre, am.nombre, m.nombres, m.primer_apellido, n.diagnostico
 ORDER BY c.fecha_hora;

-- 5. Un asegurado: sus empleos (patrón, registro patronal, subdelegación y OOAD) y sus beneficiarios.
SELECT 'empleo' AS que, p.razon_social AS detalle, rp.numero_registro AS clave, s.nombre || ' / ' || o.nombre AS lugar,
       a.fecha_inicio_vigencia AS desde, v.estado AS situacion
  FROM afiliacion.v_afiliacion v
  JOIN afiliacion.afiliacion a USING (afiliacion_id)
  JOIN afiliacion.registro_patronal rp ON rp.registro_patronal_id = a.registro_patronal_id
  LEFT JOIN afiliacion.patron p ON p.patron_id = rp.patron_id
  JOIN organizacion.subdelegacion s ON s.subdelegacion_id = rp.subdelegacion_id
  JOIN organizacion.ooad o ON o.organo_id = s.ooad_id
 WHERE a.asegurado_id = (SELECT asegurado_id FROM derechohabiencia.registro_beneficiario   -- ← cámbialo: el que tiene
                          WHERE asegurado_id <= 2000 GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1)   -- más beneficiarios
UNION ALL
SELECT 'beneficiario', b.nombres || ' ' || b.primer_apellido,
       CASE r.parentesco WHEN 'CONY' THEN 'Cónyuge' WHEN 'CONC' THEN 'Concubina(o)' WHEN 'UCIV' THEN 'Unión civil'
                         WHEN 'HIJO' THEN 'Hijo(a) menor de 16' WHEN 'HEST' THEN 'Hijo(a) estudiante'
                         WHEN 'HINC' THEN 'Hijo(a) con incapacidad' WHEN 'PADR' THEN 'Padre' ELSE 'Madre' END,
       NULL, r.fecha_alta, CASE WHEN b.con_derecho_servicio_medico THEN 'con derecho' ELSE 'sin derecho' END
  FROM derechohabiencia.registro_beneficiario r
  JOIN derechohabiencia.v_derechohabiente b ON b.derechohabiente_id = r.beneficiario_id
 WHERE r.asegurado_id = (SELECT asegurado_id FROM derechohabiencia.registro_beneficiario   -- ← cámbialo (el mismo)
                          WHERE asegurado_id <= 2000 GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1)
 ORDER BY 1, 5;

-- 6. Derechohabientes por estado y estatus, y cuántos tienen hoy derecho a servicio médico.
SELECT estado, count(*) AS derechohabientes,
       count(*) FILTER (WHERE estatus = 'vigente') AS vigentes, count(*) FILTER (WHERE estatus = 'no_vigente') AS no_vigentes,
       count(*) FILTER (WHERE estatus = 'baja') AS bajas, count(*) FILTER (WHERE con_derecho_servicio_medico) AS con_derecho
  FROM derechohabiencia.v_derechohabiente
 GROUP BY estado
 ORDER BY derechohabientes DESC;

-- 7. Asegurados vigentes por patrón, con la OOAD donde está su registro patronal.
SELECT p.rfc, p.razon_social, o.nombre AS ooad, count(DISTINCT a.asegurado_id) AS asegurados_vigentes
  FROM afiliacion.afiliacion a
  JOIN afiliacion.registro_patronal rp USING (registro_patronal_id)
  JOIN afiliacion.patron p USING (patron_id)
  JOIN organizacion.subdelegacion s ON s.subdelegacion_id = rp.subdelegacion_id
  JOIN organizacion.ooad o ON o.organo_id = s.ooad_id
 WHERE a.fecha_baja IS NULL
 GROUP BY p.rfc, p.razon_social, o.nombre
 ORDER BY asegurados_vigentes DESC
 LIMIT 20;

-- 8. Medicamentos más recetados en un estado, y qué parte se surtió.
SELECT med.nombre, med.presentacion, count(*) AS recetas, sum(dr.cantidad) AS piezas_recetadas,
       sum(dr.cantidad_surtida) AS piezas_surtidas
  FROM farmacia.detalle_receta dr
  JOIN farmacia.medicamento med USING (medicamento_id)
  JOIN farmacia.receta rc USING (receta_id)
  JOIN consulta.cita c USING (cita_id)
  JOIN organizacion.area_unidad au USING (area_unidad_id)
  JOIN organizacion.unidad_medica u USING (unidad_medica_id)
 WHERE u.estado = 'Jalisco'                                               -- ← cámbialo
 GROUP BY med.nombre, med.presentacion
 ORDER BY recetas DESC
 LIMIT 15;

-- 9. Pacientes hospitalizados ahora: cama, área, hospital, días de estancia y médico tratante.
SELECT i.ingreso_id, d.nombres || ' ' || d.primer_apellido AS paciente, u.nombre AS hospital, am.nombre AS area,
       k.numero AS cama, v.dias_estancia, m.nombres || ' ' || m.primer_apellido AS medico_tratante
  FROM hospitalizacion.v_ingreso v
  JOIN hospitalizacion.ingreso i USING (ingreso_id)
  JOIN consulta.cita c ON c.cita_id = i.cita_id
  JOIN derechohabiencia.derechohabiente d ON d.derechohabiente_id = c.derechohabiente_id
  JOIN hospitalizacion.asigna a ON a.ingreso_id = i.ingreso_id AND a.fecha_hora_fin IS NULL
  JOIN hospitalizacion.cama k ON k.cama_id = a.cama_id
  JOIN organizacion.area_unidad au ON au.area_unidad_id = k.area_unidad_id
  JOIN organizacion.area_medica am ON am.area_medica_id = au.area_medica_id
  JOIN organizacion.unidad_medica u ON u.unidad_medica_id = au.unidad_medica_id
  LEFT JOIN hospitalizacion.medico_trata t ON t.ingreso_id = i.ingreso_id AND t.rol = 'tratante'
  LEFT JOIN personal.empleado m ON m.empleado_id = t.empleado_id
 WHERE v.fecha_hora_egreso IS NULL
 ORDER BY v.dias_estancia DESC;

-- 10. Egresos hospitalarios por hospital y tipo (curación, mejoría, traslado, fuga, defunción…) y estancia promedio.
SELECT u.estado, u.nombre AS hospital, e.tipo_egreso, count(*) AS egresos, round(avg(v.dias_estancia), 1) AS estancia_promedio
  FROM hospitalizacion.egreso e
  JOIN hospitalizacion.v_ingreso v USING (ingreso_id)
  JOIN consulta.cita c ON c.cita_id = v.cita_id                           -- el hospital es la unidad de la cita
  JOIN organizacion.area_unidad au ON au.area_unidad_id = c.area_unidad_id
  JOIN organizacion.unidad_medica u ON u.unidad_medica_id = au.unidad_medica_id
 GROUP BY u.estado, u.nombre, e.tipo_egreso
 ORDER BY u.estado, u.nombre, egresos DESC;

-- 11. Urgencias: color del primer triage contra el destino del paciente.
SELECT t.color, coalesce(u.destino, '(sigue en urgencias)') AS destino, count(*) AS urgencias
  FROM consulta.urgencia u
  JOIN LATERAL (SELECT color FROM consulta.triage x WHERE x.cita_id = u.cita_id ORDER BY x.fecha_hora_inicio LIMIT 1) t ON true
 GROUP BY t.color, u.destino
 ORDER BY array_position(ARRAY['rojo', 'naranja', 'amarillo', 'verde', 'azul'], t.color), urgencias DESC;

-- 12. Incapacidades por ramo y patrón: días autorizados y la serie más larga (inicial + subsecuentes).
SELECT rs.nombre AS ramo, coalesce(p.razon_social, '(sin patrón: incorporación voluntaria)') AS patron,
       count(DISTINCT vi.incapacidad_id) AS certificados, sum(vi.dias_autorizados) AS dias, max(vi.dias_acumulados) AS serie_mas_larga
  FROM incapacidad.v_incapacidad vi
  JOIN incapacidad.ramo_seguro rs USING (ramo_seguro_id)
  JOIN incapacidad.cubre_empleo ce ON ce.incapacidad_id = vi.incapacidad_id
  JOIN afiliacion.afiliacion a ON a.afiliacion_id = ce.afiliacion_id
  JOIN afiliacion.registro_patronal rp ON rp.registro_patronal_id = a.registro_patronal_id
  LEFT JOIN afiliacion.patron p ON p.patron_id = rp.patron_id
 GROUP BY rs.nombre, p.razon_social
 ORDER BY dias DESC
 LIMIT 20;

-- 13. Resultados de laboratorio fuera de rango, por estudio y parámetro.
SELECT estudio, parametro, count(*) AS resultados, count(*) FILTER (WHERE fuera_de_rango) AS fuera_de_rango,
       round(100.0 * count(*) FILTER (WHERE fuera_de_rango) / count(*), 1) AS porcentaje
  FROM laboratorio.v_resultado
 WHERE valor_numerico IS NOT NULL
 GROUP BY estudio, parametro
 HAVING count(*) FILTER (WHERE fuera_de_rango) > 0
 ORDER BY fuera_de_rango DESC;

-- 14. Médicos con más consultas atendidas, con su unidad y especialidad.
SELECT m.matricula, m.nombres || ' ' || m.primer_apellido AS medico, coalesce(es.nombre, 'Medicina general') AS especialidad,
       u.nombre AS unidad, count(*) AS consultas_atendidas
  FROM consulta.cita c
  JOIN personal.empleado m ON m.empleado_id = c.empleado_id
  LEFT JOIN personal.especialidad es ON es.especialidad_id = m.especialidad_id
  JOIN organizacion.area_unidad au ON au.area_unidad_id = m.area_unidad_id
  JOIN organizacion.unidad_medica u ON u.unidad_medica_id = au.unidad_medica_id
 WHERE c.estado = 'atendida'
 GROUP BY m.empleado_id, es.nombre, u.nombre
 ORDER BY consultas_atendidas DESC
 LIMIT 20;

-- 15. Pacientes adscritos a una UMF, por consultorio y turno, y cuántos tienen hoy derecho.
SELECT u.nombre AS umf, k.numero AS consultorio, a.turno, count(*) AS adscritos,
       count(*) FILTER (WHERE d.con_derecho_servicio_medico) AS con_derecho
  FROM derechohabiencia.adscripcion a
  JOIN organizacion.consultorio k USING (consultorio_id)
  JOIN organizacion.area_unidad ak ON ak.area_unidad_id = k.area_unidad_id
  JOIN organizacion.unidad_medica u ON u.unidad_medica_id = ak.unidad_medica_id
  JOIN derechohabiencia.v_derechohabiente d ON d.derechohabiente_id = a.derechohabiente_id
 WHERE a.fecha_fin IS NULL
   AND u.unidad_medica_id = (SELECT ak2.unidad_medica_id FROM derechohabiencia.adscripcion a2  -- ← cámbialo: la UMF con
                               JOIN organizacion.consultorio k2 USING (consultorio_id)        --   más adscritos vigentes
                               JOIN organizacion.area_unidad ak2 ON ak2.area_unidad_id = k2.area_unidad_id
                              WHERE a2.fecha_fin IS NULL GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1)
 GROUP BY u.nombre, k.numero, a.turno
 ORDER BY k.numero, a.turno;

-- 16. Próximas citas programadas por unidad (a partir de hoy).
SELECT u.estado, u.nombre AS unidad, c.tipo, count(*) AS programadas, min(c.fecha_hora) AS proxima
  FROM consulta.cita c
  JOIN organizacion.area_unidad au USING (area_unidad_id)
  JOIN organizacion.unidad_medica u USING (unidad_medica_id)
 WHERE c.estado = 'programada' AND c.fecha_hora >= CURRENT_DATE
 GROUP BY u.estado, u.nombre, c.tipo
 ORDER BY programadas DESC
 LIMIT 20;

-- 17. Pacientes con diabetes en su expediente y su última glucosa registrada en consulta.
SELECT d.derechohabiente_id, d.nombres || ' ' || d.primer_apellido AS paciente, ult.fecha_hora, ult.glucosa
  FROM expediente.padecimiento_expediente pe
  JOIN expediente.expediente x USING (expediente_id)
  JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
  JOIN LATERAL (SELECT m.fecha_hora, nc.glucosa FROM expediente.nota_medica m JOIN expediente.nota_consulta nc USING (nota_medica_id)
                 WHERE m.expediente_id = x.expediente_id AND nc.glucosa IS NOT NULL
                 ORDER BY m.fecha_hora DESC LIMIT 1) ult ON true
 WHERE pe.padecimiento = 'Diabetes mellitus tipo 2'
 ORDER BY ult.glucosa DESC
 LIMIT 50;

-- 18. Consultas por año y tipo, de 2000 a hoy.
SELECT extract(year FROM fecha_hora)::int AS anio, count(*) AS citas,
       count(*) FILTER (WHERE tipo = 'medicina_familiar') AS medicina_familiar,
       count(*) FILTER (WHERE tipo = 'especialidad') AS especialidad, count(*) FILTER (WHERE tipo = 'urgencia') AS urgencias,
       count(DISTINCT derechohabiente_id) AS pacientes
  FROM consulta.cita
 WHERE estado <> 'programada'
 GROUP BY 1
 ORDER BY 1;

-- 19. Estudios realizados en Veracruz en 2007, con cuántos salieron fuera de rango.
SELECT e.nombre AS estudio, count(DISTINCT ds.detalle_solicitud_id) AS veces,
       count(r.resultado_id) FILTER (WHERE vr.fuera_de_rango) AS resultados_fuera_de_rango
  FROM laboratorio.detalle_solicitud ds
  JOIN laboratorio.solicitud_estudio s USING (solicitud_estudio_id)
  JOIN laboratorio.estudio e USING (estudio_id)
  JOIN organizacion.area_unidad au ON au.area_unidad_id = ds.area_unidad_id
  JOIN organizacion.unidad_medica u ON u.unidad_medica_id = au.unidad_medica_id
  LEFT JOIN laboratorio.resultado r ON r.detalle_solicitud_id = ds.detalle_solicitud_id
  LEFT JOIN laboratorio.v_resultado vr ON vr.resultado_id = r.resultado_id
 WHERE u.estado = 'Veracruz de Ignacio de la Llave'                       -- ← cámbialo
   AND s.fecha_orden BETWEEN DATE '2007-01-01' AND DATE '2007-12-31'      -- ← cámbialo
 GROUP BY e.nombre
 ORDER BY veces DESC;

-- 20. ¿Quién tenía derecho a servicio médico en una fecha pasada? Por estado y calidad.
--     Asegurado: afiliación vigente ese día. Beneficiario: registro vigente de un asegurado con afiliación vigente.
WITH f AS (SELECT DATE '2007-06-30' AS dia),                              -- ← cámbialo
     asegurados AS (SELECT DISTINCT a.asegurado_id AS id FROM afiliacion.afiliacion a, f
                     WHERE a.fecha_inicio_vigencia <= f.dia AND (a.fecha_baja IS NULL OR a.fecha_baja > f.dia)
                       AND (a.fecha_fin_vigencia IS NULL OR a.fecha_fin_vigencia >= f.dia)),
     beneficiarios AS (SELECT DISTINCT r.beneficiario_id AS id
                         FROM derechohabiencia.registro_beneficiario r JOIN asegurados s ON s.id = r.asegurado_id, f
                        WHERE r.fecha_alta <= f.dia AND (r.fecha_fin_vigencia IS NULL OR r.fecha_fin_vigencia >= f.dia)),
     con_derecho AS (SELECT id, bool_or(propio) AS propio
                       FROM (SELECT id, true AS propio FROM asegurados UNION ALL SELECT id, false FROM beneficiarios) x
                      GROUP BY id)
SELECT d.estado, count(*) FILTER (WHERE c.propio) AS asegurados, count(*) FILTER (WHERE NOT c.propio) AS solo_beneficiarios,
       count(*) AS con_derecho
  FROM con_derecho c JOIN derechohabiencia.derechohabiente d ON d.derechohabiente_id = c.id
 GROUP BY d.estado
 ORDER BY con_derecho DESC;

-- 21. Defunciones registradas en urgencias y en hospitalización, por año.
SELECT anio, sum(urgencias) AS en_urgencias, sum(hospital) AS en_hospital
  FROM (SELECT extract(year FROM u.fecha_hora_egreso)::int AS anio, 1 AS urgencias, 0 AS hospital
          FROM consulta.urgencia u WHERE u.destino = 'defuncion'
        UNION ALL
        SELECT extract(year FROM e.fecha_hora)::int, 0, 1 FROM hospitalizacion.egreso e WHERE e.tipo_egreso = 'defuncion') x
 GROUP BY anio
 ORDER BY anio;

-- 22. Los médicos que ha tenido un consultorio a lo largo del tiempo (primera y última consulta de cada uno).
SELECT k.consultorio_id, u.nombre AS unidad, m.matricula, m.nombres || ' ' || m.primer_apellido AS medico,
       min(c.fecha_hora)::date AS desde, max(c.fecha_hora)::date AS hasta, count(*) AS consultas
  FROM consulta.cita c
  JOIN organizacion.consultorio k USING (consultorio_id)
  JOIN organizacion.area_unidad ak ON ak.area_unidad_id = k.area_unidad_id
  JOIN organizacion.unidad_medica u ON u.unidad_medica_id = ak.unidad_medica_id
  JOIN personal.empleado m ON m.empleado_id = c.empleado_id
 WHERE k.consultorio_id = (SELECT consultorio_id FROM derechohabiencia.adscripcion        -- ← cámbialo: el consultorio
                             GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 1)                 --   con más adscritos
 GROUP BY k.consultorio_id, u.nombre, m.empleado_id
 ORDER BY desde;

-- 23. ¿Quién es mi médico familiar? El que tiene hoy el consultorio y el turno de mi adscripción vigente.
SELECT d.derechohabiente_id, d.nombres || ' ' || d.primer_apellido AS paciente, u.nombre AS unidad,
       k.numero AS consultorio, a.turno, m.matricula, m.nombres || ' ' || m.primer_apellido AS medico_familiar
  FROM derechohabiencia.adscripcion a
  JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
  JOIN organizacion.consultorio k ON k.consultorio_id = a.consultorio_id
  JOIN organizacion.area_unidad ak ON ak.area_unidad_id = k.area_unidad_id
  JOIN organizacion.unidad_medica u ON u.unidad_medica_id = ak.unidad_medica_id
  LEFT JOIN personal.empleado m ON m.consultorio_id = a.consultorio_id AND m.turno = a.turno
 WHERE a.fecha_fin IS NULL
 ORDER BY d.derechohabiente_id
 LIMIT 20;

-- 24. Consultas de especialidad y la cita que las originó (referencia del médico familiar o seguimiento).
SELECT c.cita_id, c.fecha_hora::date AS fecha, am.nombre AS area, o.cita_id AS cita_origen, o.fecha_hora::date AS fecha_origen,
       amo.nombre AS area_origen
  FROM consulta.cita c
  JOIN organizacion.area_unidad au ON au.area_unidad_id = c.area_unidad_id
  JOIN organizacion.area_medica am ON am.area_medica_id = au.area_medica_id
  LEFT JOIN consulta.cita o ON o.cita_id = c.cita_origen_id
  LEFT JOIN organizacion.area_unidad auo ON auo.area_unidad_id = o.area_unidad_id
  LEFT JOIN organizacion.area_medica amo ON amo.area_medica_id = auo.area_medica_id
 WHERE c.tipo = 'especialidad'
 ORDER BY c.cita_id
 LIMIT 20;

-- 25. Series de incapacidad: cada inicial con sus subsecuentes y recaídas, y los días acumulados.
SELECT coalesce(vi.incapacidad_inicial_id, vi.incapacidad_id) AS serie, vi.incapacidad_id, t.clave AS tipo, rs.clave AS ramo,
       vi.fecha_inicio, vi.fecha_fin, vi.dias_autorizados, vi.dias_acumulados
  FROM incapacidad.v_incapacidad vi
  JOIN incapacidad.tipo_incapacidad t USING (tipo_incapacidad_id)
  JOIN incapacidad.ramo_seguro rs USING (ramo_seguro_id)
 WHERE coalesce(vi.incapacidad_inicial_id, vi.incapacidad_id) IN
       (SELECT incapacidad_inicial_id FROM incapacidad.incapacidad GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 3)
 ORDER BY serie, vi.fecha_inicio;
