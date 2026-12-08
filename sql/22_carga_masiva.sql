-- Carga MASIVA de datos ficticios: 1,000,000 derechohabientes (33 tablas)
-- ARCHIVO GENERADO por datos/generar_datos_inventados.py. Ejecutar desde la carpeta raíz del proyecto,
-- en una base con la estructura (sql/instalar_esquema.sql) y los catálogos del zip (sql/20):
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

DO $$ BEGIN PERFORM public.fn_carga_masiva_inicio(ARRAY['organizacion.consultorio', 'personal.empleado', 'derechohabiencia.derechohabiente', 'derechohabiencia.asegurado', 'derechohabiencia.beneficiario', 'derechohabiencia.adscripcion', 'afiliacion.afiliacion', 'derechohabiencia.registro_beneficiario', 'consulta.cita', 'consulta.urgencia', 'consulta.triage', 'farmacia.farmacia', 'farmacia.almacena', 'farmacia.receta', 'farmacia.detalle_receta', 'laboratorio.solicitud_estudio', 'laboratorio.detalle_solicitud', 'laboratorio.detalle_laboratorio', 'laboratorio.detalle_gabinete', 'laboratorio.resultado', 'hospitalizacion.cama', 'hospitalizacion.ingreso', 'hospitalizacion.asigna', 'hospitalizacion.medico_trata', 'hospitalizacion.egreso', 'expediente.expediente', 'expediente.alergia_expediente', 'expediente.padecimiento_expediente', 'expediente.nota_medica', 'expediente.nota_consulta', 'expediente.nota_urgencia', 'incapacidad.incapacidad', 'incapacidad.cubre_empleo']::regclass[]); END $$;

\echo '  organizacion.consultorio'
\copy organizacion.consultorio (consultorio_id, area_unidad_id, numero) FROM 'datos/csv_masiva/organizacion.consultorio.csv' WITH (FORMAT csv, HEADER true)
\echo '  personal.empleado'
\copy personal.empleado (empleado_id, area_unidad_id, especialidad_id, matricula, curp, nombres, primer_apellido, segundo_apellido, puesto, tipo_contrato, cedula_profesional, cedula_especialidad, telefono, correo_electronico, consultorio_id, turno) FROM 'datos/csv_masiva/personal.empleado.csv' WITH (FORMAT csv, HEADER true)
\echo '  derechohabiencia.derechohabiente'
\copy derechohabiencia.derechohabiente (derechohabiente_id, curp, nombres, primer_apellido, segundo_apellido, sexo, fecha_nacimiento, lugar_nacimiento, estatus, calle, numero_exterior, numero_interior, colonia, codigo_postal, ciudad, municipio, estado, telefono, correo_electronico) FROM 'datos/csv_masiva/derechohabiencia.derechohabiente.csv' WITH (FORMAT csv, HEADER true)
\echo '  derechohabiencia.asegurado'
\copy derechohabiencia.asegurado (derechohabiente_id, nss) FROM 'datos/csv_masiva/derechohabiencia.asegurado.csv' WITH (FORMAT csv, HEADER true)
\echo '  derechohabiencia.beneficiario'
\copy derechohabiencia.beneficiario (derechohabiente_id) FROM 'datos/csv_masiva/derechohabiencia.beneficiario.csv' WITH (FORMAT csv, HEADER true)
\echo '  derechohabiencia.adscripcion'
\copy derechohabiencia.adscripcion (adscripcion_id, derechohabiente_id, consultorio_id, turno, fecha_inicio, fecha_fin) FROM 'datos/csv_masiva/derechohabiencia.adscripcion.csv' WITH (FORMAT csv, HEADER true)
\echo '  afiliacion.afiliacion'
\copy afiliacion.afiliacion (afiliacion_id, asegurado_id, registro_patronal_id, modalidad_id, puesto_trabajo, fecha_inicio_vigencia, fecha_fin_vigencia, fecha_baja) FROM 'datos/csv_masiva/afiliacion.afiliacion.csv' WITH (FORMAT csv, HEADER true)
\echo '  derechohabiencia.registro_beneficiario'
\copy derechohabiencia.registro_beneficiario (registro_beneficiario_id, asegurado_id, beneficiario_id, parentesco, fecha_alta, fecha_fin_vigencia) FROM 'datos/csv_masiva/derechohabiencia.registro_beneficiario.csv' WITH (FORMAT csv, HEADER true)
\echo '  consulta.cita'
\copy consulta.cita (cita_id, derechohabiente_id, area_unidad_id, consultorio_id, empleado_id, fecha_hora, tipo, motivo, estado, cita_origen_id) FROM 'datos/csv_masiva/consulta.cita.csv' WITH (FORMAT csv, HEADER true)
\echo '  consulta.urgencia'
\copy consulta.urgencia (cita_id, fecha_hora_egreso, destino) FROM 'datos/csv_masiva/consulta.urgencia.csv' WITH (FORMAT csv, HEADER true)
\echo '  consulta.triage'
\copy consulta.triage (triage_id, cita_id, fecha_hora_inicio, fecha_hora_fin, motivo_atencion, color, apertura_ocular, respuesta_verbal, respuesta_motora, peso, talla, presion_arterial, temperatura, frecuencia_cardiaca, glucosa, saturacion_oxigeno) FROM 'datos/csv_masiva/consulta.triage.csv' WITH (FORMAT csv, HEADER true)
\echo '  farmacia.farmacia'
\copy farmacia.farmacia (farmacia_id, unidad_medica_id, nombre, horario) FROM 'datos/csv_masiva/farmacia.farmacia.csv' WITH (FORMAT csv, HEADER true)
\echo '  farmacia.almacena'
\copy farmacia.almacena (farmacia_id, medicamento_id) FROM 'datos/csv_masiva/farmacia.almacena.csv' WITH (FORMAT csv, HEADER true)
\echo '  farmacia.receta'
\copy farmacia.receta (receta_id, cita_id, farmacia_id, folio, fecha_expedicion, horas_limite, fecha_surtido) FROM 'datos/csv_masiva/farmacia.receta.csv' WITH (FORMAT csv, HEADER true)
\echo '  farmacia.detalle_receta'
\copy farmacia.detalle_receta (detalle_receta_id, receta_id, medicamento_id, dosis, frecuencia, duracion_dias, cantidad, cantidad_surtida) FROM 'datos/csv_masiva/farmacia.detalle_receta.csv' WITH (FORMAT csv, HEADER true)
\echo '  laboratorio.solicitud_estudio'
\copy laboratorio.solicitud_estudio (solicitud_estudio_id, cita_id, area_unidad_id, empleado_captura_id, folio_solicitud, fecha_orden, tipo_solicitud, diagnostico_presuntivo, complemento_diagnostico, fecha_hora_admision, estado) FROM 'datos/csv_masiva/laboratorio.solicitud_estudio.csv' WITH (FORMAT csv, HEADER true)
\echo '  laboratorio.detalle_solicitud'
\copy laboratorio.detalle_solicitud (detalle_solicitud_id, solicitud_estudio_id, estudio_id, area_unidad_id, empleado_libera_id, empleado_realiza_id, metodo, fecha_hora_realizacion, fecha_hora_validacion, fecha_hora_entrega) FROM 'datos/csv_masiva/laboratorio.detalle_solicitud.csv' WITH (FORMAT csv, HEADER true)
\echo '  laboratorio.detalle_laboratorio'
\copy laboratorio.detalle_laboratorio (detalle_solicitud_id) FROM 'datos/csv_masiva/laboratorio.detalle_laboratorio.csv' WITH (FORMAT csv, HEADER true)
\echo '  laboratorio.detalle_gabinete'
\copy laboratorio.detalle_gabinete (detalle_solicitud_id, interpretacion, archivo) FROM 'datos/csv_masiva/laboratorio.detalle_gabinete.csv' WITH (FORMAT csv, HEADER true)
\echo '  laboratorio.resultado'
\copy laboratorio.resultado (resultado_id, detalle_solicitud_id, detalle_estudio_id, valor_numerico, valor_texto) FROM 'datos/csv_masiva/laboratorio.resultado.csv' WITH (FORMAT csv, HEADER true)
\echo '  hospitalizacion.cama'
\copy hospitalizacion.cama (cama_id, area_unidad_id, numero, ubicacion, censable, estado_operativo) FROM 'datos/csv_masiva/hospitalizacion.cama.csv' WITH (FORMAT csv, HEADER true)
\echo '  hospitalizacion.ingreso'
\copy hospitalizacion.ingreso (ingreso_id, cita_id, fecha_hora_ingreso, via_procedencia, motivo_ingreso, diagnostico_ingreso) FROM 'datos/csv_masiva/hospitalizacion.ingreso.csv' WITH (FORMAT csv, HEADER true)
\echo '  hospitalizacion.asigna'
\copy hospitalizacion.asigna (asigna_id, ingreso_id, cama_id, fecha_hora_inicio, fecha_hora_fin, motivo_cambio) FROM 'datos/csv_masiva/hospitalizacion.asigna.csv' WITH (FORMAT csv, HEADER true)
\echo '  hospitalizacion.medico_trata'
\copy hospitalizacion.medico_trata (medico_trata_id, ingreso_id, empleado_id, rol, fecha_hora_inicio, fecha_hora_fin) FROM 'datos/csv_masiva/hospitalizacion.medico_trata.csv' WITH (FORMAT csv, HEADER true)
\echo '  hospitalizacion.egreso'
\copy hospitalizacion.egreso (egreso_id, ingreso_id, fecha_hora, tipo_egreso, diagnostico_egreso, condicion_clinica, indicaciones, persona_recibe) FROM 'datos/csv_masiva/hospitalizacion.egreso.csv' WITH (FORMAT csv, HEADER true)
\echo '  expediente.expediente'
\copy expediente.expediente (expediente_id, derechohabiente_id, fecha_apertura, tipo_sangre) FROM 'datos/csv_masiva/expediente.expediente.csv' WITH (FORMAT csv, HEADER true)
\echo '  expediente.alergia_expediente'
\copy expediente.alergia_expediente (expediente_id, alergia) FROM 'datos/csv_masiva/expediente.alergia_expediente.csv' WITH (FORMAT csv, HEADER true)
\echo '  expediente.padecimiento_expediente'
\copy expediente.padecimiento_expediente (expediente_id, padecimiento) FROM 'datos/csv_masiva/expediente.padecimiento_expediente.csv' WITH (FORMAT csv, HEADER true)
\echo '  expediente.nota_medica'
\copy expediente.nota_medica (nota_medica_id, expediente_id, tipo_nota_id, empleado_id, fecha_hora, sintomas, diagnostico, pronostico, recomendaciones) FROM 'datos/csv_masiva/expediente.nota_medica.csv' WITH (FORMAT csv, HEADER true)
\echo '  expediente.nota_consulta'
\copy expediente.nota_consulta (nota_medica_id, cita_id, peso, talla, presion_arterial, temperatura, frecuencia_cardiaca, glucosa, saturacion_oxigeno) FROM 'datos/csv_masiva/expediente.nota_consulta.csv' WITH (FORMAT csv, HEADER true)
\echo '  expediente.nota_urgencia'
\copy expediente.nota_urgencia (nota_medica_id, cita_id) FROM 'datos/csv_masiva/expediente.nota_urgencia.csv' WITH (FORMAT csv, HEADER true)
\echo '  incapacidad.incapacidad'
\copy incapacidad.incapacidad (incapacidad_id, cita_id, empleado_autoriza_id, ramo_seguro_id, tipo_incapacidad_id, serie_folio, fecha_expedicion, fecha_inicio, dias_autorizados, documento_identificacion, numero_identificacion, incapacidad_inicial_id) FROM 'datos/csv_masiva/incapacidad.incapacidad.csv' WITH (FORMAT csv, HEADER true)
\echo '  incapacidad.cubre_empleo'
\copy incapacidad.cubre_empleo (incapacidad_id, afiliacion_id) FROM 'datos/csv_masiva/incapacidad.cubre_empleo.csv' WITH (FORMAT csv, HEADER true)

-- Los IDs se insertaron explícitos: avanzar las secuencias.
DO $$
BEGIN
    PERFORM setval(pg_get_serial_sequence('organizacion.consultorio', 'consultorio_id'), (SELECT max(consultorio_id) FROM organizacion.consultorio));
    PERFORM setval(pg_get_serial_sequence('personal.empleado', 'empleado_id'), (SELECT max(empleado_id) FROM personal.empleado));
    PERFORM setval(pg_get_serial_sequence('derechohabiencia.derechohabiente', 'derechohabiente_id'), (SELECT max(derechohabiente_id) FROM derechohabiencia.derechohabiente));
    PERFORM setval(pg_get_serial_sequence('afiliacion.afiliacion', 'afiliacion_id'), (SELECT max(afiliacion_id) FROM afiliacion.afiliacion));
    PERFORM setval(pg_get_serial_sequence('derechohabiencia.registro_beneficiario', 'registro_beneficiario_id'), (SELECT max(registro_beneficiario_id) FROM derechohabiencia.registro_beneficiario));
    PERFORM setval(pg_get_serial_sequence('consulta.cita', 'cita_id'), (SELECT max(cita_id) FROM consulta.cita));
    PERFORM setval(pg_get_serial_sequence('farmacia.farmacia', 'farmacia_id'), (SELECT max(farmacia_id) FROM farmacia.farmacia));
    PERFORM setval(pg_get_serial_sequence('farmacia.receta', 'receta_id'), (SELECT max(receta_id) FROM farmacia.receta));
    PERFORM setval(pg_get_serial_sequence('farmacia.detalle_receta', 'detalle_receta_id'), (SELECT max(detalle_receta_id) FROM farmacia.detalle_receta));
    PERFORM setval(pg_get_serial_sequence('derechohabiencia.adscripcion', 'adscripcion_id'), (SELECT max(adscripcion_id) FROM derechohabiencia.adscripcion));
    PERFORM setval(pg_get_serial_sequence('consulta.triage', 'triage_id'), (SELECT max(triage_id) FROM consulta.triage));
    PERFORM setval(pg_get_serial_sequence('hospitalizacion.asigna', 'asigna_id'), (SELECT max(asigna_id) FROM hospitalizacion.asigna));
    PERFORM setval(pg_get_serial_sequence('hospitalizacion.medico_trata', 'medico_trata_id'), (SELECT max(medico_trata_id) FROM hospitalizacion.medico_trata));
    PERFORM setval(pg_get_serial_sequence('laboratorio.solicitud_estudio', 'solicitud_estudio_id'), (SELECT max(solicitud_estudio_id) FROM laboratorio.solicitud_estudio));
    PERFORM setval(pg_get_serial_sequence('laboratorio.detalle_solicitud', 'detalle_solicitud_id'), (SELECT max(detalle_solicitud_id) FROM laboratorio.detalle_solicitud));
    PERFORM setval(pg_get_serial_sequence('laboratorio.resultado', 'resultado_id'), (SELECT max(resultado_id) FROM laboratorio.resultado));
    PERFORM setval(pg_get_serial_sequence('hospitalizacion.cama', 'cama_id'), (SELECT max(cama_id) FROM hospitalizacion.cama));
    PERFORM setval(pg_get_serial_sequence('hospitalizacion.ingreso', 'ingreso_id'), (SELECT max(ingreso_id) FROM hospitalizacion.ingreso));
    PERFORM setval(pg_get_serial_sequence('hospitalizacion.egreso', 'egreso_id'), (SELECT max(egreso_id) FROM hospitalizacion.egreso));
    PERFORM setval(pg_get_serial_sequence('expediente.expediente', 'expediente_id'), (SELECT max(expediente_id) FROM expediente.expediente));
    PERFORM setval(pg_get_serial_sequence('expediente.nota_medica', 'nota_medica_id'), (SELECT max(nota_medica_id) FROM expediente.nota_medica));
    PERFORM setval(pg_get_serial_sequence('incapacidad.incapacidad', 'incapacidad_id'), (SELECT max(incapacidad_id) FROM incapacidad.incapacidad));
END $$;

\echo '  índices, llaves foráneas y reglas del modelo'
DO $$ BEGIN PERFORM public.fn_carga_masiva_fin(); END $$;

COMMIT;
