-- Módulo 5: Consulta y urgencias

-- El tipo de cita no se guarda: sale de la categoría del área (vista v_cita)
CREATE TABLE cita (
    cita_id            SERIAL CONSTRAINT pk_cita PRIMARY KEY,
    derechohabiente_id INTEGER     NOT NULL CONSTRAINT fk_cita_derechohabiente REFERENCES derechohabiente,
    area_unidad_id     INTEGER     NOT NULL CONSTRAINT fk_cita_area_unidad REFERENCES area_unidad,
    empleado_matricula VARCHAR(12) CONSTRAINT fk_cita_empleado REFERENCES empleado,
    fecha_hora         TIMESTAMP   NOT NULL,
    motivo             TEXT,
    estatus            VARCHAR(12) NOT NULL CONSTRAINT ck_cita_estatus CHECK (estatus IN
                       ('programada', 'en_atencion', 'atendida', 'cancelada', 'no_asistio')),
    -- Solo en citas de urgencias (lo cuida el disparador de cita): cuándo y a dónde salió del servicio
    fecha_hora_egreso_urgencias TIMESTAMP,
    destino_urgencias  VARCHAR(20) CONSTRAINT ck_cita_destino_urgencias CHECK (destino_urgencias IN
                       ('alta_domicilio', 'hospitalizacion', 'traslado', 'alta_voluntaria', 'defuncion')),
    CONSTRAINT ck_cita_egreso_con_destino CHECK ((fecha_hora_egreso_urgencias IS NULL) = (destino_urgencias IS NULL)),
    CONSTRAINT ck_cita_egreso_despues CHECK (fecha_hora_egreso_urgencias IS NULL OR fecha_hora_egreso_urgencias >= fecha_hora),
    CONSTRAINT ck_cita_egreso_atendida CHECK (fecha_hora_egreso_urgencias IS NULL OR estatus = 'atendida')
);
COMMENT ON TABLE cita IS '[ENTIDAD] {consulta} Una atención a una persona en un servicio';
CREATE INDEX ix_cita_derechohabiente_id ON cita (derechohabiente_id, fecha_hora);
CREATE INDEX ix_cita_area_unidad_id ON cita (area_unidad_id, fecha_hora);
CREATE INDEX ix_cita_empleado_matricula ON cita (empleado_matricula, fecha_hora);

CREATE TABLE triage (
    triage_id         SERIAL CONSTRAINT pk_triage PRIMARY KEY,
    cita_id           INTEGER    NOT NULL CONSTRAINT fk_triage_cita REFERENCES cita,   -- solo citas de urgencias
    fecha_hora_inicio TIMESTAMP  NOT NULL,
    fecha_hora_fin    TIMESTAMP,
    color             VARCHAR(8) NOT NULL CONSTRAINT ck_triage_color CHECK (color IN ('rojo', 'naranja', 'amarillo', 'verde', 'azul')),
    apertura_ocular   SMALLINT   CONSTRAINT ck_triage_apertura_ocular CHECK (apertura_ocular BETWEEN 1 AND 4),
    respuesta_verbal  SMALLINT   CONSTRAINT ck_triage_respuesta_verbal CHECK (respuesta_verbal BETWEEN 1 AND 5),
    respuesta_motora  SMALLINT   CONSTRAINT ck_triage_respuesta_motora CHECK (respuesta_motora BETWEEN 1 AND 6),
    CONSTRAINT ck_triage_glasgow_completo CHECK (num_nulls(apertura_ocular, respuesta_verbal, respuesta_motora) IN (0, 3)),
    CONSTRAINT ck_triage_fechas CHECK (fecha_hora_fin IS NULL OR fecha_hora_fin >= fecha_hora_inicio)
);
COMMENT ON TABLE triage IS '[ENTIDAD] {consulta} Clasificación de gravedad al llegar a urgencias';
CREATE INDEX ix_triage_cita_id ON triage (cita_id);
