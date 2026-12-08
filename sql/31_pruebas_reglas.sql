-- Cada caso intenta violar una regla y DEBE ser rechazado (o detectado). No deja cambios (ROLLBACK).
-- SQL puro: funciona en psql y en el editor de cualquier cliente. Requiere los datos de 20_ y de una carga ficticia (21 o 22).
--   debe_fallar:        la base rechaza la sentencia (NOT NULL, CHECK, UNIQUE, llave foránea o disparador).
--   debe_aceptar:       la base acepta la sentencia (un caso válido que antes no se podía registrar).
--   debe_detectar:      la sentencia entra, pero fn_revisar_reglas, _cardinalidad o _coherencia la señalan (y las
--                       cargas, que llaman a fn_exigir_reglas antes del COMMIT, no guardarían nada).
--   debe_detectar_clinica: lo mismo para fn_revisar_clinica (las reglas de datos/reglas).
--   carga_debe_fallar:  dentro de una carga masiva (sin llaves foráneas ni disparadores mientras se copia), el dato
--                       inválido se rechaza igual: al copiarlo, al reponer índices y llaves, o al exigir las reglas.
--                       Con un millón de derechohabientes esta parte tarda un par de minutos.
BEGIN;

CREATE TEMP TABLE prueba (n serial, regla text, resultado text, detalle text) ON COMMIT DROP;

CREATE FUNCTION pg_temp.debe_fallar(regla text, sentencia text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE afectadas bigint;
BEGIN
    BEGIN
        EXECUTE sentencia;
        GET DIAGNOSTICS afectadas = ROW_COUNT;
        IF afectadas = 0 THEN
            INSERT INTO prueba (regla, resultado, detalle) VALUES (regla, 'SIN CASO', 'no hubo filas que probar');
            RETURN;
        END IF;
        SET CONSTRAINTS ALL IMMEDIATE;          -- dispara las reglas diferidas
        RAISE EXCEPTION 'aceptada' USING ERRCODE = 'P0099';
    EXCEPTION
        WHEN SQLSTATE 'P0099' THEN
            INSERT INTO prueba (regla, resultado, detalle) VALUES (regla, 'FALLA', 'la sentencia inválida fue aceptada');
        WHEN not_null_violation OR check_violation OR unique_violation OR foreign_key_violation OR exclusion_violation THEN
            INSERT INTO prueba (regla, resultado, detalle) VALUES (regla, 'OK', left(SQLERRM, 90));
    END;
END $$;

CREATE FUNCTION pg_temp.debe_aceptar(regla text, sentencia text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE afectadas bigint;
BEGIN
    BEGIN
        EXECUTE sentencia;
        GET DIAGNOSTICS afectadas = ROW_COUNT;
        SET CONSTRAINTS ALL IMMEDIATE;          -- dispara las reglas diferidas
        RAISE EXCEPTION '%', afectadas USING ERRCODE = 'P0096';                -- deshace la sentencia
    EXCEPTION
        WHEN SQLSTATE 'P0096' THEN
            INSERT INTO prueba (regla, resultado, detalle)
            VALUES (regla, CASE WHEN SQLERRM::bigint > 0 THEN 'OK' ELSE 'SIN CASO' END,
                    CASE WHEN SQLERRM::bigint > 0 THEN 'aceptada' ELSE 'no hubo filas que probar' END);
        WHEN OTHERS THEN
            INSERT INTO prueba (regla, resultado, detalle) VALUES (regla, 'FALLA', 'rechazada: ' || left(SQLERRM, 80));
    END;
END $$;

CREATE FUNCTION pg_temp.debe_detectar(regla text, sentencia text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE afectadas bigint; detectadas bigint;
BEGIN
    BEGIN
        EXECUTE sentencia;
        GET DIAGNOSTICS afectadas = ROW_COUNT;
        SELECT coalesce(sum(x.violaciones), 0) INTO detectadas
          FROM (SELECT * FROM public.fn_revisar_reglas() UNION ALL SELECT * FROM public.fn_revisar_cardinalidad()
                UNION ALL SELECT * FROM public.fn_revisar_coherencia()) x
         WHERE x.regla = debe_detectar.regla;
        RAISE EXCEPTION '%', detectadas USING ERRCODE = 'P0098';                -- deshace la sentencia
    EXCEPTION
        WHEN SQLSTATE 'P0098' THEN
            INSERT INTO prueba (regla, resultado, detalle)
            VALUES (regla, CASE WHEN SQLERRM::bigint > 0 THEN 'OK' WHEN afectadas = 0 THEN 'SIN CASO' ELSE 'FALLA' END,
                    CASE WHEN SQLERRM::bigint > 0 THEN 'detectada por la revisión (' || SQLERRM || ')'
                         WHEN afectadas = 0 THEN 'no hubo filas que probar' ELSE 'la revisión no la detectó' END);
    END;
END $$;

CREATE FUNCTION pg_temp.debe_detectar_clinica(regla text, sentencia text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE afectadas bigint; detectadas bigint;
BEGIN
    BEGIN
        EXECUTE sentencia;
        GET DIAGNOSTICS afectadas = ROW_COUNT;
        SELECT coalesce(sum(x.violaciones), 0) INTO detectadas
          FROM public.fn_revisar_clinica() x
         WHERE x.regla = debe_detectar_clinica.regla;
        RAISE EXCEPTION '%', detectadas USING ERRCODE = 'P0098';                -- deshace la sentencia
    EXCEPTION
        WHEN SQLSTATE 'P0098' THEN
            INSERT INTO prueba (regla, resultado, detalle)
            VALUES (regla, CASE WHEN SQLERRM::bigint > 0 THEN 'OK' WHEN afectadas = 0 THEN 'SIN CASO' ELSE 'FALLA' END,
                    CASE WHEN SQLERRM::bigint > 0 THEN 'detectada por la revisión (' || SQLERRM || ')'
                         WHEN afectadas = 0 THEN 'no hubo filas que probar' ELSE 'la revisión no la detectó' END);
    END;
END $$;

CREATE FUNCTION pg_temp.carga_debe_fallar(regla text, tabla regclass, sentencia text, motivo text) RETURNS void
LANGUAGE plpgsql AS $$
DECLARE afectadas bigint;
BEGIN
    BEGIN
        PERFORM public.fn_carga_masiva_inicio(ARRAY[tabla]);
        EXECUTE sentencia;
        GET DIAGNOSTICS afectadas = ROW_COUNT;
        IF afectadas = 0 THEN
            RAISE EXCEPTION 'sin caso' USING ERRCODE = 'P0097';
        END IF;
        PERFORM public.fn_carga_masiva_fin();
        RAISE EXCEPTION 'aceptada' USING ERRCODE = 'P0099';
    EXCEPTION
        WHEN SQLSTATE 'P0097' THEN
            INSERT INTO prueba (regla, resultado, detalle) VALUES (regla, 'SIN CASO', 'no hubo filas que probar');
        WHEN SQLSTATE 'P0099' THEN
            INSERT INTO prueba (regla, resultado, detalle) VALUES (regla, 'FALLA', 'la carga masiva aceptó el dato');
        WHEN check_violation OR unique_violation OR foreign_key_violation OR exclusion_violation THEN
            IF position(motivo IN SQLERRM) > 0 THEN                             -- rechazada, y por la razón esperada
                INSERT INTO prueba (regla, resultado, detalle) VALUES (regla, 'OK', '…' || substr(SQLERRM, position(motivo IN SQLERRM), 89));
            ELSE
                INSERT INTO prueba (regla, resultado, detalle) VALUES (regla, 'FALLA', 'rechazada por otra causa: ' || left(SQLERRM, 60));
            END IF;
    END;
END $$;

DO $pruebas$
BEGIN
PERFORM pg_temp.debe_fallar('Órgano OOAD y UMAE a la vez',
  $q$INSERT INTO organizacion.umae SELECT organo_id, 'x', NULL, NULL, NULL, 'x', '1', 'x', '01000', NULL, 'x', 'x' FROM organizacion.ooad LIMIT 1$q$);

PERFORM pg_temp.debe_fallar('Número de consultorio repetido en su área',
  $q$INSERT INTO organizacion.consultorio (consultorio_id, area_unidad_id, numero)
    SELECT 2000000000, area_unidad_id, numero FROM organizacion.consultorio LIMIT 1$q$);

PERFORM pg_temp.debe_fallar('Teléfono que no tiene 10 dígitos',
  $q$UPDATE organizacion.unidad_medica SET telefono = '123' WHERE unidad_medica_id = 1$q$);

PERFORM pg_temp.debe_fallar('Correo electrónico sin formato de correo',
  $q$UPDATE derechohabiencia.derechohabiente SET correo_electronico = 'sin arroba' WHERE derechohabiente_id = 1$q$);

PERFORM pg_temp.debe_fallar('Registro patronal sin patrón',
  $q$UPDATE afiliacion.registro_patronal SET patron_id = NULL WHERE registro_patronal_id = 1$q$);

PERFORM pg_temp.debe_fallar('Derechohabiente sin subtipo (diferida)',
  $q$INSERT INTO derechohabiencia.derechohabiente (derechohabiente_id, curp, nombres, primer_apellido, segundo_apellido, sexo,
        fecha_nacimiento, lugar_nacimiento, estatus, calle, numero_exterior, numero_interior, colonia, codigo_postal, ciudad, municipio, estado)
    SELECT 2000000000, 'ZZZZ000101HXXZZZ09', nombres, primer_apellido, segundo_apellido, 'H', fecha_nacimiento, lugar_nacimiento,
           estatus, calle, numero_exterior, numero_interior, colonia, codigo_postal, ciudad, municipio, estado
      FROM derechohabiencia.derechohabiente LIMIT 1$q$);

-- 006.6: registro provisional de quien llega a urgencias sin poder identificarse
PERFORM pg_temp.debe_fallar('Derechohabiente identificado sin CURP',
  $q$UPDATE derechohabiencia.derechohabiente SET curp = NULL WHERE derechohabiente_id = 1$q$);
PERFORM pg_temp.debe_fallar('Derechohabiente sin identificar y sin señas particulares',
  $q$INSERT INTO derechohabiencia.derechohabiente (derechohabiente_id, identificado, sexo, estatus)
    VALUES (2000000000, false, 'H', 'no_vigente')$q$);
PERFORM pg_temp.debe_aceptar('Paciente sin identificar atendido en urgencias, sin ser asegurado ni beneficiario',
  $q$WITH d AS (INSERT INTO derechohabiencia.derechohabiente (derechohabiente_id, identificado, sexo, estatus, senas_particulares)
                VALUES (2000000000, false, 'H', 'no_vigente', 'Hombre de unos 40 años, tatuaje de un ancla en el antebrazo derecho')
                RETURNING derechohabiente_id)
    INSERT INTO consulta.cita (cita_id, derechohabiente_id, area_unidad_id, fecha_hora, tipo, estado)
    SELECT 2000000000, d.derechohabiente_id, c.area_unidad_id, c.fecha_hora, 'urgencia', 'en_atencion'
      FROM d, (SELECT area_unidad_id, fecha_hora FROM consulta.cita WHERE tipo = 'urgencia' ORDER BY cita_id LIMIT 1) c$q$);

-- 006.7: el parentesco es una clave de cada registro
PERFORM pg_temp.debe_fallar('Parentesco que no está en la lista',
  $q$UPDATE derechohabiencia.registro_beneficiario SET parentesco = 'HERM' WHERE registro_beneficiario_id = 1$q$);

PERFORM pg_temp.debe_fallar('Beneficiario de sí mismo',
  $q$INSERT INTO derechohabiencia.registro_beneficiario (registro_beneficiario_id, asegurado_id, beneficiario_id, parentesco, fecha_alta)
    SELECT 2000000000, derechohabiente_id, derechohabiente_id, 'CONY', CURRENT_DATE
      FROM derechohabiencia.asegurado JOIN derechohabiencia.beneficiario USING (derechohabiente_id) LIMIT 1$q$);

PERFORM pg_temp.debe_fallar('Dos registros vigentes para la misma pareja',
  $q$INSERT INTO derechohabiencia.registro_beneficiario (registro_beneficiario_id, asegurado_id, beneficiario_id, parentesco, fecha_alta)
    SELECT 2000000000, asegurado_id, beneficiario_id, parentesco, fecha_alta
      FROM derechohabiencia.registro_beneficiario WHERE fecha_fin_vigencia IS NULL LIMIT 1$q$);

PERFORM pg_temp.debe_fallar('Beneficiario con modalidad que no los permite',
  $q$INSERT INTO derechohabiencia.registro_beneficiario (registro_beneficiario_id, asegurado_id, beneficiario_id, parentesco, fecha_alta)
    SELECT 2000000000, a.asegurado_id, b.derechohabiente_id, 'HIJO', CURRENT_DATE
      FROM afiliacion.afiliacion a JOIN afiliacion.modalidad m USING (modalidad_id), derechohabiencia.beneficiario b
     WHERE NOT m.permite_beneficiarios AND a.fecha_baja IS NULL AND a.asegurado_id <> b.derechohabiente_id
       AND NOT EXISTS (SELECT 1 FROM afiliacion.afiliacion x JOIN afiliacion.modalidad y USING (modalidad_id)
                        WHERE x.asegurado_id = a.asegurado_id AND x.fecha_baja IS NULL AND y.permite_beneficiarios) LIMIT 1$q$);

-- 006.4: el turno se valida igual en la adscripción del derechohabiente y en el consultorio del médico
PERFORM pg_temp.debe_fallar('Turno de adscripción que no es matutino ni vespertino',
  $q$UPDATE derechohabiencia.adscripcion SET turno = 'nocturno' WHERE adscripcion_id = 1$q$);

PERFORM pg_temp.debe_fallar('Segunda adscripción vigente',
  $q$INSERT INTO derechohabiencia.adscripcion (adscripcion_id, derechohabiente_id, consultorio_id, turno, fecha_inicio)
    SELECT 2000000000, derechohabiente_id, consultorio_id, turno, CURRENT_DATE FROM derechohabiencia.adscripcion WHERE fecha_fin IS NULL LIMIT 1$q$);

PERFORM pg_temp.debe_fallar('Urgencia en una cita que no es de urgencia',
  $q$INSERT INTO consulta.urgencia (cita_id) SELECT cita_id FROM consulta.cita WHERE tipo <> 'urgencia' LIMIT 1$q$);

PERFORM pg_temp.debe_fallar('Cita atendida por quien no es médico',
  $q$UPDATE consulta.cita SET empleado_id = (SELECT min(empleado_id) FROM personal.empleado WHERE puesto = 'enfermeria') WHERE cita_id = 1$q$);

PERFORM pg_temp.debe_fallar('Receta surtida sin fecha de surtido',
  $q$UPDATE farmacia.receta SET fecha_surtido = NULL
     WHERE receta_id = (SELECT min(receta_id) FROM farmacia.receta WHERE farmacia_id IS NOT NULL)$q$);

PERFORM pg_temp.debe_fallar('Segunda farmacia en la misma unidad',
  $q$INSERT INTO farmacia.farmacia (farmacia_id, unidad_medica_id, nombre)
    SELECT 2000000000, unidad_medica_id, 'Duplicada' FROM farmacia.farmacia LIMIT 1$q$);

PERFORM pg_temp.debe_fallar('Farmacia surte un medicamento que no almacena',
  $q$INSERT INTO farmacia.detalle_receta (detalle_receta_id, receta_id, medicamento_id, dosis, frecuencia, duracion_dias, cantidad, cantidad_surtida)
    SELECT 2000000000, r.receta_id, m.medicamento_id, 'x', 'x', 1, 1, 0 FROM farmacia.receta r, farmacia.medicamento m
     WHERE r.farmacia_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM farmacia.almacena a
           WHERE a.farmacia_id = r.farmacia_id AND a.medicamento_id = m.medicamento_id) LIMIT 1$q$);

PERFORM pg_temp.debe_fallar('Resultado con parámetro de otro estudio',
  $q$INSERT INTO laboratorio.resultado (resultado_id, detalle_solicitud_id, detalle_estudio_id, valor_texto)
    SELECT 2000000000, d.detalle_solicitud_id, de.detalle_estudio_id, '1'
      FROM laboratorio.detalle_laboratorio l JOIN laboratorio.detalle_solicitud d USING (detalle_solicitud_id)
      JOIN laboratorio.detalle_estudio de ON de.estudio_id <> d.estudio_id LIMIT 1$q$);

PERFORM pg_temp.debe_fallar('Estudio de laboratorio registrado como gabinete',
  $q$INSERT INTO laboratorio.detalle_gabinete (detalle_solicitud_id)
    SELECT detalle_solicitud_id FROM laboratorio.detalle_laboratorio LIMIT 1$q$);

PERFORM pg_temp.debe_fallar('Detalle procesado por un área que no hace el estudio',
  $q$UPDATE laboratorio.detalle_solicitud SET area_unidad_id =
       (SELECT area_unidad_id FROM organizacion.area_unidad WHERE area_medica_id = 1 LIMIT 1)
     WHERE detalle_solicitud_id = (SELECT min(detalle_solicitud_id) FROM laboratorio.detalle_solicitud)$q$);

PERFORM pg_temp.debe_fallar('Liberar un estudio un médico',
  $q$UPDATE laboratorio.detalle_solicitud SET empleado_libera_id =
       (SELECT min(empleado_id) FROM personal.empleado WHERE puesto = 'medico')
     WHERE detalle_solicitud_id = (SELECT min(detalle_solicitud_id) FROM laboratorio.detalle_solicitud WHERE fecha_hora_validacion IS NOT NULL)$q$);

PERFORM pg_temp.debe_fallar('Realizar un estudio un médico',
  $q$UPDATE laboratorio.detalle_solicitud SET empleado_realiza_id =
       (SELECT min(empleado_id) FROM personal.empleado WHERE puesto = 'medico')
     WHERE detalle_solicitud_id = (SELECT min(detalle_solicitud_id) FROM laboratorio.detalle_solicitud WHERE fecha_hora_realizacion IS NOT NULL)$q$);

PERFORM pg_temp.debe_fallar('Estudio validado sin haberse realizado',
  $q$UPDATE laboratorio.detalle_solicitud SET empleado_realiza_id = NULL, fecha_hora_realizacion = NULL
     WHERE detalle_solicitud_id = (SELECT min(detalle_solicitud_id) FROM laboratorio.detalle_solicitud WHERE fecha_hora_validacion IS NOT NULL)$q$);

PERFORM pg_temp.debe_fallar('Estudio entregado antes de validarse',
  $q$UPDATE laboratorio.detalle_solicitud SET fecha_hora_entrega = fecha_hora_validacion - INTERVAL '1 minute'
     WHERE detalle_solicitud_id = (SELECT min(detalle_solicitud_id) FROM laboratorio.detalle_solicitud WHERE fecha_hora_entrega IS NOT NULL)$q$);

PERFORM pg_temp.debe_fallar('Nota con dos subtipos',
  $q$INSERT INTO expediente.nota_urgencia (nota_medica_id, cita_id)
    SELECT n.nota_medica_id, u.cita_id FROM expediente.nota_consulta n, consulta.urgencia u LIMIT 1$q$);

PERFORM pg_temp.debe_fallar('Nota en el expediente de otro paciente',
  $q$UPDATE expediente.nota_consulta SET cita_id =
       (SELECT c.cita_id FROM consulta.cita c WHERE c.derechohabiente_id <>
          (SELECT e.derechohabiente_id FROM expediente.nota_medica m JOIN expediente.expediente e USING (expediente_id)
            WHERE m.nota_medica_id = nota_consulta.nota_medica_id) LIMIT 1)
     WHERE nota_medica_id = (SELECT min(nota_medica_id) FROM expediente.nota_consulta)$q$);

PERFORM pg_temp.debe_fallar('Cama en un área que no las admite',
  $q$INSERT INTO hospitalizacion.cama (cama_id, area_unidad_id, numero, censable, estado_operativo)
    SELECT 2000000000, area_unidad_id, 'X', true, 'disponible' FROM organizacion.area_unidad WHERE area_medica_id = 1 LIMIT 1$q$);

PERFORM pg_temp.debe_fallar('Dos pacientes en la misma cama a la vez',
  $q$INSERT INTO hospitalizacion.asigna (asigna_id, ingreso_id, cama_id, fecha_hora_inicio, fecha_hora_fin)
    SELECT 2000000000, i.ingreso_id, a.cama_id, a.fecha_hora_inicio, a.fecha_hora_fin
      FROM hospitalizacion.asigna a JOIN hospitalizacion.ingreso i ON i.ingreso_id <> a.ingreso_id LIMIT 1$q$);

PERFORM pg_temp.debe_fallar('Asignar una cama no censable',
  $q$UPDATE hospitalizacion.asigna SET cama_id = (SELECT min(cama_id) FROM hospitalizacion.cama WHERE NOT censable) WHERE asigna_id = 1$q$);

PERFORM pg_temp.debe_fallar('Ingreso sin cama (diferida)',
  $q$INSERT INTO hospitalizacion.ingreso SELECT 2000000000, cita_id, fecha_hora, 'programado', 'x', 'x' FROM consulta.cita c
     WHERE NOT EXISTS (SELECT 1 FROM consulta.cita o JOIN hospitalizacion.ingreso i USING (cita_id) WHERE o.derechohabiente_id = c.derechohabiente_id) LIMIT 1$q$);

PERFORM pg_temp.debe_fallar('Segundo egreso del mismo ingreso',
  $q$INSERT INTO hospitalizacion.egreso (egreso_id, ingreso_id, fecha_hora, tipo_egreso, diagnostico_egreso, condicion_clinica)
    SELECT 2000000000, ingreso_id, fecha_hora, tipo_egreso, diagnostico_egreso, condicion_clinica FROM hospitalizacion.egreso LIMIT 1$q$);

PERFORM pg_temp.debe_fallar('Defunción sin condición «fallecido»',
  $q$UPDATE hospitalizacion.egreso SET tipo_egreso = 'defuncion' WHERE egreso_id = 1$q$);

PERFORM pg_temp.debe_fallar('Incapacidad a quien no es asegurado',
  $q$INSERT INTO incapacidad.incapacidad (incapacidad_id, cita_id, empleado_autoriza_id, ramo_seguro_id, tipo_incapacidad_id, serie_folio, fecha_expedicion, fecha_inicio, dias_autorizados)
    SELECT 2000000000, c.cita_id, c.empleado_id, 1, 1, 'PRUEBA-1', CURRENT_DATE, CURRENT_DATE, 3 FROM consulta.cita c
     WHERE c.empleado_id IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM derechohabiencia.asegurado a WHERE a.derechohabiente_id = c.derechohabiente_id) LIMIT 1$q$);

PERFORM pg_temp.debe_fallar('Incapacidad que cubre el empleo de otra persona',
  $q$INSERT INTO incapacidad.cubre_empleo (incapacidad_id, afiliacion_id)
    SELECT i.incapacidad_id, a.afiliacion_id FROM incapacidad.incapacidad i JOIN consulta.cita c USING (cita_id)
      JOIN afiliacion.afiliacion a ON a.asegurado_id <> c.derechohabiente_id LIMIT 1$q$);

-- 006.3: series de incapacidad
PERFORM pg_temp.debe_fallar('Incapacidad que se continúa a sí misma',
  $q$UPDATE incapacidad.incapacidad SET incapacidad_inicial_id = incapacidad_id WHERE incapacidad_id = 1$q$);

-- 006.4: médico asignado a un consultorio y turno
PERFORM pg_temp.debe_fallar('Turno del médico que no es matutino ni vespertino',
  $q$UPDATE personal.empleado SET turno = 'nocturno' WHERE empleado_id = (SELECT min(empleado_id) FROM personal.empleado WHERE consultorio_id IS NOT NULL)$q$);
PERFORM pg_temp.debe_fallar('Médico con consultorio y sin turno',
  $q$UPDATE personal.empleado SET turno = NULL WHERE empleado_id = (SELECT min(empleado_id) FROM personal.empleado WHERE consultorio_id IS NOT NULL)$q$);
PERFORM pg_temp.debe_fallar('Dos médicos en el mismo consultorio y turno',
  $q$UPDATE personal.empleado SET (consultorio_id, turno) =
        (SELECT consultorio_id, turno FROM personal.empleado WHERE consultorio_id IS NOT NULL ORDER BY empleado_id LIMIT 1)
      WHERE empleado_id = (SELECT min(empleado_id) FROM personal.empleado WHERE puesto = 'medico' AND consultorio_id IS NULL)$q$);
PERFORM pg_temp.debe_fallar('Consultorio asignado a quien no es médico',
  $q$UPDATE personal.empleado SET turno = 'vespertino', consultorio_id =
        (SELECT min(k.consultorio_id) FROM organizacion.consultorio k
          WHERE NOT EXISTS (SELECT 1 FROM personal.empleado e WHERE e.consultorio_id = k.consultorio_id AND e.turno = 'vespertino'))
      WHERE empleado_id = (SELECT min(empleado_id) FROM personal.empleado WHERE puesto <> 'medico')$q$);

-- 006.5: cita de origen
PERFORM pg_temp.debe_fallar('Cita que se origina a sí misma',
  $q$UPDATE consulta.cita SET cita_origen_id = cita_id WHERE cita_id = 1$q$);

-- 006.1: un renglón de parámetro por sexo y edad
PERFORM pg_temp.debe_fallar('Parámetro con un sexo que no es H, M ni A (ambos)',
  $q$UPDATE laboratorio.parametro SET sexo = 'X' WHERE parametro_id = 1$q$);
PERFORM pg_temp.debe_fallar('Parámetro repetido con el mismo sexo y la misma edad mínima',
  $q$INSERT INTO laboratorio.parametro (parametro_id, nombre, unidad_medida, sexo, edad_min)
    SELECT 2000000000, nombre, unidad_medida, sexo, edad_min FROM laboratorio.parametro ORDER BY parametro_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Parámetro con edad máxima menor que la mínima',
  $q$UPDATE laboratorio.parametro SET edad_min = 10, edad_max = 5 WHERE parametro_id = 1$q$);

PERFORM pg_temp.debe_fallar('Derechohabiente con dos expedientes',
  $q$INSERT INTO expediente.expediente SELECT 2000000000, derechohabiente_id, fecha_apertura, tipo_sangre FROM expediente.expediente LIMIT 1$q$);

-- ---- Cardinalidad y coherencia: entran, pero la revisión las detecta
PERFORM pg_temp.debe_detectar('Abre (1:1): derechohabiente sin expediente',
  $q$DELETE FROM expediente.expediente WHERE expediente_id = (SELECT x.expediente_id FROM expediente.expediente x
      WHERE NOT EXISTS (SELECT 1 FROM expediente.nota_medica n WHERE n.expediente_id = x.expediente_id) ORDER BY 1 LIMIT 1)$q$);
PERFORM pg_temp.debe_detectar('Detalla (1:N): receta sin medicamentos',
  $q$DELETE FROM farmacia.detalle_receta WHERE receta_id = (SELECT min(receta_id) FROM farmacia.receta)$q$);
PERFORM pg_temp.debe_detectar('Desglosa (1:N): solicitud de estudios sin estudios',
  $q$DELETE FROM laboratorio.detalle_solicitud WHERE solicitud_estudio_id =
      (SELECT min(solicitud_estudio_id) FROM laboratorio.solicitud_estudio WHERE tipo_solicitud = 'gabinete')$q$);
PERFORM pg_temp.debe_detectar('Asigna: estancia con huecos o traslapes de cama (las camas cubren del ingreso al egreso)',
  $q$UPDATE hospitalizacion.asigna SET fecha_hora_inicio = fecha_hora_inicio + INTERVAL '1 minute'
      WHERE asigna_id = (SELECT min(asigna_id) FROM hospitalizacion.asigna WHERE fecha_hora_fin > fecha_hora_inicio + INTERVAL '1 hour')$q$);
PERFORM pg_temp.debe_detectar('Califica: parentesco que no corresponde a la edad o al sexo del beneficiario',
  $q$UPDATE derechohabiencia.registro_beneficiario SET parentesco = 'PADR'
      WHERE registro_beneficiario_id = (SELECT min(registro_beneficiario_id) FROM derechohabiencia.registro_beneficiario
                                         WHERE parentesco = 'HIJO')$q$);
PERFORM pg_temp.debe_detectar('Parámetro con dos rangos de referencia para el mismo sexo y edad',
  $q$UPDATE laboratorio.parametro SET sexo = 'A' WHERE parametro_id = (SELECT min(parametro_id) FROM laboratorio.parametro WHERE sexo = 'H')$q$);
PERFORM pg_temp.debe_detectar('Resultado con un parámetro que no corresponde al sexo o a la edad del paciente',
  $q$UPDATE laboratorio.resultado r SET detalle_estudio_id = otro.detalle_estudio_id
      FROM (SELECT r2.resultado_id, de2.detalle_estudio_id
              FROM laboratorio.resultado r2
              JOIN laboratorio.detalle_estudio de ON de.detalle_estudio_id = r2.detalle_estudio_id
              JOIN laboratorio.parametro p ON p.parametro_id = de.parametro_id
              JOIN laboratorio.parametro q ON q.nombre = p.nombre AND q.sexo <> p.sexo
              JOIN laboratorio.detalle_estudio de2 ON de2.estudio_id = de.estudio_id AND de2.parametro_id = q.parametro_id
             ORDER BY r2.resultado_id LIMIT 1) otro
     WHERE r.resultado_id = otro.resultado_id$q$);
PERFORM pg_temp.debe_detectar('Arroja: estudio de laboratorio liberado al que le faltan resultados de sus parámetros',
  $q$DELETE FROM laboratorio.resultado WHERE resultado_id = (SELECT min(resultado_id) FROM laboratorio.resultado)$q$);
PERFORM pg_temp.debe_detectar('Médico asignado a un consultorio de otra área',
  $q$UPDATE personal.empleado e SET area_unidad_id = (SELECT min(a.area_unidad_id) FROM organizacion.area_unidad a
                                                      WHERE a.area_unidad_id <> e.area_unidad_id)
      WHERE empleado_id = (SELECT min(empleado_id) FROM personal.empleado WHERE consultorio_id IS NOT NULL)$q$);
PERFORM pg_temp.debe_detectar('Cita originada por una cita de otro paciente, no anterior o no atendida',
  $q$UPDATE consulta.cita SET cita_origen_id = (SELECT max(cita_id) FROM consulta.cita)
      WHERE cita_id = (SELECT min(cita_id) FROM consulta.cita)$q$);
PERFORM pg_temp.debe_detectar('Incapacidad inicial que apunta a otra, o subsecuente o recaída sin su inicial',
  $q$UPDATE incapacidad.incapacidad SET incapacidad_inicial_id = NULL
      WHERE incapacidad_id = (SELECT min(incapacidad_id) FROM incapacidad.incapacidad WHERE incapacidad_inicial_id IS NOT NULL)$q$);
PERFORM pg_temp.debe_detectar('Incapacidad que continúa una que no es inicial, de otra persona, de otro ramo o que no terminó antes',
  $q$UPDATE incapacidad.incapacidad SET incapacidad_inicial_id = (SELECT max(incapacidad_id) FROM incapacidad.incapacidad)
      WHERE incapacidad_id = (SELECT min(incapacidad_id) FROM incapacidad.incapacidad WHERE incapacidad_inicial_id IS NOT NULL)$q$);
PERFORM pg_temp.debe_detectar('Subsecuente que no empieza al día siguiente de que termina otra incapacidad de su serie',
  $q$UPDATE incapacidad.incapacidad SET fecha_inicio = fecha_inicio + 5
      WHERE incapacidad_id = (SELECT min(i.incapacidad_id) FROM incapacidad.incapacidad i
                                JOIN incapacidad.tipo_incapacidad t USING (tipo_incapacidad_id) WHERE t.clave = 'SUB')$q$);
PERFORM pg_temp.debe_detectar('Cita sin ingreso hospitalario con más de una incapacidad',
  $q$INSERT INTO incapacidad.incapacidad (incapacidad_id, cita_id, empleado_autoriza_id, ramo_seguro_id, tipo_incapacidad_id,
        incapacidad_inicial_id, serie_folio, fecha_expedicion, fecha_inicio, dias_autorizados)
    SELECT 2000000000, i.cita_id, i.empleado_autoriza_id, i.ramo_seguro_id,
           (SELECT tipo_incapacidad_id FROM incapacidad.tipo_incapacidad WHERE clave = 'SUB'),
           coalesce(i.incapacidad_inicial_id, i.incapacidad_id), 'PRUEBA-2', i.fecha_expedicion, i.fecha_fin + 1, 3
      FROM incapacidad.incapacidad i
     WHERE NOT EXISTS (SELECT 1 FROM hospitalizacion.ingreso h WHERE h.cita_id = i.cita_id)
     ORDER BY i.incapacidad_id LIMIT 1$q$);
PERFORM pg_temp.debe_detectar('Incapacidad que ampara una afiliación de pensionado',
  $q$UPDATE afiliacion.afiliacion SET modalidad_id = (SELECT modalidad_id FROM afiliacion.modalidad WHERE clave = 'PE')
      WHERE afiliacion_id = (SELECT min(afiliacion_id) FROM incapacidad.cubre_empleo)$q$);
PERFORM pg_temp.debe_detectar('Cita atendida por un médico de otra unidad',
  $q$UPDATE consulta.cita c SET empleado_id = (SELECT e.empleado_id FROM personal.empleado e JOIN organizacion.area_unidad a USING (area_unidad_id)
                                              WHERE e.puesto = 'medico' AND a.unidad_medica_id <>
                                                    (SELECT unidad_medica_id FROM organizacion.area_unidad WHERE area_unidad_id = c.area_unidad_id)
                                              ORDER BY 1 LIMIT 1)
      WHERE cita_id = (SELECT min(cita_id) FROM consulta.cita WHERE estado = 'atendida')$q$);
PERFORM pg_temp.debe_detectar('Llaves: número de consultorio repetido en la misma unidad médica',
  $q$INSERT INTO organizacion.consultorio (consultorio_id, area_unidad_id, numero)
    SELECT 2000000000, a2.area_unidad_id, k.numero FROM organizacion.consultorio k JOIN organizacion.area_unidad a USING (area_unidad_id)
      JOIN organizacion.area_unidad a2 ON a2.unidad_medica_id = a.unidad_medica_id AND a2.area_unidad_id <> a.area_unidad_id
     ORDER BY k.consultorio_id, a2.area_unidad_id LIMIT 1$q$);
PERFORM pg_temp.debe_detectar('Solicitud cuyo estado no corresponde a la admisión y al avance de sus estudios',
  $q$UPDATE laboratorio.solicitud_estudio SET estado = 'recibida'
      WHERE solicitud_estudio_id = (SELECT min(solicitud_estudio_id) FROM laboratorio.solicitud_estudio WHERE estado = 'completada')$q$);
PERFORM pg_temp.debe_detectar('Derechohabiente dado de baja con afiliación, registro de beneficiario o adscripción abiertos',
  $q$UPDATE derechohabiencia.derechohabiente SET estatus = 'baja'
      WHERE derechohabiente_id = (SELECT min(derechohabiente_id) FROM derechohabiencia.adscripcion WHERE fecha_fin IS NULL)$q$);

PERFORM pg_temp.debe_detectar('Estatus del derechohabiente distinto de su derecho a la fecha de corte',
  $q$UPDATE derechohabiencia.derechohabiente SET estatus = 'no_vigente'
      WHERE derechohabiente_id = (SELECT min(derechohabiente_id) FROM derechohabiencia.derechohabiente WHERE estatus = 'vigente')$q$);

-- ---- Coherencia clínica y de contenido (datos/reglas)
PERFORM pg_temp.debe_detectar_clinica('Receta con un medicamento al que el paciente es alérgico',
  $q$INSERT INTO expediente.alergia_expediente
    SELECT e.expediente_id, 'Paracetamol' FROM farmacia.detalle_receta d JOIN farmacia.medicamento m USING (medicamento_id)
      JOIN farmacia.receta r USING (receta_id) JOIN consulta.cita c USING (cita_id)
      JOIN expediente.expediente e USING (derechohabiente_id)
     WHERE m.nombre = 'Paracetamol' ORDER BY d.detalle_receta_id LIMIT 1$q$);
PERFORM pg_temp.debe_detectar_clinica('Receta que repite un principio activo o junta dos antiinflamatorios',
  $q$INSERT INTO farmacia.detalle_receta
    SELECT 2000000000, d.receta_id, m2.medicamento_id, d.dosis, d.frecuencia, d.duracion_dias, d.cantidad, 0
      FROM farmacia.detalle_receta d JOIN farmacia.receta r USING (receta_id) JOIN farmacia.medicamento m USING (medicamento_id)
      JOIN farmacia.medicamento m2 ON m2.nombre = m.nombre AND m2.medicamento_id <> m.medicamento_id
     WHERE r.farmacia_id IS NULL ORDER BY d.detalle_receta_id LIMIT 1$q$);
PERFORM pg_temp.debe_detectar_clinica('Talla de un adulto que cambia más de lo admitido entre mediciones',
  $q$UPDATE expediente.nota_consulta SET talla = talla + 0.20
      WHERE nota_medica_id = (SELECT min(x.nota_medica_id) FROM expediente.nota_consulta x JOIN consulta.cita c USING (cita_id)
              JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
             WHERE c.fecha_hora >= d.fecha_nacimiento + INTERVAL '20 years'
               AND (SELECT count(*) FROM expediente.nota_consulta x2 JOIN consulta.cita c2 USING (cita_id)
                     WHERE c2.derechohabiente_id = c.derechohabiente_id) > 1)$q$);
PERFORM pg_temp.debe_detectar_clinica('Adulto con obesidad en su expediente y un IMC bajo',
  $q$INSERT INTO expediente.padecimiento_expediente
    SELECT n.expediente_id, 'Obesidad' FROM expediente.nota_consulta x JOIN expediente.nota_medica n USING (nota_medica_id)
      JOIN expediente.expediente e USING (expediente_id) JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
     WHERE x.imc < 25 AND n.fecha_hora >= d.fecha_nacimiento + INTERVAL '20 years'
       AND NOT EXISTS (SELECT 1 FROM expediente.padecimiento_expediente p
                        WHERE p.expediente_id = n.expediente_id AND p.padecimiento = 'Obesidad')
     ORDER BY n.nota_medica_id LIMIT 1$q$);
PERFORM pg_temp.debe_detectar_clinica('Diagnóstico fuera de la edad en que se admite',
  $q$UPDATE expediente.nota_medica SET diagnostico = 'F10.1 Trastorno por consumo perjudicial de alcohol'
      WHERE nota_medica_id = (SELECT min(n.nota_medica_id) FROM expediente.nota_medica n
              JOIN expediente.expediente e USING (expediente_id) JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
             WHERE n.fecha_hora < d.fecha_nacimiento + INTERVAL '10 years')$q$);
PERFORM pg_temp.debe_detectar_clinica('Consulta de especialidad en un área que no corresponde a la edad o al sexo',
  $q$UPDATE consulta.cita SET consultorio_id = NULL, area_unidad_id =
       (SELECT min(a.area_unidad_id) FROM organizacion.area_unidad a JOIN organizacion.area_medica m USING (area_medica_id)
         WHERE m.nombre = 'Medicina Interna')
     WHERE cita_id = (SELECT min(c.cita_id) FROM consulta.cita c JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
             WHERE c.tipo = 'especialidad' AND c.fecha_hora < d.fecha_nacimiento + INTERVAL '10 years')$q$);
PERFORM pg_temp.debe_detectar_clinica('Medicamento recetado por debajo de su edad mínima',
  $q$INSERT INTO farmacia.detalle_receta
    SELECT 2000000000, r.receta_id, (SELECT min(medicamento_id) FROM farmacia.medicamento WHERE nombre = 'Tramadol'),
           '1', 'cada 8 horas', 3, 1, 0
      FROM farmacia.receta r JOIN consulta.cita c USING (cita_id) JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
     WHERE r.farmacia_id IS NULL AND r.fecha_expedicion < d.fecha_nacimiento + INTERVAL '10 years' ORDER BY r.receta_id LIMIT 1$q$);
PERFORM pg_temp.debe_detectar_clinica('Medicamento con una frecuencia que no le corresponde',
  $q$INSERT INTO farmacia.detalle_receta
    SELECT 2000000000, r.receta_id, (SELECT min(medicamento_id) FROM farmacia.medicamento WHERE nombre = 'Metotrexato'),
           '1', 'cada 8 horas', 3, 1, 0
      FROM farmacia.receta r JOIN consulta.cita c USING (cita_id) JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
     WHERE r.farmacia_id IS NULL ORDER BY r.receta_id LIMIT 1$q$);
PERFORM pg_temp.debe_detectar_clinica('Medicamento recetado sin el diagnóstico que lo justifica',
  $q$INSERT INTO farmacia.detalle_receta
    SELECT 2000000000, r.receta_id, (SELECT min(medicamento_id) FROM farmacia.medicamento WHERE nombre = 'Insulina glargina'),
           '1', 'cada 24 horas', 3, 1, 0
      FROM farmacia.receta r JOIN consulta.cita c USING (cita_id) JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
     WHERE r.farmacia_id IS NULL AND NOT EXISTS (SELECT 1 FROM expediente.nota_consulta x JOIN expediente.nota_medica n USING (nota_medica_id) WHERE x.cita_id = r.cita_id AND n.diagnostico ~ '^(E1|O24)') ORDER BY r.receta_id LIMIT 1$q$);
PERFORM pg_temp.debe_detectar_clinica('Menor con presión o frecuencia cardiaca fuera de lo normal para su edad en consulta',
  $q$UPDATE expediente.nota_consulta SET frecuencia_cardiaca = 55
      WHERE nota_medica_id = (SELECT min(x.nota_medica_id) FROM expediente.nota_consulta x JOIN consulta.cita c USING (cita_id)
              JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
             WHERE c.fecha_hora < d.fecha_nacimiento + INTERVAL '1 year')$q$);
PERFORM pg_temp.debe_detectar_clinica('Diagnóstico crónico sin su padecimiento en el expediente',
  $q$DELETE FROM expediente.padecimiento_expediente
      WHERE padecimiento = 'Hipertensión arterial sistémica'
        AND expediente_id = (SELECT min(expediente_id) FROM expediente.nota_medica WHERE diagnostico LIKE 'I10%')$q$);
PERFORM pg_temp.debe_detectar_clinica('Persona con diagnósticos que se excluyen o repetidos cuando ocurren una sola vez',
  $q$UPDATE expediente.nota_medica SET diagnostico = 'E10.9 Diabetes mellitus tipo 1 sin complicaciones'
      WHERE nota_medica_id = (SELECT min(n.nota_medica_id) FROM expediente.nota_medica n
              WHERE n.diagnostico NOT LIKE 'E1%' AND EXISTS (SELECT 1 FROM expediente.nota_medica o
                     WHERE o.expediente_id = n.expediente_id AND o.diagnostico LIKE 'E11%'))$q$);
PERFORM pg_temp.debe_detectar_clinica('Defunción por un diagnóstico que no la explica',
  $q$UPDATE hospitalizacion.egreso SET diagnostico_egreso = 'E78.2 Hiperlipidemia mixta'
      WHERE egreso_id = (SELECT min(egreso_id) FROM hospitalizacion.egreso WHERE tipo_egreso = 'defuncion')$q$);
PERFORM pg_temp.debe_detectar_clinica('Hospitalización o triage rojo por un padecimiento ambulatorio',
  $q$UPDATE hospitalizacion.ingreso SET diagnostico_ingreso = 'K02.1 Caries de la dentina'
      WHERE ingreso_id = (SELECT min(ingreso_id) FROM hospitalizacion.ingreso)$q$);
PERFORM pg_temp.debe_detectar_clinica('Incapacidad por enfermedad general con un motivo que no incapacita',
  $q$UPDATE expediente.nota_medica SET diagnostico = 'Z00.0 Examen médico general'
      WHERE nota_medica_id = (SELECT min(x.nota_medica_id) FROM expediente.nota_consulta x
              JOIN incapacidad.incapacidad i USING (cita_id) JOIN incapacidad.ramo_seguro s USING (ramo_seguro_id)
             WHERE s.clave = 'EG')$q$);
PERFORM pg_temp.debe_detectar_clinica('Grupo sanguíneo o factor Rh distinto al del expediente',
  $q$UPDATE laboratorio.resultado SET valor_texto = 'A, B, AB u O'
      WHERE resultado_id = (SELECT min(r.resultado_id) FROM laboratorio.resultado r
              JOIN laboratorio.detalle_estudio de USING (detalle_estudio_id) JOIN laboratorio.parametro p USING (parametro_id)
             WHERE p.nombre = 'Grupo Sanguíneo ABO')$q$);
PERFORM pg_temp.debe_detectar_clinica('Prueba de embarazo que contradice el diagnóstico',
  $q$UPDATE laboratorio.resultado SET valor_texto = 'Positivo'
      WHERE resultado_id = (SELECT min(r.resultado_id) FROM laboratorio.resultado r
              JOIN laboratorio.detalle_estudio de USING (detalle_estudio_id) JOIN laboratorio.parametro p USING (parametro_id)
              JOIN laboratorio.detalle_solicitud ds USING (detalle_solicitud_id)
              JOIN laboratorio.solicitud_estudio s USING (solicitud_estudio_id)
             WHERE p.nombre = 'Prueba Inmunológica de Embarazo en Orina' AND r.valor_texto = 'Negativo'
               AND s.diagnostico_presuntivo !~ '^(O|Z3)')$q$);
PERFORM pg_temp.debe_detectar_clinica('Indicación impropia de la edad o de lo que padece la persona',
  $q$UPDATE expediente.nota_medica SET recomendaciones = 'Lactancia materna exclusiva.'
      WHERE nota_medica_id = (SELECT min(n.nota_medica_id) FROM expediente.nota_medica n
              JOIN expediente.expediente e USING (expediente_id) JOIN derechohabiencia.derechohabiente d USING (derechohabiente_id)
             WHERE n.fecha_hora >= d.fecha_nacimiento + INTERVAL '20 years')$q$);
PERFORM pg_temp.debe_detectar_clinica('Hermanos nacidos con pocos meses de diferencia sin ser gemelos',
  $q$WITH hijo AS (SELECT r.asegurado_id, h.derechohabiente_id AS id, h.fecha_nacimiento AS f
              FROM derechohabiencia.registro_beneficiario r
              JOIN derechohabiencia.derechohabiente h ON h.derechohabiente_id = r.beneficiario_id WHERE r.parentesco = 'HIJO'),
         par AS (SELECT a.f, b.id FROM hijo a JOIN hijo b ON b.asegurado_id = a.asegurado_id AND b.f > a.f
                  ORDER BY b.id LIMIT 1)
    UPDATE derechohabiencia.derechohabiente d SET fecha_nacimiento = par.f + 100 FROM par WHERE d.derechohabiente_id = par.id$q$);
PERFORM pg_temp.debe_detectar_clinica('Puesto de trabajo que no corresponde a la modalidad',
  $q$UPDATE afiliacion.afiliacion SET puesto_trabajo = 'Abogado'
      WHERE afiliacion_id = (SELECT min(a.afiliacion_id) FROM afiliacion.afiliacion a
              JOIN afiliacion.modalidad m USING (modalidad_id) WHERE m.clave = '13')$q$);
PERFORM pg_temp.debe_detectar_clinica('Código postal que no corresponde al estado del domicilio',
  $q$UPDATE derechohabiencia.derechohabiente SET codigo_postal = '01000'
      WHERE derechohabiente_id = (SELECT min(derechohabiente_id) FROM derechohabiencia.derechohabiente
              WHERE estado <> 'Ciudad de México')$q$);

-- ---- Carga masiva: sin llaves foráneas ni disparadores mientras copia, y aun así no guarda datos inválidos
PERFORM pg_temp.carga_debe_fallar('Carga masiva: UNIQUE activo al copiar (dos expedientes del mismo derechohabiente)',
  'expediente.expediente',
  $q$INSERT INTO expediente.expediente SELECT 2000000000, derechohabiente_id, fecha_apertura, tipo_sangre FROM expediente.expediente LIMIT 1$q$,
  'uq_expediente_derechohabiente');
PERFORM pg_temp.carga_debe_fallar('Carga masiva: llave foránea revisada al reponerla (detalle de una receta inexistente)',
  'farmacia.detalle_receta',
  $q$INSERT INTO farmacia.detalle_receta VALUES (2000000000, 2000000000, 1, 'x', 'x', 1, 1, 0)$q$, 'fk_detalle_receta_receta');
PERFORM pg_temp.carga_debe_fallar('Carga masiva: índice único parcial revisado al reponerlo (dos adscripciones vigentes)',
  'derechohabiencia.adscripcion',
  $q$INSERT INTO derechohabiencia.adscripcion SELECT 2000000000, derechohabiente_id, consultorio_id, turno, fecha_inicio
      FROM derechohabiencia.adscripcion WHERE fecha_fin IS NULL LIMIT 1$q$, 'uq_adscripcion_vigente');
PERFORM pg_temp.carga_debe_fallar('Carga masiva: cardinalidad exigida antes del COMMIT (receta sin medicamentos)',
  'farmacia.receta',
  $q$INSERT INTO farmacia.receta (receta_id, cita_id, folio, fecha_expedicion, horas_limite)
      SELECT 2000000000, cita_id, 'PRUEBA-R', fecha_hora, 72 FROM consulta.cita WHERE estado = 'atendida' ORDER BY cita_id LIMIT 1$q$,
  'receta sin medicamentos');

END $pruebas$;

SELECT n, regla, resultado, detalle FROM prueba ORDER BY n;
SELECT count(*) FILTER (WHERE resultado = 'OK') AS correctas, count(*) AS total FROM prueba;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM prueba WHERE resultado <> 'OK') THEN
        RAISE EXCEPTION 'Reglas que no rechazaron el dato inválido: %',
              (SELECT string_agg(regla || ' (' || resultado || ')', '; ') FROM prueba WHERE resultado <> 'OK');
    END IF;
END $$;

ROLLBACK;
