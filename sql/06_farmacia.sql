-- Módulo 6: Farmacia (la farmacia de una unidad es su área de categoría 'farmacia')

CREATE TABLE medicamento (
    medicamento_id     SERIAL CONSTRAINT pk_medicamento PRIMARY KEY,
    nombre             VARCHAR(120) NOT NULL,
    presentacion       VARCHAR(80)  NOT NULL,
    via_administracion VARCHAR(20)  NOT NULL CONSTRAINT ck_medicamento_via CHECK (via_administracion IN
                       ('oral', 'intravenosa', 'intramuscular', 'subcutanea', 'topica', 'inhalada', 'oftalmica',
                        'otica', 'rectal', 'sublingual')),
    dosis_maxima_dia   VARCHAR(60)  NOT NULL,
    uso                VARCHAR(12)  NOT NULL CONSTRAINT ck_medicamento_uso CHECK (uso IN ('ambulatorio', 'urgencias')),
    riesgo_embarazo    CHAR(1)      NOT NULL CONSTRAINT ck_medicamento_riesgo_embarazo
                                    CHECK (riesgo_embarazo IN ('A', 'B', 'C', 'D', 'X')),
    CONSTRAINT uq_medicamento_nombre_presentacion UNIQUE (nombre, presentacion)
);
COMMENT ON TABLE medicamento IS '[ENTIDAD] {farmacia} Medicamento del cuadro básico';
COMMENT ON COLUMN medicamento.dosis_maxima_dia IS 'Dosis máxima al día según el Compendio Nacional de Insumos para la Salud 2025';
COMMENT ON COLUMN medicamento.uso IS 'ambulatorio: se receta para casa; urgencias: solo se aplica durante la atención';
COMMENT ON COLUMN medicamento.riesgo_embarazo IS 'Categoría de riesgo en el embarazo (A, B, C, D o X) según el CNIS 2025';

CREATE TABLE receta (
    receta_id        SERIAL      CONSTRAINT pk_receta PRIMARY KEY,
    folio            VARCHAR(20) NOT NULL CONSTRAINT uq_receta_folio UNIQUE,
    cita_id          INTEGER     NOT NULL CONSTRAINT fk_receta_cita REFERENCES cita,
    fecha_expedicion TIMESTAMP   NOT NULL CONSTRAINT ck_receta_expedicion CHECK (fecha_expedicion::date <= CURRENT_DATE),
    fecha_surtido    TIMESTAMP,
    CONSTRAINT ck_receta_surtido CHECK (fecha_surtido IS NULL OR fecha_surtido >= fecha_expedicion)
);
COMMENT ON TABLE receta IS '[ENTIDAD] {farmacia} Prescripción emitida en una atención';
CREATE INDEX ix_receta_cita_id ON receta (cita_id);

CREATE TABLE detalle_receta (
    detalle_receta_id SERIAL CONSTRAINT pk_detalle_receta PRIMARY KEY,
    receta_id         INTEGER     NOT NULL CONSTRAINT fk_detalle_receta_receta REFERENCES receta ON DELETE CASCADE,
    medicamento_id    INTEGER     NOT NULL CONSTRAINT fk_detalle_receta_medicamento REFERENCES medicamento,
    dosis             VARCHAR(40) NOT NULL,
    frecuencia        VARCHAR(40) NOT NULL,
    duracion_dias     SMALLINT    NOT NULL CONSTRAINT ck_detalle_receta_duracion CHECK (duracion_dias > 0),
    cantidad          SMALLINT    NOT NULL CONSTRAINT ck_detalle_receta_cantidad CHECK (cantidad > 0),
    cantidad_surtida  SMALLINT    NOT NULL,
    CONSTRAINT ck_detalle_receta_surtida CHECK (cantidad_surtida BETWEEN 0 AND cantidad),
    CONSTRAINT ck_detalle_receta_indicacion CHECK (btrim(dosis) <> '' AND btrim(frecuencia) <> ''),
    CONSTRAINT uq_detalle_receta_receta_medicamento UNIQUE (receta_id, medicamento_id)
);
COMMENT ON TABLE detalle_receta IS '[ASOCIATIVA] {farmacia} Un medicamento recetado y cuánto se surtió';
CREATE INDEX ix_detalle_receta_receta_id ON detalle_receta (receta_id);
CREATE INDEX ix_detalle_receta_medicamento_id ON detalle_receta (medicamento_id);
