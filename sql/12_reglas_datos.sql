-- ARCHIVO GENERADO por datos/reglas.py a partir de datos/reglas/*.csv: no editar aquí.
-- Reglas clínicas y de negocio que usa public.fn_revisar_clinica() (13_revision.sql). Son vistas de
-- apoyo en public; no forman parte del modelo.

CREATE VIEW public.regla_areas AS
SELECT n, area::text AS area, edad_min::numeric AS edad_min, edad_max::numeric AS edad_max, sexo::text AS sexo
  FROM (VALUES
    (1, 'Medicina Interna', '16', '120', NULL),
    (2, 'Pediatría Médica', '0', '15', NULL),
    (3, 'Ginecología y Obstetricia', '12', '120', 'M')
  ) AS t (n, area, edad_min, edad_max, sexo);

CREATE VIEW public.regla_cp_estados AS
SELECT n, estado::text AS estado, cp_min::numeric AS cp_min, cp_max::numeric AS cp_max
  FROM (VALUES
    (1, 'Ciudad de México', '1', '16'),
    (2, 'Aguascalientes', '20', '20'),
    (3, 'Baja California', '21', '22'),
    (4, 'Baja California Sur', '23', '23'),
    (5, 'Campeche', '24', '24'),
    (6, 'Coahuila de Zaragoza', '25', '27'),
    (7, 'Colima', '28', '28'),
    (8, 'Chiapas', '29', '30'),
    (9, 'Chihuahua', '31', '33'),
    (10, 'Durango', '34', '35'),
    (11, 'Guanajuato', '36', '38'),
    (12, 'Guerrero', '39', '41'),
    (13, 'Hidalgo', '42', '43'),
    (14, 'Jalisco', '44', '49'),
    (15, 'Estado de México', '50', '57'),
    (16, 'Michoacán de Ocampo', '58', '61'),
    (17, 'Morelos', '62', '62'),
    (18, 'Nayarit', '63', '63'),
    (19, 'Nuevo León', '64', '67'),
    (20, 'Oaxaca', '68', '71'),
    (21, 'Puebla', '72', '75'),
    (22, 'Querétaro', '76', '76'),
    (23, 'Quintana Roo', '77', '77'),
    (24, 'San Luis Potosí', '78', '79'),
    (25, 'Sinaloa', '80', '82'),
    (26, 'Sonora', '83', '85'),
    (27, 'Tabasco', '86', '86'),
    (28, 'Tamaulipas', '87', '89'),
    (29, 'Tlaxcala', '90', '90'),
    (30, 'Veracruz de Ignacio de la Llave', '91', '96'),
    (31, 'Yucatán', '97', '97'),
    (32, 'Zacatecas', '98', '99')
  ) AS t (n, estado, cp_min, cp_max);

CREATE VIEW public.regla_crecimiento AS
SELECT n, sexo::text AS sexo, edad::numeric AS edad, talla_cm::numeric AS talla_cm
  FROM (VALUES
    (1, 'H', '0', '49.9'),
    (2, 'H', '1', '75.7'),
    (3, 'H', '2', '87.1'),
    (4, 'H', '5', '110.0'),
    (5, 'H', '10', '137.8'),
    (6, 'H', '12', '149.1'),
    (7, 'H', '15', '169.0'),
    (8, 'H', '18', '176.1'),
    (9, 'M', '0', '49.1'),
    (10, 'M', '1', '74.0'),
    (11, 'M', '2', '85.7'),
    (12, 'M', '5', '109.4'),
    (13, 'M', '10', '138.6'),
    (14, 'M', '12', '151.2'),
    (15, 'M', '15', '161.7'),
    (16, 'M', '18', '163.1')
  ) AS t (n, sexo, edad, talla_cm);

CREATE VIEW public.regla_diagnosticos_edad AS
SELECT n, clave::text AS clave, texto::text AS texto, edad_min::numeric AS edad_min, edad_max::numeric AS edad_max
  FROM (VALUES
    (1, NULL, 'artroplastia|prótesis articular', '40', '120'),
    (2, NULL, 'histerectom|mastectom', '25', '120'),
    (3, NULL, 'hemorroidectom|túnel carpiano|safenectom|\badulto\b', '18', '120'),
    (4, NULL, 'colecistectom|septoplast', '15', '120'),
    (5, 'A51', NULL, '15', '120'),
    (6, 'A53', NULL, '15', '120'),
    (7, 'A54', NULL, '15', '120'),
    (8, 'A56', NULL, '15', '120'),
    (9, 'A59', NULL, '15', '120'),
    (10, 'A60', NULL, '15', '120'),
    (11, 'A63', NULL, '15', '120'),
    (12, 'B02.2', NULL, '18', '120'),
    (13, 'D25', NULL, '18', '120'),
    (14, 'D68.6', NULL, '15', '120'),
    (15, 'E66', NULL, '6', '120'),
    (16, 'E88.8', NULL, '12', '120'),
    (17, 'F10', NULL, '15', '120'),
    (18, 'F15', NULL, '15', '120'),
    (19, 'F25', NULL, '15', '120'),
    (20, 'F31', NULL, '15', '120'),
    (21, 'F32', NULL, '12', '120'),
    (22, 'F33', NULL, '12', '120'),
    (23, 'F45', NULL, '12', '120'),
    (24, 'F50', NULL, '12', '120'),
    (25, 'G12.2', NULL, '25', '120'),
    (26, 'G35', NULL, '15', '120'),
    (27, 'G44.0', NULL, '18', '120'),
    (28, 'G45', NULL, '30', '120'),
    (29, 'G56', NULL, '18', '120'),
    (30, 'G57.1', NULL, '18', '120'),
    (31, 'G63.2', NULL, '25', '120'),
    (32, 'G81.9', NULL, '30', '120'),
    (33, 'H34', NULL, '30', '120'),
    (34, 'H35.0', NULL, '25', '120'),
    (35, 'H35.3', NULL, '55', '120'),
    (36, 'H35.8', NULL, '25', '120'),
    (37, 'H36', NULL, '25', '120'),
    (38, 'H81.0', NULL, '18', '120'),
    (39, 'H91.1', NULL, '55', '120'),
    (40, 'H91.9', NULL, '18', '120'),
    (41, 'J42', NULL, '30', '120'),
    (42, 'J43', NULL, '40', '120'),
    (43, 'J84.1', NULL, '45', '120'),
    (44, 'K00.6', NULL, '17', '120'),
    (45, 'K05.3', NULL, '18', '120'),
    (46, 'K25', NULL, '12', '120'),
    (47, 'K26', NULL, '12', '120'),
    (48, 'K57', NULL, '30', '120'),
    (49, 'K70', NULL, '30', '120'),
    (50, 'K80', NULL, '15', '120'),
    (51, 'K81', NULL, '15', '120'),
    (52, 'K83', NULL, '15', '120'),
    (53, 'K85', NULL, '15', '120'),
    (54, 'K86.1', NULL, '18', '120'),
    (55, 'N30.1', NULL, '18', '120'),
    (56, 'N39.3', NULL, '18', '120'),
    (57, 'N41', NULL, '18', '120'),
    (58, 'N64.4', NULL, '12', '50'),
    (59, 'N70', NULL, '15', '120'),
    (60, 'N71', NULL, '15', '120'),
    (61, 'N72', NULL, '15', '120'),
    (62, 'N73', NULL, '15', '120'),
    (63, 'N76', NULL, '12', '120'),
    (64, 'N80', NULL, '15', '50'),
    (65, 'N83', NULL, '12', '50'),
    (66, 'N95', NULL, '45', '65'),
    (67, 'N97', NULL, '18', '45'),
    (68, 'R56.0', NULL, '0', '6'),
    (69, 'R73.0', NULL, '12', '120'),
    (70, 'Z02.1', NULL, '18', '120'),
    (71, 'Z13.1', NULL, '18', '120'),
    (72, 'Z13.6', NULL, '18', '120'),
    (73, 'Z27.8', NULL, '0', '9'),
    (74, 'Z95.1', NULL, '30', '120')
  ) AS t (n, clave, texto, edad_min, edad_max);

CREATE VIEW public.regla_estudios AS
SELECT n, estudio::text AS estudio, sexo::text AS sexo, edad_min::numeric AS edad_min, edad_max::numeric AS edad_max
  FROM (VALUES
    (1, 'Antígeno Prostático Específico (APE Total y Libre)', 'H', '40', '120'),
    (2, 'Citología Cervical (Papanicolaou)', 'M', '21', '120'),
    (3, 'Mastografía Bilateral', 'M', '40', '120'),
    (4, 'Ultrasonido Mamario Bilateral', 'M', '15', '120'),
    (5, 'Ultrasonido Pélvico / Ginecológico', 'M', '12', '120'),
    (6, 'Fracción Beta de Gonadotropina Coriónica Humana (Beta-hCG)', NULL, '12', '120'),
    (7, 'Prueba Inmunológica de Embarazo en Orina (PIE)', 'M', '12', '55'),
    (8, 'Perfil Prenatal Básico IMSS', 'M', '15', '45'),
    (9, 'Ultrasonido Obstétrico', 'M', '15', '45'),
    (10, 'Densitometría Ósea (Columna Lumbar y Cadera DEXA)', NULL, '45', '120'),
    (11, 'Prolactina Sérica', NULL, '12', '120'),
    (12, 'Curva de Tolerancia a la Glucosa Oral (CTGO 75 g)', NULL, '12', '120'),
    (13, 'Prueba de Esfuerzo en Banda sin Fin (Ergometría)', NULL, '18', '120'),
    (14, 'Espirometría Basal y Postbroncodilatador', NULL, '6', '120'),
    (15, 'Insulina Basal e Índice HOMA-IR', NULL, '12', '120')
  ) AS t (n, estudio, sexo, edad_min, edad_max);

CREATE VIEW public.regla_excluyentes AS
SELECT n, clave_a::text AS clave_a, clave_b::text AS clave_b
  FROM (VALUES
    (1, 'E10', 'E11'),
    (2, 'E03', 'E05'),
    (3, 'K35', 'K35')
  ) AS t (n, clave_a, clave_b);

CREATE VIEW public.regla_gravedad AS
SELECT n, regla::text AS regla, patron::text AS patron
  FROM (VALUES
    (1, 'causa_muerte', '^(A41|C|E10\.1|G00|I21|I50|I6[13]|J18|J96|K35\.2|N17|N18\.[45]|R57)'),
    (2, 'ambulatorio', '^(Z0|Z1|Z2|Z34|Z48|Z98|K0[0-5]|B07|B35|J00|L70|H52|R51)'),
    (3, 'sin_incapacidad', '^Z(0|1|2|7)')
  ) AS t (n, regla, patron);

CREATE VIEW public.regla_imc_menores AS
SELECT n, sexo::text AS sexo, edad::numeric AS edad, imc_menos1de::numeric AS imc_menos1de, imc_mediana::numeric AS imc_mediana, imc_mas1de::numeric AS imc_mas1de, imc_mas2de::numeric AS imc_mas2de, imc_mas3de::numeric AS imc_mas3de
  FROM (VALUES
    (1, 'H', '5', '14.1', '15.3', '16.6', '18.3', '20.2'),
    (2, 'H', '6', '14.1', '15.3', '16.8', '18.5', '20.7'),
    (3, 'H', '7', '14.2', '15.5', '17.0', '19.0', '21.6'),
    (4, 'H', '8', '14.4', '15.7', '17.4', '19.7', '22.8'),
    (5, 'H', '9', '14.6', '16.0', '17.9', '20.5', '24.3'),
    (6, 'H', '10', '14.9', '16.4', '18.5', '21.4', '26.1'),
    (7, 'H', '11', '15.3', '16.9', '19.2', '22.5', '28.0'),
    (8, 'H', '12', '15.8', '17.5', '19.9', '23.6', '30.0'),
    (9, 'H', '13', '16.4', '18.2', '20.8', '24.8', '31.7'),
    (10, 'H', '14', '17.0', '19.0', '21.8', '25.9', '33.1'),
    (11, 'H', '15', '17.6', '19.8', '22.7', '27.0', '34.1'),
    (12, 'H', '16', '18.2', '20.5', '23.5', '27.9', '34.8'),
    (13, 'H', '17', '18.8', '21.1', '24.3', '28.6', '35.2'),
    (14, 'H', '18', '19.2', '21.7', '24.9', '29.2', '35.4'),
    (15, 'H', '19', '19.6', '22.2', '25.4', '29.7', '35.5'),
    (16, 'M', '5', '13.9', '15.2', '16.9', '18.9', '21.3'),
    (17, 'M', '6', '13.9', '15.3', '17.0', '19.2', '22.1'),
    (18, 'M', '7', '13.9', '15.4', '17.3', '19.8', '23.3'),
    (19, 'M', '8', '14.1', '15.7', '17.7', '20.6', '24.8'),
    (20, 'M', '9', '14.4', '16.1', '18.3', '21.5', '26.5'),
    (21, 'M', '10', '14.8', '16.6', '19.0', '22.6', '28.4'),
    (22, 'M', '11', '15.3', '17.2', '19.9', '23.7', '30.2'),
    (23, 'M', '12', '16.0', '18.0', '20.8', '25.0', '31.9'),
    (24, 'M', '13', '16.6', '18.8', '21.8', '26.2', '33.4'),
    (25, 'M', '14', '17.2', '19.6', '22.7', '27.3', '34.7'),
    (26, 'M', '15', '17.8', '20.2', '23.5', '28.2', '35.5'),
    (27, 'M', '16', '18.2', '20.7', '24.1', '28.9', '36.1'),
    (28, 'M', '17', '18.4', '21.0', '24.5', '29.3', '36.3'),
    (29, 'M', '18', '18.6', '21.3', '24.8', '29.5', '36.3'),
    (30, 'M', '19', '18.7', '21.4', '25.0', '29.7', '36.2')
  ) AS t (n, sexo, edad, imc_menos1de, imc_mediana, imc_mas1de, imc_mas2de, imc_mas3de);

CREATE VIEW public.regla_medicamentos AS
SELECT n, patron::text AS patron, presentacion::text AS presentacion, edad_min::numeric AS edad_min, frecuencias::text AS frecuencias, requiere_dx::text AS requiere_dx, familia::text AS familia
  FROM (VALUES
    (1, 'ibuprofeno|naproxeno|diclofenaco|ketorolaco|indometacina|celecoxib', NULL, NULL, NULL, NULL, 'AINE'),
    (2, 'metotrexato', NULL, NULL, 'cada 7 días', NULL, NULL),
    (3, 'azitromicina', NULL, NULL, 'cada 24 horas', NULL, NULL),
    (4, 'levotiroxina', NULL, NULL, 'en ayunas;cada 24 horas', NULL, NULL),
    (5, 'floxacino', 'tableta|cápsula|comprimido|gragea|inyectable', '18', NULL, NULL, NULL),
    (6, 'tramadol', NULL, '12', NULL, NULL, NULL),
    (7, 'doxiciclina', NULL, '8', NULL, NULL, NULL),
    (8, 'acetilsalicílico', NULL, '12', NULL, NULL, NULL),
    (9, 'insulina', NULL, NULL, NULL, '^(E1[0-4]|O24)', NULL),
    (10, '.', 'tableta|cápsula|comprimido|gragea', '6', NULL, NULL, NULL)
  ) AS t (n, patron, presentacion, edad_min, frecuencias, requiere_dx, familia);

CREATE VIEW public.regla_metodos AS
SELECT n, estudio::text AS estudio, metodo::text AS metodo, fuente::text AS fuente
  FROM (VALUES
    (1, 'Biometría Hemática Completa (BHC)', 'Citometría de flujo e impedancia (analizador hematológico)', NULL),
    (2, 'Velocidad de Sedimentación Globular (VSG)', 'Método de Westergren', NULL),
    (3, 'Recuento de Reticulocitos', 'Citometría de flujo con fluorescencia', NULL),
    (4, 'Grupo Sanguíneo y Factor Rh', 'Hemaglutinación en columna (gel)', NULL),
    (5, 'Tiempos de Coagulación (TP, TTPa e INR)', 'Coagulometría (detección óptica del coágulo)', NULL),
    (6, 'Dímero D Cuantitativo', 'Inmunoturbidimetría', NULL),
    (7, 'Fibrinógeno Plasmático', 'Coagulometría (método de Clauss)', NULL),
    (8, 'Glucosa Sérica en Ayunas', 'Fotometría enzimática (glucosa oxidasa)', NULL),
    (9, 'Química Sanguínea de 3 Elementos', 'Fotometría enzimática automatizada', NULL),
    (10, 'Química Sanguínea de 6 Elementos', 'Fotometría enzimática automatizada', NULL),
    (11, 'Hemoglobina Glucosilada (HbA1c)', 'Cromatografía de intercambio iónico (HPLC)', 'https://reposipot.imss.gob.mx/OOAD/TABASCO/1ER%20TRIMESTRE%202025/SEIT252804170010_050GYR015T04025-001-00_VERSION%20PUBLICA.pdf'),
    (12, 'Curva de Tolerancia a la Glucosa Oral (CTGO 75 g)', 'Fotometría enzimática (glucosa oxidasa)', NULL),
    (13, 'Perfil de Lípidos Completo', 'Fotometría enzimática colorimétrica', NULL),
    (14, 'Pruebas de Función Hepática (PFH)', 'Fotometría enzimática automatizada', NULL),
    (15, 'Electrolitos Séricos', 'Potenciometría con electrodo ion selectivo (ISE)', NULL),
    (16, 'Pruebas de Función Renal', 'Fotometría (Jaffé cinético y ureasa)', NULL),
    (17, 'Enzimas Pancreáticas (Amilasa y Lipasa)', 'Fotometría enzimática', NULL),
    (18, 'Perfil de Hierro Completo', 'Fotometría colorimétrica e inmunoturbidimetría', NULL),
    (19, 'Proteínas Totales y Relación Albúmina/Globulina', 'Fotometría (biuret y verde de bromocresol)', NULL),
    (20, 'Perfil de Enzimas Cardíacas y Biomarcadores', 'Inmunoensayo por quimioluminiscencia', NULL),
    (21, 'Gasometría Arterial', 'Electroquímica (electrodos de pH, pO2 y pCO2)', NULL),
    (22, 'Perfil Tiroideo Completo', 'Inmunoensayo por quimioluminiscencia', 'https://reposipot.imss.gob.mx/OOAD/GUERRERO-CAE/CONTRATOS_TESTADOS_2024/PRIMER_TRISMESTRE_2024/S4M0008.pdf#page=29'),
    (23, 'Fracción Beta de Gonadotropina Coriónica Humana (Beta-hCG)', 'Inmunoensayo por quimioluminiscencia', NULL),
    (24, 'Prolactina Sérica', 'Inmunoensayo por quimioluminiscencia', NULL),
    (25, 'Cortisol Sérico Matutino', 'Inmunoensayo por quimioluminiscencia', NULL),
    (26, 'Insulina Basal e Índice HOMA-IR', 'Inmunoensayo por quimioluminiscencia', NULL),
    (27, 'Examen General de Orina (EGO)', 'Fotometría de reflexión (tira reactiva) y microscopía del sedimento', 'https://reposipot.imss.gob.mx/OOAD/TABASCO/1ER%20TRIMESTRE%202025/SEIT252804170010_050GYR015T04025-001-00_VERSION%20PUBLICA.pdf'),
    (28, 'Microalbuminuria y Relación Albúmina/Creatinina en Orina', 'Inmunoturbidimetría', NULL),
    (29, 'Depuración de Creatinina en Orina de 24 Horas', 'Fotometría (Jaffé cinético)', NULL),
    (30, 'Coproparasitoscópico Seriado (3 Muestras)', 'Microscopía directa y de concentración (Faust)', NULL),
    (31, 'Coprológico General y Sangre Oculta en Heces', 'Microscopía e inmunocromatografía (sangre oculta)', NULL),
    (32, 'Reacciones Febriles', 'Aglutinación en placa', NULL),
    (33, 'VDRL (Serología para Sífilis)', 'Floculación en lámina (VDRL)', NULL),
    (34, 'Serología para VIH 1 y 2 (Tamizaje)', 'Inmunoensayo por quimioluminiscencia', NULL),
    (35, 'Panel Viral de Hepatitis (VHB y VHC)', 'Inmunoensayo por quimioluminiscencia', 'https://reposipot.imss.gob.mx/OOAD/GUERRERO-CAE/CONTRATOS_TESTADOS_2024/PRIMER_TRISMESTRE_2024/S4M0008.pdf#page=29'),
    (36, 'Perfil Reumático e Inflamatorio (PCR, FR, ASLO)', 'Inmunoturbidimetría', NULL),
    (37, 'Antígeno Prostático Específico (APE Total y Libre)', 'Inmunoensayo por quimioluminiscencia', 'https://reposipot.imss.gob.mx/OOAD/GUERRERO-CAE/CONTRATOS_TESTADOS_2024/PRIMER_TRISMESTRE_2024/S4M0008.pdf#page=29'),
    (38, 'Prueba Inmunológica de Embarazo en Orina (PIE)', 'Inmunocromatografía', NULL),
    (39, 'Perfil Prenatal Básico IMSS', 'Citometría, fotometría, aglutinación y tira reactiva', 'https://reposipot.imss.gob.mx/OOAD/TABASCO/1ER%20TRIMESTRE%202025/SEIT252804170010_050GYR015T04025-001-00_VERSION%20PUBLICA.pdf'),
    (40, 'Urocultivo con Antibiograma', 'Cultivo, identificación y antibiograma automatizado', 'https://reposipot.imss.gob.mx/OOAD/TABASCO/1ER%20TRIMESTRE%202025/SEIT252804170010_050GYR015T04025-001-00_VERSION%20PUBLICA.pdf'),
    (41, 'Cultivo de Exudado Faríngeo con Antibiograma', 'Cultivo, identificación y antibiograma automatizado', 'https://reposipot.imss.gob.mx/OOAD/TABASCO/1ER%20TRIMESTRE%202025/SEIT252804170010_050GYR015T04025-001-00_VERSION%20PUBLICA.pdf'),
    (42, 'Coprocultivo con Antibiograma', 'Cultivo, identificación y antibiograma automatizado', 'https://reposipot.imss.gob.mx/OOAD/TABASCO/1ER%20TRIMESTRE%202025/SEIT252804170010_050GYR015T04025-001-00_VERSION%20PUBLICA.pdf'),
    (43, 'Baciloscopía en Expectoración (BAAR Seriada)', 'Tinción de Ziehl-Neelsen y microscopía', 'https://imss.gob.mx/sites/all/statics/pdf/marconormativo/NormasOficiales/4350.pdf#page=4'),
    (44, 'Citología Cervical (Papanicolaou)', 'Tinción de Papanicolaou y microscopía', 'https://revistamedica.imss.gob.mx/index.php/revista_medica/article/view/4343')
  ) AS t (n, estudio, metodo, fuente);

CREATE VIEW public.regla_modalidad_registro AS
SELECT n, modalidad::text AS modalidad, registro::text AS registro
  FROM (VALUES
    (1, '10', '10'),
    (2, '13', '13'),
    (3, '14', '14'),
    (4, '17', '17'),
    (5, '30', '30'),
    (6, '32', '32'),
    (7, '33', '33'),
    (8, '35', '35'),
    (9, '36', '36'),
    (10, '38', '38'),
    (11, '40', '33'),
    (12, '42', '42'),
    (13, '43', '43'),
    (14, '44', '44'),
    (15, 'PE', '33')
  ) AS t (n, modalidad, registro);

CREATE VIEW public.regla_obesidad AS
SELECT n, grado::text AS grado, imc_min::numeric AS imc_min, imc_max::numeric AS imc_max, peso::numeric AS peso
  FROM (VALUES
    (1, 'I', '30.7', '33.5', '55'),
    (2, 'II', '35.7', '38.5', '20'),
    (3, 'III', '40.7', '43', '10'),
    (4, NULL, '27', '31', '15')
  ) AS t (n, grado, imc_min, imc_max, peso);

CREATE VIEW public.regla_padecimientos AS
SELECT n, padecimiento::text AS padecimiento, claves::text AS claves, edad_min::numeric AS edad_min, inicio_min::numeric AS inicio_min, inicio_max::numeric AS inicio_max, p_menor_15::numeric AS p_menor_15, p_15_39::numeric AS p_15_39, p_40_59::numeric AS p_40_59, p_60_mas::numeric AS p_60_mas, sexo::text AS sexo
  FROM (VALUES
    (1, 'Diabetes mellitus tipo 2', 'E11', '25', '35', '65', '0', '0.03', '0.16', '0.27', NULL),
    (2, 'Hipertensión arterial sistémica', 'I10;I11', '25', '35', '65', '0', '0.05', '0.22', '0.42', NULL),
    (3, 'Dislipidemia', 'E78', '20', '30', '60', '0', '0.06', '0.18', '0.22', NULL),
    (4, 'Obesidad', 'E66', '6', '8', '45', '0.08', '0.18', '0.24', '0.18', NULL),
    (5, 'Diabetes mellitus tipo 1', 'E10', '1', '3', '20', '0.002', '0.003', '0.002', '0.001', NULL),
    (6, 'Asma', 'J45', '3', '3', '30', '0.06', '0.04', '0.03', '0.03', NULL),
    (7, 'Enfermedad pulmonar obstructiva crónica', 'J44', '45', '50', '75', '0', '0', '0.02', '0.07', NULL),
    (8, 'Hipotiroidismo', 'E03', '15', '20', '60', '0', '0.02', '0.05', '0.06', 'M'),
    (9, 'Enfermedad renal crónica', 'N18', '30', '45', '75', '0', '0.003', '0.02', '0.07', NULL),
    (10, 'Artritis reumatoide', 'M05;M06', '20', '30', '60', '0', '0.005', '0.015', '0.02', NULL),
    (11, 'Osteoartrosis', 'M15;M16;M17', '40', '45', '75', '0', '0', '0.07', '0.2', NULL),
    (12, 'Cardiopatía isquémica', 'I20;I25', '40', '45', '80', '0', '0', '0.02', '0.07', NULL),
    (13, 'Insuficiencia cardíaca', 'I50', '50', '55', '85', '0', '0', '0.005', '0.04', NULL),
    (14, 'Epilepsia', 'G40', '1', '2', '30', '0.008', '0.008', '0.008', '0.008', NULL),
    (15, 'Trastorno depresivo', 'F32;F33', '15', '18', '60', '0', '0.04', '0.05', '0.05', NULL),
    (16, 'Trastorno de ansiedad', 'F41', '15', '18', '50', '0', '0.04', '0.04', '0.03', NULL),
    (17, 'Hiperplasia prostática benigna', 'N40', '50', '50', '80', '0', '0', '0.06', '0.25', 'H'),
    (18, 'Insuficiencia venosa periférica', 'I83;I87', '30', '35', '70', '0', '0.02', '0.07', '0.12', NULL),
    (19, 'Enfermedad por reflujo gastroesofágico', 'K21', '15', '20', '60', '0', '0.04', '0.07', '0.08', NULL),
    (20, 'Migraña', 'G43', '12', '14', '40', '0', '0.06', '0.04', '0.02', NULL),
    (21, 'Hipertiroidismo', 'E05', '18', '20', '50', '0', '0.005', '0.005', '0.004', NULL),
    (22, 'Gota', 'M10', '30', '35', '70', '0', '0.002', '0.015', '0.03', 'H'),
    (23, 'Psoriasis', 'L40', '10', '15', '50', '0.002', '0.01', '0.012', '0.012', NULL),
    (24, 'Fibrilación auricular', 'I48', '50', '60', '85', '0', '0', '0.004', '0.03', NULL),
    (25, 'Cirrosis hepática', 'K74', '35', '45', '70', '0', '0', '0.006', '0.01', NULL)
  ) AS t (n, padecimiento, claves, edad_min, inicio_min, inicio_max, p_menor_15, p_15_39, p_40_59, p_60_mas, sexo);

CREATE VIEW public.regla_parametros AS
SELECT n, nombre::text AS nombre, valor::numeric AS valor
  FROM (VALUES
    (1, 'intervalo_hermanos_dias', '270'),
    (2, 'talla_adulto_max_cambio_m', '0.05'),
    (3, 'continuacion_semanas_minimas', '52'),
    (4, 'continuacion_anios', '5')
  ) AS t (n, nombre, valor);

CREATE VIEW public.regla_puestos AS
SELECT n, modalidad::text AS modalidad, actividad::text AS actividad, puesto::text AS puesto
  FROM (VALUES
    (1, '32', NULL, 'Estudiante'),
    (2, 'PE', NULL, 'Pensionado'),
    (3, '33', NULL, NULL),
    (4, '40', NULL, NULL),
    (5, NULL, NULL, 'Auxiliar administrativo'),
    (6, NULL, NULL, 'Contador'),
    (7, NULL, NULL, 'Auxiliar contable'),
    (8, NULL, NULL, 'Chofer'),
    (9, NULL, NULL, 'Recepcionista'),
    (10, NULL, NULL, 'Intendente'),
    (11, NULL, NULL, 'Velador'),
    (12, NULL, NULL, 'Secretaria'),
    (13, NULL, NULL, 'Asistente de dirección'),
    (14, NULL, NULL, 'Archivista'),
    (15, NULL, NULL, 'Capturista de datos'),
    (16, NULL, NULL, 'Analista'),
    (17, NULL, NULL, 'Supervisor'),
    (18, NULL, NULL, 'Almacenista'),
    (19, NULL, NULL, 'Encargado de almacén'),
    (20, NULL, NULL, 'Gerente de recursos humanos'),
    (21, NULL, NULL, 'Reclutador'),
    (22, NULL, NULL, 'Capacitador'),
    (23, NULL, NULL, 'Abogado'),
    (24, NULL, NULL, 'Auditor'),
    (25, NULL, NULL, 'Comprador'),
    (26, NULL, NULL, 'Gestor de cobranza'),
    (27, NULL, NULL, 'Mensajero'),
    (28, NULL, NULL, 'Programador'),
    (29, NULL, NULL, 'Soporte técnico'),
    (30, NULL, NULL, 'Técnico de mantenimiento'),
    (31, NULL, NULL, 'Electricista'),
    (32, NULL, NULL, 'Ayudante general'),
    (33, NULL, NULL, 'Jefe de turno'),
    (34, NULL, '0', 'Jornalero agrícola'),
    (35, NULL, '0', 'Ordeñador'),
    (36, NULL, '0', 'Avicultor'),
    (37, NULL, '0', 'Agrónomo'),
    (38, NULL, '0', 'Pescador'),
    (39, NULL, '0', 'Operador de maquinaria agrícola'),
    (40, NULL, '0', 'Empacador'),
    (41, NULL, '1', 'Operador de planta'),
    (42, NULL, '1', 'Soldador'),
    (43, NULL, '1', 'Operador de maquinaria'),
    (44, NULL, '1', 'Operador de grúa'),
    (45, NULL, '1', 'Ingeniero de procesos'),
    (46, NULL, '1', 'Laboratorista industrial'),
    (47, NULL, '1', 'Topógrafo'),
    (48, NULL, '2', 'Operador de producción'),
    (49, NULL, '2', 'Empacador'),
    (50, NULL, '2', 'Inspector de calidad'),
    (51, NULL, '2', 'Jefe de producción'),
    (52, NULL, '2', 'Operador de maquinaria'),
    (53, NULL, '2', 'Montacarguista'),
    (54, NULL, '20', 'Panadero'),
    (55, NULL, '20', 'Carnicero'),
    (56, NULL, '23', 'Costurera'),
    (57, NULL, '23', 'Cortador'),
    (58, NULL, '26', 'Carpintero'),
    (59, NULL, '26', 'Pintor'),
    (60, NULL, '28', 'Diseñador gráfico'),
    (61, NULL, '3', 'Operador de producción'),
    (62, NULL, '3', 'Empacador'),
    (63, NULL, '3', 'Inspector de calidad'),
    (64, NULL, '3', 'Jefe de producción'),
    (65, NULL, '3', 'Operador de maquinaria'),
    (66, NULL, '3', 'Montacarguista'),
    (67, NULL, '3', 'Operador de montacargas'),
    (68, NULL, '3', 'Ingeniero de procesos'),
    (69, NULL, '3', 'Ingeniero de calidad'),
    (70, NULL, '30', 'Químico de laboratorio'),
    (71, NULL, '30', 'Laboratorista industrial'),
    (72, NULL, '35', 'Soldador'),
    (73, NULL, '35', 'Tornero'),
    (74, NULL, '35', 'Fresador'),
    (75, NULL, '36', 'Soldador'),
    (76, NULL, '36', 'Tornero'),
    (77, NULL, '36', 'Técnico electrónico'),
    (78, NULL, '38', 'Soldador'),
    (79, NULL, '38', 'Técnico electrónico'),
    (80, NULL, '4', 'Albañil'),
    (81, NULL, '4', 'Plomero'),
    (82, NULL, '4', 'Pintor'),
    (83, NULL, '4', 'Carpintero'),
    (84, NULL, '4', 'Supervisor de obra'),
    (85, NULL, '4', 'Arquitecto'),
    (86, NULL, '4', 'Ingeniero civil'),
    (87, NULL, '4', 'Topógrafo'),
    (88, NULL, '4', 'Operador de grúa'),
    (89, NULL, '4', 'Soldador'),
    (90, NULL, '5', 'Operador de planta'),
    (91, NULL, '5', 'Técnico electrónico'),
    (92, NULL, '5', 'Ingeniero de procesos'),
    (93, NULL, '5', 'Instalador de redes'),
    (94, NULL, '5', 'Técnico en refrigeración'),
    (95, NULL, '6', 'Vendedor'),
    (96, NULL, '6', 'Cajero'),
    (97, NULL, '6', 'Ejecutivo de ventas'),
    (98, NULL, '6', 'Gerente de tienda'),
    (99, NULL, '6', 'Promotor'),
    (100, NULL, '6', 'Despachador'),
    (101, NULL, '6', 'Repartidor'),
    (102, NULL, '6', 'Empacador'),
    (103, NULL, '6', 'Estibador'),
    (104, NULL, '64', 'Dependiente de farmacia'),
    (105, NULL, '64', 'Farmacéutico'),
    (106, NULL, '7', 'Operador de transporte'),
    (107, NULL, '7', 'Coordinador de logística'),
    (108, NULL, '7', 'Repartidor'),
    (109, NULL, '7', 'Estibador'),
    (110, NULL, '7', 'Mecánico automotriz'),
    (111, NULL, '7', 'Despachador'),
    (112, NULL, '7', 'Montacarguista'),
    (113, NULL, '7', 'Operador de grúa'),
    (114, NULL, '83', 'Asesor inmobiliario'),
    (115, NULL, '83', 'Ejecutivo de ventas'),
    (116, NULL, '83', 'Arquitecto'),
    (117, NULL, '841', 'Asesor financiero'),
    (118, NULL, '841', 'Agente de call center'),
    (119, NULL, '841', 'Diseñador gráfico'),
    (120, NULL, '841', 'Instalador de redes'),
    (121, NULL, '842', 'Jardinero'),
    (122, NULL, '842', 'Técnico en refrigeración'),
    (123, NULL, '842', 'Instalador de redes'),
    (124, NULL, '842', 'Agente de call center'),
    (125, NULL, '845', 'Guardia de seguridad'),
    (126, NULL, '87', 'Recamarista'),
    (127, NULL, '87', 'Camarista'),
    (128, NULL, '87', 'Botones'),
    (129, NULL, '87', 'Hostess'),
    (130, NULL, '87', 'Barista'),
    (131, NULL, '87', 'Cocinero'),
    (132, NULL, '87', 'Mesero'),
    (133, NULL, '87', 'Lavaplatos'),
    (134, NULL, '921', 'Docente'),
    (135, NULL, '921', 'Educadora'),
    (136, NULL, '921', 'Profesor de educación física'),
    (137, NULL, '921', 'Bibliotecario'),
    (138, NULL, '921', 'Psicólogo'),
    (139, NULL, '921', 'Trabajador social'),
    (140, NULL, '922', 'Enfermero'),
    (141, NULL, '922', 'Auxiliar de enfermería'),
    (142, NULL, '922', 'Químico de laboratorio'),
    (143, NULL, '922', 'Nutriólogo'),
    (144, NULL, '922', 'Farmacéutico'),
    (145, NULL, '922', 'Psicólogo'),
    (146, NULL, '922', 'Trabajador social')
  ) AS t (n, modalidad, actividad, puesto);

CREATE VIEW public.regla_registros AS
SELECT n, registro::text AS registro, grupo::text AS grupo, razon_social::text AS razon_social, rfc::text AS rfc
  FROM (VALUES
    (1, '32', 'Institución educativa pública (seguro facultativo de sus estudiantes)', '^(Universidad|Benemérita Universidad|Instituto Politécnico Nacional|Tecnológico Nacional de México|Colegio de Bachilleres)', NULL),
    (2, '33', 'Instituto Mexicano del Seguro Social (pensionados, Seguro de Salud para la Familia y continuación voluntaria)', NULL, 'IMS421231I45'),
    (3, '38', 'Administración pública federal, estatal o municipal', '^(Secretaría|Gobierno|H\. Ayuntamiento|Ayuntamiento|Municipio)', NULL)
  ) AS t (n, registro, grupo, razon_social, rfc);

CREATE VIEW public.regla_resultados AS
SELECT n, parametro::text AS parametro, regla::text AS regla, patron::text AS patron, marcador::text AS marcador
  FROM (VALUES
    (1, 'Grupo Sanguíneo ABO', 'grupo_sanguineo', NULL, NULL),
    (2, 'Factor Rh (Antígeno D)', 'factor_rh', NULL, NULL),
    (3, 'Prueba Inmunológica de Embarazo en Orina', 'embarazo', '^(Z32\.1|Z3[345]|O)', NULL),
    (4, 'Fracción Beta-hCG Cuantitativa', 'embarazo_hcg', '^(Z32\.1|Z3[345]|O)', '^C62')
  ) AS t (n, parametro, regla, patron, marcador);

CREATE VIEW public.regla_signos_vitales AS
SELECT n, edad_min::numeric AS edad_min, edad_max::numeric AS edad_max, sistolica_min::numeric AS sistolica_min, sistolica_max::numeric AS sistolica_max, diastolica_min::numeric AS diastolica_min, diastolica_max::numeric AS diastolica_max, fc_min::numeric AS fc_min, fc_max::numeric AS fc_max, fr_min::numeric AS fr_min, fr_max::numeric AS fr_max
  FROM (VALUES
    (1, '0', '0', '72', '104', '37', '56', '100', '190', '30', '53'),
    (2, '1', '2', '86', '106', '42', '63', '98', '140', '22', '37'),
    (3, '3', '5', '89', '112', '46', '72', '80', '120', '20', '28'),
    (4, '6', '9', '97', '115', '57', '76', '75', '118', '18', '25'),
    (5, '10', '11', '102', '120', '61', '80', '75', '118', '18', '25'),
    (6, '12', '17', '110', '119', '64', '79', '60', '100', '12', '20')
  ) AS t (n, edad_min, edad_max, sistolica_min, sistolica_max, diastolica_min, diastolica_max, fc_min, fc_max, fr_min, fr_max);

CREATE VIEW public.regla_textos AS
SELECT n, texto::text AS texto, edad_max::numeric AS edad_max, requiere_dx::text AS requiere_dx
  FROM (VALUES
    (1, 'Lactancia materna|Ablactación', '1', NULL),
    (2, 'Estimulación temprana', '5', NULL),
    (3, 'DiabetIMSS|glucosa capilar|diabético|Revisión diaria de los pies', NULL, '^(E1[0-4]|O24|R73)'),
    (4, 'presión arterial en casa', NULL, '^(I1[0-5]|O1)')
  ) AS t (n, texto, edad_max, requiere_dx);

CREATE VIEW public.regla_triage_colores AS
SELECT n, color::text AS color, signo::text AS signo, minimo::numeric AS minimo, maximo::numeric AS maximo
  FROM (VALUES
    (1, 'rojo', 'glasgow', '3', '8'),
    (2, 'rojo', 'saturacion', '75', '85'),
    (3, 'rojo', 'frecuencia_cardiaca', '30', '39'),
    (4, 'rojo', 'frecuencia_cardiaca', '141', '170'),
    (5, 'rojo', 'presion_sistolica', '60', '79'),
    (6, 'rojo', 'presion_sistolica', '220', '240'),
    (7, 'rojo', 'temperatura', '33.5', '34.9'),
    (8, 'rojo', 'temperatura', '41.0', '41.8'),
    (9, 'rojo', 'glucosa', '30', '49'),
    (10, 'rojo', 'glucosa', '450', '600'),
    (11, 'naranja', 'glasgow', '9', '12'),
    (12, 'naranja', 'saturacion', '86', '90'),
    (13, 'naranja', 'frecuencia_cardiaca', '40', '50'),
    (14, 'naranja', 'frecuencia_cardiaca', '121', '140'),
    (15, 'naranja', 'presion_sistolica', '80', '89'),
    (16, 'naranja', 'presion_sistolica', '180', '219'),
    (17, 'naranja', 'temperatura', '35.0', '35.4'),
    (18, 'naranja', 'temperatura', '39.6', '40.9'),
    (19, 'naranja', 'glucosa', '50', '69'),
    (20, 'naranja', 'glucosa', '350', '449'),
    (21, 'amarillo', 'glasgow', '13', '15'),
    (22, 'amarillo', 'saturacion', '91', '94'),
    (23, 'amarillo', 'frecuencia_cardiaca', '51', '59'),
    (24, 'amarillo', 'frecuencia_cardiaca', '101', '120'),
    (25, 'amarillo', 'presion_sistolica', '90', '99'),
    (26, 'amarillo', 'presion_sistolica', '160', '179'),
    (27, 'amarillo', 'temperatura', '38.5', '39.5'),
    (28, 'amarillo', 'glucosa', '250', '349'),
    (29, 'verde', 'glasgow', '15', '15'),
    (30, 'verde', 'saturacion', '95', '100'),
    (31, 'verde', 'frecuencia_cardiaca', '60', '100'),
    (32, 'verde', 'presion_sistolica', '100', '159'),
    (33, 'verde', 'temperatura', '37.6', '38.4'),
    (34, 'verde', 'glucosa', '140', '249'),
    (35, 'azul', 'glasgow', '15', '15'),
    (36, 'azul', 'saturacion', '96', '100'),
    (37, 'azul', 'frecuencia_cardiaca', '60', '95'),
    (38, 'azul', 'presion_sistolica', '100', '139'),
    (39, 'azul', 'temperatura', '36.0', '37.5'),
    (40, 'azul', 'glucosa', '70', '139')
  ) AS t (n, color, signo, minimo, maximo);

CREATE VIEW public.regla_triage_gravedad AS
SELECT n, gravedad::text AS gravedad, rojo::numeric AS rojo, naranja::numeric AS naranja, amarillo::numeric AS amarillo, verde::numeric AS verde, azul::numeric AS azul
  FROM (VALUES
    (1, 'Grave', '15', '35', '40', '10', '0'),
    (2, 'Moderada', '2', '4', '49', '31', '14'),
    (3, 'Leve', '0', '2', '28', '50', '20')
  ) AS t (n, gravedad, rojo, naranja, amarillo, verde, azul);
