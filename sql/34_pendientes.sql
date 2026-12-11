-- Pendientes de datos: lo que sigue abierto porque falta una fuente (no se inventa). Detalle y fuentes en
-- Desarrollo/11_pendientes_y_entrada_de_datos.md y docs/catalogos.md.
-- Solo lee y nunca falla: no es una regla del modelo (esas están en 13_revision.sql y deben dar 0, y las del generador
-- en 35_validacion_datos.sql). Sirve con la carga básica y con la masiva:
--   psql -d imss -f sql/34_pendientes.sql
-- «pendiente» pasa a «ok» cuando entra el dato (los conteos que no salen de la base son los de docs/catalogos.md).
--   1 Unidades médicas frente al Informe de Gestión del IMSS    2 Medicamentos    3 Modalidades

CREATE TEMP VIEW pendiente AS
-- IMSS, Informe de Gestión Gubernamental 2018-2024: 1,262 UMF de primer nivel, 282 unidades de segundo y 33 de tercero
WITH oficial (nivel, unidades) AS (VALUES (1, 1262), (2, 282), (3, 33)),
     catalogo AS (SELECT t.nivel_atencion AS nivel, count(*) AS unidades
                    FROM unidad_medica u JOIN tipo_unidad_medica t ON t.tipo_unidad_medica_id = u.tipo_unidad_medica_id GROUP BY 1),
     antifimico AS (SELECT 1 FROM medicamento WHERE nombre ~* 'isoniazida|rifampicina|pirazinamida|etambutol')
SELECT 1 AS seccion, format('Unidades de nivel %s que faltan frente al Informe de Gestión (%s oficiales)', o.nivel,
                            to_char(o.unidades, 'FM9,999')) AS pendiente,
       greatest(o.unidades - coalesce(c.unidades, 0), 0) AS casos,
       format('%s en el catálogo', coalesce(c.unidades, 0)) AS ejemplo,
       'unidad_medica en una Parte-N.zip nueva; hace falta el directorio oficial de unidades' AS donde
  FROM oficial o LEFT JOIN catalogo c USING (nivel)
UNION ALL
SELECT 2, 'Tuberculosis sin antifímicos en el catálogo (sus consultas van sin receta)',
       CASE WHEN EXISTS (SELECT 1 FROM antifimico) THEN 0
            ELSE (SELECT count(*) FROM nota_medica WHERE diagnostico ~ '^A1[5-9]') END,
       'isoniazida, rifampicina, pirazinamida y etambutol (CNIS 2025)',
       'datos/fuentes/complementos/medicamentos_nuevos.csv, con su posología y fuente'
UNION ALL
SELECT 2, 'Medicamentos de nivel A por agregar (≈ 40: los que piden los diagnósticos del catálogo)', 40,
       'los antifímicos, entre otros', 'datos/fuentes/complementos/medicamentos_nuevos.csv, con su posología y fuente'
UNION ALL
SELECT 2, 'Medicamentos de nivel B por agregar (≈ 690 claves del CNIS 2025)', 690,
       'CNIS 2025 (DOF 26-04-2025)', 'datos/fuentes/complementos/medicamentos_nuevos.csv, con su posología y fuente'
UNION ALL
SELECT 3, 'Modalidad 34 (personas trabajadoras del hogar) sin confirmar: apartada',
       CASE WHEN EXISTS (SELECT 1 FROM modalidad WHERE modalidad_id = 34) THEN 0 ELSE 3 END,
       '3 registros patronales y 3 patrones apartados; el «34» no está en la LSS ni en el RACERF',
       'datos/catalogos/apartados (regla modalidad_34_sin_confirmar)';

SELECT seccion, pendiente, casos, CASE WHEN casos = 0 THEN 'ok' ELSE 'pendiente' END AS estado, ejemplo, donde
  FROM pendiente ORDER BY seccion, (casos = 0), pendiente;
SELECT seccion, count(*) FILTER (WHERE casos > 0) AS pendientes, count(*) FILTER (WHERE casos = 0) AS resueltos
  FROM pendiente GROUP BY seccion ORDER BY seccion;
