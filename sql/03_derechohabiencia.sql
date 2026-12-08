-- Módulo 3: Derechohabiencia

CREATE TABLE derechohabiencia.derechohabiente (
    derechohabiente_id SERIAL CONSTRAINT pk_derechohabiente PRIMARY KEY,
    -- identificado = false: registro provisional de alguien que llega a urgencias sin poder identificarse. Puede no
    -- tener CURP, nombre, nacimiento ni domicilio, pero sí sexo y señas particulares.
    identificado       BOOLEAN     NOT NULL DEFAULT true,
    curp               CHAR(18)    CONSTRAINT uq_derechohabiente_curp UNIQUE
                       CONSTRAINT ck_derechohabiente_curp CHECK (curp ~ '^[A-Z]{4}[0-9]{6}[HM][A-Z]{5}[A-Z0-9][0-9]$'),
    nombres            VARCHAR(80),
    primer_apellido    VARCHAR(60),
    segundo_apellido   VARCHAR(60),
    sexo               CHAR(1)     NOT NULL CONSTRAINT ck_derechohabiente_sexo CHECK (sexo IN ('H', 'M')),
    fecha_nacimiento   DATE        CONSTRAINT ck_derechohabiente_nacimiento CHECK (fecha_nacimiento <= CURRENT_DATE),
    lugar_nacimiento   VARCHAR(40),
    estatus            VARCHAR(12) NOT NULL CONSTRAINT ck_derechohabiente_estatus CHECK (estatus IN ('vigente', 'no_vigente', 'baja')),
    calle              VARCHAR(120),
    numero_exterior    VARCHAR(10),
    numero_interior    VARCHAR(10),
    colonia            VARCHAR(80),
    codigo_postal      CHAR(5)      CONSTRAINT ck_derechohabiente_codigo_postal CHECK (codigo_postal ~ '^[0-9]{5}$'),
    ciudad             VARCHAR(80),
    municipio          VARCHAR(80),
    estado             VARCHAR(40),
    telefono           VARCHAR(15)  CONSTRAINT ck_derechohabiente_telefono CHECK (telefono ~ '^[0-9]{10}$'),
    correo_electronico VARCHAR(100) CONSTRAINT ck_derechohabiente_correo CHECK (correo_electronico ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'),
    senas_particulares TEXT,
    -- identificado: lo que antes era NOT NULL lo sigue siendo; sin identificar: las señas son obligatorias
    CONSTRAINT ck_derechohabiente_identificado CHECK (
        CASE WHEN identificado
             THEN curp IS NOT NULL AND nombres IS NOT NULL AND primer_apellido IS NOT NULL AND fecha_nacimiento IS NOT NULL
                  AND calle IS NOT NULL AND numero_exterior IS NOT NULL AND colonia IS NOT NULL
                  AND codigo_postal IS NOT NULL AND municipio IS NOT NULL AND estado IS NOT NULL
             ELSE senas_particulares IS NOT NULL END)
);
COMMENT ON TABLE derechohabiencia.derechohabiente IS '[ENTIDAD] Supertipo de Asegurado y Beneficiario';

CREATE TABLE derechohabiencia.asegurado (
    derechohabiente_id INTEGER CONSTRAINT pk_asegurado PRIMARY KEY
                       CONSTRAINT fk_asegurado_derechohabiente REFERENCES derechohabiencia.derechohabiente ON DELETE CASCADE,
    nss                CHAR(11) NOT NULL CONSTRAINT uq_asegurado_nss UNIQUE
                       CONSTRAINT ck_asegurado_nss CHECK (nss ~ '^[0-9]{11}$')
);
COMMENT ON TABLE derechohabiencia.asegurado IS '[SUBTIPO] ES Derechohabiente';

CREATE TABLE derechohabiencia.beneficiario (
    derechohabiente_id INTEGER CONSTRAINT pk_beneficiario PRIMARY KEY
                       CONSTRAINT fk_beneficiario_derechohabiente REFERENCES derechohabiencia.derechohabiente ON DELETE CASCADE
);
COMMENT ON TABLE derechohabiencia.beneficiario IS '[SUBTIPO] ES Derechohabiente';

CREATE TABLE derechohabiencia.registro_beneficiario (
    registro_beneficiario_id SERIAL CONSTRAINT pk_registro_beneficiario PRIMARY KEY,
    asegurado_id             INTEGER NOT NULL CONSTRAINT fk_registro_beneficiario_asegurado REFERENCES derechohabiencia.asegurado,
    beneficiario_id          INTEGER NOT NULL CONSTRAINT fk_registro_beneficiario_beneficiario REFERENCES derechohabiencia.beneficiario,
    -- parentesco del beneficiario con ese asegurado: CONY cónyuge, CONC concubina(o), UCIV unión civil, HIJO menor de
    -- 16 años, HEST estudiante de 16 a 25, HINC mayor de 16 con incapacidad, PADR padre, MADR madre
    parentesco               VARCHAR(4) NOT NULL CONSTRAINT ck_registro_beneficiario_parentesco CHECK (parentesco IN
                             ('CONY', 'CONC', 'UCIV', 'HIJO', 'HEST', 'HINC', 'PADR', 'MADR')),
    fecha_alta               DATE    NOT NULL CONSTRAINT ck_registro_beneficiario_alta CHECK (fecha_alta <= CURRENT_DATE),
    fecha_fin_vigencia       DATE,
    CONSTRAINT ck_registro_beneficiario_distintos CHECK (asegurado_id <> beneficiario_id),
    CONSTRAINT ck_registro_beneficiario_fechas CHECK (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= fecha_alta)
);
COMMENT ON TABLE derechohabiencia.registro_beneficiario IS '[ASOCIATIVA] Asegurado N:M Beneficiario';
CREATE UNIQUE INDEX uq_registro_beneficiario_vigente ON derechohabiencia.registro_beneficiario (asegurado_id, beneficiario_id)
    WHERE fecha_fin_vigencia IS NULL;
CREATE INDEX ix_registro_beneficiario_asegurado_id ON derechohabiencia.registro_beneficiario (asegurado_id);
CREATE INDEX ix_registro_beneficiario_beneficiario_id ON derechohabiencia.registro_beneficiario (beneficiario_id);

CREATE TABLE derechohabiencia.adscripcion (
    adscripcion_id     SERIAL CONSTRAINT pk_adscripcion PRIMARY KEY,
    derechohabiente_id INTEGER     NOT NULL CONSTRAINT fk_adscripcion_derechohabiente REFERENCES derechohabiencia.derechohabiente,
    consultorio_id     INTEGER     NOT NULL CONSTRAINT fk_adscripcion_consultorio REFERENCES organizacion.consultorio,
    turno              VARCHAR(10) NOT NULL CONSTRAINT ck_adscripcion_turno CHECK (turno IN ('matutino', 'vespertino')),
    fecha_inicio       DATE        NOT NULL,
    fecha_fin          DATE,
    CONSTRAINT ck_adscripcion_fechas CHECK (fecha_fin IS NULL OR fecha_fin >= fecha_inicio)
);
COMMENT ON TABLE derechohabiencia.adscripcion IS '[ASOCIATIVA] Derechohabiente N:M Consultorio, con historial';
CREATE UNIQUE INDEX uq_adscripcion_vigente ON derechohabiencia.adscripcion (derechohabiente_id) WHERE fecha_fin IS NULL;
CREATE INDEX ix_adscripcion_derechohabiente_id ON derechohabiencia.adscripcion (derechohabiente_id);
CREATE INDEX ix_adscripcion_consultorio_id ON derechohabiencia.adscripcion (consultorio_id);
