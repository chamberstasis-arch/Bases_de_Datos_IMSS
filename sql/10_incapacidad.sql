-- Módulo 10: Incapacidades

CREATE TABLE incapacidad.tipo_incapacidad (
    tipo_incapacidad_id SERIAL CONSTRAINT pk_tipo_incapacidad PRIMARY KEY,
    clave               VARCHAR(5)  NOT NULL CONSTRAINT uq_tipo_incapacidad_clave UNIQUE
                        CONSTRAINT ck_tipo_incapacidad_clave CHECK (clave IN ('INI', 'SUB', 'REC')),
    nombre              VARCHAR(60) NOT NULL,
    descripcion         TEXT
);
COMMENT ON TABLE incapacidad.tipo_incapacidad IS '[ENTIDAD] Catálogo';

CREATE TABLE incapacidad.ramo_seguro (
    ramo_seguro_id SERIAL CONSTRAINT pk_ramo_seguro PRIMARY KEY,
    clave          VARCHAR(5)  NOT NULL CONSTRAINT uq_ramo_seguro_clave UNIQUE
                   CONSTRAINT ck_ramo_seguro_clave CHECK (clave IN ('EG', 'RT', 'MAT')),
    nombre         VARCHAR(60) NOT NULL,
    descripcion    TEXT
);
COMMENT ON TABLE incapacidad.ramo_seguro IS '[ENTIDAD] Catálogo';

CREATE TABLE incapacidad.incapacidad (
    incapacidad_id           SERIAL CONSTRAINT pk_incapacidad PRIMARY KEY,
    cita_id                  INTEGER     NOT NULL CONSTRAINT fk_incapacidad_cita REFERENCES consulta.cita,
    empleado_autoriza_id     INTEGER     NOT NULL CONSTRAINT fk_incapacidad_empleado REFERENCES personal.empleado,
    ramo_seguro_id           INTEGER     NOT NULL CONSTRAINT fk_incapacidad_ramo_seguro REFERENCES incapacidad.ramo_seguro,
    tipo_incapacidad_id      INTEGER     NOT NULL CONSTRAINT fk_incapacidad_tipo_incapacidad REFERENCES incapacidad.tipo_incapacidad,
    -- la inicial (INI) de la serie: vacía en la inicial; las subsecuentes (SUB) y recaídas (REC) apuntan a ella
    incapacidad_inicial_id   INTEGER     CONSTRAINT fk_incapacidad_inicial REFERENCES incapacidad.incapacidad,
    serie_folio              VARCHAR(20) NOT NULL CONSTRAINT uq_incapacidad_serie_folio UNIQUE,
    fecha_expedicion         DATE        NOT NULL CONSTRAINT ck_incapacidad_expedicion CHECK (fecha_expedicion <= CURRENT_DATE),
    fecha_inicio             DATE        NOT NULL,
    dias_autorizados         SMALLINT    NOT NULL CONSTRAINT ck_incapacidad_dias CHECK (dias_autorizados > 0),
    fecha_fin                DATE        GENERATED ALWAYS AS (fecha_inicio + dias_autorizados - 1) STORED,
    documento_identificacion VARCHAR(30) CONSTRAINT ck_incapacidad_documento CHECK (documento_identificacion IN
                             ('INE', 'pasaporte', 'cedula_profesional', 'licencia')),
    numero_identificacion    VARCHAR(30),
    CONSTRAINT ck_incapacidad_identificacion CHECK ((documento_identificacion IS NULL) = (numero_identificacion IS NULL)),
    CONSTRAINT ck_incapacidad_inicial_distinta CHECK (incapacidad_inicial_id <> incapacidad_id)
);
COMMENT ON TABLE incapacidad.incapacidad IS '[ENTIDAD]';
CREATE INDEX ix_incapacidad_cita_id ON incapacidad.incapacidad (cita_id);
CREATE INDEX ix_incapacidad_empleado_autoriza_id ON incapacidad.incapacidad (empleado_autoriza_id);
CREATE INDEX ix_incapacidad_ramo_seguro_id ON incapacidad.incapacidad (ramo_seguro_id);
CREATE INDEX ix_incapacidad_tipo_incapacidad_id ON incapacidad.incapacidad (tipo_incapacidad_id);
CREATE INDEX ix_incapacidad_incapacidad_inicial_id ON incapacidad.incapacidad (incapacidad_inicial_id);

CREATE TABLE incapacidad.cubre_empleo (
    incapacidad_id INTEGER CONSTRAINT fk_cubre_empleo_incapacidad REFERENCES incapacidad.incapacidad,
    afiliacion_id  INTEGER CONSTRAINT fk_cubre_empleo_afiliacion REFERENCES afiliacion.afiliacion,
    CONSTRAINT pk_cubre_empleo PRIMARY KEY (incapacidad_id, afiliacion_id)
);
COMMENT ON TABLE incapacidad.cubre_empleo IS '[PUENTE] Incapacidad N:M Afiliacion';
CREATE INDEX ix_cubre_empleo_afiliacion_id ON incapacidad.cubre_empleo (afiliacion_id);
