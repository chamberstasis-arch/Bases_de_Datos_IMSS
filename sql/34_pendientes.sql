-- Pendientes de datos: lo que la base todavía no tiene resuelto y alguien debe investigar o decidir.
-- Solo lee y nunca falla: no es una regla del modelo (esas están en 13_revision.sql y deben dar 0), sino el tablero de
-- lo que falta para que entren los demás datos. Sirve con la carga básica y con la masiva:
--   psql -d imss -f sql/34_pendientes.sql
-- Cada renglón dice en qué sección va (las que se reparten entre el equipo), cuántos casos hay, un ejemplo y dónde
-- se corrige. «pendiente» pasa a «ok» solo cuando entra el dato: se vuelve a correr y la lista se acorta.
--   1 Afiliación y patrones          2 Unidades médicas          3 Laboratorio y gabinete
--   4 Clínica (diagnósticos y medicamentos)                      5 Reunión del 8 de diciembre
-- Cosas de las que la base no se entera (texto libre del generador, folios, nombres, volumen) están en
-- Desarrollo/11_pendientes_y_entrada_de_datos.md.

CREATE TEMP VIEW pendiente AS
WITH
-- ventana de fechas que pidió la reunión del 8 de diciembre: datos clínicos de enero de 2026 a febrero de 2027
param AS (SELECT DATE '2026-01-01' AS desde, DATE '2027-02-28' AS hasta),
registro AS (SELECT registro_patronal_id, substr(numero_registro, 9, 2) AS mod, patron_id, subdelegacion_id, fraccion
               FROM registro_patronal),
-- el corte de los datos: la última cita ya ocurrida
corte AS (SELECT max(fecha_hora)::date AS dia FROM cita WHERE estatus <> 'programada'),
-- familia vigente de cada asegurado al corte
familia AS (SELECT d.derechohabiente_id,
                   count(*) FILTER (WHERE b.parentesco IN ('CONY', 'CONC', 'UCIV')) AS pareja,
                   count(*) FILTER (WHERE b.parentesco IN ('HIJO', 'HEST', 'HINC')) AS hijos,
                   count(*) FILTER (WHERE b.parentesco IN ('PADR', 'MADR')) AS padres
              FROM derechohabiente d CROSS JOIN corte
              LEFT JOIN beneficiario b ON b.titular_id = d.derechohabiente_id AND b.fecha_alta <= corte.dia
                                      AND (b.fecha_baja IS NULL OR b.fecha_baja >= corte.dia)
             WHERE d.tipo_registro = 'asegurado' GROUP BY d.derechohabiente_id),
escenario AS (SELECT * FROM (VALUES
       ('asegurado solo', (SELECT count(*) FROM familia WHERE pareja + hijos + padres = 0)),
       ('con cónyuge o pareja', (SELECT count(*) FROM familia WHERE pareja > 0)),
       ('con 1 hijo', (SELECT count(*) FROM familia WHERE hijos = 1)),
       ('con 2 hijos', (SELECT count(*) FROM familia WHERE hijos = 2)),
       ('con 3 hijos', (SELECT count(*) FROM familia WHERE hijos = 3)),
       ('con padres', (SELECT count(*) FROM familia WHERE padres > 0)),
       ('con cónyuge, padres e hijos', (SELECT count(*) FROM familia WHERE pareja > 0 AND padres > 0 AND hijos > 0))
     ) AS t (escenario, titulares)),
-- estudios: renglones (parámetro de un estudio) fuera del sexo o la edad del estudio
renglon_fuera AS (SELECT e.nombre AS estudio, p.nombre AS parametro
                    FROM detalle_estudio d JOIN estudio e USING (estudio_id) JOIN parametro p USING (parametro_id)
                    JOIN regla_estudios x ON x.estudio = e.nombre
                   WHERE NOT ((x.sexo IS NULL OR p.sexo IN ('A', x.sexo))
                              AND p.edad_min <= x.edad_max AND coalesce(p.edad_max, 999) >= x.edad_min)),
-- medicamentos que ninguna regla de medicamentos.csv toca (sin edad mínima, frecuencia ni diagnóstico)
medicamento_sin_regla AS (SELECT m.nombre FROM medicamento m
                           WHERE NOT EXISTS (SELECT 1 FROM regla_medicamentos x
                                              WHERE lower(m.nombre) ~ x.patron
                                                AND (x.presentacion IS NULL OR lower(m.presentacion) ~ x.presentacion))),
servicio AS (SELECT au.unidad_medica_id, am.categoria FROM area_unidad au JOIN area_medica am USING (area_medica_id)),
unidad AS (SELECT u.unidad_medica_id, u.tipo_unidad_medica_clave AS tipo, t.nivel_atencion AS nivel, u.telefono
             FROM unidad_medica u JOIN tipo_unidad_medica t ON t.clave = u.tipo_unidad_medica_clave)
SELECT 1 AS seccion, 'Modalidades que ningún registro patronal puede tener (no se pueden usar)' AS pendiente,
       count(*) AS casos, coalesce(string_agg(m.clave, ', ' ORDER BY m.clave), '') AS ejemplo,
       'datos/reglas/modalidad_registro.csv y registro_patronal del zip' AS donde
  FROM modalidad m
 WHERE m.clave <> 'PE' AND NOT EXISTS (SELECT 1 FROM regla_modalidad_registro x JOIN registro r ON r.mod = x.registro
                                        WHERE x.modalidad = m.clave)
UNION ALL
SELECT 1, 'Estados sin ningún registro patronal de gobierno (modalidad 38)', count(*), '', 'registro_patronal y patron del zip'
  FROM (SELECT DISTINCT estado FROM organo_desconcentrado WHERE tipo = 'OOAD') e
 WHERE NOT EXISTS (SELECT 1 FROM registro r JOIN subdelegacion s USING (subdelegacion_id)
                    JOIN organo_desconcentrado o ON o.organo_id = s.ooad_id
                   WHERE r.mod = '38' AND o.estado = e.estado)
UNION ALL
SELECT 1, 'Patrones que viven en otro estado que la delegación de su registro (confirmar)', count(DISTINCT p.patron_id),
       coalesce(min(p.razon_social), ''), 'patron y registro_patronal del zip'
  FROM registro r JOIN patron p USING (patron_id) JOIN subdelegacion s USING (subdelegacion_id)
  JOIN organo_desconcentrado o ON o.organo_id = s.ooad_id
 WHERE p.estado <> o.estado
UNION ALL
SELECT 1, 'Fracciones de actividad sin puestos propios (usan el puesto general)', count(DISTINCT r.fraccion),
       coalesce(min(r.fraccion), ''), 'datos/reglas/puestos.csv'
  FROM registro r
 WHERE NOT EXISTS (SELECT 1 FROM regla_puestos p WHERE p.actividad IS NOT NULL AND r.fraccion LIKE p.actividad || '%')
UNION ALL
SELECT 1, 'Registros de puestos.csv o registros.csv que no tienen nada a qué aplicarse', count(*), '',
       'datos/reglas/puestos.csv y registros.csv'
  FROM (SELECT 1 FROM regla_puestos x WHERE x.actividad IS NOT NULL
           AND NOT EXISTS (SELECT 1 FROM registro r WHERE r.fraccion LIKE x.actividad || '%')
        UNION ALL
        SELECT 1 FROM regla_registros x
         WHERE NOT EXISTS (SELECT 1 FROM patron p WHERE (x.razon_social IS NOT NULL AND p.razon_social ~ x.razon_social)
                                                     OR (x.rfc IS NOT NULL AND p.rfc = x.rfc))) z
-- ---- 2 Unidades médicas
UNION ALL
SELECT 2, 'Tipos de unidad que no tienen ninguna unidad', count(*), coalesce(string_agg(t.clave, ', ' ORDER BY t.clave), ''),
       'tipo_unidad_medica y unidad_medica del zip'
  FROM tipo_unidad_medica t WHERE NOT EXISTS (SELECT 1 FROM unidad u WHERE u.tipo = t.clave)
UNION ALL
SELECT 2, 'Unidades médicas sin teléfono', count(*), coalesce(min(nombre), ''), 'unidad_medica del zip'
  FROM unidad_medica WHERE telefono IS NULL
UNION ALL
SELECT 2, 'Unidades médicas de alta especialidad (UMAE) sin estado', count(*), coalesce(min(nombre), ''),
       'organo_desconcentrado del zip'
  FROM organo_desconcentrado WHERE tipo = 'UMAE' AND estado IS NULL
UNION ALL
SELECT 2, 'Delegaciones (OOAD) sin responsable', count(*), coalesce(min(nombre), ''),
       'organo_desconcentrado del zip (el más reciente, si el responsable fue suspendido)'
  FROM organo_desconcentrado WHERE tipo = 'OOAD' AND coalesce(nombre_director, '') = ''
UNION ALL
SELECT 2, 'Unidades de primer nivel sin servicio de medicina familiar', count(*),
       coalesce(string_agg(DISTINCT u.tipo, ', '), ''), 'area_unidad del zip'
  FROM unidad u WHERE u.nivel = 1 AND NOT EXISTS (SELECT 1 FROM servicio s WHERE s.unidad_medica_id = u.unidad_medica_id
                                                   AND s.categoria = 'medicina_familiar')
UNION ALL
SELECT 2, 'Unidades de segundo o tercer nivel sin servicio de urgencias', count(*),
       coalesce(string_agg(DISTINCT u.tipo, ', '), ''), 'area_unidad del zip'
  FROM unidad u WHERE u.nivel >= 2 AND NOT EXISTS (SELECT 1 FROM servicio s WHERE s.unidad_medica_id = u.unidad_medica_id
                                                    AND s.categoria = 'urgencias')
UNION ALL
SELECT 2, 'Unidades de primer nivel con camas de hospitalización', count(*), coalesce(string_agg(DISTINCT u.tipo, ', '), ''),
       'area_unidad del zip'
  FROM unidad u WHERE u.nivel = 1 AND EXISTS (SELECT 1 FROM servicio s WHERE s.unidad_medica_id = u.unidad_medica_id
                                               AND s.categoria = 'hospitalizacion')
-- ---- 3 Laboratorio y gabinete
UNION ALL
SELECT 3, 'Parámetros de un estudio fuera de su sexo o edad (la cobertura los exime)', count(*),
       coalesce(min(estudio), ''), 'detalle_estudio del zip (quitarlos del estudio)'
  FROM renglon_fuera
UNION ALL
SELECT 3, 'Estudios de laboratorio sin ningún parámetro', count(*), coalesce(min(e.nombre), ''), 'detalle_estudio del zip'
  FROM v_estudio e WHERE e.tipo = 'laboratorio' AND NOT EXISTS (SELECT 1 FROM detalle_estudio d WHERE d.estudio_id = e.estudio_id)
UNION ALL
SELECT 3, 'Estudios realizados en un área distinta a la del catálogo (estudio.area_medica_id)', count(*), '',
       'decisión pendiente: estudio y área (Desarrollo/09_reunion_08_dic.md § 2.1)'
  FROM detalle_solicitud d JOIN estudio e USING (estudio_id) JOIN cita c ON c.cita_id = d.cita_id
  JOIN solicitud_estudio s ON s.folio = d.solicitud_estudio_folio
  JOIN area_unidad au ON au.area_unidad_id = c.area_unidad_id
 WHERE au.area_medica_id <> e.area_medica_id AND c.cita_id <> s.cita_id      -- en urgencias se hace en la misma urgencia
UNION ALL
SELECT 3, 'Citas de estudios programadas para una solicitud cancelada', count(DISTINCT c.cita_id), '',
       'regla por decidir: al cancelar una solicitud se cancelan sus citas'
  FROM detalle_solicitud d JOIN v_solicitud_estudio s ON s.folio = d.solicitud_estudio_folio
  JOIN cita c ON c.cita_id = d.cita_id WHERE s.estatus = 'cancelada' AND c.estatus = 'programada'
-- ---- 4 Clínica
UNION ALL
SELECT 4, 'Medicamentos sin regla de edad, frecuencia ni diagnóstico', count(*), coalesce(min(nombre), ''),
       'datos/reglas/medicamentos.csv (con el Cuadro Básico)'
  FROM medicamento_sin_regla
UNION ALL
SELECT 4, 'Medicamentos con varias sustancias en el nombre (« / »)', count(*), coalesce(min(nombre), ''),
       'decisión pendiente: sustancias activas en su propia columna'
  FROM medicamento WHERE nombre LIKE '% / %'
-- ---- 5 Reunión del 8 de diciembre
UNION ALL
SELECT 5, 'Citas fuera de la ventana de la reunión (enero de 2026 a febrero de 2027)', count(*),
       coalesce(min(c.fecha_hora)::date || ' a ' || max(c.fecha_hora)::date, ''),
       'generador: datos/generar_datos_inventados.py (INICIO, corte y HORIZONTE)'
  FROM cita c, param p WHERE c.fecha_hora::date < p.desde OR c.fecha_hora::date > p.hasta
UNION ALL
SELECT 5, 'Recetas con surtido después de 72 horas', count(*), '',
       'regla por decidir: ¿restricción o política de la aplicación?'
  FROM receta WHERE fecha_surtido > fecha_expedicion + INTERVAL '72 hours'
UNION ALL
SELECT 5, 'Escenarios de familia sin ningún asegurado (' || (SELECT count(*) FROM escenario) || ' pedidos)',
       count(*) FILTER (WHERE titulares = 0), coalesce(string_agg(escenario, ', ') FILTER (WHERE titulares = 0), ''),
       'generador: composición de las familias'
  FROM escenario
UNION ALL
SELECT 5, 'Nombres de estudio repetidos', count(*), coalesce(min(nombre), ''), 'estudio del zip'
  FROM (SELECT nombre FROM estudio GROUP BY nombre HAVING count(*) > 1) x;

SELECT seccion, pendiente, casos, CASE WHEN casos = 0 THEN 'ok' ELSE 'pendiente' END AS estado, ejemplo, donde
  FROM pendiente ORDER BY seccion, (casos = 0), pendiente;
SELECT seccion, count(*) FILTER (WHERE casos > 0) AS pendientes, count(*) FILTER (WHERE casos = 0) AS resueltos
  FROM pendiente GROUP BY seccion ORDER BY seccion;
