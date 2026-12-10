-- Módulo 9: Expediente clínico

-- El expediente guarda las notas médicas del paciente (NOM-004): cada nota pertenece a un expediente y es el
-- resultado de una cita de esa misma persona (lo exige tg_validar de nota_medica). Los signos vitales se toman
-- durante la cita y se consultan por ella.
CREATE TABLE expediente (
    expediente_id      SERIAL CONSTRAINT pk_expediente PRIMARY KEY,
    derechohabiente_id INTEGER NOT NULL CONSTRAINT uq_expediente_derechohabiente UNIQUE
                       CONSTRAINT fk_expediente_derechohabiente REFERENCES derechohabiente,
    fecha_apertura     DATE    NOT NULL CONSTRAINT ck_expediente_apertura CHECK (fecha_apertura <= CURRENT_DATE)
);
COMMENT ON TABLE expediente IS '[ENTIDAD] {expediente} Carpeta clínica de una persona';
CREATE INDEX ix_expediente_derechohabiente_id ON expediente (derechohabiente_id);

CREATE TABLE nota_medica (
    nota_medica_id  SERIAL CONSTRAINT pk_nota_medica PRIMARY KEY,
    cita_id         INTEGER     NOT NULL CONSTRAINT fk_nota_medica_cita REFERENCES cita,
    expediente_id   INTEGER     NOT NULL CONSTRAINT fk_nota_medica_expediente REFERENCES expediente,
    empleado_matricula VARCHAR(12) NOT NULL CONSTRAINT fk_nota_medica_empleado REFERENCES empleado,
    tipo            VARCHAR(20) NOT NULL CONSTRAINT ck_nota_medica_tipo CHECK (tipo IN
                    ('historia_clinica', 'inicial', 'evolucion', 'interconsulta', 'referencia_traslado',
                     'contrarreferencia', 'control_prenatal', 'control_nino_sano', 'control_cronico', 'salud_trabajo',
                     'choque_reanimacion', 'observacion', 'egreso')),
    fecha_hora      TIMESTAMP   NOT NULL,
    sintomas        TEXT,
    diagnostico     TEXT        NOT NULL CONSTRAINT ck_nota_medica_diagnostico CHECK (btrim(diagnostico) <> ''),
    pronostico      TEXT,
    recomendaciones TEXT
);
COMMENT ON TABLE nota_medica IS '[ENTIDAD] {expediente} Lo que el médico escribe de una atención';
CREATE INDEX ix_nota_medica_expediente_id ON nota_medica (expediente_id, fecha_hora);
CREATE INDEX ix_nota_medica_cita_id ON nota_medica (cita_id);
CREATE INDEX ix_nota_medica_empleado_matricula ON nota_medica (empleado_matricula);

CREATE TABLE signos_vitales (
    signos_vitales_id       SERIAL CONSTRAINT pk_signos_vitales PRIMARY KEY,
    cita_id                 INTEGER       NOT NULL CONSTRAINT fk_signos_vitales_cita REFERENCES cita,
    fecha_hora              TIMESTAMP     NOT NULL,
    peso                    NUMERIC(5, 2) CONSTRAINT ck_signos_vitales_peso CHECK (peso > 0 AND peso <= 400),
    talla                   NUMERIC(3, 2) CONSTRAINT ck_signos_vitales_talla CHECK (talla BETWEEN 0.30 AND 2.50),
    presion_sistolica       SMALLINT      CONSTRAINT ck_signos_vitales_sistolica CHECK (presion_sistolica BETWEEN 50 AND 300),
    presion_diastolica      SMALLINT      CONSTRAINT ck_signos_vitales_diastolica CHECK (presion_diastolica BETWEEN 20 AND 200),
    temperatura             NUMERIC(4, 1) CONSTRAINT ck_signos_vitales_temperatura CHECK (temperatura BETWEEN 30 AND 45),
    frecuencia_cardiaca     SMALLINT      CONSTRAINT ck_signos_vitales_cardiaca CHECK (frecuencia_cardiaca BETWEEN 20 AND 250),
    frecuencia_respiratoria SMALLINT      CONSTRAINT ck_signos_vitales_respiratoria CHECK (frecuencia_respiratoria BETWEEN 4 AND 80),
    glucosa                 SMALLINT      CONSTRAINT ck_signos_vitales_glucosa CHECK (glucosa BETWEEN 10 AND 1000),
    saturacion_oxigeno      SMALLINT      CONSTRAINT ck_signos_vitales_saturacion CHECK (saturacion_oxigeno BETWEEN 0 AND 100),
    imc                     NUMERIC(5, 2) GENERATED ALWAYS AS (CASE WHEN talla > 0 THEN round(peso / (talla * talla), 2) END) STORED,
    CONSTRAINT ck_signos_vitales_presion CHECK (presion_diastolica < presion_sistolica),
    CONSTRAINT ck_signos_vitales_presion_completa CHECK ((presion_sistolica IS NULL) = (presion_diastolica IS NULL)),
    CONSTRAINT ck_signos_vitales_con_medida CHECK (num_nonnulls(peso, talla, presion_sistolica, presion_diastolica, temperatura,
                                                                frecuencia_cardiaca, frecuencia_respiratoria, glucosa,
                                                                saturacion_oxigeno) > 0)
);
COMMENT ON TABLE signos_vitales IS '[ENTIDAD] {expediente} Una toma de signos vitales y somatometría durante una atención';
CREATE INDEX ix_signos_vitales_cita_id ON signos_vitales (cita_id, fecha_hora);
