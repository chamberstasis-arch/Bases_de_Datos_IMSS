-- Módulo 8: Hospitalización

CREATE TABLE ingreso (
    ingreso_id          SERIAL CONSTRAINT pk_ingreso PRIMARY KEY,
    cita_id             INTEGER     NOT NULL CONSTRAINT fk_ingreso_cita REFERENCES cita,
    fecha_hora_ingreso  TIMESTAMP   NOT NULL,
    via_procedencia     VARCHAR(20) NOT NULL CONSTRAINT ck_ingreso_via CHECK (via_procedencia IN
                        ('urgencias', 'consulta_externa', 'traslado', 'programado')),
    diagnostico_ingreso TEXT        NOT NULL CONSTRAINT ck_ingreso_diagnostico CHECK (btrim(diagnostico_ingreso) <> '')
);
COMMENT ON TABLE ingreso IS '[ENTIDAD] {hospitalizacion} Entrada de una persona a hospitalización';
CREATE INDEX ix_ingreso_cita_id ON ingreso (cita_id);

CREATE TABLE egreso (
    egreso_id          SERIAL CONSTRAINT pk_egreso PRIMARY KEY,
    ingreso_id         INTEGER     NOT NULL CONSTRAINT uq_egreso_ingreso UNIQUE
                       CONSTRAINT fk_egreso_ingreso REFERENCES ingreso,
    fecha_hora_egreso  TIMESTAMP   NOT NULL,
    tipo_egreso        VARCHAR(20) NOT NULL CONSTRAINT ck_egreso_tipo CHECK (tipo_egreso IN
                       ('curacion', 'mejoria', 'traslado', 'alta_voluntaria', 'fuga', 'defuncion')),
    diagnostico_egreso TEXT        NOT NULL CONSTRAINT ck_egreso_diagnostico CHECK (btrim(diagnostico_egreso) <> ''),
    condicion_clinica  VARCHAR(20) CONSTRAINT ck_egreso_condicion CHECK (condicion_clinica IN
                       ('mejorado', 'estable', 'delicado', 'grave')),
    indicaciones       TEXT,
    persona_recibe     VARCHAR(120),
    CONSTRAINT ck_egreso_defuncion CHECK ((tipo_egreso = 'defuncion') = (condicion_clinica IS NULL))
);
COMMENT ON TABLE egreso IS '[ENTIDAD] {hospitalizacion} Salida de hospitalización';

-- Una cama está ocupada si tiene una asignación sin fecha_hora_fin (vista v_cama)
CREATE TABLE cama (
    cama_id        SERIAL CONSTRAINT pk_cama PRIMARY KEY,
    area_unidad_id INTEGER     NOT NULL CONSTRAINT fk_cama_area_unidad REFERENCES area_unidad,
    numero         VARCHAR(10) NOT NULL,
    censable       BOOLEAN     NOT NULL,
    estatus        VARCHAR(15) NOT NULL CONSTRAINT ck_cama_estatus CHECK (estatus IN ('disponible', 'mantenimiento', 'bloqueada')),
    CONSTRAINT uq_cama_area_numero UNIQUE (area_unidad_id, numero)
);
COMMENT ON TABLE cama IS '[ENTIDAD] {hospitalizacion} Cama de un servicio';
CREATE INDEX ix_cama_area_unidad_id ON cama (area_unidad_id);

CREATE TABLE asigna (
    asigna_id         SERIAL CONSTRAINT pk_asigna PRIMARY KEY,
    ingreso_id        INTEGER   NOT NULL CONSTRAINT fk_asigna_ingreso REFERENCES ingreso,
    cama_id           INTEGER   NOT NULL CONSTRAINT fk_asigna_cama REFERENCES cama,
    fecha_hora_inicio TIMESTAMP NOT NULL,
    fecha_hora_fin    TIMESTAMP,
    motivo_cambio     VARCHAR(120),
    CONSTRAINT ck_asigna_fechas CHECK (fecha_hora_fin IS NULL OR fecha_hora_fin > fecha_hora_inicio),
    CONSTRAINT ex_asigna_cama_sin_traslape EXCLUDE USING gist
               (cama_id WITH =, tsrange(fecha_hora_inicio, fecha_hora_fin) WITH &&)
);
COMMENT ON TABLE asigna IS '[ASOCIATIVA] {hospitalizacion} Qué cama ocupó un ingreso y cuándo';
CREATE UNIQUE INDEX uq_asigna_cama_ocupada ON asigna (cama_id) WHERE fecha_hora_fin IS NULL;
CREATE UNIQUE INDEX uq_asigna_ingreso_activo ON asigna (ingreso_id) WHERE fecha_hora_fin IS NULL;
CREATE INDEX ix_asigna_ingreso_id ON asigna (ingreso_id);
CREATE INDEX ix_asigna_cama_id ON asigna (cama_id);

CREATE TABLE medico_trata (
    medico_trata_id   SERIAL CONSTRAINT pk_medico_trata PRIMARY KEY,
    ingreso_id        INTEGER     NOT NULL CONSTRAINT fk_medico_trata_ingreso REFERENCES ingreso,
    empleado_matricula VARCHAR(12) NOT NULL CONSTRAINT fk_medico_trata_empleado REFERENCES empleado,
    rol               VARCHAR(20) NOT NULL CONSTRAINT ck_medico_trata_rol CHECK (rol IN ('tratante', 'residente', 'interconsultante')),
    fecha_hora_inicio TIMESTAMP   NOT NULL,
    fecha_hora_fin    TIMESTAMP,
    CONSTRAINT ck_medico_trata_fechas CHECK (fecha_hora_fin IS NULL OR fecha_hora_fin >= fecha_hora_inicio),
    -- un solo médico tratante a la vez en cada ingreso (residentes e interconsultantes pueden ser varios)
    CONSTRAINT ex_medico_trata_un_tratante EXCLUDE USING gist
               (ingreso_id WITH =, tsrange(fecha_hora_inicio, fecha_hora_fin) WITH &&) WHERE (rol = 'tratante')
);
COMMENT ON TABLE medico_trata IS '[ASOCIATIVA] {hospitalizacion} Médicos que atienden un ingreso y en qué papel';
CREATE INDEX ix_medico_trata_ingreso_id ON medico_trata (ingreso_id);
CREATE INDEX ix_medico_trata_empleado_matricula ON medico_trata (empleado_matricula);
