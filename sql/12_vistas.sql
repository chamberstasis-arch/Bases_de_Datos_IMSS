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
-- sexo (M masculino, F femenino) + año de nacimiento + régimen (O obligatorio, V voluntario) + clave: el tipo de
-- asegurado o el parentesco del beneficiario.
-- tipo_asegurado: sale de la modalidad de su afiliación vigente (si no tiene, la más reciente): 32 estudiante (ES),
-- 33 seguro de salud para la familia (FA), 35 a 44 incorporación o continuación voluntaria (VO), PE pensionado (PE),
-- cualquier otra ordinario (OR).
CREATE VIEW derechohabiencia.v_asegurado AS
SELECT a.derechohabiente_id, a.nss, r.tipo_asegurado,
       CASE d.sexo WHEN 'H' THEN 'M' ELSE 'F' END || to_char(d.fecha_nacimiento, 'YYYY')
       || coalesce(upper(left(r.regimen, 1)), 'X') || r.tipo_asegurado AS agregado_medico
  FROM derechohabiencia.asegurado a
  JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
  LEFT JOIN LATERAL (SELECT m.regimen,
                            CASE WHEN m.clave = '32' THEN 'ES' WHEN m.clave = '33' THEN 'FA' WHEN m.clave = 'PE' THEN 'PE'
                                 WHEN m.clave IN ('35', '36', '38', '40', '42', '43', '44') THEN 'VO' ELSE 'OR' END AS tipo_asegurado
                       FROM afiliacion.afiliacion f JOIN afiliacion.modalidad m USING (modalidad_id)
                      WHERE f.asegurado_id = a.derechohabiente_id
                      ORDER BY (f.fecha_baja IS NULL) DESC, f.fecha_inicio_vigencia DESC, f.afiliacion_id LIMIT 1) r ON true;

CREATE VIEW derechohabiencia.v_registro_beneficiario AS
SELECT rb.*,
       CASE d.sexo WHEN 'H' THEN 'M' ELSE 'F' END || to_char(d.fecha_nacimiento, 'YYYY')
       || coalesce(upper(left(r.regimen, 1)), 'X') || rb.parentesco AS agregado_medico
  FROM derechohabiencia.registro_beneficiario rb
  JOIN derechohabiencia.derechohabiente d ON d.derechohabiente_id = rb.beneficiario_id
  LEFT JOIN LATERAL (SELECT m.regimen FROM afiliacion.afiliacion f JOIN afiliacion.modalidad m USING (modalidad_id)
                      WHERE f.asegurado_id = rb.asegurado_id
                      ORDER BY (f.fecha_baja IS NULL) DESC, f.fecha_inicio_vigencia DESC, f.afiliacion_id LIMIT 1) r ON true;

-- ¿El renglón de un parámetro corresponde a una persona de ese sexo, nacida ese día, en esa fecha? Sin fecha de
-- nacimiento (paciente sin identificar) solo corresponden los renglones que no dependen de la edad.
CREATE FUNCTION laboratorio.fn_parametro_aplica(p_sexo char, p_edad_min smallint, p_edad_max smallint,
                                                sexo char, nacimiento date, fecha date)
RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
    SELECT p_sexo IN ('A', sexo)
       AND CASE WHEN nacimiento IS NULL THEN p_edad_min = 0 AND p_edad_max IS NULL
                ELSE date_part('year', age(fecha, nacimiento)) BETWEEN p_edad_min AND coalesce(p_edad_max, 32767) END
$$;

-- El resultado apunta al renglón del parámetro que corresponde al paciente: su rango ya es el de su sexo y edad
CREATE VIEW laboratorio.v_resultado AS
SELECT r.resultado_id, r.detalle_solicitud_id, e.nombre AS estudio, p.nombre AS parametro,
       r.valor_numerico, r.valor_texto, p.unidad_medida, p.sexo, p.edad_min, p.edad_max,
       p.valor_ref_min, p.valor_ref_max, p.valor_ref_texto,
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

-- dias_acumulados: los de la serie hasta esta incapacidad. La serie es la inicial (INI) y las subsecuentes (SUB) y
-- recaídas (REC) que apuntan a ella.
CREATE VIEW incapacidad.v_incapacidad AS
SELECT i.*, c.derechohabiente_id,
       sum(i.dias_autorizados) OVER (PARTITION BY coalesce(i.incapacidad_inicial_id, i.incapacidad_id)
                                     ORDER BY i.fecha_inicio, i.incapacidad_id) AS dias_acumulados
  FROM incapacidad.incapacidad i
  JOIN consulta.cita c USING (cita_id);
