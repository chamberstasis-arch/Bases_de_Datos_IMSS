-- Módulo 7: Laboratorio y gabinete

-- El estudio no pertenece a un área: lo pueden pedir y hacer varias. El área que lo pide sale de la cita de la
-- solicitud, y la que lo realiza, de la cita de realización (detalle_solicitud.cita_id). Es el supertipo: todo
-- estudio es de laboratorio o de gabinete (uno solo, lo cuidan los disparadores de sql/11), y eso decide cómo se
-- libera (gabinete con interpretación) y en qué citas se agenda. nivel_atencion_minimo: el nivel de la unidad
-- más baja que lo puede realizar (el primer nivel no hace tomografía ni resonancia).
CREATE TABLE estudio (
    estudio_id            SERIAL CONSTRAINT pk_estudio PRIMARY KEY,
    clave                 VARCHAR(12)  NOT NULL CONSTRAINT uq_estudio_clave UNIQUE,
    nombre                VARCHAR(160) NOT NULL CONSTRAINT uq_estudio_nombre UNIQUE,
    nivel_atencion_minimo SMALLINT     NOT NULL CONSTRAINT ck_estudio_nivel CHECK (nivel_atencion_minimo BETWEEN 1 AND 3),
    preparacion           TEXT         NOT NULL
);
COMMENT ON TABLE estudio IS '[ENTIDAD] {laboratorio} Estudio de laboratorio o gabinete que se puede pedir (supertipo)';

CREATE TABLE estudio_laboratorio (
    estudio_id INTEGER     CONSTRAINT pk_estudio_laboratorio PRIMARY KEY
                           CONSTRAINT fk_estudio_laboratorio_estudio REFERENCES estudio ON DELETE CASCADE,
    grupo      VARCHAR(60) NOT NULL,
    muestra    VARCHAR(40) NOT NULL
);
COMMENT ON TABLE estudio_laboratorio IS '[ENTIDAD] {laboratorio} Subtipo del estudio: el que se hace sobre una muestra y lleva parámetros';

CREATE TABLE estudio_gabinete (
    estudio_id     INTEGER     CONSTRAINT pk_estudio_gabinete PRIMARY KEY
                               CONSTRAINT fk_estudio_gabinete_estudio REFERENCES estudio ON DELETE CASCADE,
    modalidad      VARCHAR(40) NOT NULL,
    medio_contraste BOOLEAN    NOT NULL
);
COMMENT ON TABLE estudio_gabinete IS '[ENTIDAD] {laboratorio} Subtipo del estudio: imagen o prueba funcional que se libera con interpretación';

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
    valor_ref_texto VARCHAR(160),
    CONSTRAINT ck_parametro_rango CHECK (valor_ref_min IS NULL OR valor_ref_max IS NULL OR valor_ref_min <= valor_ref_max),
    CONSTRAINT ck_parametro_edades CHECK (edad_max IS NULL OR edad_max >= edad_min),
    CONSTRAINT ck_parametro_con_referencia CHECK (num_nonnulls(valor_ref_min, valor_ref_max, valor_ref_texto) > 0),
    CONSTRAINT uq_parametro_nombre_sexo_edad UNIQUE (nombre, sexo, edad_min)
);
COMMENT ON TABLE parametro IS '[ENTIDAD] {laboratorio} Valor que se mide y su rango de referencia';

CREATE TABLE detalle_estudio (
    detalle_estudio_id SERIAL CONSTRAINT pk_detalle_estudio PRIMARY KEY,
    estudio_id         INTEGER NOT NULL CONSTRAINT fk_detalle_estudio_estudio_laboratorio REFERENCES estudio_laboratorio ON DELETE CASCADE,
    parametro_id       INTEGER NOT NULL CONSTRAINT fk_detalle_estudio_parametro REFERENCES parametro,
    CONSTRAINT uq_detalle_estudio_estudio_parametro UNIQUE (estudio_id, parametro_id)
);
COMMENT ON TABLE detalle_estudio IS '[ASOCIATIVA] {laboratorio} Qué parámetros lleva un estudio de laboratorio';
CREATE INDEX ix_detalle_estudio_estudio_id ON detalle_estudio (estudio_id);
CREATE INDEX ix_detalle_estudio_parametro_id ON detalle_estudio (parametro_id);

CREATE TABLE solicitud_estudio (
    solicitud_estudio_id   SERIAL      CONSTRAINT pk_solicitud_estudio PRIMARY KEY,
    folio                  VARCHAR(20) NOT NULL CONSTRAINT uq_solicitud_estudio_folio UNIQUE,
    cita_id                INTEGER     NOT NULL CONSTRAINT fk_solicitud_estudio_cita REFERENCES cita,
    fecha_orden            DATE        NOT NULL,
    diagnostico_presuntivo TEXT        NOT NULL,
    fecha_hora_admision    TIMESTAMP,
    fecha_hora_cancelacion TIMESTAMP,   -- el estatus se calcula en v_solicitud_estudio
    CONSTRAINT ck_solicitud_estudio_diagnostico CHECK (btrim(diagnostico_presuntivo) <> ''),
    CONSTRAINT ck_solicitud_estudio_cancelacion CHECK (fecha_hora_cancelacion IS NULL OR fecha_hora_admision IS NULL),
    CONSTRAINT ck_solicitud_estudio_cancelacion_fecha CHECK (fecha_hora_cancelacion IS NULL OR fecha_hora_cancelacion::date >= fecha_orden)
);
COMMENT ON TABLE solicitud_estudio IS '[ENTIDAD] {laboratorio} Orden de estudios emitida en una atención';
CREATE INDEX ix_solicitud_estudio_cita_id ON solicitud_estudio (cita_id);

-- Cada estudio se realiza, se libera y se entrega, en ese orden; cada paso exige el anterior. interpretacion y archivo
-- son del informe de gabinete.
-- Dos citas con papeles distintos: la que pide el estudio (solicitud_estudio.cita_id) y la que lo realiza
-- (cita_id, vacía mientras no se agenda). En una cita de laboratorio o gabinete se hacen varios estudios; en urgencias
-- se realizan en la misma cita que los pide. cita.fecha_hora es la hora agendada; fecha_hora_realizacion, la real.
CREATE TABLE detalle_solicitud (
    detalle_solicitud_id   SERIAL CONSTRAINT pk_detalle_solicitud PRIMARY KEY,
    solicitud_estudio_id   INTEGER NOT NULL CONSTRAINT fk_detalle_solicitud_solicitud_estudio REFERENCES solicitud_estudio,
    estudio_id             INTEGER NOT NULL CONSTRAINT fk_detalle_solicitud_estudio REFERENCES estudio,
    cita_id                INTEGER CONSTRAINT fk_detalle_solicitud_cita REFERENCES cita,
    empleado_realiza_matricula VARCHAR(12) CONSTRAINT fk_detalle_solicitud_empleado_realiza REFERENCES empleado,
    empleado_libera_matricula  VARCHAR(12) CONSTRAINT fk_detalle_solicitud_empleado_libera REFERENCES empleado,
    metodo                 VARCHAR(80),
    fecha_hora_realizacion TIMESTAMP,
    fecha_hora_liberacion  TIMESTAMP,
    fecha_hora_entrega     TIMESTAMP,
    interpretacion         TEXT,
    archivo                VARCHAR(255),
    CONSTRAINT uq_detalle_solicitud_solicitud_estudio UNIQUE (solicitud_estudio_id, estudio_id),
    CONSTRAINT ck_detalle_solicitud_cita CHECK (fecha_hora_realizacion IS NULL OR cita_id IS NOT NULL),
    CONSTRAINT ck_detalle_solicitud_realiza CHECK ((empleado_realiza_matricula IS NULL) = (fecha_hora_realizacion IS NULL)),
    CONSTRAINT ck_detalle_solicitud_libera CHECK ((empleado_libera_matricula IS NULL) = (fecha_hora_liberacion IS NULL)),
    CONSTRAINT ck_detalle_solicitud_fechas CHECK (
        (fecha_hora_liberacion IS NULL OR (fecha_hora_realizacion IS NOT NULL AND fecha_hora_liberacion >= fecha_hora_realizacion))
        AND (fecha_hora_entrega IS NULL OR (fecha_hora_liberacion IS NOT NULL AND fecha_hora_entrega >= fecha_hora_liberacion)))
);
COMMENT ON TABLE detalle_solicitud IS '[ASOCIATIVA] {laboratorio} Un estudio pedido, la cita en que se realiza, quién lo hizo y su avance';
CREATE INDEX ix_detalle_solicitud_solicitud_estudio_id ON detalle_solicitud (solicitud_estudio_id);
CREATE INDEX ix_detalle_solicitud_estudio_id ON detalle_solicitud (estudio_id);
CREATE INDEX ix_detalle_solicitud_cita_id ON detalle_solicitud (cita_id);
CREATE INDEX ix_detalle_solicitud_empleado_realiza_matricula ON detalle_solicitud (empleado_realiza_matricula);
CREATE INDEX ix_detalle_solicitud_empleado_libera_matricula ON detalle_solicitud (empleado_libera_matricula);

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
