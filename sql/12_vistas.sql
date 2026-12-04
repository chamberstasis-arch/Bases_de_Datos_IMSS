-- Atributos derivados que dependen de la fecha actual o de otra tabla (no se guardan): las 7 vistas que declara la
-- página «Constraints y checks» del diagrama.

CREATE VIEW afiliacion.v_afiliacion AS
SELECT a.*,
       CASE WHEN a.fecha_baja IS NOT NULL THEN 'baja'
            WHEN a.fecha_fin_vigencia < CURRENT_DATE THEN 'vencida'
            ELSE 'vigente' END AS estado
  FROM afiliacion.afiliacion a;

CREATE VIEW derechohabiencia.v_derechohabiente AS
SELECT d.*,
       date_part('year', age(d.fecha_nacimiento))::int AS edad,
       d.estatus <> 'baja' AND (
       EXISTS (SELECT 1 FROM afiliacion.v_afiliacion a
                WHERE a.asegurado_id = d.derechohabiente_id AND a.estado = 'vigente')
    OR EXISTS (SELECT 1 FROM derechohabiencia.registro_beneficiario r
                 JOIN afiliacion.v_afiliacion a ON a.asegurado_id = r.asegurado_id AND a.estado = 'vigente'
                WHERE r.beneficiario_id = d.derechohabiente_id
                  AND (r.fecha_fin_vigencia IS NULL OR r.fecha_fin_vigencia >= CURRENT_DATE)))
       AS con_derecho_servicio_medico
  FROM derechohabiencia.derechohabiente d;

-- Agregado médico. FORMATO SUPUESTO, POR CONFIRMAR:
-- sexo (M masculino, F femenino) + año de nacimiento + régimen (O obligatorio, V voluntario) + clave de parentesco.
CREATE VIEW derechohabiencia.v_asegurado AS
SELECT a.derechohabiente_id, a.nss, a.parentesco_id,
       CASE d.sexo WHEN 'H' THEN 'M' ELSE 'F' END || to_char(d.fecha_nacimiento, 'YYYY')
       || coalesce(upper(left(r.regimen, 1)), 'X') || p.clave AS agregado_medico
  FROM derechohabiencia.asegurado a
  JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
  JOIN derechohabiencia.parentesco p USING (parentesco_id)
  LEFT JOIN LATERAL (SELECT m.regimen FROM afiliacion.afiliacion f JOIN afiliacion.modalidad m USING (modalidad_id)
                      WHERE f.asegurado_id = a.derechohabiente_id
                      ORDER BY (f.fecha_baja IS NULL) DESC, f.fecha_inicio_vigencia DESC, f.afiliacion_id LIMIT 1) r ON true;

CREATE VIEW derechohabiencia.v_registro_beneficiario AS
SELECT rb.*,
       CASE d.sexo WHEN 'H' THEN 'M' ELSE 'F' END || to_char(d.fecha_nacimiento, 'YYYY')
       || coalesce(upper(left(r.regimen, 1)), 'X') || p.clave AS agregado_medico
  FROM derechohabiencia.registro_beneficiario rb
  JOIN derechohabiencia.derechohabiente d ON d.derechohabiente_id = rb.beneficiario_id
  JOIN derechohabiencia.parentesco p ON p.parentesco_id = rb.parentesco_id
  LEFT JOIN LATERAL (SELECT m.regimen FROM afiliacion.afiliacion f JOIN afiliacion.modalidad m USING (modalidad_id)
                      WHERE f.asegurado_id = rb.asegurado_id
                      ORDER BY (f.fecha_baja IS NULL) DESC, f.fecha_inicio_vigencia DESC, f.afiliacion_id LIMIT 1) r ON true;

CREATE VIEW laboratorio.v_resultado AS
SELECT r.resultado_id, r.detalle_solicitud_id, e.nombre AS estudio, p.nombre AS parametro,
       r.valor_numerico, r.valor_texto, p.unidad_medida, p.valor_ref_min, p.valor_ref_max, p.valor_ref_texto,
       r.valor_numerico < p.valor_ref_min OR r.valor_numerico > p.valor_ref_max AS fuera_de_rango
  FROM laboratorio.resultado r
  JOIN laboratorio.detalle_estudio de USING (detalle_estudio_id)
  JOIN laboratorio.estudio e USING (estudio_id)
  JOIN laboratorio.parametro p USING (parametro_id);

CREATE VIEW hospitalizacion.v_ingreso AS
SELECT i.*, e.fecha_hora AS fecha_hora_egreso,
       greatest(coalesce(e.fecha_hora::date, CURRENT_DATE) - i.fecha_hora_ingreso::date, 0) AS dias_estancia
  FROM hospitalizacion.ingreso i
  LEFT JOIN hospitalizacion.egreso e USING (ingreso_id);

-- dias_acumulados: mismo derechohabiente y mismo ramo, dentro de la serie. Cada incapacidad inicial (INI) abre una
-- serie; las subsecuentes (SUB) y recaídas (REC) se suman a la serie abierta más reciente.
CREATE VIEW incapacidad.v_incapacidad AS
WITH s AS (
    SELECT i.*, c.derechohabiente_id,
           count(*) FILTER (WHERE t.clave = 'INI') OVER (PARTITION BY c.derechohabiente_id, i.ramo_seguro_id
                                                        ORDER BY i.fecha_inicio, i.incapacidad_id) AS serie
      FROM incapacidad.incapacidad i
      JOIN consulta.cita c USING (cita_id)
      JOIN incapacidad.tipo_incapacidad t USING (tipo_incapacidad_id))
SELECT s.*, sum(s.dias_autorizados) OVER (PARTITION BY s.derechohabiente_id, s.ramo_seguro_id, s.serie
                                          ORDER BY s.fecha_inicio, s.incapacidad_id) AS dias_acumulados
  FROM s;
