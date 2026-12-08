-- Módulo 1: Organización y unidades médicas

CREATE TABLE organo_desconcentrado (
    organo_id              SERIAL CONSTRAINT pk_organo_desconcentrado PRIMARY KEY,
    tipo                   VARCHAR(4)   NOT NULL CONSTRAINT ck_organo_desconcentrado_tipo CHECK (tipo IN ('OOAD', 'UMAE')),
    nombre                 VARCHAR(120) NOT NULL CONSTRAINT uq_organo_desconcentrado_nombre UNIQUE,
    nombre_director        VARCHAR(120),
    telefono               VARCHAR(15)  CONSTRAINT ck_organo_desconcentrado_telefono CHECK (telefono ~ '^[0-9]{10}$'),
    estado                 VARCHAR(40),   -- solo OOAD: entidad que atiende
    especialidad_principal VARCHAR(80),   -- solo UMAE
    CONSTRAINT ck_organo_desconcentrado_estado CHECK ((tipo = 'OOAD') = (estado IS NOT NULL)),
    CONSTRAINT ck_organo_desconcentrado_especialidad CHECK (tipo = 'UMAE' OR especialidad_principal IS NULL)
);
COMMENT ON TABLE organo_desconcentrado IS '[ENTIDAD] {organizacion} De quién depende una unidad médica: una delegación (OOAD) o una UMAE';

-- ooad_id apunta a un órgano de tipo OOAD; que lo sea lo cuida la aplicación
CREATE TABLE subdelegacion (
    subdelegacion_id SERIAL CONSTRAINT pk_subdelegacion PRIMARY KEY,
    ooad_id          INTEGER      NOT NULL CONSTRAINT fk_subdelegacion_organo_desconcentrado REFERENCES organo_desconcentrado,
    nombre           VARCHAR(120) NOT NULL,
    municipio        VARCHAR(80)  NOT NULL,
    telefono         VARCHAR(15)  CONSTRAINT ck_subdelegacion_telefono CHECK (telefono ~ '^[0-9]{10}$')
);
COMMENT ON TABLE subdelegacion IS '[ENTIDAD] {organizacion} Oficina de trámites de una delegación';
CREATE INDEX ix_subdelegacion_ooad_id ON subdelegacion (ooad_id);

CREATE TABLE tipo_unidad_medica (
    tipo_unidad_medica_id SERIAL CONSTRAINT pk_tipo_unidad_medica PRIMARY KEY,
    clave                 VARCHAR(10) NOT NULL CONSTRAINT uq_tipo_unidad_medica_clave UNIQUE,
    nombre                VARCHAR(80) NOT NULL,
    nivel_atencion        SMALLINT    NOT NULL CONSTRAINT ck_tipo_unidad_medica_nivel CHECK (nivel_atencion IN (1, 2, 3))
);
COMMENT ON TABLE tipo_unidad_medica IS '[ENTIDAD] {organizacion} Clase de unidad médica y su nivel de atención';

CREATE TABLE unidad_medica (
    unidad_medica_id      SERIAL CONSTRAINT pk_unidad_medica PRIMARY KEY,
    tipo_unidad_medica_id INTEGER      NOT NULL CONSTRAINT fk_unidad_medica_tipo_unidad_medica REFERENCES tipo_unidad_medica,
    organo_id             INTEGER      NOT NULL CONSTRAINT fk_unidad_medica_organo_desconcentrado REFERENCES organo_desconcentrado,
    numero_unidad         VARCHAR(10)  NOT NULL CONSTRAINT uq_unidad_medica_numero_unidad UNIQUE,
    nombre                VARCHAR(120) NOT NULL,
    hora_apertura         TIME,
    hora_cierre           TIME,
    calle                 VARCHAR(120) NOT NULL,
    numero_exterior       VARCHAR(10)  NOT NULL,
    colonia               VARCHAR(80)  NOT NULL,
    codigo_postal         CHAR(5)      NOT NULL CONSTRAINT ck_unidad_medica_codigo_postal CHECK (codigo_postal ~ '^[0-9]{5}$'),
    ciudad                VARCHAR(80),
    municipio             VARCHAR(80)  NOT NULL,
    estado                VARCHAR(40)  NOT NULL,
    telefono              VARCHAR(15)  CONSTRAINT ck_unidad_medica_telefono CHECK (telefono ~ '^[0-9]{10}$'),
    CONSTRAINT ck_unidad_medica_horario CHECK (hora_cierre IS NULL OR hora_cierre > hora_apertura)
);
COMMENT ON TABLE unidad_medica IS '[ENTIDAD] {organizacion} Un lugar del IMSS que atiende pacientes';
CREATE INDEX ix_unidad_medica_tipo_unidad_medica_id ON unidad_medica (tipo_unidad_medica_id);
CREATE INDEX ix_unidad_medica_organo_id ON unidad_medica (organo_id);

CREATE TABLE area_medica (
    area_medica_id SERIAL CONSTRAINT pk_area_medica PRIMARY KEY,
    nombre         VARCHAR(80) NOT NULL CONSTRAINT uq_area_medica_nombre UNIQUE,
    descripcion    TEXT,
    categoria      VARCHAR(20) NOT NULL CONSTRAINT ck_area_medica_categoria CHECK (categoria IN
                   ('medicina_familiar', 'consulta_externa', 'urgencias', 'hospitalizacion', 'laboratorio', 'gabinete',
                    'farmacia', 'administrativa')),
    admite_camas   BOOLEAN     NOT NULL
);
COMMENT ON TABLE area_medica IS '[ENTIDAD] {organizacion} Tipo de servicio';

CREATE TABLE area_unidad (
    area_unidad_id   SERIAL CONSTRAINT pk_area_unidad PRIMARY KEY,
    unidad_medica_id INTEGER     NOT NULL CONSTRAINT fk_area_unidad_unidad_medica REFERENCES unidad_medica,
    area_medica_id   INTEGER     NOT NULL CONSTRAINT fk_area_unidad_area_medica REFERENCES area_medica,
    piso_ala         VARCHAR(40),
    estatus          VARCHAR(15) NOT NULL CONSTRAINT ck_area_unidad_estatus CHECK (estatus IN ('activa', 'inactiva', 'en_remodelacion')),
    CONSTRAINT uq_area_unidad_unidad_area_piso UNIQUE NULLS NOT DISTINCT (unidad_medica_id, area_medica_id, piso_ala)
);
COMMENT ON TABLE area_unidad IS '[ASOCIATIVA] {organizacion} Un servicio instalado en una unidad médica';
CREATE INDEX ix_area_unidad_unidad_medica_id ON area_unidad (unidad_medica_id);
CREATE INDEX ix_area_unidad_area_medica_id ON area_unidad (area_medica_id);

CREATE TABLE consultorio (
    consultorio_id SERIAL CONSTRAINT pk_consultorio PRIMARY KEY,
    area_unidad_id INTEGER     NOT NULL CONSTRAINT fk_consultorio_area_unidad REFERENCES area_unidad,
    numero         VARCHAR(10) NOT NULL,
    CONSTRAINT uq_consultorio_area_numero UNIQUE (area_unidad_id, numero)
);
COMMENT ON TABLE consultorio IS '[ENTIDAD] {organizacion} Cuarto de consulta o de trabajo dentro de un servicio';
CREATE INDEX ix_consultorio_area_unidad_id ON consultorio (area_unidad_id);
