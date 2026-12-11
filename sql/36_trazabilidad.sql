-- Consistencia, sentido común y trazabilidad del derechohabiente (carga básica o masiva). La corre construir.py
-- después de sql/35 y hace fallar la construcción si algo no se cumple. Solo lee. Tres partes:
--   · VIOLACIONES: deben dar 0. Siguen la cadena de cada persona: beneficiario → titular → afiliación → registro
--     patronal → subdelegación → OOAD, y su adscripción → consultorio → UMF → órgano; y revisan que los datos tengan
--     sentido (edades, domicilio, apellidos, signos vitales, una consulta al día, datos reconocibles como ficticios).
--   · CASOS: cada parentesco aparece al menos una vez.
--   · TRAZABILIDAD: una persona de cada parentesco con toda su cadena y sus citas; citas por derechohabiente.
-- Lo que ya revisan fn_exigir_reglas() (sql/13) y sql/35 no se repite.
--   psql -d imss -f sql/36_trazabilidad.sql
\set ON_ERROR_STOP on

CREATE TEMP TABLE t36 (n serial, tipo text, regla text, cantidad bigint);
-- fecha de corte: la última cita ya ocurrida (como sql/13)
CREATE TEMP TABLE corte36 AS SELECT max(fecha_hora)::date AS d FROM cita WHERE estatus <> 'programada';
-- estado de cada registro patronal: el del OOAD de su subdelegación
CREATE TEMP VIEW registro_estado AS
SELECT r.registro_patronal_id, o.estado
  FROM registro_patronal r JOIN subdelegacion s USING (subdelegacion_id) JOIN organo_desconcentrado o ON o.organo_desconcentrado_id = s.organo_desconcentrado_id;
-- vigente al corte: ya empezó y su baja (si la tiene) no ha llegado; un HIJO trae de baja la víspera de sus 16 años
CREATE TEMP VIEW beneficiario_vigente AS
SELECT r.* FROM beneficiario r, corte36 c WHERE r.fecha_alta <= c.d AND coalesce(r.fecha_baja, 'infinity') >= c.d;
CREATE TEMP VIEW afiliacion_vigente AS
SELECT a.* FROM afiliacion a, corte36 c
 WHERE a.fecha_alta <= c.d AND coalesce(a.fecha_baja, 'infinity') >= c.d AND coalesce(a.fecha_fin_vigencia, 'infinity') >= c.d;
-- UMF de cada adscripción
CREATE TEMP VIEW adscripcion_umf AS
SELECT s.adscripcion_id, s.derechohabiente_id, s.fecha_inicio, s.fecha_fin, u.unidad_medica_id, u.tipo_unidad_medica_id,
       u.estado, m.nombre AS area
  FROM adscripcion s JOIN consultorio k USING (consultorio_id) JOIN area_unidad au USING (area_unidad_id)
  JOIN area_medica m USING (area_medica_id) JOIN unidad_medica u USING (unidad_medica_id);

-- =================================================================================== violaciones (deben dar 0)
INSERT INTO t36 (tipo, regla, cantidad)
SELECT 'violación', x.regla, x.n FROM (
  -- beneficiario → titular
  SELECT 'Beneficiario cuyo familiar no es un registro de beneficiario, o que es la misma persona (CURP) que su titular' AS regla,
         (SELECT count(*) FROM beneficiario r JOIN derechohabiente b ON b.derechohabiente_id = r.familiar_id
            JOIN derechohabiente t ON t.derechohabiente_id = r.titular_id
           WHERE fn_es_asegurado(b.agregado_medico) OR b.curp = t.curp) AS n
  UNION ALL SELECT 'Beneficiario dado de alta antes de nacer o antes de la primera afiliación de su titular',
         (SELECT count(*) FROM beneficiario r JOIN derechohabiente b ON b.derechohabiente_id = r.familiar_id
           WHERE r.fecha_alta < b.fecha_nacimiento
              OR r.fecha_alta < (SELECT min(a.fecha_alta) FROM afiliacion a WHERE a.derechohabiente_id = r.titular_id))
  UNION ALL SELECT 'Beneficiario vigente con el titular o el familiar ya fallecido',
         (SELECT count(*) FROM beneficiario_vigente r JOIN derechohabiente b ON b.derechohabiente_id = r.familiar_id
            JOIN derechohabiente t ON t.derechohabiente_id = r.titular_id
           WHERE b.fecha_defuncion IS NOT NULL OR t.fecha_defuncion IS NOT NULL)
  -- D5: domicilio por parentesco (plan_por_etapas §12.3); lo vigente al corte, porque el domicilio guardado es el actual
  UNION ALL SELECT 'D5.1 Padre, madre o concubina(rio) vigente con otro domicilio que su titular',
         (SELECT count(*) FROM beneficiario_vigente r JOIN derechohabiente b ON b.derechohabiente_id = r.familiar_id
            JOIN derechohabiente t ON t.derechohabiente_id = r.titular_id
           WHERE r.parentesco IN ('PADR', 'MADR', 'CONC')
             AND (b.calle, b.numero_exterior, b.numero_interior, b.colonia, b.codigo_postal, b.municipio, b.estado)
                 IS DISTINCT FROM (t.calle, t.numero_exterior, t.numero_interior, t.colonia, t.codigo_postal, t.municipio, t.estado))
  UNION ALL SELECT 'D5.2 Beneficiario vigente con domicilio en otro estado que su titular',
         (SELECT count(*) FROM beneficiario_vigente r JOIN derechohabiente b ON b.derechohabiente_id = r.familiar_id
            JOIN derechohabiente t ON t.derechohabiente_id = r.titular_id WHERE b.estado <> t.estado)
  UNION ALL SELECT 'D5.3 Beneficiario vigente que vive con su titular y está adscrito a otra UMF',
         (SELECT count(*) FROM beneficiario_vigente r JOIN derechohabiente b ON b.derechohabiente_id = r.familiar_id
            JOIN derechohabiente t ON t.derechohabiente_id = r.titular_id
            JOIN adscripcion_umf sb ON sb.derechohabiente_id = r.familiar_id AND sb.fecha_fin IS NULL
            JOIN adscripcion_umf st ON st.derechohabiente_id = r.titular_id AND st.fecha_fin IS NULL
           WHERE (b.calle, b.numero_exterior, b.numero_interior, b.colonia, b.codigo_postal, b.municipio, b.estado)
                 IS NOT DISTINCT FROM (t.calle, t.numero_exterior, t.numero_interior, t.colonia, t.codigo_postal, t.municipio, t.estado)
             AND sb.unidad_medica_id <> st.unidad_medica_id)
  UNION ALL SELECT 'D5.4 Padre o madre beneficiario vigente con afiliación propia vigente (no depende económicamente del asegurado)',
         (SELECT count(*) FROM beneficiario_vigente r JOIN derechohabiente b ON b.derechohabiente_id = r.familiar_id
           WHERE r.parentesco IN ('PADR', 'MADR')
             AND EXISTS (SELECT 1 FROM derechohabiente o JOIN afiliacion_vigente a ON a.derechohabiente_id = o.derechohabiente_id
                          WHERE o.curp = b.curp))
  UNION ALL SELECT 'Hijo sin el primer apellido de su titular, padre sin el primero o madre sin el segundo',
         (SELECT count(*) FROM beneficiario r JOIN derechohabiente b ON b.derechohabiente_id = r.familiar_id
            JOIN derechohabiente t ON t.derechohabiente_id = r.titular_id
           WHERE (r.parentesco IN ('HIJO', 'HEST', 'HINC') AND t.primer_apellido NOT IN (b.primer_apellido, coalesce(b.segundo_apellido, '')))
              OR (r.parentesco = 'PADR' AND b.primer_apellido <> t.primer_apellido)
              OR (r.parentesco = 'MADR' AND b.primer_apellido IS DISTINCT FROM t.segundo_apellido))
  -- titular → afiliación → registro patronal → subdelegación → OOAD
  UNION ALL SELECT 'Registro de asegurado sin ninguna afiliación',
         (SELECT count(*) FROM derechohabiente d WHERE fn_es_asegurado(d.agregado_medico)
             AND NOT EXISTS (SELECT 1 FROM afiliacion a WHERE a.derechohabiente_id = d.derechohabiente_id))
  UNION ALL SELECT 'Afiliación vigente en un registro patronal de otro estado que el domicilio (salvo los registros del IMSS: 33, 40 y 45, pensionados)',
         (SELECT count(*) FROM afiliacion_vigente a JOIN derechohabiente d USING (derechohabiente_id)
            JOIN registro_estado e USING (registro_patronal_id)
           WHERE a.modalidad_id NOT IN (33, 40, 45) AND e.estado <> d.estado)
  -- adscripción → consultorio → UMF
  UNION ALL SELECT 'Adscripción en un consultorio que no es de Medicina Familiar de una UMF',
         (SELECT count(*) FROM adscripcion_umf WHERE area <> 'Medicina Familiar' OR tipo_unidad_medica_id <> 30 /* UMF */)
  UNION ALL SELECT 'Adscripción vigente en una UMF de otro estado que el domicilio',
         (SELECT count(*) FROM adscripcion_umf s JOIN derechohabiente d USING (derechohabiente_id)
           WHERE s.fecha_fin IS NULL AND s.estado <> d.estado)
  -- sentido común: la persona
  UNION ALL SELECT 'Persona viva de más de 105 años, nacida después del corte, o con alta o defunción fuera de su vida',
         (SELECT count(*) FROM derechohabiente d, corte36 c
           WHERE (d.fecha_defuncion IS NULL AND d.fecha_nacimiento < c.d - INTERVAL '105 years')
              OR d.fecha_nacimiento > c.d OR d.fecha_alta < d.fecha_nacimiento
              OR d.fecha_defuncion < d.fecha_nacimiento OR d.fecha_defuncion > c.d)
  UNION ALL SELECT 'Dato personal que no se reconoce como ficticio (CURP sin XX, NSS sin 00, teléfono sin 000, correo fuera de example)',
         (SELECT count(*) FROM derechohabiente
           WHERE substr(curp, 12, 2) <> 'XX' OR left(nss, 2) <> '00' OR telefono !~ '^000'
              OR correo_electronico !~ '@example\.(com|net|org)$')
       + (SELECT count(*) FROM empleado
           WHERE substr(curp, 12, 2) <> 'XX' OR telefono !~ '^000' OR correo_electronico !~ '@example\.(com|net|org)$')
  -- sentido común: la atención
  UNION ALL SELECT 'Dos consultas (medicina familiar o especialidad) de la misma persona el mismo día',
         (SELECT count(*) FROM (SELECT 1 FROM v_cita WHERE tipo IN ('medicina_familiar', 'especialidad') AND estatus <> 'cancelada'
                                  GROUP BY derechohabiente_id, fecha_hora::date HAVING count(*) > 1) x)
  UNION ALL SELECT 'Signos vitales imposibles (temperatura, saturación, frecuencias, presión, peso, talla, glucosa o IMC)',
         (SELECT count(*) FROM signos_vitales s JOIN v_cita c USING (cita_id)
           WHERE s.temperatura NOT BETWEEN 32 AND 43
              OR (c.tipo <> 'urgencia' AND s.temperatura NOT BETWEEN 35 AND 41)
              OR s.saturacion_oxigeno NOT BETWEEN 50 AND 100 OR s.frecuencia_cardiaca NOT BETWEEN 20 AND 250
              OR s.frecuencia_respiratoria NOT BETWEEN 5 AND 80 OR s.presion_sistolica <= s.presion_diastolica
              OR s.peso NOT BETWEEN 0.4 AND 300 OR s.talla NOT BETWEEN 0.25 AND 2.3 OR s.glucosa NOT BETWEEN 20 AND 800
              OR (s.imc IS NOT NULL AND abs(s.imc - s.peso / (s.talla * s.talla)) > 0.15))
  UNION ALL SELECT 'Hospitalización de más de un año, incapacidad con un fin que no da sus días, o renglón de receta con más piezas surtidas que recetadas',
         (SELECT count(*) FROM v_ingreso WHERE dias_estancia > 365)
       + (SELECT count(*) FROM incapacidad WHERE fecha_fin <> fecha_inicio + dias_autorizados - 1)
       + (SELECT count(*) FROM detalle_receta d
           WHERE (SELECT sum(s.cantidad) FROM surtido s WHERE s.detalle_receta_id = d.detalle_receta_id) > d.cantidad)
) x;

-- =================================================================================== casos (al menos uno)
INSERT INTO t36 (tipo, regla, cantidad)
SELECT 'caso', 'Beneficiario con parentesco ' || p.clave || ' (' || p.nombre || ')',
       (SELECT count(*) FROM beneficiario r WHERE r.parentesco = p.clave)
  FROM (VALUES (1, 'CONY', 'cónyuge'), (2, 'CONC', 'concubina o concubino'), (3, 'UCIV', 'unión civil'),
               (4, 'HIJO', 'hijo menor de 16'), (5, 'HEST', 'hijo estudiante de 16 a 25'),
               (6, 'HINC', 'hijo mayor de 16 con incapacidad'), (7, 'PADR', 'padre'), (8, 'MADR', 'madre')) p (k, clave, nombre)
 ORDER BY p.k;

INSERT INTO t36 (tipo, regla, cantidad)
SELECT 'caso', 'D5: beneficiario vigente con domicilio propio, ' || p.clave,
       (SELECT count(*) FROM beneficiario_vigente r JOIN derechohabiente b ON b.derechohabiente_id = r.familiar_id
          JOIN derechohabiente t ON t.derechohabiente_id = r.titular_id
         WHERE r.parentesco = p.clave
           AND (b.calle, b.numero_exterior, b.numero_interior, b.colonia, b.codigo_postal, b.municipio, b.estado)
               IS DISTINCT FROM (t.calle, t.numero_exterior, t.numero_interior, t.colonia, t.codigo_postal, t.municipio, t.estado))
  FROM (VALUES (1, 'CONY'), (2, 'UCIV'), (3, 'HIJO'), (4, 'HEST'), (5, 'HINC')) p (k, clave)
 ORDER BY p.k;

-- =================================================================================== resultado
SELECT n, tipo, regla, cantidad,
       CASE WHEN (tipo = 'violación' AND cantidad = 0) OR (tipo = 'caso' AND cantidad > 0) THEN 'OK' ELSE 'FALLA' END AS resultado
  FROM t36 ORDER BY n;

-- =================================================================================== trazabilidad
\echo 'Trazabilidad: un beneficiario vigente de cada parentesco, con su titular, su afiliación y sus citas'
-- primero la muestra (uno «al azar» de cada parentesco, siempre el mismo) y después su cadena y sus citas
WITH muestra AS (
  SELECT DISTINCT ON (r.parentesco) r.*
    FROM beneficiario_vigente r
   WHERE EXISTS (SELECT 1 FROM afiliacion_vigente a WHERE a.derechohabiente_id = r.titular_id)
     AND EXISTS (SELECT 1 FROM adscripcion s WHERE s.derechohabiente_id = r.familiar_id AND s.fecha_fin IS NULL)
   ORDER BY r.parentesco, md5(r.beneficiario_id::text))
SELECT r.parentesco,
       b.nombres || ' ' || b.primer_apellido AS beneficiario,
       date_part('year', age(c.d, b.fecha_nacimiento))::int AS edad,
       t.nombres || ' ' || t.primer_apellido AS titular,
       t.nss,
       b.estado,
       'UMF ' || u.numero_unidad AS umf,
       ou.nombre AS organo_umf,
       a.modalidad_id AS modalidad,
       rp.numero_registro AS registro,
       left(pa.razon_social, 30) AS patron,
       orr.nombre AS ooad_registro,
       (SELECT count(*) FROM cita x WHERE x.derechohabiente_id = b.derechohabiente_id) AS citas_beneficiario,
       (SELECT count(*) FROM cita x WHERE x.derechohabiente_id = t.derechohabiente_id) AS citas_titular
  FROM muestra r CROSS JOIN corte36 c
  JOIN derechohabiente b ON b.derechohabiente_id = r.familiar_id
  JOIN derechohabiente t ON t.derechohabiente_id = r.titular_id
  JOIN adscripcion_umf s ON s.derechohabiente_id = b.derechohabiente_id AND s.fecha_fin IS NULL
  JOIN unidad_medica u ON u.unidad_medica_id = s.unidad_medica_id
  JOIN organo_desconcentrado ou ON ou.organo_desconcentrado_id = u.organo_desconcentrado_id
  CROSS JOIN LATERAL (SELECT * FROM afiliacion_vigente a WHERE a.derechohabiente_id = t.derechohabiente_id
                       ORDER BY a.fecha_alta DESC LIMIT 1) a
  JOIN registro_patronal rp ON rp.registro_patronal_id = a.registro_patronal_id
  JOIN patron pa ON pa.patron_id = rp.patron_id
  JOIN subdelegacion sd ON sd.subdelegacion_id = rp.subdelegacion_id
  JOIN organo_desconcentrado orr ON orr.organo_desconcentrado_id = sd.organo_desconcentrado_id
 ORDER BY r.parentesco;

\echo 'Citas por derechohabiente (de enero de 2026 a febrero de 2027, incluidas las programadas), según su derecho al corte'
-- con derecho: lo mismo que fn_tiene_derecho(persona, corte), en una sola pasada (llamarla un millón de veces tarda)
WITH vale AS (SELECT a.derechohabiente_id FROM afiliacion a, corte36 c
               WHERE a.fecha_alta <= c.d AND a.modalidad_id NOT IN (40, 17) AND (a.fecha_baja IS NULL OR a.fecha_baja + 56 >= c.d)
                 AND (a.fecha_fin_vigencia IS NULL OR a.fecha_fin_vigencia >= c.d)),
     con_derecho AS (SELECT derechohabiente_id FROM vale
                     UNION SELECT r.familiar_id FROM beneficiario r JOIN vale v ON v.derechohabiente_id = r.titular_id, corte36 c
                            WHERE r.fecha_baja IS NULL OR r.fecha_baja >= c.d)
SELECT CASE WHEN fn_es_asegurado(d.agregado_medico) THEN 'asegurado' ELSE 'beneficiario' END AS clase, k.derechohabiente_id IS NOT NULL AS con_derecho, count(*) AS registros, count(*) FILTER (WHERE x.n > 0) AS con_citas,
       round(avg(coalesce(x.n, 0)), 1) AS promedio,
       percentile_disc(0.5) WITHIN GROUP (ORDER BY coalesce(x.n, 0)) AS mediana,
       percentile_disc(0.95) WITHIN GROUP (ORDER BY coalesce(x.n, 0)) AS p95,
       max(coalesce(x.n, 0)) AS maximo
  FROM derechohabiente d
  LEFT JOIN con_derecho k USING (derechohabiente_id)
  LEFT JOIN (SELECT derechohabiente_id, count(*) AS n FROM cita GROUP BY 1) x USING (derechohabiente_id)
 GROUP BY 1, 2 ORDER BY 1, 2;

\echo 'Unidades que atiende el OOAD de un estado vecino (así viene en el catálogo del IMSS; no es error)'
SELECT u.estado AS estado_unidad, o.nombre AS ooad, count(*) AS unidades
  FROM unidad_medica u JOIN organo_desconcentrado o USING (organo_desconcentrado_id)
 WHERE o.tipo = 'OOAD' AND u.estado <> o.estado GROUP BY 1, 2 ORDER BY 1, 2;

SELECT count(*) FILTER (WHERE tipo = 'violación') AS reglas, count(*) FILTER (WHERE tipo = 'violación' AND cantidad = 0) AS sin_violaciones,
       count(*) FILTER (WHERE tipo = 'caso') AS casos, count(*) FILTER (WHERE tipo = 'caso' AND cantidad > 0) AS casos_con_filas FROM t36;
DO $$
DECLARE malas text;
BEGIN
    SELECT string_agg(regla || ' (' || cantidad || ')', '; ' ORDER BY n) INTO malas
      FROM t36 WHERE (tipo = 'violación' AND cantidad > 0) OR (tipo = 'caso' AND cantidad = 0);
    IF malas IS NOT NULL THEN
        RAISE EXCEPTION 'sql/36: fallan: %', malas;
    END IF;
END $$;
