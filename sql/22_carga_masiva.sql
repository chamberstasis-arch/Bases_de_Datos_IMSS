-- Carga MASIVA de datos ficticios: 1,000,000 derechohabientes (23 tablas)
-- ARCHIVO GENERADO por datos/generar_datos_inventados.py. Ejecutar desde la carpeta raíz del proyecto,
-- en una base con la estructura (sql/instalar_esquema.sql) y los catálogos depurados (sql/20):
--   psql -v ON_ERROR_STOP=1 -d imss -f sql/22_carga_masiva.sql
-- Volumen grande: fn_carga_masiva_inicio quita las llaves foráneas y los índices secundarios de estas
-- tablas y apaga sus disparadores (llaves primarias, UNIQUE y CHECK siguen activos); fn_carga_masiva_fin
-- los repone (la base revisa cada llave contra todas las filas) y exige todas las reglas en bloque
-- (fn_exigir_reglas: disparadores, cardinalidades del E-R y coherencia). Si algo falla, no se guarda nada.
\set ON_ERROR_STOP on
SET client_encoding = 'UTF8';
SET maintenance_work_mem = '1GB';
SET synchronous_commit = off;
BEGIN;
SET LOCAL imss.carga = 'on';

DO $$ BEGIN PERFORM fn_carga_masiva_inicio(ARRAY['consultorio', 'empleado', 'derechohabiente', 'beneficiario', 'adscripcion', 'afiliacion', 'cita', 'triage', 'receta', 'detalle_receta', 'surtido', 'solicitud_estudio', 'detalle_solicitud', 'resultado', 'cama', 'ingreso', 'asigna', 'medico_trata', 'egreso', 'expediente', 'nota_medica', 'signos_vitales', 'incapacidad']::regclass[]); END $$;

\echo '  consultorio'
\copy consultorio (consultorio_id, area_unidad_id, numero) FROM 'datos/csv_masiva/consultorio.csv' WITH (FORMAT csv, HEADER true)
\echo '  empleado'
\copy empleado (empleado_id, consultorio_id, especialidad_id, curp, nombres, primer_apellido, segundo_apellido, puesto, tipo_contrato, turno, cedula_profesional, cedula_especialidad, telefono, correo_electronico) FROM 'datos/csv_masiva/empleado.csv' WITH (FORMAT csv, HEADER true)
\echo '  derechohabiente'
\copy derechohabiente (derechohabiente_id, nss, agregado_medico, curp, nombres, primer_apellido, segundo_apellido, sexo, fecha_nacimiento, lugar_nacimiento, fecha_alta, fecha_defuncion, tipo_sangre, calle, numero_exterior, numero_interior, colonia, codigo_postal, ciudad, municipio, estado, telefono, correo_electronico) FROM 'datos/csv_masiva/derechohabiente.csv' WITH (FORMAT csv, HEADER true)
\echo '  beneficiario'
\copy beneficiario (beneficiario_id, titular_id, familiar_id, parentesco, fecha_alta, fecha_baja) FROM 'datos/csv_masiva/beneficiario.csv' WITH (FORMAT csv, HEADER true)
\echo '  adscripcion'
\copy adscripcion (adscripcion_id, derechohabiente_id, consultorio_id, turno, fecha_inicio, fecha_fin) FROM 'datos/csv_masiva/adscripcion.csv' WITH (FORMAT csv, HEADER true)
\echo '  afiliacion'
\copy afiliacion (afiliacion_id, derechohabiente_id, registro_patronal_id, modalidad_id, puesto_trabajo, fecha_alta, fecha_fin_vigencia, fecha_baja) FROM 'datos/csv_masiva/afiliacion.csv' WITH (FORMAT csv, HEADER true)
\echo '  cita'
\copy cita (cita_id, derechohabiente_id, area_unidad_id, empleado_id, fecha_hora, motivo, estatus, fecha_hora_egreso_urgencias, destino_urgencias) FROM 'datos/csv_masiva/cita.csv' WITH (FORMAT csv, HEADER true)
\echo '  triage'
\copy triage (triage_id, cita_id, fecha_hora_inicio, fecha_hora_fin, color, apertura_ocular, respuesta_verbal, respuesta_motora) FROM 'datos/csv_masiva/triage.csv' WITH (FORMAT csv, HEADER true)
\echo '  receta'
\copy receta (receta_id, cita_id, fecha_expedicion, fecha_vencimiento) FROM 'datos/csv_masiva/receta.csv' WITH (FORMAT csv, HEADER true)
\echo '  detalle_receta'
\copy detalle_receta (detalle_receta_id, receta_id, medicamento_id, dosis, frecuencia, duracion_dias, cantidad) FROM 'datos/csv_masiva/detalle_receta.csv' WITH (FORMAT csv, HEADER true)
\echo '  surtido'
\copy surtido (surtido_id, detalle_receta_id, farmacia_id, fecha_hora, cantidad) FROM 'datos/csv_masiva/surtido.csv' WITH (FORMAT csv, HEADER true)
\echo '  solicitud_estudio'
\copy solicitud_estudio (solicitud_estudio_id, cita_id, fecha_orden, diagnostico_presuntivo, fecha_hora_admision, fecha_hora_cancelacion) FROM 'datos/csv_masiva/solicitud_estudio.csv' WITH (FORMAT csv, HEADER true)
\echo '  detalle_solicitud'
\copy detalle_solicitud (detalle_solicitud_id, solicitud_estudio_id, estudio_id, cita_id, empleado_realiza_id, empleado_libera_id, metodo, fecha_hora_realizacion, fecha_hora_liberacion, fecha_hora_entrega, interpretacion, archivo) FROM 'datos/csv_masiva/detalle_solicitud.csv' WITH (FORMAT csv, HEADER true)
\echo '  resultado'
\copy resultado (resultado_id, detalle_solicitud_id, parametro_id, valor_numerico, valor_texto) FROM 'datos/csv_masiva/resultado.csv' WITH (FORMAT csv, HEADER true)
\echo '  cama'
\copy cama (cama_id, area_unidad_id, numero, censable, estatus) FROM 'datos/csv_masiva/cama.csv' WITH (FORMAT csv, HEADER true)
\echo '  ingreso'
\copy ingreso (ingreso_id, cita_id, fecha_hora_ingreso, via_procedencia, diagnostico_ingreso) FROM 'datos/csv_masiva/ingreso.csv' WITH (FORMAT csv, HEADER true)
\echo '  asigna'
\copy asigna (asigna_id, ingreso_id, cama_id, fecha_hora_inicio, fecha_hora_fin, motivo_cambio) FROM 'datos/csv_masiva/asigna.csv' WITH (FORMAT csv, HEADER true)
\echo '  medico_trata'
\copy medico_trata (medico_trata_id, ingreso_id, empleado_id, rol, fecha_hora_inicio, fecha_hora_fin) FROM 'datos/csv_masiva/medico_trata.csv' WITH (FORMAT csv, HEADER true)
\echo '  egreso'
\copy egreso (egreso_id, ingreso_id, fecha_hora_egreso, tipo_egreso, diagnostico_egreso, condicion_clinica, indicaciones, persona_recibe) FROM 'datos/csv_masiva/egreso.csv' WITH (FORMAT csv, HEADER true)
\echo '  expediente'
\copy expediente (expediente_id, derechohabiente_id, fecha_apertura) FROM 'datos/csv_masiva/expediente.csv' WITH (FORMAT csv, HEADER true)
\echo '  nota_medica'
\copy nota_medica (nota_medica_id, cita_id, expediente_id, empleado_id, tipo, fecha_hora, sintomas, diagnostico, pronostico, recomendaciones) FROM 'datos/csv_masiva/nota_medica.csv' WITH (FORMAT csv, HEADER true)
\echo '  signos_vitales'
\copy signos_vitales (signos_vitales_id, cita_id, fecha_hora, peso, talla, presion_sistolica, presion_diastolica, temperatura, frecuencia_cardiaca, frecuencia_respiratoria, glucosa, saturacion_oxigeno) FROM 'datos/csv_masiva/signos_vitales.csv' WITH (FORMAT csv, HEADER true)
\echo '  incapacidad'
\copy incapacidad (incapacidad_id, cita_id, ramo_seguro, tipo, fecha_expedicion, fecha_inicio, dias_autorizados) FROM 'datos/csv_masiva/incapacidad.csv' WITH (FORMAT csv, HEADER true)

-- Los IDs se insertaron explícitos: avanzar las secuencias.
DO $$
BEGIN
    PERFORM setval(pg_get_serial_sequence('consultorio', 'consultorio_id'), (SELECT max(consultorio_id) FROM consultorio));
    PERFORM setval(pg_get_serial_sequence('empleado', 'empleado_id'), (SELECT max(empleado_id) FROM empleado));
    PERFORM setval(pg_get_serial_sequence('derechohabiente', 'derechohabiente_id'), (SELECT max(derechohabiente_id) FROM derechohabiente));
    PERFORM setval(pg_get_serial_sequence('beneficiario', 'beneficiario_id'), (SELECT max(beneficiario_id) FROM beneficiario));
    PERFORM setval(pg_get_serial_sequence('adscripcion', 'adscripcion_id'), (SELECT max(adscripcion_id) FROM adscripcion));
    PERFORM setval(pg_get_serial_sequence('afiliacion', 'afiliacion_id'), (SELECT max(afiliacion_id) FROM afiliacion));
    PERFORM setval(pg_get_serial_sequence('cita', 'cita_id'), (SELECT max(cita_id) FROM cita));
    PERFORM setval(pg_get_serial_sequence('triage', 'triage_id'), (SELECT max(triage_id) FROM triage));
    PERFORM setval(pg_get_serial_sequence('receta', 'receta_id'), (SELECT max(receta_id) FROM receta));
    PERFORM setval(pg_get_serial_sequence('detalle_receta', 'detalle_receta_id'), (SELECT max(detalle_receta_id) FROM detalle_receta));
    PERFORM setval(pg_get_serial_sequence('surtido', 'surtido_id'), (SELECT max(surtido_id) FROM surtido));
    PERFORM setval(pg_get_serial_sequence('solicitud_estudio', 'solicitud_estudio_id'), (SELECT max(solicitud_estudio_id) FROM solicitud_estudio));
    PERFORM setval(pg_get_serial_sequence('detalle_solicitud', 'detalle_solicitud_id'), (SELECT max(detalle_solicitud_id) FROM detalle_solicitud));
    PERFORM setval(pg_get_serial_sequence('resultado', 'resultado_id'), (SELECT max(resultado_id) FROM resultado));
    PERFORM setval(pg_get_serial_sequence('cama', 'cama_id'), (SELECT max(cama_id) FROM cama));
    PERFORM setval(pg_get_serial_sequence('ingreso', 'ingreso_id'), (SELECT max(ingreso_id) FROM ingreso));
    PERFORM setval(pg_get_serial_sequence('asigna', 'asigna_id'), (SELECT max(asigna_id) FROM asigna));
    PERFORM setval(pg_get_serial_sequence('medico_trata', 'medico_trata_id'), (SELECT max(medico_trata_id) FROM medico_trata));
    PERFORM setval(pg_get_serial_sequence('egreso', 'egreso_id'), (SELECT max(egreso_id) FROM egreso));
    PERFORM setval(pg_get_serial_sequence('expediente', 'expediente_id'), (SELECT max(expediente_id) FROM expediente));
    PERFORM setval(pg_get_serial_sequence('nota_medica', 'nota_medica_id'), (SELECT max(nota_medica_id) FROM nota_medica));
    PERFORM setval(pg_get_serial_sequence('signos_vitales', 'signos_vitales_id'), (SELECT max(signos_vitales_id) FROM signos_vitales));
    PERFORM setval(pg_get_serial_sequence('incapacidad', 'incapacidad_id'), (SELECT max(incapacidad_id) FROM incapacidad));
END $$;

\echo '  índices, llaves foráneas y reglas del modelo'
DO $$ BEGIN PERFORM fn_carga_masiva_fin(); END $$;

COMMIT;
