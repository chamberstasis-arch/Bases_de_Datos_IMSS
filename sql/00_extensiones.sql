-- BD IMSS · según modelo/IMSS_relacional_v19.drawio
-- Todas las tablas van en un solo esquema (public): los módulos solo agrupan el diagrama. El módulo de cada tabla
-- queda en su comentario, entre llaves. Requiere PostgreSQL 15 o posterior.
CREATE EXTENSION IF NOT EXISTS btree_gist;   -- para la restricción de exclusión (traslapes de cama)
