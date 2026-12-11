-- Comprobación de la revisión clínica (Desarrollo/13_revision_clinica.md) sobre una base ya construida.
-- Cada consulta cuenta lo que la revisión marcó como «Mal»; vuelve a correrse tras cambiar el generador o las reglas:
--   psql -d imss -f Desarrollo/13_verificacion_clinica.sql
-- Solo lee (crea una vista temporal). Desde M6 la base no guarda dosis máxima, uso ni riesgo en el embarazo del medicamento:
-- salen de datos/reglas/medicamentos.csv, que llega a la base como la vista de apoyo regla_medicamentos.
-- Resultados de la carga básica del 10 de diciembre de 2026: en Desarrollo/13_revision_clinica.md, al final.

CREATE TEMP VIEW med AS
SELECT m.*, x.uso, x.dosis_maxima_dia
  FROM medicamento m JOIN regla_medicamentos x
    ON lower(m.nombre) ~ x.patron AND (x.presentacion IS NULL OR lower(m.presentacion) ~ x.presentacion)
 WHERE x.dosis_maxima_dia IS NOT NULL;

\echo '== 2. Urgencias: fármacos de uso «urgencias» en recetas, por tipo de cita (debe haber solo urgencias)'
SELECT c.tipo, count(*) AS renglones, min(d.duracion_dias) AS dias_min, max(d.duracion_dias) AS dias_max
  FROM detalle_receta d JOIN med m USING (medicamento_id) JOIN receta r ON r.receta_id = d.receta_id JOIN v_cita c ON c.cita_id = r.cita_id
 WHERE m.uso = 'urgencias' GROUP BY c.tipo ORDER BY 1;
\echo '== 3. Posología: renglones con dosis, frecuencia o duración fuera de medicamentos.csv, y diagnóstico que contraindica (revisión en bloque)'
SELECT regla, violaciones FROM fn_revisar_clinica()
 WHERE regla IN ('Medicamento con una dosis o una duración fuera de su posología', 'Medicamento con una frecuencia que no le corresponde',
                 'Medicamento recetado con un diagnóstico que lo contraindica', 'Medicamento recetado por debajo de su edad mínima',
                 'Medicamento recetado sin el diagnóstico que lo justifica', 'Diagnóstico fuera de la edad en que se admite',
                 'Diagnóstico de un solo sexo en una persona del otro') ORDER BY 1;
\echo '== 3b. Dosis diaria mayor que dosis_maxima_dia, medicamentos con tope en mg o g (dosis en tabletas × fuerza × tomas)'
WITH x AS (
  SELECT d.medicamento_id, m.nombre, m.presentacion, m.dosis_maxima_dia,
         (substring(m.dosis_maxima_dia FROM '^\s*([0-9.,]+)\s*m?g\y'))::text AS tope_txt,
         (m.dosis_maxima_dia ~ '^\s*[0-9.,]+\s*g\y') AS en_g,
         (substring(m.presentacion FROM '([0-9.]+)\s*mg'))::numeric AS fuerza_mg,
         (substring(d.dosis FROM '^\s*([0-9.]+)\s*(?:tableta|cápsula|comprimido|gragea)'))::numeric AS piezas,
         (substring(d.dosis FROM '^\s*([0-9.]+)\s*mg'))::numeric AS dosis_mg,
         CASE WHEN d.frecuencia ~ '^cada [0-9]+ horas$' THEN 24.0 / substring(d.frecuencia FROM '[0-9]+')::int
              WHEN d.frecuencia IN ('cada 24 horas', 'por la noche', 'en ayunas') THEN 1 END AS tomas
    FROM detalle_receta d JOIN med m USING (medicamento_id)
   WHERE m.dosis_maxima_dia ~ '^\s*[0-9.,]+\s*m?g\y(?!/kg)' AND m.dosis_maxima_dia !~ '^\s*[0-9.,]+\s*m?g/kg')
SELECT count(*) FILTER (WHERE tomas IS NOT NULL AND coalesce(piezas * fuerza_mg, dosis_mg) IS NOT NULL) AS evaluables,
       count(*) FILTER (WHERE tomas * coalesce(piezas * fuerza_mg, dosis_mg) >
             replace(tope_txt, ',', '')::numeric * CASE WHEN en_g THEN 1000 ELSE 1 END * 1.0001) AS rebasan_su_tope
  FROM x;
\echo '== 4. Edad y sexo: ver la regla en bloque de arriba (debe ser 0)'
\echo '== 6. Especialidades que atienden consulta (citas de especialidad, por área)'
SELECT a.nombre AS area, count(*) AS citas
  FROM v_cita c JOIN area_unidad au USING (area_unidad_id) JOIN area_medica a USING (area_medica_id)
 WHERE c.tipo = 'especialidad' GROUP BY 1 ORDER BY 2 DESC;
\echo '== 6b. Áreas de consulta externa y hospitalización que existen en el catálogo y nunca atienden una consulta de especialidad'
SELECT count(*) FILTER (WHERE a.categoria IN ('consulta_externa','hospitalizacion')) AS areas_de_especialidad,
       count(*) FILTER (WHERE a.categoria IN ('consulta_externa','hospitalizacion') AND a.area_medica_id IN
           (SELECT au.area_medica_id FROM v_cita c JOIN area_unidad au USING (area_unidad_id) WHERE c.tipo = 'especialidad')) AS con_citas
  FROM area_medica a;

\echo '== 1. Medicamentos por diagnóstico: los casos graves de la revisión (recetas con lo contraindicado)'
WITH rx AS (
  SELECT n.diagnostico, m.nombre
    FROM nota_medica n JOIN receta r USING (cita_id) JOIN detalle_receta d ON d.receta_id = r.receta_id JOIN medicamento m USING (medicamento_id))
SELECT caso, count(*) FILTER (WHERE nombre ~* mal) AS recetas_con_lo_contraindicado, count(*) AS renglones_del_diagnostico
  FROM (VALUES ('I61 EVC hemorrágico: ácido acetilsalicílico o ketorolaco', '^I61', 'acetilsalic|ketorolaco'),
               ('I21 infarto: AINE (diclofenaco, ketorolaco, ibuprofeno, naproxeno)', '^I21', 'diclofenaco|ketorolaco|ibuprofeno|naproxeno|indometacina'),
               ('A90/A91 dengue: AINE o antibióticos', '^A9[01]', 'diclofenaco|ketorolaco|ibuprofeno|naproxeno|acetilsalic|cef|micina|penem|floxacino|penicilina|amoxicilina'),
               ('A15 tuberculosis: cualquier fármaco que no sea antifímico (no hay antifímicos en el catálogo)', '^A15', '.'),
               ('B01/B05/B26: carbapenémicos', '^B(01|05|26)', 'penem|imipenem'))
       AS c (caso, dx, mal) JOIN rx ON rx.diagnostico ~ c.dx
 GROUP BY caso ORDER BY caso;
