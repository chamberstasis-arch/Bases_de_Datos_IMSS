-- Módulo 5: Consulta y urgencias

CREATE TABLE consulta.cita (
    cita_id            SERIAL CONSTRAINT pk_cita PRIMARY KEY,
    derechohabiente_id INTEGER     NOT NULL CONSTRAINT fk_cita_derechohabiente REFERENCES derechohabiencia.derechohabiente,
    area_unidad_id     INTEGER     NOT NULL CONSTRAINT fk_cita_area_unidad REFERENCES organizacion.area_unidad,
    consultorio_id     INTEGER     CONSTRAINT fk_cita_consultorio REFERENCES organizacion.consultorio,
    empleado_id        INTEGER     CONSTRAINT fk_cita_empleado REFERENCES personal.empleado,
    -- cita que la originó (referencia o seguimiento); vacía si no viene de otra, como la primera consulta o urgencias
    cita_origen_id     INTEGER     CONSTRAINT fk_cita_cita_origen REFERENCES consulta.cita,
    fecha_hora         TIMESTAMP   NOT NULL,
    -- tipo: v15 dice VARCHAR(15), pero 'medicina_familiar' mide 17 (docs/arquitectura.md §5.1, desviación 1)
    tipo               VARCHAR(20) NOT NULL CONSTRAINT ck_cita_tipo CHECK (tipo IN ('medicina_familiar', 'especialidad', 'urgencia')),
    motivo             TEXT,
    estado             VARCHAR(12) NOT NULL CONSTRAINT ck_cita_estado CHECK (estado IN
                       ('programada', 'en_atencion', 'atendida', 'cancelada', 'no_asistio')),
    CONSTRAINT ck_cita_origen_distinta CHECK (cita_origen_id <> cita_id)
);
COMMENT ON TABLE consulta.cita IS '[ENTIDAD] Origen de urgencia, receta, estudios, ingreso e incapacidad';
CREATE INDEX ix_cita_derechohabiente_id ON consulta.cita (derechohabiente_id, fecha_hora);
CREATE INDEX ix_cita_area_unidad_id ON consulta.cita (area_unidad_id, fecha_hora);
CREATE INDEX ix_cita_consultorio_id ON consulta.cita (consultorio_id);
CREATE INDEX ix_cita_empleado_id ON consulta.cita (empleado_id);
CREATE INDEX ix_cita_cita_origen_id ON consulta.cita (cita_origen_id);

CREATE TABLE consulta.urgencia (
    cita_id           INTEGER CONSTRAINT pk_urgencia PRIMARY KEY
                      CONSTRAINT fk_urgencia_cita REFERENCES consulta.cita ON DELETE CASCADE,
    fecha_hora_egreso TIMESTAMP,
    destino           VARCHAR(20) CONSTRAINT ck_urgencia_destino CHECK (destino IN
                      ('alta_domicilio', 'hospitalizacion', 'traslado', 'alta_voluntaria', 'defuncion'))
);
COMMENT ON TABLE consulta.urgencia IS '[SUBTIPO] Cita de tipo urgencia';

CREATE TABLE consulta.triage (
    triage_id           SERIAL CONSTRAINT pk_triage PRIMARY KEY,
    cita_id             INTEGER    NOT NULL CONSTRAINT fk_triage_urgencia REFERENCES consulta.urgencia,
    fecha_hora_inicio   TIMESTAMP  NOT NULL,
    fecha_hora_fin      TIMESTAMP,
    motivo_atencion     TEXT       NOT NULL,
    color               VARCHAR(8) NOT NULL CONSTRAINT ck_triage_color CHECK (color IN ('rojo', 'naranja', 'amarillo', 'verde', 'azul')),
    apertura_ocular     SMALLINT      CONSTRAINT ck_triage_apertura_ocular CHECK (apertura_ocular BETWEEN 1 AND 4),
    respuesta_verbal    SMALLINT      CONSTRAINT ck_triage_respuesta_verbal CHECK (respuesta_verbal BETWEEN 1 AND 5),
    respuesta_motora    SMALLINT      CONSTRAINT ck_triage_respuesta_motora CHECK (respuesta_motora BETWEEN 1 AND 6),
    peso                NUMERIC(5, 2) CONSTRAINT ck_triage_peso CHECK (peso > 0 AND peso <= 400),
    talla               NUMERIC(3, 2) CONSTRAINT ck_triage_talla CHECK (talla BETWEEN 0.30 AND 2.50),
    presion_arterial    VARCHAR(7)    CONSTRAINT ck_triage_presion CHECK (presion_arterial ~ '^[0-9]{2,3}/[0-9]{2,3}$'),
    temperatura         NUMERIC(4, 1) CONSTRAINT ck_triage_temperatura CHECK (temperatura BETWEEN 30 AND 45),
    frecuencia_cardiaca SMALLINT      CONSTRAINT ck_triage_frecuencia CHECK (frecuencia_cardiaca BETWEEN 20 AND 250),
    glucosa             SMALLINT      CONSTRAINT ck_triage_glucosa CHECK (glucosa BETWEEN 10 AND 1000),
    saturacion_oxigeno  SMALLINT      CONSTRAINT ck_triage_saturacion CHECK (saturacion_oxigeno BETWEEN 0 AND 100),
    CONSTRAINT ck_triage_fechas CHECK (fecha_hora_fin IS NULL OR fecha_hora_fin >= fecha_hora_inicio)
);
COMMENT ON TABLE consulta.triage IS '[ENTIDAD] Una urgencia puede tener varios';
CREATE INDEX ix_triage_cita_id ON consulta.triage (cita_id);
