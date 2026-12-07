-- ARCHIVO GENERADO por datos/reglas.py a partir de datos/reglas/*.csv: no editar aquí.
-- Reglas clínicas y de negocio que usa public.fn_revisar_clinica() (13_revision.sql). Son vistas de
-- apoyo en public; no forman parte del modelo.

CREATE VIEW public.regla_alergias AS
SELECT n, alergia::text AS alergia, patron::text AS patron
  FROM (VALUES
    (1, 'Penicilina', 'amoxicilina|ampicilina|penicilina|dicloxacilina'),
    (2, 'Cefalosporinas', '^cef'),
    (3, 'Sulfonamidas', 'sulfametoxazol|sulfadiazina'),
    (4, 'AINEs', 'ibuprofeno|naproxeno|diclofenaco|ketorolaco|indometacina|celecoxib|metamizol|acetilsalicílico'),
    (5, 'Ácido acetilsalicílico', 'ibuprofeno|naproxeno|diclofenaco|ketorolaco|indometacina|acetilsalicílico'),
    (6, 'Metamizol', 'metamizol'),
    (7, 'Paracetamol', 'paracetamol'),
    (8, 'Macrólidos', 'azitromicina|claritromicina|eritromicina'),
    (9, 'Quinolonas', 'floxacino'),
    (10, 'Tetraciclinas', 'doxiciclina|tetraciclina'),
    (11, 'Morfina', '^morfina'),
    (12, 'Carbamazepina', 'carbamazepina'),
    (13, 'Fenitoína', 'fenitoína'),
    (14, 'Lidocaína', 'lidocaína')
  ) AS t (n, alergia, patron);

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
    (1, 'H', '0', '50'),
    (2, 'H', '1', '76'),
    (3, 'H', '2', '87'),
    (4, 'H', '5', '110'),
    (5, 'H', '10', '138'),
    (6, 'H', '12', '149'),
    (7, 'H', '15', '169'),
    (8, 'H', '18', '171'),
    (9, 'M', '0', '50'),
    (10, 'M', '1', '74'),
    (11, 'M', '2', '86'),
    (12, 'M', '5', '109'),
    (13, 'M', '10', '138'),
    (14, 'M', '12', '150'),
    (15, 'M', '15', '157'),
    (16, 'M', '18', '158')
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
    (3, 'imc_min_obesidad', '29')
  ) AS t (n, nombre, valor);

CREATE VIEW public.regla_puestos AS
SELECT n, modalidad::text AS modalidad, puesto::text AS puesto
  FROM (VALUES
    (1, '13', 'Jornalero agrícola'),
    (2, '13', 'Ordeñador'),
    (3, '13', 'Avicultor'),
    (4, '13', 'Agrónomo'),
    (5, '13', 'Pescador'),
    (6, '13', 'Operador de maquinaria agrícola'),
    (7, '14', 'Cortador de caña'),
    (8, '14', 'Jornalero agrícola'),
    (9, '14', 'Operador de alzadora de caña'),
    (10, '14', 'Operador de maquinaria agrícola'),
    (11, '34', 'Trabajador del hogar'),
    (12, '34', 'Cocinero'),
    (13, '34', 'Jardinero'),
    (14, '34', 'Chofer'),
    (15, '34', 'Niñera'),
    (16, '34', 'Cuidador de adulto mayor')
  ) AS t (n, modalidad, puesto);

CREATE VIEW public.regla_resultados AS
SELECT n, parametro::text AS parametro, regla::text AS regla, patron::text AS patron
  FROM (VALUES
    (1, 'Grupo Sanguíneo ABO', 'grupo_sanguineo', NULL),
    (2, 'Factor Rh (Antígeno D)', 'factor_rh', NULL),
    (3, 'Prueba Inmunológica de Embarazo en Orina', 'embarazo', '^(Z32\.1|Z3[345]|O)'),
    (4, 'Fracción Beta-hCG Cuantitativa', 'embarazo_hcg', '^(Z32\.1|Z3[345]|O)')
  ) AS t (n, parametro, regla, patron);

CREATE VIEW public.regla_signos_vitales AS
SELECT n, edad_min::numeric AS edad_min, edad_max::numeric AS edad_max, sistolica_min::numeric AS sistolica_min, sistolica_max::numeric AS sistolica_max, diastolica_min::numeric AS diastolica_min, diastolica_max::numeric AS diastolica_max, fc_min::numeric AS fc_min, fc_max::numeric AS fc_max
  FROM (VALUES
    (1, '0', '0', '70', '100', '45', '65', '100', '160'),
    (2, '1', '2', '80', '105', '45', '70', '90', '150'),
    (3, '3', '5', '85', '110', '50', '72', '80', '125'),
    (4, '6', '11', '90', '118', '55', '75', '70', '115'),
    (5, '12', '17', '95', '125', '60', '80', '60', '100')
  ) AS t (n, edad_min, edad_max, sistolica_min, sistolica_max, diastolica_min, diastolica_max, fc_min, fc_max);

CREATE VIEW public.regla_textos AS
SELECT n, texto::text AS texto, edad_max::numeric AS edad_max, requiere_dx::text AS requiere_dx, requiere_padecimiento::text AS requiere_padecimiento
  FROM (VALUES
    (1, 'Lactancia materna|Ablactación', '1', NULL, NULL),
    (2, 'Estimulación temprana', '5', NULL, NULL),
    (3, 'DiabetIMSS|glucosa capilar|diabético|Revisión diaria de los pies', NULL, '^(E1[0-4]|O24|R73)', '^Diabetes'),
    (4, 'presión arterial en casa', NULL, '^(I1[0-5]|O1)', '^Hipertensión')
  ) AS t (n, texto, edad_max, requiere_dx, requiere_padecimiento);
