-- BD IMSS · según modelo/IMSS_relacional_v20.drawio
-- Todas las tablas van en un solo esquema (public): los módulos solo agrupan el diagrama. El módulo de cada tabla
-- queda en su comentario, entre llaves. Requiere PostgreSQL 15 o posterior.
CREATE EXTENSION IF NOT EXISTS btree_gist;   -- para las exclusiones (traslapes de cama y de médico tratante)

-- Dígitos verificadores, para los CHECK de empleado y derechohabiente (van aquí porque las tablas los usan).
-- CURP (RENAPO): cada uno de los 17 primeros caracteres vale su posición en el diccionario y pesa de 18 a 2; el
-- dígito es lo que le falta a la suma para llegar a la siguiente decena.
CREATE FUNCTION fn_curp_digito(curp text) RETURNS text LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
SELECT ((10 - sum((strpos('0123456789ABCDEFGHIJKLMNÑOPQRSTUVWXYZ', substr(curp, i, 1)) - 1) * (19 - i)) % 10) % 10)::text
  FROM generate_series(1, 17) i
$$;
-- Clase de un registro (M4): el agregado médico termina en el tipo de asegurado (OR, ES, PE, FA, VO) o en el parentesco
-- (CONY, CONC, UCIV, HIJO, HEST, HINC, PADR, MADR). Así no hace falta una columna que lo repita.
CREATE FUNCTION fn_es_asegurado(agregado_medico text) RETURNS boolean LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
SELECT right(agregado_medico, 2) IN ('OR', 'ES', 'PE', 'FA', 'VO')
$$;
-- NSS: algoritmo de Luhn sobre los 10 primeros dígitos (se duplica uno sí y uno no, empezando por el segundo).
CREATE FUNCTION fn_nss_digito(nss text) RETURNS text LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
SELECT ((10 - sum(d / 10 + d % 10) % 10) % 10)::text
  FROM (SELECT substr(nss, i, 1)::int * (2 - i % 2) AS d FROM generate_series(1, 10) i) x
$$;
