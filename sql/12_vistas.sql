-- Lo que se calcula y no se guarda (depende de la fecha actual o de otra tabla).

CREATE VIEW v_cita AS
SELECT c.*,
       CASE m.categoria WHEN 'urgencias' THEN 'urgencia' WHEN 'medicina_familiar' THEN 'medicina_familiar'
                        ELSE 'especialidad' END AS tipo,
       a.unidad_medica_id
  FROM cita c
  JOIN area_unidad a USING (area_unidad_id)
  JOIN area_medica m USING (area_medica_id);

CREATE VIEW v_afiliacion AS
SELECT a.*,
       CASE WHEN a.fecha_baja IS NOT NULL THEN 'baja'
            WHEN a.fecha_fin_vigencia < CURRENT_DATE THEN 'vencida'
            ELSE 'vigente' END AS situacion
  FROM afiliacion a;

-- Derecho a servicio médico: sin fecha de defunción y con afiliación vigente propia o de su titular, o dentro de las
-- ocho semanas de conservación de derechos posteriores a la baja (Ley del Seguro Social, art. 109).
-- Se arma como un LEFT JOIN contra el conjunto de personas con derecho: con EXISTS sobre un CTE materializado, el
-- planificador podía recorrer el CTE completo por cada persona (cuadrático: no terminaba con un millón).
CREATE VIEW v_derechohabiente AS
WITH cubre AS NOT MATERIALIZED (
         SELECT derechohabiente_id FROM afiliacion
          WHERE (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= CURRENT_DATE)
            AND (fecha_baja IS NULL OR fecha_baja >= CURRENT_DATE - 56)),
     con_derecho AS (
         SELECT derechohabiente_id FROM cubre
         UNION
         SELECT b.familiar_id FROM beneficiario b JOIN cubre x ON x.derechohabiente_id = b.titular_id
          WHERE b.fecha_baja IS NULL OR b.fecha_baja >= CURRENT_DATE)
SELECT d.*,
       date_part('year', age(coalesce(d.fecha_defuncion, CURRENT_DATE), d.fecha_nacimiento))::int AS edad,
       d.fecha_defuncion IS NULL AND s.derechohabiente_id IS NOT NULL AS con_derecho_servicio_medico
  FROM derechohabiente d
  LEFT JOIN con_derecho s ON s.derechohabiente_id = d.derechohabiente_id;

CREATE VIEW v_triage AS
SELECT t.*, t.apertura_ocular + t.respuesta_verbal + t.respuesta_motora AS glasgow
  FROM triage t;

-- El plazo de 72 horas es una política: aquí es solo informativo
CREATE VIEW v_receta AS
SELECT r.*, r.fecha_expedicion + INTERVAL '72 hours' AS fecha_hora_limite
  FROM receta r;

CREATE VIEW v_estudio AS
SELECT e.*, m.categoria AS tipo
  FROM estudio e
  JOIN area_medica m USING (area_medica_id);

CREATE VIEW v_solicitud_estudio AS
SELECT s.*, (SELECT string_agg(DISTINCT e.tipo, ', ') FROM detalle_solicitud d JOIN v_estudio e USING (estudio_id)
              WHERE d.solicitud_estudio_id = s.solicitud_estudio_id) AS tipo_solicitud
  FROM solicitud_estudio s;

-- ¿El renglón de un parámetro corresponde a una persona de ese sexo, nacida ese día, en esa fecha?
CREATE FUNCTION fn_parametro_aplica(p_sexo char, p_edad_min smallint, p_edad_max smallint,
                                    sexo char, nacimiento date, fecha date)
RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
    SELECT p_sexo IN ('A', sexo)
       AND date_part('year', age(fecha, nacimiento)) BETWEEN p_edad_min AND coalesce(p_edad_max, 32767)
$$;

-- El resultado apunta al renglón del parámetro que corresponde al paciente: su rango ya es el de su sexo y edad
CREATE VIEW v_resultado AS
SELECT r.resultado_id, r.detalle_solicitud_id, e.nombre AS estudio, p.nombre AS parametro,
       r.valor_numerico, r.valor_texto, p.unidad_medida, p.sexo, p.edad_min, p.edad_max,
       p.valor_ref_min, p.valor_ref_max, p.valor_ref_texto,
       r.valor_numerico < p.valor_ref_min OR r.valor_numerico > p.valor_ref_max AS fuera_de_rango
  FROM resultado r
  JOIN detalle_solicitud d USING (detalle_solicitud_id)
  JOIN estudio e USING (estudio_id)
  JOIN parametro p USING (parametro_id);

CREATE VIEW v_ingreso AS
SELECT i.*, e.fecha_hora_egreso,
       greatest(coalesce(e.fecha_hora_egreso::date, CURRENT_DATE) - i.fecha_hora_ingreso::date, 0) AS dias_estancia
  FROM ingreso i
  LEFT JOIN egreso e USING (ingreso_id);

CREATE VIEW v_cama AS
SELECT c.*, EXISTS (SELECT 1 FROM asigna a WHERE a.cama_id = c.cama_id AND a.fecha_hora_fin IS NULL) AS ocupada
  FROM cama c;

CREATE VIEW v_incapacidad AS
SELECT i.*, c.derechohabiente_id, c.empleado_id AS empleado_autoriza_id
  FROM incapacidad i
  JOIN cita c USING (cita_id);

-- Una pensión (modalidad PE) no es un empleo
CREATE VIEW v_incapacidad_empleo AS
SELECT i.incapacidad_id, a.afiliacion_id, a.registro_patronal_id, a.modalidad_id
  FROM incapacidad i
  JOIN cita c USING (cita_id)
  JOIN afiliacion a ON a.derechohabiente_id = c.derechohabiente_id
  JOIN modalidad m ON m.modalidad_id = a.modalidad_id
 WHERE m.clave <> 'PE'
   AND a.fecha_alta <= i.fecha_inicio
   AND (a.fecha_baja IS NULL OR a.fecha_baja > i.fecha_inicio)
   AND (a.fecha_fin_vigencia IS NULL OR a.fecha_fin_vigencia >= i.fecha_inicio);

-- Contenido del expediente: sus notas médicas, y las tomas de signos de las citas de la persona
CREATE VIEW v_expediente AS
SELECT x.expediente_id, x.derechohabiente_id, n.cita_id, n.fecha_hora, 'nota' AS registro, n.nota_medica_id AS registro_id,
       n.tipo, n.diagnostico
  FROM expediente x JOIN nota_medica n USING (expediente_id)
UNION ALL
SELECT x.expediente_id, x.derechohabiente_id, c.cita_id, s.fecha_hora, 'signos_vitales', s.signos_vitales_id, NULL, NULL
  FROM expediente x JOIN cita c USING (derechohabiente_id) JOIN signos_vitales s USING (cita_id);
