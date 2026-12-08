-- Módulo 4: Afiliación

CREATE TABLE patron (
    patron_id          SERIAL CONSTRAINT pk_patron PRIMARY KEY,
    rfc                VARCHAR(13)  NOT NULL CONSTRAINT uq_patron_rfc UNIQUE
                       CONSTRAINT ck_patron_rfc CHECK (rfc ~ '^[A-ZÑ&]{3,4}[0-9]{6}[A-Z0-9]{3}$'),
    razon_social       VARCHAR(150) NOT NULL,
    calle              VARCHAR(120) NOT NULL,
    numero_exterior    VARCHAR(10)  NOT NULL,
    colonia            VARCHAR(80)  NOT NULL,
    codigo_postal      CHAR(5)      NOT NULL CONSTRAINT ck_patron_codigo_postal CHECK (codigo_postal ~ '^[0-9]{5}$'),
    ciudad             VARCHAR(80),
    municipio          VARCHAR(80)  NOT NULL,
    estado             VARCHAR(40)  NOT NULL,
    telefono           VARCHAR(15)  CONSTRAINT ck_patron_telefono CHECK (telefono ~ '^[0-9]{10}$'),
    correo_electronico VARCHAR(100) CONSTRAINT ck_patron_correo CHECK (correo_electronico ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$')
);
COMMENT ON TABLE patron IS '[ENTIDAD] {afiliacion} Quien paga cuotas por sus trabajadores';

CREATE TABLE registro_patronal (
    registro_patronal_id SERIAL CONSTRAINT pk_registro_patronal PRIMARY KEY,
    patron_id            INTEGER       NOT NULL CONSTRAINT fk_registro_patronal_patron REFERENCES patron,
    subdelegacion_id     INTEGER       NOT NULL CONSTRAINT fk_registro_patronal_subdelegacion REFERENCES subdelegacion,
    numero_registro      CHAR(11)      NOT NULL CONSTRAINT uq_registro_patronal_numero UNIQUE,
    clase                SMALLINT      NOT NULL CONSTRAINT ck_registro_patronal_clase CHECK (clase BETWEEN 1 AND 5),
    fraccion             VARCHAR(5)    NOT NULL,
    prima                NUMERIC(7, 5) NOT NULL CONSTRAINT ck_registro_patronal_prima CHECK (prima BETWEEN 0.00500 AND 0.15000),
    estatus              VARCHAR(12)   NOT NULL CONSTRAINT ck_registro_patronal_estatus CHECK (estatus IN ('vigente', 'suspendido', 'baja'))
);
COMMENT ON TABLE registro_patronal IS '[ENTIDAD] {afiliacion} Alta de un patrón ante una subdelegación';
CREATE INDEX ix_registro_patronal_patron_id ON registro_patronal (patron_id);
CREATE INDEX ix_registro_patronal_subdelegacion_id ON registro_patronal (subdelegacion_id);

CREATE TABLE modalidad (
    modalidad_id          SERIAL CONSTRAINT pk_modalidad PRIMARY KEY,
    clave                 VARCHAR(5)  NOT NULL CONSTRAINT uq_modalidad_clave UNIQUE,
    regimen               VARCHAR(20) NOT NULL CONSTRAINT ck_modalidad_regimen CHECK (regimen IN ('obligatorio', 'voluntario')),
    descripcion           TEXT,
    permite_beneficiarios BOOLEAN     NOT NULL
);
COMMENT ON TABLE modalidad IS '[ENTIDAD] {afiliacion} Tipo de aseguramiento';

CREATE TABLE afiliacion (
    afiliacion_id        SERIAL CONSTRAINT pk_afiliacion PRIMARY KEY,
    derechohabiente_id   INTEGER NOT NULL CONSTRAINT fk_afiliacion_derechohabiente REFERENCES derechohabiente,
    registro_patronal_id INTEGER NOT NULL CONSTRAINT fk_afiliacion_registro_patronal REFERENCES registro_patronal,
    modalidad_id         INTEGER NOT NULL CONSTRAINT fk_afiliacion_modalidad REFERENCES modalidad,
    puesto_trabajo       VARCHAR(80),
    fecha_alta           DATE    NOT NULL,
    fecha_fin_vigencia   DATE,
    fecha_baja           DATE,
    CONSTRAINT ck_afiliacion_vigencia CHECK (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= fecha_alta),
    CONSTRAINT ck_afiliacion_baja CHECK (fecha_baja IS NULL OR fecha_baja >= fecha_alta)
);
COMMENT ON TABLE afiliacion IS '[ASOCIATIVA] {afiliacion} Relación laboral (o voluntaria) que da el derecho';
CREATE UNIQUE INDEX uq_afiliacion_vigente ON afiliacion (derechohabiente_id, registro_patronal_id) WHERE fecha_baja IS NULL;
CREATE INDEX ix_afiliacion_derechohabiente_id ON afiliacion (derechohabiente_id);
CREATE INDEX ix_afiliacion_registro_patronal_id ON afiliacion (registro_patronal_id);
CREATE INDEX ix_afiliacion_modalidad_id ON afiliacion (modalidad_id);
