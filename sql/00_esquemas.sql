-- BD IMSS · según modelo/IMSS_relacional_v15.drawio
-- Un esquema por módulo. Requiere PostgreSQL 15 o posterior.
CREATE EXTENSION IF NOT EXISTS btree_gist;   -- para la restricción de exclusión (traslapes de cama)

CREATE SCHEMA organizacion;
CREATE SCHEMA personal;
CREATE SCHEMA derechohabiencia;
CREATE SCHEMA afiliacion;
CREATE SCHEMA consulta;
CREATE SCHEMA farmacia;
CREATE SCHEMA laboratorio;
CREATE SCHEMA hospitalizacion;
CREATE SCHEMA expediente;
CREATE SCHEMA incapacidad;

COMMENT ON SCHEMA organizacion     IS 'Organización y unidades médicas';
COMMENT ON SCHEMA personal         IS 'Personal';
COMMENT ON SCHEMA derechohabiencia IS 'Derechohabiencia';
COMMENT ON SCHEMA afiliacion       IS 'Afiliación';
COMMENT ON SCHEMA consulta         IS 'Consulta y urgencias';
COMMENT ON SCHEMA farmacia         IS 'Farmacia';
COMMENT ON SCHEMA laboratorio      IS 'Laboratorio y gabinete';
COMMENT ON SCHEMA hospitalizacion  IS 'Hospitalización';
COMMENT ON SCHEMA expediente       IS 'Expediente clínico';
COMMENT ON SCHEMA incapacidad      IS 'Incapacidades';
