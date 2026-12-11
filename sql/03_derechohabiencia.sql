-- Módulo 3: Derechohabiencia

CREATE TABLE derechohabiente (
    derechohabiente_id SERIAL CONSTRAINT pk_derechohabiente PRIMARY KEY,
    nss                CHAR(11)    NOT NULL CONSTRAINT ck_derechohabiente_nss CHECK (nss ~ '^[0-9]{11}$'),
    agregado_medico    VARCHAR(10) NOT NULL,
    curp               CHAR(18)    NOT NULL       -- sin UNIQUE: hasta dos registros por persona, uno de cada clase
                       CONSTRAINT ck_derechohabiente_curp CHECK (curp ~ '^[A-Z]{4}[0-9]{6}[HM][A-Z]{5}[A-Z0-9][0-9]$'),
    nombres            VARCHAR(80) NOT NULL,
    primer_apellido    VARCHAR(60) NOT NULL,
    segundo_apellido   VARCHAR(60),
    sexo               CHAR(1)     NOT NULL CONSTRAINT ck_derechohabiente_sexo CHECK (sexo IN ('H', 'M')),
    fecha_nacimiento   DATE        NOT NULL CONSTRAINT ck_derechohabiente_nacimiento CHECK (fecha_nacimiento <= CURRENT_DATE),
    lugar_nacimiento   VARCHAR(40),
    fecha_alta         DATE        NOT NULL,   -- alta en el IMSS
    fecha_defuncion    DATE,
    tipo_sangre        VARCHAR(3)  CONSTRAINT ck_derechohabiente_tipo_sangre CHECK (tipo_sangre IN
                       ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')),
    calle              VARCHAR(120) NOT NULL,
    numero_exterior    VARCHAR(10)  NOT NULL,
    numero_interior    VARCHAR(10),
    colonia            VARCHAR(80)  NOT NULL,
    codigo_postal      CHAR(5)      NOT NULL CONSTRAINT ck_derechohabiente_codigo_postal CHECK (codigo_postal ~ '^[0-9]{5}$'),
    ciudad             VARCHAR(80),
    municipio          VARCHAR(80)  NOT NULL,
    estado             VARCHAR(40)  NOT NULL,
    telefono           VARCHAR(15)  CONSTRAINT ck_derechohabiente_telefono CHECK (telefono ~ '^[0-9]{10}$'),
    correo_electronico VARCHAR(100) CONSTRAINT ck_derechohabiente_correo CHECK (correo_electronico ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'),
    CONSTRAINT uq_derechohabiente_nss_agregado UNIQUE (nss, agregado_medico),
    CONSTRAINT ck_derechohabiente_nss_digito CHECK (right(nss, 1) = fn_nss_digito(nss)),
    CONSTRAINT ck_derechohabiente_curp_digito CHECK (right(curp, 1) = fn_curp_digito(curp)),
    -- la CURP lleva la fecha de nacimiento (AAMMDD) y el sexo de la persona
    CONSTRAINT ck_derechohabiente_curp_datos CHECK (substr(curp, 5, 6) = to_char(fecha_nacimiento, 'YYMMDD')
                                                    AND substr(curp, 11, 1) = sexo),
    -- posición 17 de la CURP (RENAPO): un dígito si la persona nació antes del 2000, una letra desde el 2000
    CONSTRAINT ck_derechohabiente_curp_siglo CHECK ((substr(curp, 17, 1) ~ '[0-9]') = (fecha_nacimiento < DATE '2000-01-01')),
    CONSTRAINT ck_derechohabiente_textos CHECK (btrim(nombres) <> '' AND btrim(primer_apellido) <> '' AND btrim(calle) <> ''
                                                AND btrim(numero_exterior) <> '' AND btrim(colonia) <> ''
                                                AND btrim(municipio) <> '' AND btrim(estado) <> ''),
    CONSTRAINT ck_derechohabiente_alta CHECK (fecha_alta >= fecha_nacimiento),
    CONSTRAINT ck_derechohabiente_defuncion CHECK (fecha_defuncion IS NULL OR fecha_defuncion >= fecha_nacimiento)
);
COMMENT ON TABLE derechohabiente IS '[ENTIDAD] {derechohabiencia} Persona con derecho a atención médica';
-- Una persona física (CURP) tiene a lo más dos registros, uno de cada clase: asegurado (su NSS; el agregado
-- médico termina en OR, ES, PE, FA o VO y no cambia) y beneficiario (el NSS de su titular; el agregado termina en
-- su parentesco). El agregado médico vive solo aquí y es un campo capturado: quien da de alta un registro nuevo en
-- beneficiario también pone el NSS de su titular y el agregado (la base los valida, no los recalcula); el historial queda en beneficiario.
-- La clase la dice el agregado médico (fn_es_asegurado), por eso no hay una columna aparte (M4) y el índice único va sobre
-- la CURP y esa clase. Cada registro tiene su expediente: una persona llega a tener dos. Sus datos personales coinciden (disparador).
CREATE UNIQUE INDEX uq_derechohabiente_curp_clase ON derechohabiente (curp, fn_es_asegurado(agregado_medico));

-- parentesco del familiar con su titular: CONY cónyuge, CONC concubina(o), UCIV unión civil, HIJO menor de 16 años,
-- HEST estudiante de 16 a 25, HINC mayor de 16 con incapacidad, PADR padre, MADR madre.
-- Historial: un registro por alta; la misma pareja de titular y familiar se repite, pero solo uno sin baja.
CREATE TABLE beneficiario (
    beneficiario_id SERIAL CONSTRAINT pk_beneficiario PRIMARY KEY,
    titular_id      INTEGER    NOT NULL CONSTRAINT fk_beneficiario_titular REFERENCES derechohabiente,
    familiar_id     INTEGER    NOT NULL CONSTRAINT fk_beneficiario_familiar REFERENCES derechohabiente,
    parentesco      VARCHAR(4) NOT NULL CONSTRAINT ck_beneficiario_parentesco CHECK (parentesco IN
                    ('CONY', 'CONC', 'UCIV', 'HIJO', 'HEST', 'HINC', 'PADR', 'MADR')),
    fecha_alta      DATE       NOT NULL DEFAULT CURRENT_DATE,
    fecha_baja      DATE,
    CONSTRAINT ck_beneficiario_distintos CHECK (titular_id <> familiar_id),
    CONSTRAINT ck_beneficiario_fechas CHECK (fecha_baja IS NULL OR fecha_baja >= fecha_alta),
    -- a lo más una pareja (cónyuge, concubino o unión civil), un padre y una madre a la vez por titular, también en el
    -- historial: dos periodos del mismo vínculo no se traslapan (la baja vacía cuenta como abierta)
    CONSTRAINT ex_beneficiario_una_pareja EXCLUDE USING gist
               (titular_id WITH =, daterange(fecha_alta, fecha_baja) WITH &&) WHERE (parentesco IN ('CONY', 'CONC', 'UCIV')),
    CONSTRAINT ex_beneficiario_un_padre EXCLUDE USING gist
               (titular_id WITH =, parentesco WITH =, daterange(fecha_alta, fecha_baja) WITH &&) WHERE (parentesco IN ('PADR', 'MADR')),
    -- D1: un familiar tiene un titular a la vez; la baja con uno y el alta con otro el mismo día no se traslapan
    CONSTRAINT ex_beneficiario_un_titular EXCLUDE USING gist
               (familiar_id WITH =, daterange(fecha_alta, fecha_baja) WITH &&)
);
COMMENT ON TABLE beneficiario IS '[ASOCIATIVA] {derechohabiencia} Quién es beneficiario de quién y con qué parentesco, con historial';
CREATE UNIQUE INDEX uq_beneficiario_vigente ON beneficiario (titular_id, familiar_id) WHERE fecha_baja IS NULL;
CREATE INDEX ix_beneficiario_titular_id ON beneficiario (titular_id);
CREATE INDEX ix_beneficiario_familiar_id ON beneficiario (familiar_id);

CREATE TABLE adscripcion (
    adscripcion_id     SERIAL CONSTRAINT pk_adscripcion PRIMARY KEY,
    derechohabiente_id INTEGER     NOT NULL CONSTRAINT fk_adscripcion_derechohabiente REFERENCES derechohabiente,
    consultorio_id     INTEGER     NOT NULL CONSTRAINT fk_adscripcion_consultorio REFERENCES consultorio,
    turno              VARCHAR(10) NOT NULL CONSTRAINT ck_adscripcion_turno CHECK (turno IN ('matutino', 'vespertino')),
    fecha_inicio       DATE        NOT NULL,
    fecha_fin          DATE,
    CONSTRAINT ck_adscripcion_fechas CHECK (fecha_fin IS NULL OR fecha_fin >= fecha_inicio)
);
COMMENT ON TABLE adscripcion IS '[ASOCIATIVA] {derechohabiencia} Consultorio y turno asignados a la persona, con historial';
CREATE UNIQUE INDEX uq_adscripcion_vigente ON adscripcion (derechohabiente_id) WHERE fecha_fin IS NULL;
CREATE INDEX ix_adscripcion_derechohabiente_id ON adscripcion (derechohabiente_id);
CREATE INDEX ix_adscripcion_consultorio_id ON adscripcion (consultorio_id);
