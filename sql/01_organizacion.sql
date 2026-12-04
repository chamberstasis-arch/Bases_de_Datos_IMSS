-- Módulo 1: Organización y unidades médicas

CREATE TABLE organizacion.organo_desconcentrado (
    organo_id SERIAL CONSTRAINT pk_organo_desconcentrado PRIMARY KEY,
    nombre    VARCHAR(120) NOT NULL CONSTRAINT uq_organo_desconcentrado_nombre UNIQUE
);
COMMENT ON TABLE organizacion.organo_desconcentrado IS '[ENTIDAD] Supertipo de OOAD y UMAE';

CREATE TABLE organizacion.umae (
    organo_id              INTEGER CONSTRAINT pk_umae PRIMARY KEY
                           CONSTRAINT fk_umae_organo_desconcentrado REFERENCES organizacion.organo_desconcentrado ON DELETE CASCADE,
    nombre                 VARCHAR(120) NOT NULL,
    director               VARCHAR(120),
    telefono               VARCHAR(15)  CONSTRAINT ck_umae_telefono CHECK (telefono ~ '^[0-9]{10}$'),
    especialidad_principal VARCHAR(80),
    calle                  VARCHAR(120) NOT NULL,
    numero                 VARCHAR(10)  NOT NULL,
    colonia                VARCHAR(80)  NOT NULL,
    codigo_postal          CHAR(5)      NOT NULL CONSTRAINT ck_umae_codigo_postal CHECK (codigo_postal ~ '^[0-9]{5}$'),
    ciudad                 VARCHAR(80),
    municipio              VARCHAR(80)  NOT NULL,
    estado                 VARCHAR(40)  NOT NULL
);
COMMENT ON TABLE organizacion.umae IS '[SUBTIPO] ES Órgano desconcentrado';

CREATE TABLE organizacion.ooad (
    organo_id        INTEGER CONSTRAINT pk_ooad PRIMARY KEY
                     CONSTRAINT fk_ooad_organo_desconcentrado REFERENCES organizacion.organo_desconcentrado ON DELETE CASCADE,
    nombre           VARCHAR(120) NOT NULL,
    nombre_director  VARCHAR(120),
    estado_ubicacion VARCHAR(40)  NOT NULL,
    telefono         VARCHAR(15)  CONSTRAINT ck_ooad_telefono CHECK (telefono ~ '^[0-9]{10}$')
);
COMMENT ON TABLE organizacion.ooad IS '[SUBTIPO] ES Órgano desconcentrado';

CREATE TABLE organizacion.subdelegacion (
    subdelegacion_id SERIAL CONSTRAINT pk_subdelegacion PRIMARY KEY,
    ooad_id          INTEGER      NOT NULL CONSTRAINT fk_subdelegacion_ooad REFERENCES organizacion.ooad,
    nombre           VARCHAR(120) NOT NULL,
    municipio        VARCHAR(80)  NOT NULL,
    telefono         VARCHAR(15)  CONSTRAINT ck_subdelegacion_telefono CHECK (telefono ~ '^[0-9]{10}$')
);
COMMENT ON TABLE organizacion.subdelegacion IS '[ENTIDAD]';
CREATE INDEX ix_subdelegacion_ooad_id ON organizacion.subdelegacion (ooad_id);

CREATE TABLE organizacion.tipo_unidad_medica (
    tipo_unidad_medica_id SERIAL CONSTRAINT pk_tipo_unidad_medica PRIMARY KEY,
    clave                 VARCHAR(10) NOT NULL CONSTRAINT uq_tipo_unidad_medica_clave UNIQUE,
    nombre                VARCHAR(80) NOT NULL,
    nivel_atencion        SMALLINT    NOT NULL CONSTRAINT ck_tipo_unidad_medica_nivel CHECK (nivel_atencion IN (1, 2, 3))
);
COMMENT ON TABLE organizacion.tipo_unidad_medica IS '[ENTIDAD] Catálogo';

CREATE TABLE organizacion.unidad_medica (
    unidad_medica_id      SERIAL CONSTRAINT pk_unidad_medica PRIMARY KEY,
    tipo_unidad_medica_id INTEGER      NOT NULL CONSTRAINT fk_unidad_medica_tipo_unidad_medica REFERENCES organizacion.tipo_unidad_medica,
    organo_id             INTEGER      NOT NULL CONSTRAINT fk_unidad_medica_organo_desconcentrado REFERENCES organizacion.organo_desconcentrado,
    numero_unidad         VARCHAR(10)  NOT NULL CONSTRAINT uq_unidad_medica_numero_unidad UNIQUE,
    nombre                VARCHAR(120) NOT NULL,
    hora_apertura         TIME,
    hora_cierre           TIME,
    calle                 VARCHAR(120) NOT NULL,
    numero                VARCHAR(10)  NOT NULL,
    colonia               VARCHAR(80)  NOT NULL,
    codigo_postal         CHAR(5)      NOT NULL CONSTRAINT ck_unidad_medica_codigo_postal CHECK (codigo_postal ~ '^[0-9]{5}$'),
    ciudad                VARCHAR(80),
    municipio             VARCHAR(80)  NOT NULL,
    estado                VARCHAR(40)  NOT NULL,
    telefono              VARCHAR(15)  CONSTRAINT ck_unidad_medica_telefono CHECK (telefono ~ '^[0-9]{10}$'),
    CONSTRAINT ck_unidad_medica_horario CHECK (hora_cierre IS NULL OR hora_cierre > hora_apertura)
);
COMMENT ON TABLE organizacion.unidad_medica IS '[ENTIDAD]';
CREATE INDEX ix_unidad_medica_tipo_unidad_medica_id ON organizacion.unidad_medica (tipo_unidad_medica_id);
CREATE INDEX ix_unidad_medica_organo_id ON organizacion.unidad_medica (organo_id);

CREATE TABLE organizacion.area_medica (
    area_medica_id SERIAL CONSTRAINT pk_area_medica PRIMARY KEY,
    nombre         VARCHAR(80) NOT NULL CONSTRAINT uq_area_medica_nombre UNIQUE,
    descripcion    TEXT,
    categoria      VARCHAR(20) NOT NULL CONSTRAINT ck_area_medica_categoria CHECK (categoria IN
                   ('laboratorio', 'gabinete', 'consulta_externa', 'urgencias', 'hospitalizacion', 'farmacia', 'administrativa')),
    admite_camas   BOOLEAN     NOT NULL
);
COMMENT ON TABLE organizacion.area_medica IS '[ENTIDAD] Catálogo';

CREATE TABLE organizacion.area_unidad (
    area_unidad_id   SERIAL CONSTRAINT pk_area_unidad PRIMARY KEY,
    unidad_medica_id INTEGER     NOT NULL CONSTRAINT fk_area_unidad_unidad_medica REFERENCES organizacion.unidad_medica,
    area_medica_id   INTEGER     NOT NULL CONSTRAINT fk_area_unidad_area_medica REFERENCES organizacion.area_medica,
    piso_ala         VARCHAR(40),
    estatus          VARCHAR(15) NOT NULL CONSTRAINT ck_area_unidad_estatus CHECK (estatus IN ('activa', 'inactiva', 'en_remodelacion')),
    CONSTRAINT uq_area_unidad_unidad_area_piso UNIQUE NULLS NOT DISTINCT (unidad_medica_id, area_medica_id, piso_ala)
);
COMMENT ON TABLE organizacion.area_unidad IS '[ASOCIATIVA] Unidad_medica N:M Area_medica';
CREATE INDEX ix_area_unidad_unidad_medica_id ON organizacion.area_unidad (unidad_medica_id);
CREATE INDEX ix_area_unidad_area_medica_id ON organizacion.area_unidad (area_medica_id);

-- La unidad del consultorio es la de su área (Ubica); el número no se repite en la unidad (fn_revisar_cardinalidad)
CREATE TABLE organizacion.consultorio (
    consultorio_id SERIAL CONSTRAINT pk_consultorio PRIMARY KEY,
    area_unidad_id INTEGER     NOT NULL CONSTRAINT fk_consultorio_area_unidad REFERENCES organizacion.area_unidad,
    numero         VARCHAR(10) NOT NULL,
    CONSTRAINT uq_consultorio_area_numero UNIQUE (area_unidad_id, numero)
);
COMMENT ON TABLE organizacion.consultorio IS '[ENTIDAD]';   -- el índice de uq_consultorio_area_numero sirve a la FK
