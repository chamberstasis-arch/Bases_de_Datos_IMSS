-- Módulo 7: Laboratorio y gabinete

CREATE TABLE laboratorio.estudio (
    estudio_id     SERIAL CONSTRAINT pk_estudio PRIMARY KEY,
    area_medica_id INTEGER      NOT NULL CONSTRAINT fk_estudio_area_medica REFERENCES organizacion.area_medica,
    nombre         VARCHAR(120) NOT NULL CONSTRAINT uq_estudio_nombre UNIQUE,
    tipo           VARCHAR(12)  NOT NULL CONSTRAINT ck_estudio_tipo CHECK (tipo IN ('laboratorio', 'gabinete')),
    indicaciones   TEXT
);
COMMENT ON TABLE laboratorio.estudio IS '[ENTIDAD] Catálogo';
CREATE INDEX ix_estudio_area_medica_id ON laboratorio.estudio (area_medica_id);

-- Un renglón por rango de referencia: si el rango cambia con el sexo o la edad, el parámetro se repite (Hemoglobina
-- para hombres y para mujeres) y cada estudio lleva todos sus renglones; el resultado usa el que corresponde al
-- paciente. sexo A: ambos. Edades en años cumplidos; edad_max vacía: sin tope.
CREATE TABLE laboratorio.parametro (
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
COMMENT ON TABLE laboratorio.parametro IS '[ENTIDAD] Catálogo';

CREATE TABLE laboratorio.bloque (
    bloque_id SERIAL CONSTRAINT pk_bloque PRIMARY KEY,
    nombre    VARCHAR(80) NOT NULL CONSTRAINT uq_bloque_nombre UNIQUE
);
COMMENT ON TABLE laboratorio.bloque IS '[ENTIDAD] Catálogo';

CREATE TABLE laboratorio.detalle_estudio (
    detalle_estudio_id SERIAL CONSTRAINT pk_detalle_estudio PRIMARY KEY,
    estudio_id         INTEGER NOT NULL CONSTRAINT fk_detalle_estudio_estudio REFERENCES laboratorio.estudio ON DELETE CASCADE,
    parametro_id       INTEGER NOT NULL CONSTRAINT fk_detalle_estudio_parametro REFERENCES laboratorio.parametro,
    bloque_id          INTEGER CONSTRAINT fk_detalle_estudio_bloque REFERENCES laboratorio.bloque,
    CONSTRAINT uq_detalle_estudio_estudio_parametro UNIQUE (estudio_id, parametro_id)
);
COMMENT ON TABLE laboratorio.detalle_estudio IS '[ASOCIATIVA] Estudio N:M Parametro';
CREATE INDEX ix_detalle_estudio_estudio_id ON laboratorio.detalle_estudio (estudio_id);
CREATE INDEX ix_detalle_estudio_parametro_id ON laboratorio.detalle_estudio (parametro_id);
CREATE INDEX ix_detalle_estudio_bloque_id ON laboratorio.detalle_estudio (bloque_id);

CREATE TABLE laboratorio.solicitud_estudio (
    solicitud_estudio_id    SERIAL CONSTRAINT pk_solicitud_estudio PRIMARY KEY,
    cita_id                 INTEGER     NOT NULL CONSTRAINT fk_solicitud_estudio_cita REFERENCES consulta.cita,
    area_unidad_id          INTEGER     NOT NULL CONSTRAINT fk_solicitud_estudio_area_unidad REFERENCES organizacion.area_unidad,
    empleado_captura_id     INTEGER     CONSTRAINT fk_solicitud_estudio_empleado REFERENCES personal.empleado,
    folio_solicitud         VARCHAR(20) NOT NULL CONSTRAINT uq_solicitud_estudio_folio UNIQUE,
    fecha_orden             DATE        NOT NULL,
    tipo_solicitud          VARCHAR(12) NOT NULL CONSTRAINT ck_solicitud_estudio_tipo CHECK (tipo_solicitud IN ('laboratorio', 'gabinete')),
    diagnostico_presuntivo  TEXT        NOT NULL,
    complemento_diagnostico TEXT,
    fecha_hora_admision     TIMESTAMP,
    estado                  VARCHAR(12) NOT NULL CONSTRAINT ck_solicitud_estudio_estado CHECK (estado IN
                            ('solicitada', 'recibida', 'en_proceso', 'completada', 'cancelada'))
);
COMMENT ON TABLE laboratorio.solicitud_estudio IS '[ENTIDAD]';
CREATE INDEX ix_solicitud_estudio_cita_id ON laboratorio.solicitud_estudio (cita_id);
CREATE INDEX ix_solicitud_estudio_area_unidad_id ON laboratorio.solicitud_estudio (area_unidad_id);
CREATE INDEX ix_solicitud_estudio_empleado_captura_id ON laboratorio.solicitud_estudio (empleado_captura_id);

CREATE TABLE laboratorio.detalle_solicitud (
    detalle_solicitud_id SERIAL CONSTRAINT pk_detalle_solicitud PRIMARY KEY,
    solicitud_estudio_id INTEGER NOT NULL CONSTRAINT fk_detalle_solicitud_solicitud_estudio REFERENCES laboratorio.solicitud_estudio,
    estudio_id           INTEGER NOT NULL CONSTRAINT fk_detalle_solicitud_estudio REFERENCES laboratorio.estudio,
    area_unidad_id       INTEGER NOT NULL CONSTRAINT fk_detalle_solicitud_area_unidad REFERENCES organizacion.area_unidad,
    empleado_libera_id     INTEGER CONSTRAINT fk_detalle_solicitud_empleado REFERENCES personal.empleado,
    empleado_realiza_id    INTEGER CONSTRAINT fk_detalle_solicitud_empleado_realiza REFERENCES personal.empleado,
    metodo                 VARCHAR(80),
    fecha_hora_realizacion TIMESTAMP,
    fecha_hora_validacion  TIMESTAMP,
    fecha_hora_entrega     TIMESTAMP,
    -- Cada estudio se realiza (Realiza), se valida (Libera) y se entrega, en ese orden; cada paso exige el anterior
    CONSTRAINT ck_detalle_solicitud_realiza CHECK ((empleado_realiza_id IS NULL) = (fecha_hora_realizacion IS NULL)),
    CONSTRAINT ck_detalle_solicitud_libera CHECK ((empleado_libera_id IS NULL) = (fecha_hora_validacion IS NULL)),
    CONSTRAINT ck_detalle_solicitud_fechas CHECK (
        (fecha_hora_validacion IS NULL OR (fecha_hora_realizacion IS NOT NULL AND fecha_hora_validacion >= fecha_hora_realizacion))
        AND (fecha_hora_entrega IS NULL OR (fecha_hora_validacion IS NOT NULL AND fecha_hora_entrega >= fecha_hora_validacion)))
);
COMMENT ON TABLE laboratorio.detalle_solicitud IS '[ASOCIATIVA] Solicitud_estudio N:M Estudio';
CREATE INDEX ix_detalle_solicitud_solicitud_estudio_id ON laboratorio.detalle_solicitud (solicitud_estudio_id);
CREATE INDEX ix_detalle_solicitud_estudio_id ON laboratorio.detalle_solicitud (estudio_id);
CREATE INDEX ix_detalle_solicitud_area_unidad_id ON laboratorio.detalle_solicitud (area_unidad_id);
CREATE INDEX ix_detalle_solicitud_empleado_libera_id ON laboratorio.detalle_solicitud (empleado_libera_id);
CREATE INDEX ix_detalle_solicitud_empleado_realiza_id ON laboratorio.detalle_solicitud (empleado_realiza_id);

CREATE TABLE laboratorio.detalle_laboratorio (
    detalle_solicitud_id INTEGER CONSTRAINT pk_detalle_laboratorio PRIMARY KEY
                         CONSTRAINT fk_detalle_laboratorio_detalle_solicitud REFERENCES laboratorio.detalle_solicitud ON DELETE CASCADE
);
COMMENT ON TABLE laboratorio.detalle_laboratorio IS '[SUBTIPO] ES Detalle_solicitud';

CREATE TABLE laboratorio.detalle_gabinete (
    detalle_solicitud_id INTEGER CONSTRAINT pk_detalle_gabinete PRIMARY KEY
                         CONSTRAINT fk_detalle_gabinete_detalle_solicitud REFERENCES laboratorio.detalle_solicitud ON DELETE CASCADE,
    interpretacion       TEXT,
    archivo              VARCHAR(255)
);
COMMENT ON TABLE laboratorio.detalle_gabinete IS '[SUBTIPO] ES Detalle_solicitud';

CREATE TABLE laboratorio.resultado (
    resultado_id         SERIAL CONSTRAINT pk_resultado PRIMARY KEY,
    detalle_solicitud_id INTEGER NOT NULL CONSTRAINT fk_resultado_detalle_laboratorio REFERENCES laboratorio.detalle_laboratorio,
    detalle_estudio_id   INTEGER NOT NULL CONSTRAINT fk_resultado_detalle_estudio REFERENCES laboratorio.detalle_estudio,
    valor_numerico       NUMERIC(10, 3),
    valor_texto          VARCHAR(80),
    CONSTRAINT ck_resultado_con_valor CHECK (valor_numerico IS NOT NULL OR valor_texto IS NOT NULL),
    CONSTRAINT uq_resultado_detalle UNIQUE (detalle_solicitud_id, detalle_estudio_id)
);
COMMENT ON TABLE laboratorio.resultado IS '[ASOCIATIVA] Detalle_laboratorio N:M Detalle_estudio';
CREATE INDEX ix_resultado_detalle_solicitud_id ON laboratorio.resultado (detalle_solicitud_id);
CREATE INDEX ix_resultado_detalle_estudio_id ON laboratorio.resultado (detalle_estudio_id);
