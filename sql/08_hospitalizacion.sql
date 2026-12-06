-- Módulo 8: Hospitalización

CREATE TABLE hospitalizacion.ingreso (
    ingreso_id          SERIAL CONSTRAINT pk_ingreso PRIMARY KEY,
    cita_id             INTEGER     NOT NULL CONSTRAINT fk_ingreso_cita REFERENCES consulta.cita,
    fecha_hora_ingreso  TIMESTAMP   NOT NULL,
    via_procedencia     VARCHAR(20) NOT NULL CONSTRAINT ck_ingreso_via CHECK (via_procedencia IN
                        ('urgencias', 'consulta_externa', 'traslado', 'programado')),
    motivo_ingreso      TEXT        NOT NULL,
    diagnostico_ingreso TEXT        NOT NULL
);
COMMENT ON TABLE hospitalizacion.ingreso IS '[ENTIDAD]';
CREATE INDEX ix_ingreso_cita_id ON hospitalizacion.ingreso (cita_id);

CREATE TABLE hospitalizacion.egreso (
    egreso_id          SERIAL CONSTRAINT pk_egreso PRIMARY KEY,
    ingreso_id         INTEGER     NOT NULL CONSTRAINT uq_egreso_ingreso UNIQUE
                       CONSTRAINT fk_egreso_ingreso REFERENCES hospitalizacion.ingreso,
    fecha_hora         TIMESTAMP   NOT NULL,
    tipo_egreso        VARCHAR(20) NOT NULL CONSTRAINT ck_egreso_tipo CHECK (tipo_egreso IN
                       ('curacion', 'mejoria', 'traslado', 'alta_voluntaria', 'fuga', 'defuncion')),
    diagnostico_egreso TEXT        NOT NULL,
    condicion_clinica  VARCHAR(20) NOT NULL CONSTRAINT ck_egreso_condicion CHECK (condicion_clinica IN
                       ('mejorado', 'estable', 'delicado', 'grave', 'fallecido')),
    indicaciones       TEXT,
    persona_recibe     VARCHAR(120),
    CONSTRAINT ck_egreso_defuncion CHECK ((tipo_egreso = 'defuncion') = (condicion_clinica = 'fallecido'))
);
COMMENT ON TABLE hospitalizacion.egreso IS '[ENTIDAD] Concluye el ingreso (1 : 0..1)';

CREATE TABLE hospitalizacion.cama (
    cama_id          SERIAL CONSTRAINT pk_cama PRIMARY KEY,
    area_unidad_id   INTEGER     NOT NULL CONSTRAINT fk_cama_area_unidad REFERENCES organizacion.area_unidad,
    numero           VARCHAR(10) NOT NULL,
    ubicacion        VARCHAR(60),
    censable         BOOLEAN     NOT NULL,
    estado_operativo VARCHAR(15) NOT NULL CONSTRAINT ck_cama_estado CHECK (estado_operativo IN
                     ('disponible', 'ocupada', 'mantenimiento', 'bloqueada')),
    CONSTRAINT uq_cama_area_numero UNIQUE (area_unidad_id, numero)
);
COMMENT ON TABLE hospitalizacion.cama IS '[ENTIDAD]';
CREATE INDEX ix_cama_area_unidad_id ON hospitalizacion.cama (area_unidad_id);

CREATE TABLE hospitalizacion.asigna (
    asigna_id         SERIAL CONSTRAINT pk_asigna PRIMARY KEY,
    ingreso_id        INTEGER   NOT NULL CONSTRAINT fk_asigna_ingreso REFERENCES hospitalizacion.ingreso,
    cama_id           INTEGER   NOT NULL CONSTRAINT fk_asigna_cama REFERENCES hospitalizacion.cama,
    fecha_hora_inicio TIMESTAMP NOT NULL,
    fecha_hora_fin    TIMESTAMP,
    motivo_cambio     VARCHAR(120),
    CONSTRAINT ck_asigna_fechas CHECK (fecha_hora_fin IS NULL OR fecha_hora_fin > fecha_hora_inicio),
    CONSTRAINT ex_asigna_cama_sin_traslape EXCLUDE USING gist
               (cama_id WITH =, tsrange(fecha_hora_inicio, fecha_hora_fin) WITH &&)
);
COMMENT ON TABLE hospitalizacion.asigna IS '[ASOCIATIVA] Ingreso N:M Cama, con historial';
CREATE UNIQUE INDEX uq_asigna_cama_ocupada ON hospitalizacion.asigna (cama_id) WHERE fecha_hora_fin IS NULL;
CREATE UNIQUE INDEX uq_asigna_ingreso_activo ON hospitalizacion.asigna (ingreso_id) WHERE fecha_hora_fin IS NULL;
CREATE INDEX ix_asigna_ingreso_id ON hospitalizacion.asigna (ingreso_id);
CREATE INDEX ix_asigna_cama_id ON hospitalizacion.asigna (cama_id);

CREATE TABLE hospitalizacion.medico_trata (
    medico_trata_id   SERIAL CONSTRAINT pk_medico_trata PRIMARY KEY,
    -- rol: v15 dice VARCHAR(15), pero 'interconsultante' mide 16 (docs/arquitectura.md §5.1, desviación 2)
    ingreso_id        INTEGER     NOT NULL CONSTRAINT fk_medico_trata_ingreso REFERENCES hospitalizacion.ingreso,
    empleado_id       INTEGER     NOT NULL CONSTRAINT fk_medico_trata_empleado REFERENCES personal.empleado,
    rol               VARCHAR(20) NOT NULL CONSTRAINT ck_medico_trata_rol CHECK (rol IN ('tratante', 'residente', 'interconsultante')),
    fecha_hora_inicio TIMESTAMP   NOT NULL,
    fecha_hora_fin    TIMESTAMP,
    CONSTRAINT ck_medico_trata_fechas CHECK (fecha_hora_fin IS NULL OR fecha_hora_fin >= fecha_hora_inicio)
);
COMMENT ON TABLE hospitalizacion.medico_trata IS '[ASOCIATIVA] Ingreso N:M Empleado (médico)';
CREATE INDEX ix_medico_trata_ingreso_id ON hospitalizacion.medico_trata (ingreso_id);
CREATE INDEX ix_medico_trata_empleado_id ON hospitalizacion.medico_trata (empleado_id);
