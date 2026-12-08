-- Módulo 10: Incapacidades

-- Los empleos que ampara no se guardan: son las afiliaciones vigentes en fecha_inicio (vista v_incapacidad_empleo)
CREATE TABLE incapacidad (
    incapacidad_id           SERIAL CONSTRAINT pk_incapacidad PRIMARY KEY,
    cita_id                  INTEGER     NOT NULL CONSTRAINT fk_incapacidad_cita REFERENCES cita,
    serie_folio              VARCHAR(20) NOT NULL CONSTRAINT uq_incapacidad_serie_folio UNIQUE,
    ramo_seguro              VARCHAR(3)  NOT NULL CONSTRAINT ck_incapacidad_ramo CHECK (ramo_seguro IN ('EG', 'RT', 'MAT')),
    tipo                     VARCHAR(3)  NOT NULL CONSTRAINT ck_incapacidad_tipo CHECK (tipo IN ('INI', 'SUB', 'REC')),
    fecha_expedicion         DATE        NOT NULL CONSTRAINT ck_incapacidad_expedicion CHECK (fecha_expedicion <= CURRENT_DATE),
    fecha_inicio             DATE        NOT NULL,
    dias_autorizados         SMALLINT    NOT NULL CONSTRAINT ck_incapacidad_dias CHECK (dias_autorizados > 0),
    fecha_fin                DATE        GENERATED ALWAYS AS (fecha_inicio + dias_autorizados - 1) STORED,
    documento_identificacion VARCHAR(30) CONSTRAINT ck_incapacidad_documento CHECK (documento_identificacion IN
                             ('INE', 'pasaporte', 'cedula_profesional', 'licencia')),
    numero_identificacion    VARCHAR(30),
    CONSTRAINT ck_incapacidad_identificacion CHECK ((documento_identificacion IS NULL) = (numero_identificacion IS NULL))
);
COMMENT ON TABLE incapacidad IS '[ENTIDAD] {incapacidad} Días de reposo autorizados en una atención';
CREATE INDEX ix_incapacidad_cita_id ON incapacidad (cita_id);
