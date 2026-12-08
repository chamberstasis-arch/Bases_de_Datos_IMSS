-- Módulo 2: Personal

CREATE TABLE personal.especialidad (
    especialidad_id SERIAL CONSTRAINT pk_especialidad PRIMARY KEY,
    nombre          VARCHAR(80) NOT NULL CONSTRAINT uq_especialidad_nombre UNIQUE
);
COMMENT ON TABLE personal.especialidad IS '[ENTIDAD] Catálogo';

CREATE TABLE personal.empleado (
    empleado_id         SERIAL CONSTRAINT pk_empleado PRIMARY KEY,
    area_unidad_id      INTEGER     CONSTRAINT fk_empleado_area_unidad REFERENCES organizacion.area_unidad,
    especialidad_id     INTEGER     CONSTRAINT fk_empleado_especialidad REFERENCES personal.especialidad,
    -- consultorio y turno que atiende hoy (solo médicos; sin historial: las citas pasadas guardan a su médico)
    consultorio_id      INTEGER     CONSTRAINT fk_empleado_consultorio REFERENCES organizacion.consultorio,
    turno               VARCHAR(10) CONSTRAINT ck_empleado_turno CHECK (turno IN ('matutino', 'vespertino')),
    matricula          VARCHAR(12) NOT NULL CONSTRAINT uq_empleado_matricula UNIQUE,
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
    cedula_profesional  VARCHAR(10) CONSTRAINT uq_empleado_cedula_profesional UNIQUE,
    cedula_especialidad VARCHAR(10) CONSTRAINT uq_empleado_cedula_especialidad UNIQUE,
    telefono            VARCHAR(15)  CONSTRAINT ck_empleado_telefono CHECK (telefono ~ '^[0-9]{10}$'),
    correo_electronico  VARCHAR(100) CONSTRAINT ck_empleado_correo CHECK (correo_electronico ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'),
    CONSTRAINT ck_empleado_medico_con_cedula CHECK (puesto <> 'medico' OR cedula_profesional IS NOT NULL),
    CONSTRAINT ck_empleado_especialidad_con_cedula CHECK (especialidad_id IS NULL OR cedula_especialidad IS NOT NULL),
    CONSTRAINT ck_empleado_consultorio_turno CHECK ((consultorio_id IS NULL) = (turno IS NULL)),
    CONSTRAINT ck_empleado_consultorio_medico CHECK (consultorio_id IS NULL OR puesto = 'medico'),
    CONSTRAINT uq_empleado_consultorio_turno UNIQUE (consultorio_id, turno)
);
COMMENT ON TABLE personal.empleado IS '[ENTIDAD]';
CREATE INDEX ix_empleado_area_unidad_id ON personal.empleado (area_unidad_id);
CREATE INDEX ix_empleado_especialidad_id ON personal.empleado (especialidad_id);
CREATE INDEX ix_empleado_consultorio_id ON personal.empleado (consultorio_id);
