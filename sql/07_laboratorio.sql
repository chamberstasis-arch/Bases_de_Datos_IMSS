-- Módulo 7: Laboratorio y gabinete

CREATE TABLE estudio (
    estudio_id     SERIAL CONSTRAINT pk_estudio PRIMARY KEY,
    area_medica_id INTEGER      NOT NULL CONSTRAINT fk_estudio_area_medica REFERENCES area_medica,
    nombre         VARCHAR(120) NOT NULL CONSTRAINT uq_estudio_nombre UNIQUE,
    preparacion    TEXT
);
COMMENT ON TABLE estudio IS '[ENTIDAD] {laboratorio} Estudio de laboratorio o gabinete que se puede pedir';
CREATE INDEX ix_estudio_area_medica_id ON estudio (area_medica_id);

-- Un renglón por rango de referencia: si el rango cambia con el sexo o la edad, el parámetro se repite (Hemoglobina
-- para hombres y para mujeres) y cada estudio lleva todos sus renglones; el resultado usa el que corresponde al
-- paciente. sexo A: ambos. Edades en años cumplidos; edad_max vacía: sin tope.
CREATE TABLE parametro (
    parametro_id    SERIAL CONSTRAINT pk_parametro PRIMARY KEY,
    nombre          VARCHAR(80) NOT NULL,
    unidad_medida   VARCHAR(20),
    sexo            CHAR(1)     NOT NULL DEFAULT 'A' CONSTRAINT ck_parametro_sexo CHECK (sexo IN ('H', 'M', 'A')),
    edad_min        SMALLINT    NOT NULL DEFAULT 0 CONSTRAINT ck_parametro_edad_min CHECK (edad_min >= 0),
    edad_max        SMALLINT,
    valor_ref_min   NUMERIC(10, 3),
    valor_ref_max   NUMERIC(10, 3),
    valor_ref_texto VARCHAR(80),
    CONSTRAINT ck_parametro_rango CHECK (valor_ref_min IS NULL OR valor_ref_max IS NULL OR valor_ref_min <= valor_ref_max),
    CONSTRAINT ck_parametro_edades CHECK (edad_max IS NULL OR edad_max >= edad_min),
    CONSTRAINT uq_parametro_nombre_sexo_edad UNIQUE (nombre, sexo, edad_min)
);
COMMENT ON TABLE parametro IS '[ENTIDAD] {laboratorio} Valor que se mide y su rango de referencia';

CREATE TABLE bloque (
    bloque_id SERIAL CONSTRAINT pk_bloque PRIMARY KEY,
    nombre    VARCHAR(80) NOT NULL CONSTRAINT uq_bloque_nombre UNIQUE
);
COMMENT ON TABLE bloque IS '[ENTIDAD] {laboratorio} Sección de un informe de resultados';

CREATE TABLE detalle_estudio (
    detalle_estudio_id SERIAL CONSTRAINT pk_detalle_estudio PRIMARY KEY,
    estudio_id         INTEGER NOT NULL CONSTRAINT fk_detalle_estudio_estudio REFERENCES estudio ON DELETE CASCADE,
    parametro_id       INTEGER NOT NULL CONSTRAINT fk_detalle_estudio_parametro REFERENCES parametro,
    bloque_id          INTEGER CONSTRAINT fk_detalle_estudio_bloque REFERENCES bloque,
    CONSTRAINT uq_detalle_estudio_estudio_parametro UNIQUE (estudio_id, parametro_id)
);
COMMENT ON TABLE detalle_estudio IS '[ASOCIATIVA] {laboratorio} Qué parámetros lleva un estudio y en qué sección del informe';
CREATE INDEX ix_detalle_estudio_estudio_id ON detalle_estudio (estudio_id);
CREATE INDEX ix_detalle_estudio_parametro_id ON detalle_estudio (parametro_id);
CREATE INDEX ix_detalle_estudio_bloque_id ON detalle_estudio (bloque_id);

CREATE TABLE solicitud_estudio (
    solicitud_estudio_id   SERIAL CONSTRAINT pk_solicitud_estudio PRIMARY KEY,
    cita_id                INTEGER     NOT NULL CONSTRAINT fk_solicitud_estudio_cita REFERENCES cita,
    folio                  VARCHAR(20) NOT NULL CONSTRAINT uq_solicitud_estudio_folio UNIQUE,
    fecha_orden            DATE        NOT NULL,
    diagnostico_presuntivo TEXT        NOT NULL,
    fecha_hora_admision    TIMESTAMP,
    fecha_hora_cancelacion TIMESTAMP,   -- el estatus se calcula en v_solicitud_estudio
    CONSTRAINT ck_solicitud_estudio_cancelacion CHECK (fecha_hora_cancelacion IS NULL OR fecha_hora_admision IS NULL),
    CONSTRAINT ck_solicitud_estudio_cancelacion_fecha CHECK (fecha_hora_cancelacion IS NULL OR fecha_hora_cancelacion::date >= fecha_orden)
);
COMMENT ON TABLE solicitud_estudio IS '[ENTIDAD] {laboratorio} Orden de estudios emitida en una atención';
CREATE INDEX ix_solicitud_estudio_cita_id ON solicitud_estudio (cita_id);

-- Cada estudio se realiza, se libera y se entrega, en ese orden; cada paso exige el anterior. interpretacion y archivo
-- son del informe de gabinete.
CREATE TABLE detalle_solicitud (
    detalle_solicitud_id   SERIAL CONSTRAINT pk_detalle_solicitud PRIMARY KEY,
    solicitud_estudio_id   INTEGER NOT NULL CONSTRAINT fk_detalle_solicitud_solicitud_estudio REFERENCES solicitud_estudio,
    estudio_id             INTEGER NOT NULL CONSTRAINT fk_detalle_solicitud_estudio REFERENCES estudio,
    empleado_realiza_id    INTEGER CONSTRAINT fk_detalle_solicitud_empleado_realiza REFERENCES empleado,
    empleado_libera_id     INTEGER CONSTRAINT fk_detalle_solicitud_empleado_libera REFERENCES empleado,
    metodo                 VARCHAR(80),
    fecha_hora_realizacion TIMESTAMP,
    fecha_hora_liberacion  TIMESTAMP,
    fecha_hora_entrega     TIMESTAMP,
    interpretacion         TEXT,
    archivo                VARCHAR(255),
    CONSTRAINT uq_detalle_solicitud_solicitud_estudio UNIQUE (solicitud_estudio_id, estudio_id),
    CONSTRAINT ck_detalle_solicitud_realiza CHECK ((empleado_realiza_id IS NULL) = (fecha_hora_realizacion IS NULL)),
    CONSTRAINT ck_detalle_solicitud_libera CHECK ((empleado_libera_id IS NULL) = (fecha_hora_liberacion IS NULL)),
    CONSTRAINT ck_detalle_solicitud_fechas CHECK (
        (fecha_hora_liberacion IS NULL OR (fecha_hora_realizacion IS NOT NULL AND fecha_hora_liberacion >= fecha_hora_realizacion))
        AND (fecha_hora_entrega IS NULL OR (fecha_hora_liberacion IS NOT NULL AND fecha_hora_entrega >= fecha_hora_liberacion)))
);
COMMENT ON TABLE detalle_solicitud IS '[ASOCIATIVA] {laboratorio} Un estudio pedido, quién lo hizo y su avance';
CREATE INDEX ix_detalle_solicitud_solicitud_estudio_id ON detalle_solicitud (solicitud_estudio_id);
CREATE INDEX ix_detalle_solicitud_estudio_id ON detalle_solicitud (estudio_id);
CREATE INDEX ix_detalle_solicitud_empleado_realiza_id ON detalle_solicitud (empleado_realiza_id);
CREATE INDEX ix_detalle_solicitud_empleado_libera_id ON detalle_solicitud (empleado_libera_id);

CREATE TABLE resultado (
    resultado_id         SERIAL CONSTRAINT pk_resultado PRIMARY KEY,
    detalle_solicitud_id INTEGER NOT NULL CONSTRAINT fk_resultado_detalle_solicitud REFERENCES detalle_solicitud,
    parametro_id         INTEGER NOT NULL CONSTRAINT fk_resultado_parametro REFERENCES parametro,
    valor_numerico       NUMERIC(10, 3),
    valor_texto          VARCHAR(80),
    CONSTRAINT ck_resultado_con_valor CHECK (valor_numerico IS NOT NULL OR valor_texto IS NOT NULL),
    CONSTRAINT uq_resultado_detalle_parametro UNIQUE (detalle_solicitud_id, parametro_id)
);
COMMENT ON TABLE resultado IS '[ASOCIATIVA] {laboratorio} Valor obtenido de un parámetro en un estudio pedido';
CREATE INDEX ix_resultado_detalle_solicitud_id ON resultado (detalle_solicitud_id);
CREATE INDEX ix_resultado_parametro_id ON resultado (parametro_id);
