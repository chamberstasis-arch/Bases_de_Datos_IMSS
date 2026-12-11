-- Módulo 2: Personal

CREATE TABLE especialidad (
    especialidad_id SERIAL CONSTRAINT pk_especialidad PRIMARY KEY,
    nombre          VARCHAR(80) NOT NULL CONSTRAINT uq_especialidad_nombre UNIQUE
);
COMMENT ON TABLE especialidad IS '[ENTIDAD] {personal} Especialidad médica';

CREATE TABLE empleado (
    empleado_id         SERIAL      CONSTRAINT pk_empleado PRIMARY KEY,   -- el número de la matrícula
    consultorio_id      INTEGER     CONSTRAINT fk_empleado_consultorio REFERENCES consultorio,  -- su área y unidad son las del consultorio
    especialidad_id     INTEGER     CONSTRAINT fk_empleado_especialidad REFERENCES especialidad,
    curp                CHAR(18)    NOT NULL CONSTRAINT uq_empleado_curp UNIQUE
                        CONSTRAINT ck_empleado_curp CHECK (curp ~ '^[A-Z]{4}[0-9]{6}[HM][A-Z]{5}[A-Z0-9][0-9]$'),
    nombres             VARCHAR(80) NOT NULL,
    primer_apellido     VARCHAR(60) NOT NULL,
    segundo_apellido    VARCHAR(60),
    puesto              VARCHAR(40) NOT NULL CONSTRAINT ck_empleado_puesto CHECK (puesto IN
                        ('medico', 'enfermeria', 'laboratorista', 'tecnico_radiologo', 'quimico', 'farmaceutico',
                         'asistente_medica', 'trabajo_social', 'administrativo')),
    tipo_contrato       VARCHAR(20) NOT NULL CONSTRAINT ck_empleado_tipo_contrato CHECK (tipo_contrato IN
                        ('base', 'confianza', 'eventual', 'sustituto', 'residente')),
    turno               VARCHAR(10) NOT NULL CONSTRAINT ck_empleado_turno CHECK (turno IN ('matutino', 'vespertino', 'nocturno')),
    cedula_profesional  VARCHAR(10) CONSTRAINT uq_empleado_cedula_profesional UNIQUE,
    cedula_especialidad VARCHAR(10) CONSTRAINT uq_empleado_cedula_especialidad UNIQUE,
    telefono            VARCHAR(15)  CONSTRAINT ck_empleado_telefono CHECK (telefono ~ '^[0-9]{10}$'),
    correo_electronico  VARCHAR(100) CONSTRAINT ck_empleado_correo CHECK (correo_electronico ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'),
    CONSTRAINT ck_empleado_curp_digito CHECK (right(curp, 1) = fn_curp_digito(curp)),
    CONSTRAINT ck_empleado_nombre CHECK (btrim(nombres) <> '' AND btrim(primer_apellido) <> ''),
    CONSTRAINT ck_empleado_medico_con_cedula CHECK (puesto <> 'medico' OR cedula_profesional IS NOT NULL),
    CONSTRAINT ck_empleado_especialidad_con_cedula CHECK (especialidad_id IS NULL OR cedula_especialidad IS NOT NULL)
);
COMMENT ON TABLE empleado IS '[ENTIDAD] {personal} Persona que trabaja en el IMSS';
CREATE INDEX ix_empleado_consultorio_id ON empleado (consultorio_id);
CREATE INDEX ix_empleado_especialidad_id ON empleado (especialidad_id);
