-- Módulo 10: Incapacidades

-- Los empleos que ampara no se guardan: son las afiliaciones vigentes en fecha_inicio (vista v_incapacidad_empleo)
CREATE TABLE incapacidad (
    incapacidad_id           SERIAL      CONSTRAINT pk_incapacidad PRIMARY KEY,
    serie_folio              VARCHAR(20) NOT NULL CONSTRAINT uq_incapacidad_serie_folio UNIQUE,
    cita_id                  INTEGER     NOT NULL CONSTRAINT fk_incapacidad_cita REFERENCES cita,
    ramo_seguro              VARCHAR(3)  NOT NULL CONSTRAINT ck_incapacidad_ramo CHECK (ramo_seguro IN ('EG', 'RT', 'MAT')),
    tipo                     VARCHAR(3)  NOT NULL CONSTRAINT ck_incapacidad_tipo CHECK (tipo IN ('INI', 'SUB', 'REC')),
    fecha_expedicion         DATE        NOT NULL CONSTRAINT ck_incapacidad_expedicion CHECK (fecha_expedicion <= CURRENT_DATE),
    fecha_inicio             DATE        NOT NULL,
    dias_autorizados         SMALLINT    NOT NULL CONSTRAINT ck_incapacidad_dias CHECK (dias_autorizados > 0),
    fecha_fin                DATE        GENERATED ALWAYS AS (fecha_inicio + dias_autorizados - 1) STORED,
    -- la maternidad no tiene recaída (que sea de una mujer lo cuida el disparador)
    CONSTRAINT ck_incapacidad_maternidad CHECK (ramo_seguro <> 'MAT' OR tipo <> 'REC')
);
COMMENT ON TABLE incapacidad IS '[ENTIDAD] {incapacidad} Días de reposo autorizados en una atención';
CREATE INDEX ix_incapacidad_cita_id ON incapacidad (cita_id);
