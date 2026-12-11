-- Módulo 6: Farmacia (la farmacia de una unidad es su área de categoría 'farmacia')

CREATE TABLE medicamento (
    medicamento_id     SERIAL CONSTRAINT pk_medicamento PRIMARY KEY,
    nombre             VARCHAR(120) NOT NULL,
    presentacion       VARCHAR(80)  NOT NULL,
    via_administracion VARCHAR(20)  NOT NULL CONSTRAINT ck_medicamento_via CHECK (via_administracion IN
                       ('oral', 'intravenosa', 'intramuscular', 'subcutanea', 'topica', 'inhalada', 'oftalmica',
                        'otica', 'rectal', 'sublingual', 'transdermica', 'vaginal', 'nasal', 'subdermica',
                        'intraperitoneal', 'intratecal', 'intrauterina',      -- D14: las que pide el catálogo ampliado
                        'intravitrea', 'epidural', 'intravesical', 'intraarticular', 'intralesional',
                        'intratraqueal', 'intradermica', 'bucal')),            -- la vía que dice la ficha del IMSS (M5)
    CONSTRAINT uq_medicamento_nombre_presentacion UNIQUE (nombre, presentacion)
);
COMMENT ON TABLE medicamento IS '[ENTIDAD] {farmacia} Medicamento del cuadro básico';

-- La farmacia de una unidad: su área de categoría 'farmacia' (M2). Una por área.
CREATE TABLE farmacia (
    farmacia_id    SERIAL      CONSTRAINT pk_farmacia PRIMARY KEY,
    area_unidad_id INTEGER     NOT NULL CONSTRAINT uq_farmacia_area_unidad UNIQUE
                               CONSTRAINT fk_farmacia_area_unidad REFERENCES area_unidad,
    nombre         VARCHAR(80) NOT NULL CONSTRAINT ck_farmacia_nombre CHECK (btrim(nombre) <> '')
);
COMMENT ON TABLE farmacia IS '[ENTIDAD] {farmacia} Farmacia de una unidad médica: su área de categoría farmacia';

CREATE TABLE receta (
    receta_id        SERIAL      CONSTRAINT pk_receta PRIMARY KEY,
    folio            VARCHAR(20) NOT NULL CONSTRAINT uq_receta_folio UNIQUE,
    cita_id          INTEGER     NOT NULL CONSTRAINT fk_receta_cita REFERENCES cita,
    fecha_expedicion TIMESTAMP   NOT NULL CONSTRAINT ck_receta_expedicion CHECK (fecha_expedicion::date <= CURRENT_DATE),
    fecha_vencimiento DATE       NOT NULL,       -- M8: hasta cuándo se puede surtir (por partes si hace falta)
    CONSTRAINT ck_receta_vencimiento CHECK (fecha_vencimiento >= fecha_expedicion::date)
);
COMMENT ON TABLE receta IS '[ENTIDAD] {farmacia} Prescripción emitida en una atención, con su plazo para surtirse';
CREATE INDEX ix_receta_cita_id ON receta (cita_id);

CREATE TABLE detalle_receta (
    detalle_receta_id SERIAL CONSTRAINT pk_detalle_receta PRIMARY KEY,
    receta_id         INTEGER     NOT NULL CONSTRAINT fk_detalle_receta_receta REFERENCES receta ON DELETE CASCADE,
    medicamento_id    INTEGER     NOT NULL CONSTRAINT fk_detalle_receta_medicamento REFERENCES medicamento,
    dosis             VARCHAR(40) NOT NULL,
    frecuencia        VARCHAR(40) NOT NULL,
    duracion_dias     SMALLINT    NOT NULL CONSTRAINT ck_detalle_receta_duracion CHECK (duracion_dias > 0),
    cantidad          SMALLINT    NOT NULL CONSTRAINT ck_detalle_receta_cantidad CHECK (cantidad > 0),
    CONSTRAINT ck_detalle_receta_indicacion CHECK (btrim(dosis) <> '' AND btrim(frecuencia) <> ''),
    CONSTRAINT uq_detalle_receta_receta_medicamento UNIQUE (receta_id, medicamento_id)
);
COMMENT ON TABLE detalle_receta IS '[ASOCIATIVA] {farmacia} Un medicamento recetado';
CREATE INDEX ix_detalle_receta_receta_id ON detalle_receta (receta_id);
CREATE INDEX ix_detalle_receta_medicamento_id ON detalle_receta (medicamento_id);

-- Cada entrega de piezas de un medicamento recetado: cuánto, en qué farmacia y cuándo (M7). Un renglón puede surtirse en
-- varias partes; lo entregado es la suma de sus surtidos. Sin borrado en cascada: un surtido es una constancia.
CREATE TABLE surtido (
    surtido_id        SERIAL      CONSTRAINT pk_surtido PRIMARY KEY,
    detalle_receta_id INTEGER     NOT NULL CONSTRAINT fk_surtido_detalle_receta REFERENCES detalle_receta,
    farmacia_id       INTEGER     NOT NULL CONSTRAINT fk_surtido_farmacia REFERENCES farmacia,
    fecha_hora        TIMESTAMP   NOT NULL CONSTRAINT ck_surtido_fecha CHECK (fecha_hora::date <= CURRENT_DATE),
    cantidad          SMALLINT    NOT NULL CONSTRAINT ck_surtido_cantidad CHECK (cantidad > 0)
);
COMMENT ON TABLE surtido IS '[ASOCIATIVA] {farmacia} Entrega de piezas de un medicamento recetado: cuánto, en qué farmacia y cuándo';
CREATE INDEX ix_surtido_detalle_receta_id ON surtido (detalle_receta_id);
CREATE INDEX ix_surtido_farmacia_id ON surtido (farmacia_id);
