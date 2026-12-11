-- Crea toda la estructura en una base vacía.
-- Uso:  psql -v ON_ERROR_STOP=1 -d imss -f sql/instalar_esquema.sql
\set ON_ERROR_STOP on
\ir 00_extensiones.sql
\ir 01_organizacion.sql
\ir 02_personal.sql
\ir 03_derechohabiencia.sql
\ir 04_afiliacion.sql
\ir 05_consulta.sql
\ir 06_farmacia.sql
\ir 07_laboratorio.sql
\ir 08_hospitalizacion.sql
\ir 09_expediente.sql
\ir 10_incapacidad.sql
\ir 11_constantes.sql
\ir 11_reglas.sql
\ir 12_vistas.sql
\ir 12_reglas_datos.sql
\ir 13_revision.sql
\ir 14_carga_masiva.sql
