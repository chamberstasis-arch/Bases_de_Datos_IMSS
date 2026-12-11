-- Cada caso intenta violar una regla y DEBE ser rechazado (o detectado). No deja cambios (ROLLBACK).
-- SQL puro: funciona en psql y en el editor de cualquier cliente. Requiere los datos de 20_ y de una carga ficticia (21 o 22).
--   debe_fallar:        la base rechaza la sentencia (NOT NULL, CHECK, UNIQUE, llave foránea o disparador).
--   debe_aceptar:       la base acepta la sentencia (un caso válido que antes no se podía registrar).
--   debe_cumplir:       un flujo de captura a mano entra completo y los disparadores automáticos dejan lo que el
--                       negocio exige (expediente abierto, nota creada, cama liberada…). Ver docs/disparadores.md.
--   debe_detectar:      la sentencia entra, pero fn_revisar_reglas, _cardinalidad o _coherencia la señalan (y las
--                       cargas, que llaman a fn_exigir_reglas antes del COMMIT, no guardarían nada).
--   debe_detectar_clinica: lo mismo para fn_revisar_clinica (las reglas de datos/reglas).
--   no_debe_detectar_clinica: un caso válido que fn_revisar_clinica NO debe señalar (una excepción de la regla).
--   carga_debe_fallar:  dentro de una carga masiva (sin llaves foráneas ni disparadores mientras se copia), el dato
--                       inválido se rechaza igual: al copiarlo, al reponer índices y llaves, o al exigir las reglas.
--                       Con un millón de derechohabientes esta parte tarda un par de minutos.
BEGIN;

CREATE TEMP TABLE prueba (n serial, regla text, resultado text, detalle text) ON COMMIT DROP;

CREATE FUNCTION pg_temp.debe_fallar(regla text, sentencia text, tablas regclass[] DEFAULT ARRAY[]::regclass[])
RETURNS void LANGUAGE plpgsql AS $$
DECLARE afectadas bigint; t regclass;
BEGIN
    BEGIN
        FOREACH t IN ARRAY tablas LOOP                          -- sin los disparadores de esas tablas: prueba la restricción sola
            EXECUTE format('ALTER TABLE %s DISABLE TRIGGER USER', t);
        END LOOP;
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

CREATE FUNCTION pg_temp.debe_cumplir(regla text, pasos text, comprobacion text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE cumple boolean;
BEGIN
    BEGIN
        EXECUTE pasos;
        SET CONSTRAINTS ALL IMMEDIATE;          -- dispara las reglas diferidas
        EXECUTE comprobacion INTO cumple;
        RAISE EXCEPTION '%', coalesce(cumple, false) USING ERRCODE = 'P0095';    -- deshace el flujo
    EXCEPTION
        WHEN SQLSTATE 'P0095' THEN
            INSERT INTO prueba (regla, resultado, detalle)
            VALUES (regla, CASE WHEN SQLERRM::boolean THEN 'OK' ELSE 'FALLA' END,
                    CASE WHEN SQLERRM::boolean THEN 'el flujo entró y quedó completo' ELSE 'el flujo entró, pero incompleto' END);
        WHEN OTHERS THEN
            INSERT INTO prueba (regla, resultado, detalle) VALUES (regla, 'FALLA', 'rechazado: ' || left(SQLERRM, 80));
    END;
END $$;

CREATE FUNCTION pg_temp.debe_detectar(regla text, sentencia text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE afectadas bigint; detectadas bigint;
BEGIN
    BEGIN
        EXECUTE sentencia;
        GET DIAGNOSTICS afectadas = ROW_COUNT;
        SELECT coalesce(sum(x.violaciones), 0) INTO detectadas
          FROM (SELECT * FROM fn_revisar_reglas() UNION ALL SELECT * FROM fn_revisar_cardinalidad()
                UNION ALL SELECT * FROM fn_revisar_coherencia()) x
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
          FROM fn_revisar_clinica() x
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

CREATE FUNCTION pg_temp.no_debe_detectar_clinica(regla text, sentencia text, tablas regclass[] DEFAULT ARRAY[]::regclass[])
RETURNS void LANGUAGE plpgsql AS $$
DECLARE afectadas bigint; antes bigint; despues bigint; t regclass;
BEGIN
    SELECT coalesce(sum(x.violaciones), 0) INTO antes FROM fn_revisar_clinica() x WHERE x.regla = no_debe_detectar_clinica.regla;
    BEGIN
        FOREACH t IN ARRAY tablas LOOP                          -- el caso se arma a mano: sin disparadores, como en la carga masiva
            EXECUTE format('ALTER TABLE %s DISABLE TRIGGER USER', t);
        END LOOP;
        EXECUTE sentencia;
        GET DIAGNOSTICS afectadas = ROW_COUNT;
        SELECT coalesce(sum(x.violaciones), 0) INTO despues
          FROM fn_revisar_clinica() x
         WHERE x.regla = no_debe_detectar_clinica.regla;
        RAISE EXCEPTION '%', despues - antes USING ERRCODE = 'P0098';           -- deshace la sentencia
    EXCEPTION
        WHEN SQLSTATE 'P0098' THEN
            INSERT INTO prueba (regla, resultado, detalle)
            VALUES (regla || ' (excepción)', CASE WHEN afectadas = 0 THEN 'SIN CASO' WHEN SQLERRM::bigint = 0 THEN 'OK' ELSE 'FALLA' END,
                    CASE WHEN afectadas = 0 THEN 'no hubo filas que probar' WHEN SQLERRM::bigint = 0 THEN 'la revisión la admite'
                         ELSE 'la revisión la señaló (' || SQLERRM || ')' END);
    END;
END $$;

-- revision_detecta: con los disparadores de esas tablas apagados (como en la carga masiva), la sentencia entra y
-- la revisión en bloque la señala: la regla en bloque equivale al disparador.
CREATE FUNCTION pg_temp.revision_detecta(regla text, tablas regclass[], sentencia text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE afectadas bigint; detectadas bigint; t regclass;
BEGIN
    BEGIN
        FOREACH t IN ARRAY tablas LOOP
            EXECUTE format('ALTER TABLE %s DISABLE TRIGGER USER', t);
        END LOOP;
        EXECUTE sentencia;
        GET DIAGNOSTICS afectadas = ROW_COUNT;
        SELECT coalesce(sum(x.violaciones), 0) INTO detectadas
          FROM (SELECT * FROM fn_revisar_reglas() UNION ALL SELECT * FROM fn_revisar_cardinalidad()
                UNION ALL SELECT * FROM fn_revisar_coherencia() UNION ALL SELECT * FROM fn_revisar_clinica()) x
         WHERE x.regla = revision_detecta.regla;
        RAISE EXCEPTION '%', detectadas USING ERRCODE = 'P0098';                -- deshace la sentencia y el ALTER
    EXCEPTION
        WHEN SQLSTATE 'P0098' THEN
            INSERT INTO prueba (regla, resultado, detalle)
            VALUES ('Sin disparador: ' || regla, CASE WHEN SQLERRM::bigint > 0 THEN 'OK' WHEN afectadas = 0 THEN 'SIN CASO' ELSE 'FALLA' END,
                    CASE WHEN SQLERRM::bigint > 0 THEN 'detectada por la revisión (' || SQLERRM || ')'
                         WHEN afectadas = 0 THEN 'no hubo filas que probar' ELSE 'la revisión no la detectó' END);
    END;
END $$;

CREATE FUNCTION pg_temp.carga_debe_fallar(regla text, tabla regclass, sentencia text, motivo text) RETURNS void
LANGUAGE plpgsql AS $$
DECLARE afectadas bigint;
BEGIN
    BEGIN
        PERFORM fn_carga_masiva_inicio(ARRAY[tabla]);
        EXECUTE sentencia;
        GET DIAGNOSTICS afectadas = ROW_COUNT;
        IF afectadas = 0 THEN
            RAISE EXCEPTION 'sin caso' USING ERRCODE = 'P0097';
        END IF;
        PERFORM fn_carga_masiva_fin();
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
-- ---- Dominios y llaves
PERFORM pg_temp.debe_fallar('Órgano OOAD sin estado',
  $q$UPDATE organo_desconcentrado SET estado = NULL WHERE organo_desconcentrado_id = (SELECT min(organo_desconcentrado_id) FROM organo_desconcentrado WHERE tipo = 'OOAD')$q$);
PERFORM pg_temp.debe_fallar('Número de consultorio repetido en su área',
  $q$INSERT INTO consultorio (consultorio_id, area_unidad_id, numero)
    SELECT 2000000000, area_unidad_id, numero FROM consultorio LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Teléfono que no tiene 10 dígitos',
  $q$UPDATE unidad_medica SET telefono = '123' WHERE unidad_medica_id = 1$q$);
PERFORM pg_temp.debe_fallar('Correo electrónico sin formato de correo',
  $q$UPDATE derechohabiente SET correo_electronico = 'sin arroba' WHERE derechohabiente_id = 1$q$);
PERFORM pg_temp.debe_fallar('Registro patronal sin patrón',
  $q$UPDATE registro_patronal SET patron_id = NULL WHERE registro_patronal_id = 1$q$);
PERFORM pg_temp.debe_fallar('Derechohabiente sin CURP',
  $q$UPDATE derechohabiente SET curp = NULL WHERE derechohabiente_id = 1$q$);
PERFORM pg_temp.debe_fallar('Dos personas con el mismo NSS y agregado médico',
  $q$UPDATE derechohabiente SET (nss, agregado_medico) =
        (SELECT nss, agregado_medico FROM derechohabiente WHERE derechohabiente_id = 1) WHERE derechohabiente_id = 2$q$);
PERFORM pg_temp.debe_fallar('Parentesco que no está en la lista',
  $q$UPDATE beneficiario SET parentesco = 'HERM' WHERE beneficiario_id = 1$q$);
PERFORM pg_temp.debe_fallar('Beneficiario de sí mismo',
  $q$UPDATE beneficiario SET familiar_id = titular_id WHERE beneficiario_id = 1$q$);
-- sin baja solo pueden estar las parejas, los padres y un hijo con incapacidad (HINC): al hijo y al estudiante el disparador les
-- exige su baja a los 16 y a los 25 años, y a las parejas y los padres los cuidan las exclusiones de abajo
PERFORM pg_temp.debe_fallar('La misma pareja de titular y familiar dos veces sin baja',
  $q$INSERT INTO beneficiario (beneficiario_id, titular_id, familiar_id, parentesco, fecha_alta)
    SELECT 2000000000 + n, b.titular_id, b.familiar_id, 'HINC', b.fecha_alta
      FROM (SELECT * FROM beneficiario WHERE parentesco = 'HIJO' ORDER BY beneficiario_id LIMIT 1) b, generate_series(1, 2) n$q$);
PERFORM pg_temp.debe_fallar('Registro de beneficiario con baja anterior a su alta',
  $q$UPDATE beneficiario SET fecha_baja = fecha_alta - 1 WHERE beneficiario_id = 1$q$);
PERFORM pg_temp.debe_fallar('Agregado médico que no termina en un tipo de asegurado ni en un parentesco',
  $q$UPDATE derechohabiente SET agregado_medico = substr(agregado_medico, 1, 6) || 'XX' WHERE derechohabiente_id = 1$q$);
PERFORM pg_temp.debe_fallar('Turno de adscripción que no es matutino ni vespertino',
  $q$UPDATE adscripcion SET turno = 'nocturno' WHERE adscripcion_id = 1$q$);
PERFORM pg_temp.debe_fallar('Segunda adscripción vigente desde el mismo día',
  $q$INSERT INTO adscripcion (adscripcion_id, derechohabiente_id, consultorio_id, turno, fecha_inicio)
    SELECT 2000000000, derechohabiente_id, consultorio_id, turno, fecha_inicio FROM adscripcion WHERE fecha_fin IS NULL LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Receta surtida antes de expedirse',
  $q$UPDATE surtido SET fecha_hora = (SELECT r.fecha_expedicion - INTERVAL '1 hour' FROM detalle_receta d JOIN receta r USING (receta_id)
                                       WHERE d.detalle_receta_id = surtido.detalle_receta_id) WHERE surtido_id = 1$q$);
PERFORM pg_temp.debe_fallar('Surtir más piezas de las recetadas',
  $q$UPDATE surtido SET cantidad = (SELECT d.cantidad + 1 FROM detalle_receta d WHERE d.detalle_receta_id = surtido.detalle_receta_id)
      WHERE surtido_id = 1$q$);
PERFORM pg_temp.debe_fallar('Estudio liberado sin haberse realizado',
  $q$UPDATE detalle_solicitud SET empleado_realiza_id = NULL, fecha_hora_realizacion = NULL
     WHERE detalle_solicitud_id = (SELECT min(detalle_solicitud_id) FROM detalle_solicitud WHERE fecha_hora_liberacion IS NOT NULL)$q$);
PERFORM pg_temp.debe_fallar('Estudio entregado antes de liberarse',
  $q$UPDATE detalle_solicitud SET fecha_hora_entrega = fecha_hora_liberacion - INTERVAL '1 minute'
     WHERE detalle_solicitud_id = (SELECT min(detalle_solicitud_id) FROM detalle_solicitud WHERE fecha_hora_entrega IS NOT NULL)$q$);
PERFORM pg_temp.debe_fallar('Parámetro con un sexo que no es H, M ni A (ambos)',
  $q$UPDATE parametro SET sexo = 'X' WHERE parametro_id = 1$q$);
PERFORM pg_temp.debe_fallar('Parámetro repetido con el mismo sexo y la misma edad mínima',
  $q$INSERT INTO parametro (parametro_id, nombre, unidad_medida, sexo, edad_min)
    SELECT 2000000000, nombre, unidad_medida, sexo, edad_min FROM parametro ORDER BY parametro_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Parámetro con edad máxima menor que la mínima',
  $q$UPDATE parametro SET edad_min = 10, edad_max = 5 WHERE parametro_id = 1$q$);
PERFORM pg_temp.debe_fallar('Derechohabiente con dos expedientes',
  $q$INSERT INTO expediente SELECT 2000000000, derechohabiente_id, fecha_apertura FROM expediente LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Tipo de nota que no está en la lista',
  $q$UPDATE nota_medica SET tipo = 'otra' WHERE nota_medica_id = 1$q$);
PERFORM pg_temp.debe_fallar('Presión diastólica mayor que la sistólica',
  $q$UPDATE signos_vitales SET presion_sistolica = 80, presion_diastolica = 120 WHERE signos_vitales_id = 1$q$);
PERFORM pg_temp.debe_fallar('Dos pacientes en la misma cama a la vez',
  $q$UPDATE asigna SET cama_id = x.cama_id
      FROM (SELECT a.asigna_id, b.cama_id
              FROM asigna a JOIN cama ka ON ka.cama_id = a.cama_id JOIN area_unidad ua ON ua.area_unidad_id = ka.area_unidad_id
              JOIN asigna b ON b.ingreso_id <> a.ingreso_id AND b.cama_id <> a.cama_id
                           AND tsrange(a.fecha_hora_inicio, a.fecha_hora_fin) && tsrange(b.fecha_hora_inicio, b.fecha_hora_fin)
              JOIN cama kb ON kb.cama_id = b.cama_id JOIN area_unidad ub ON ub.area_unidad_id = kb.area_unidad_id
             WHERE ua.unidad_medica_id = ub.unidad_medica_id AND kb.censable
             ORDER BY 1, 2 LIMIT 1) x
     WHERE asigna.asigna_id = x.asigna_id$q$);
PERFORM pg_temp.debe_fallar('Segundo egreso del mismo ingreso',
  $q$INSERT INTO egreso (egreso_id, ingreso_id, fecha_hora_egreso, tipo_egreso, diagnostico_egreso, condicion_clinica)
    SELECT 2000000000, ingreso_id, fecha_hora_egreso, tipo_egreso, diagnostico_egreso, condicion_clinica FROM egreso LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Defunción con condición clínica',
  $q$UPDATE egreso SET tipo_egreso = 'defuncion'
     WHERE egreso_id = (SELECT min(egreso_id) FROM egreso WHERE condicion_clinica IS NOT NULL)$q$);
PERFORM pg_temp.debe_fallar('Incapacidad con un ramo que no está en la lista',
  $q$UPDATE incapacidad SET ramo_seguro = 'XX' WHERE incapacidad_id = 1$q$);
PERFORM pg_temp.debe_fallar('CURP con dígito verificador incorrecto',
  $q$UPDATE derechohabiente SET curp = left(curp, 17) || ((right(curp, 1)::int + 1) % 10)::text WHERE derechohabiente_id = 1$q$);
PERFORM pg_temp.debe_fallar('NSS con dígito verificador incorrecto',
  $q$UPDATE derechohabiente SET nss = left(nss, 10) || ((right(nss, 1)::int + 1) % 10)::text WHERE derechohabiente_id = 1$q$);
PERFORM pg_temp.debe_fallar('Empleado con CURP de dígito verificador incorrecto',
  $q$UPDATE empleado SET curp = left(curp, 17) || ((right(curp, 1)::int + 1) % 10)::text
      WHERE empleado_id = (SELECT min(empleado_id) FROM empleado)$q$);
PERFORM pg_temp.debe_fallar('CURP que no corresponde a la fecha de nacimiento',
  $q$UPDATE derechohabiente SET fecha_nacimiento = fecha_nacimiento + 1
      WHERE derechohabiente_id = (SELECT min(derechohabiente_id) FROM derechohabiente
                                   WHERE to_char(fecha_nacimiento, 'MMDD') < '1231' AND fecha_alta > fecha_nacimiento + 1)$q$);
PERFORM pg_temp.debe_fallar('CURP que no corresponde al sexo',
  $q$UPDATE derechohabiente SET sexo = CASE sexo WHEN 'H' THEN 'M' ELSE 'H' END,
           agregado_medico = left(agregado_medico, 1) || CASE sexo WHEN 'H' THEN 'F' ELSE 'M' END || substr(agregado_medico, 3)
      WHERE derechohabiente_id = 1$q$);
PERFORM pg_temp.debe_fallar('CURP con la posición 17 que no corresponde a su siglo',
  $q$UPDATE derechohabiente d SET curp = x.c17 || fn_curp_digito(x.c17)
      FROM (SELECT derechohabiente_id, left(curp, 16) || CASE WHEN substr(curp, 17, 1) ~ '[0-9]' THEN 'A' ELSE '0' END AS c17
              FROM derechohabiente WHERE derechohabiente_id = 1) x
     WHERE d.derechohabiente_id = x.derechohabiente_id$q$);
PERFORM pg_temp.debe_fallar('Nombre del derechohabiente en blanco',
  $q$UPDATE derechohabiente SET nombres = '   ' WHERE derechohabiente_id = 1$q$);
PERFORM pg_temp.debe_fallar('Dosis en blanco',
  $q$UPDATE detalle_receta SET dosis = '' WHERE detalle_receta_id = 1$q$);
PERFORM pg_temp.debe_fallar('Frecuencia en blanco',
  $q$UPDATE detalle_receta SET frecuencia = ' ' WHERE detalle_receta_id = 1$q$);
PERFORM pg_temp.debe_fallar('Domicilio del derechohabiente en blanco',
  $q$UPDATE derechohabiente SET calle = ' ' WHERE derechohabiente_id = 1$q$);
PERFORM pg_temp.debe_fallar('Nombre del empleado en blanco',
  $q$UPDATE empleado SET nombres = '' WHERE empleado_id = (SELECT min(empleado_id) FROM empleado)$q$);
PERFORM pg_temp.debe_fallar('Diagnóstico de la nota médica en blanco',
  $q$UPDATE nota_medica SET diagnostico = '' WHERE nota_medica_id = 1$q$);
PERFORM pg_temp.debe_fallar('Diagnóstico presuntivo en blanco',
  $q$UPDATE solicitud_estudio SET diagnostico_presuntivo = ' ' WHERE solicitud_estudio_id = (SELECT min(solicitud_estudio_id) FROM solicitud_estudio)$q$);
PERFORM pg_temp.debe_fallar('Diagnóstico de ingreso en blanco',
  $q$UPDATE ingreso SET diagnostico_ingreso = '' WHERE ingreso_id = (SELECT min(ingreso_id) FROM ingreso)$q$);
PERFORM pg_temp.debe_fallar('Diagnóstico de egreso en blanco',
  $q$UPDATE egreso SET diagnostico_egreso = '' WHERE egreso_id = (SELECT min(egreso_id) FROM egreso)$q$);
PERFORM pg_temp.debe_fallar('Escala de Glasgow incompleta',
  $q$UPDATE triage SET respuesta_verbal = NULL
      WHERE triage_id = (SELECT min(triage_id) FROM triage WHERE respuesta_verbal IS NOT NULL)$q$);
PERFORM pg_temp.debe_fallar('Presión sistólica sin diastólica',
  $q$UPDATE signos_vitales SET presion_diastolica = NULL
      WHERE signos_vitales_id = (SELECT min(signos_vitales_id) FROM signos_vitales WHERE presion_diastolica IS NOT NULL)$q$);
PERFORM pg_temp.debe_fallar('Toma de signos vitales sin ninguna medida',
  $q$UPDATE signos_vitales SET peso = NULL, talla = NULL, presion_sistolica = NULL, presion_diastolica = NULL,
           temperatura = NULL, frecuencia_cardiaca = NULL, frecuencia_respiratoria = NULL, glucosa = NULL,
           saturacion_oxigeno = NULL
      WHERE signos_vitales_id = 1$q$);
PERFORM pg_temp.debe_fallar('Parámetro sin valor de referencia',
  $q$UPDATE parametro SET valor_ref_min = NULL, valor_ref_max = NULL, valor_ref_texto = NULL WHERE parametro_id = 1$q$);
PERFORM pg_temp.debe_fallar('Recaída de una incapacidad por maternidad',
  $q$UPDATE incapacidad SET tipo = 'REC'
      WHERE incapacidad_id = (SELECT min(incapacidad_id) FROM incapacidad WHERE ramo_seguro = 'MAT')$q$,
  ARRAY['incapacidad'::regclass]);          -- sin disparador: el de recaídas la rechazaría antes por otra razón
PERFORM pg_temp.debe_fallar('Segunda pareja vigente del mismo titular',
  $q$INSERT INTO beneficiario (beneficiario_id, titular_id, familiar_id, parentesco, fecha_alta)
    SELECT 2000000000, b.titular_id, o.familiar_id, 'CONC', b.fecha_alta
      FROM beneficiario b
      JOIN beneficiario o ON o.parentesco = 'CONY' AND o.titular_id <> b.titular_id AND o.familiar_id <> b.titular_id
     WHERE b.parentesco = 'CONY' AND b.fecha_baja IS NULL
       AND o.fecha_baja < b.fecha_alta       -- la pareja de o ya terminó: solo choca la segunda pareja de b, no el único titular de o
       AND NOT EXISTS (SELECT 1 FROM beneficiario v WHERE v.familiar_id = o.familiar_id AND v.fecha_baja IS NULL)
     ORDER BY b.beneficiario_id, o.beneficiario_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Dos padres vigentes del mismo titular',
  $q$INSERT INTO beneficiario (beneficiario_id, titular_id, familiar_id, parentesco, fecha_alta)
    SELECT 2000000001, b.titular_id, o.familiar_id, 'PADR', b.fecha_alta
      FROM beneficiario b
      JOIN derechohabiente t ON t.derechohabiente_id = b.titular_id
      JOIN beneficiario o ON o.parentesco = 'PADR' AND o.titular_id <> b.titular_id AND o.familiar_id <> b.titular_id
      JOIN derechohabiente f ON f.derechohabiente_id = o.familiar_id AND f.fecha_defuncion IS NULL
                            AND f.fecha_nacimiento < t.fecha_nacimiento - 4400
     WHERE b.parentesco = 'PADR' AND b.fecha_baja IS NULL AND t.fecha_defuncion IS NULL
     ORDER BY b.beneficiario_id, o.beneficiario_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Dos parejas del mismo titular con periodos que se traslapan en el historial',
  $q$INSERT INTO beneficiario (beneficiario_id, titular_id, familiar_id, parentesco, fecha_alta, fecha_baja)
    SELECT 2000000002, b.titular_id, o.familiar_id, 'CONC', b.fecha_alta - 400, b.fecha_alta + 30
      FROM beneficiario b
      JOIN beneficiario o ON o.parentesco = 'CONY' AND o.titular_id <> b.titular_id AND o.familiar_id <> b.titular_id
      JOIN derechohabiente f ON f.derechohabiente_id = o.familiar_id
     WHERE b.parentesco = 'CONY' AND b.fecha_baja IS NULL AND f.fecha_nacimiento < b.fecha_alta - 400 - 6600
       AND o.fecha_baja < b.fecha_alta - 400
       AND NOT EXISTS (SELECT 1 FROM beneficiario v WHERE v.familiar_id = o.familiar_id AND v.fecha_baja IS NULL)
     ORDER BY b.beneficiario_id, o.beneficiario_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Dos médicos tratantes a la vez en el mismo ingreso',
  $q$INSERT INTO medico_trata (medico_trata_id, ingreso_id, empleado_id, rol, fecha_hora_inicio, fecha_hora_fin)
    SELECT 2000000000, ingreso_id, empleado_id, 'tratante', fecha_hora_inicio, fecha_hora_fin
      FROM medico_trata WHERE rol = 'tratante' ORDER BY medico_trata_id LIMIT 1$q$);

-- ---- Disparadores
PERFORM pg_temp.debe_fallar('Egreso de urgencias antes de la cita',
  $q$UPDATE cita SET fecha_hora_egreso_urgencias = fecha_hora - INTERVAL '1 hour'
      WHERE cita_id = (SELECT min(cita_id) FROM cita WHERE fecha_hora_egreso_urgencias IS NOT NULL)$q$);
PERFORM pg_temp.debe_fallar('Egreso de urgencias sin su destino',
  $q$UPDATE cita SET destino_urgencias = NULL
      WHERE cita_id = (SELECT min(cita_id) FROM cita WHERE fecha_hora_egreso_urgencias IS NOT NULL)$q$);
PERFORM pg_temp.debe_fallar('Egreso de urgencias en una cita que no está atendida',
  $q$INSERT INTO cita (derechohabiente_id, area_unidad_id, fecha_hora, estatus, fecha_hora_egreso_urgencias, destino_urgencias)
    SELECT derechohabiente_id, area_unidad_id, fecha_hora + INTERVAL '1 minute', 'cancelada', fecha_hora_egreso_urgencias,
           destino_urgencias
      FROM cita WHERE fecha_hora_egreso_urgencias IS NOT NULL ORDER BY cita_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Solicitud de estudios cancelada después de admitirse',
  $q$UPDATE solicitud_estudio SET fecha_hora_cancelacion = fecha_hora_admision + INTERVAL '1 hour'
      WHERE solicitud_estudio_id = (SELECT min(solicitud_estudio_id) FROM solicitud_estudio WHERE fecha_hora_admision IS NOT NULL)$q$);
PERFORM pg_temp.debe_fallar('Solicitud de estudios cancelada antes de ordenarse',
  $q$UPDATE solicitud_estudio SET fecha_hora_cancelacion = fecha_orden - 1 + TIME '10:00'
      WHERE solicitud_estudio_id = (SELECT min(solicitud_estudio_id) FROM solicitud_estudio WHERE fecha_hora_admision IS NULL)$q$);
PERFORM pg_temp.debe_fallar('Resultado con parámetro de otro estudio',
  $q$INSERT INTO resultado (resultado_id, detalle_solicitud_id, parametro_id, valor_texto)
    SELECT 2000000000, d.detalle_solicitud_id, p.parametro_id, '1' FROM detalle_solicitud d, parametro p
     WHERE NOT EXISTS (SELECT 1 FROM detalle_estudio e WHERE e.estudio_id = d.estudio_id AND e.parametro_id = p.parametro_id)
     LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Segundo ingreso abierto del mismo paciente (diferida)',
  $q$WITH abierto AS (DELETE FROM egreso WHERE egreso_id = (SELECT min(egreso_id) FROM egreso) RETURNING ingreso_id)
    INSERT INTO ingreso SELECT 2000000000, i.cita_id, i.fecha_hora_ingreso, i.via_procedencia, i.diagnostico_ingreso
      FROM ingreso i JOIN abierto USING (ingreso_id)$q$);
PERFORM pg_temp.debe_fallar('Egreso hospitalario antes del ingreso',
  $q$UPDATE egreso e SET fecha_hora_egreso = i.fecha_hora_ingreso - INTERVAL '1 hour'
      FROM ingreso i WHERE i.ingreso_id = e.ingreso_id AND e.egreso_id = 1$q$);

-- ---- Disparadores de validación (docs/disparadores.md)
PERFORM pg_temp.debe_fallar('Borrar un expediente clínico',
  $q$DELETE FROM expediente WHERE expediente_id = (SELECT min(expediente_id) FROM expediente)$q$);
PERFORM pg_temp.debe_fallar('Borrar una nota médica',
  $q$DELETE FROM nota_medica WHERE nota_medica_id = (SELECT min(nota_medica_id) FROM nota_medica)$q$);
PERFORM pg_temp.debe_fallar('Nota médica en el expediente de otra persona que la de su cita',
  $q$UPDATE nota_medica n SET expediente_id = (SELECT min(x.expediente_id) FROM expediente x WHERE x.expediente_id <> n.expediente_id)
      WHERE nota_medica_id = (SELECT min(nota_medica_id) FROM nota_medica)$q$);
PERFORM pg_temp.debe_fallar('Expediente que cambia de derechohabiente',
  $q$UPDATE expediente SET derechohabiente_id = (SELECT max(derechohabiente_id) FROM derechohabiente)
      WHERE expediente_id = (SELECT min(expediente_id) FROM expediente)$q$);
PERFORM pg_temp.debe_fallar('Cita con notas en el expediente que cambia de paciente',
  $q$UPDATE cita c SET derechohabiente_id = b.familiar_id
      FROM beneficiario b
     WHERE b.titular_id = c.derechohabiente_id AND b.fecha_baja IS NULL
       AND c.cita_id = (SELECT min(c2.cita_id) FROM cita c2 JOIN beneficiario b2 ON b2.titular_id = c2.derechohabiente_id
                         WHERE b2.fecha_baja IS NULL AND EXISTS (SELECT 1 FROM nota_medica n WHERE n.cita_id = c2.cita_id))$q$);
PERFORM pg_temp.debe_fallar('Subdelegación que depende de un órgano que no es OOAD',
  $q$UPDATE subdelegacion SET organo_desconcentrado_id = (SELECT min(organo_desconcentrado_id) FROM organo_desconcentrado WHERE tipo = 'UMAE')
      WHERE subdelegacion_id = 1$q$);
PERFORM pg_temp.debe_fallar('Agregado médico que no corresponde al sexo o al año de nacimiento',
  $q$UPDATE derechohabiente SET agregado_medico = '9M1800OR' WHERE derechohabiente_id = 1$q$);
PERFORM pg_temp.debe_fallar('Cambiar un registro de asegurado a beneficiario (su agregado pasa a terminar en un parentesco)',
  $q$UPDATE derechohabiente SET agregado_medico = '9' || substr(agregado_medico, 2, 5) || 'CONY'
      WHERE derechohabiente_id = (SELECT min(derechohabiente_id) FROM derechohabiente WHERE fn_es_asegurado(agregado_medico))$q$);
PERFORM pg_temp.debe_fallar('Afiliación en un registro de beneficiario',
  $q$UPDATE afiliacion SET derechohabiente_id = (SELECT min(derechohabiente_id) FROM derechohabiente
                                                 WHERE NOT fn_es_asegurado(agregado_medico))
      WHERE afiliacion_id = 1$q$);
PERFORM pg_temp.debe_fallar('Titular que es un registro de beneficiario',
  $q$UPDATE beneficiario b SET titular_id = (SELECT min(derechohabiente_id) FROM derechohabiente
                                             WHERE NOT fn_es_asegurado(agregado_medico) AND derechohabiente_id <> b.familiar_id)
      WHERE beneficiario_id = 1$q$);
PERFORM pg_temp.debe_fallar('Parentesco que no corresponde a la edad o al sexo del beneficiario',
  $q$UPDATE beneficiario SET parentesco = 'PADR'
      WHERE beneficiario_id = (SELECT min(beneficiario_id) FROM beneficiario WHERE parentesco = 'HIJO')$q$);
PERFORM pg_temp.debe_fallar('Defunción anterior a atenciones ya registradas',
  $q$UPDATE derechohabiente d SET fecha_defuncion = d.fecha_alta
      WHERE derechohabiente_id = (SELECT min(c.derechohabiente_id) FROM cita c JOIN derechohabiente x USING (derechohabiente_id)
                                   WHERE c.estatus = 'atendida' AND c.fecha_hora::date > x.fecha_alta)$q$);
PERFORM pg_temp.debe_fallar('Cita sin derecho a servicio médico',
  $q$INSERT INTO cita (derechohabiente_id, area_unidad_id, fecha_hora, estatus)
    SELECT a.derechohabiente_id, (SELECT min(area_unidad_id) FROM area_unidad), min(a.fecha_alta) - 1 + TIME '10:00', 'cancelada'
      FROM afiliacion a WHERE NOT EXISTS (SELECT 1 FROM beneficiario b WHERE b.familiar_id = a.derechohabiente_id)
     GROUP BY a.derechohabiente_id ORDER BY 1 LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Cita de quien solo tiene la modalidad 17 (reversión de cuotas: sin servicio médico del IMSS)',
  $q$INSERT INTO cita (derechohabiente_id, area_unidad_id, fecha_hora, estatus)
    SELECT a.derechohabiente_id, k.area_unidad_id, GREATEST(a.fecha_alta, s.fecha_inicio) + 1 + TIME '10:00', 'cancelada'
      FROM afiliacion a JOIN adscripcion s ON s.derechohabiente_id = a.derechohabiente_id AND s.fecha_fin IS NULL
      JOIN consultorio k USING (consultorio_id)
     WHERE a.modalidad_id = 17 AND a.fecha_baja IS NULL AND a.fecha_fin_vigencia IS NULL
       AND NOT EXISTS (SELECT 1 FROM afiliacion o WHERE o.derechohabiente_id = a.derechohabiente_id AND o.modalidad_id NOT IN (40, 17))
       AND NOT EXISTS (SELECT 1 FROM beneficiario b WHERE b.familiar_id = a.derechohabiente_id)
     ORDER BY a.derechohabiente_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Cita atendida por alguien que no es médico',
  $q$UPDATE cita SET empleado_id = (SELECT min(empleado_id) FROM empleado WHERE puesto = 'enfermeria') WHERE cita_id = 1$q$);
PERFORM pg_temp.debe_fallar('Cita atendida por un médico de otra unidad',
  $q$UPDATE cita c SET empleado_id = (SELECT e.empleado_id FROM v_empleado e
                                       WHERE e.puesto = 'medico' AND e.unidad_medica_id <>
                                             (SELECT unidad_medica_id FROM area_unidad WHERE area_unidad_id = c.area_unidad_id)
                                       ORDER BY 1 LIMIT 1)
      WHERE cita_id = (SELECT min(cita_id) FROM cita WHERE estatus = 'atendida')$q$);
PERFORM pg_temp.debe_fallar('Cita cancelada que se vuelve a programar',
  $q$UPDATE cita SET estatus = 'programada' WHERE cita_id = (SELECT min(cita_id) FROM cita WHERE estatus = 'cancelada')$q$);
PERFORM pg_temp.debe_fallar('Cita atendida con fecha futura',
  $q$UPDATE cita SET fecha_hora = LOCALTIMESTAMP(0) + INTERVAL '30 days'
      WHERE cita_id = (SELECT min(cita_id) FROM cita WHERE estatus = 'atendida')$q$);
PERFORM pg_temp.debe_fallar('Dar por atendida una cita cuya nota médica no tiene diagnóstico (diferida)',
  $q$UPDATE cita SET estatus = 'atendida'
      WHERE cita_id = (SELECT min(cita_id) FROM v_cita WHERE estatus = 'programada' AND tipo IN ('medicina_familiar', 'especialidad')
                         AND fecha_hora <= LOCALTIMESTAMP)$q$);
PERFORM pg_temp.debe_fallar('Nota de consulta firmada por otro médico que el que atendió la cita',
  $q$UPDATE nota_medica n SET empleado_id = (SELECT min(e.empleado_id) FROM empleado e
                                               WHERE e.puesto = 'medico' AND e.empleado_id <> c.empleado_id)
      FROM v_cita c WHERE c.cita_id = n.cita_id AND c.tipo <> 'urgencia'
       AND n.nota_medica_id = (SELECT min(n2.nota_medica_id) FROM nota_medica n2 JOIN v_cita c2 USING (cita_id)
                                WHERE c2.tipo <> 'urgencia')$q$);
PERFORM pg_temp.debe_fallar('Egreso de urgencias en una cita que no es de urgencias',
  $q$UPDATE cita SET fecha_hora_egreso_urgencias = fecha_hora + INTERVAL '1 hour', destino_urgencias = 'alta_domicilio'
      WHERE cita_id = (SELECT min(cita_id) FROM v_cita WHERE tipo <> 'urgencia' AND estatus = 'atendida')$q$);
PERFORM pg_temp.debe_fallar('Triage en una cita que no es de urgencias',
  $q$INSERT INTO triage (cita_id, fecha_hora_inicio, color)
    SELECT cita_id, fecha_hora, 'verde' FROM v_cita WHERE tipo <> 'urgencia' AND estatus = 'atendida' ORDER BY cita_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Estudio realizado en una solicitud cancelada',
  $q$UPDATE detalle_solicitud d SET empleado_realiza_id = x.empleado_realiza_id, fecha_hora_realizacion = s.fecha_orden + TIME '23:00'
      FROM solicitud_estudio s,
           (SELECT empleado_realiza_id FROM detalle_solicitud WHERE empleado_realiza_id IS NOT NULL ORDER BY 1 LIMIT 1) x
     WHERE s.solicitud_estudio_id = d.solicitud_estudio_id
       AND d.detalle_solicitud_id = (SELECT min(d2.detalle_solicitud_id) FROM detalle_solicitud d2
                                       JOIN solicitud_estudio s2 ON s2.solicitud_estudio_id = d2.solicitud_estudio_id
                                      WHERE s2.fecha_hora_cancelacion IS NOT NULL)$q$);
PERFORM pg_temp.debe_fallar('Receta en una cita que no se atendió',
  $q$INSERT INTO receta (cita_id, fecha_expedicion, fecha_vencimiento)
    SELECT cita_id, fecha_hora, fecha_hora::date + 15 FROM cita WHERE estatus = 'cancelada' ORDER BY cita_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Estudio realizado o liberado por quien no puede',
  $q$UPDATE detalle_solicitud SET empleado_libera_id = (SELECT min(empleado_id) FROM empleado WHERE puesto = 'medico')
     WHERE detalle_solicitud_id = (SELECT min(detalle_solicitud_id) FROM detalle_solicitud WHERE fecha_hora_liberacion IS NOT NULL)$q$);
PERFORM pg_temp.debe_fallar('Resultado con un parámetro que no corresponde al sexo o a la edad del paciente',
  $q$UPDATE resultado r SET parametro_id = otro.parametro_id
      FROM (SELECT r2.resultado_id, q.parametro_id
              FROM resultado r2
              JOIN detalle_solicitud d USING (detalle_solicitud_id)
              JOIN parametro p ON p.parametro_id = r2.parametro_id
              JOIN parametro q ON q.nombre = p.nombre AND q.sexo <> p.sexo
              JOIN detalle_estudio de ON de.estudio_id = d.estudio_id AND de.parametro_id = q.parametro_id
             ORDER BY r2.resultado_id LIMIT 1) otro
     WHERE r.resultado_id = otro.resultado_id$q$);
PERFORM pg_temp.debe_fallar('Ingreso por urgencias desde una cita de consulta',
  $q$INSERT INTO ingreso (cita_id, fecha_hora_ingreso, via_procedencia, diagnostico_ingreso)
    SELECT cita_id, fecha_hora, 'urgencias', 'R69 Causas de morbilidad desconocidas'
      FROM v_cita WHERE tipo = 'medicina_familiar' AND estatus = 'atendida' ORDER BY cita_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Asignación de cama abierta después del egreso',
  $q$UPDATE asigna SET fecha_hora_fin = NULL
      WHERE asigna_id = (SELECT max(a.asigna_id) FROM asigna a JOIN egreso e USING (ingreso_id))$q$);
PERFORM pg_temp.debe_fallar('Incapacidades traslapadas de la misma persona',
  $q$INSERT INTO incapacidad (cita_id, ramo_seguro, tipo, fecha_expedicion, fecha_inicio, dias_autorizados)
    SELECT cita_id, ramo_seguro, 'INI', fecha_expedicion, fecha_inicio, dias_autorizados
      FROM incapacidad ORDER BY incapacidad_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Receta con un folio que ya existe (el folio es la llave, receta_id)',
  $q$INSERT INTO receta (receta_id, cita_id, fecha_expedicion, fecha_vencimiento)
    SELECT receta_id, cita_id, fecha_expedicion, fecha_vencimiento FROM receta ORDER BY receta_id LIMIT 1$q$,
  ARRAY['receta'::regclass]);               -- sin disparadores: prueba la restricción sola
PERFORM pg_temp.debe_fallar('Incapacidad con un folio que ya existe (el folio es la llave, incapacidad_id)',
  $q$INSERT INTO incapacidad (incapacidad_id, cita_id, ramo_seguro, tipo, fecha_expedicion, fecha_inicio, dias_autorizados)
    SELECT incapacidad_id, cita_id, ramo_seguro, tipo, fecha_expedicion, fecha_inicio, dias_autorizados
      FROM incapacidad ORDER BY incapacidad_id LIMIT 1$q$,
  ARRAY['incapacidad'::regclass]);
PERFORM pg_temp.debe_fallar('Incapacidad por maternidad de un hombre',
  $q$UPDATE incapacidad SET ramo_seguro = 'MAT'
      WHERE incapacidad_id = (SELECT min(i.incapacidad_id) FROM v_incapacidad i JOIN derechohabiente d USING (derechohabiente_id)
                            WHERE d.sexo = 'H' AND i.tipo = 'INI')$q$);
PERFORM pg_temp.debe_fallar('Pareja menor de edad al darse de alta como beneficiario',
  $q$UPDATE beneficiario b SET fecha_alta = f.fecha_nacimiento + INTERVAL '17 years'
      FROM derechohabiente f
     WHERE f.derechohabiente_id = b.familiar_id
       AND b.beneficiario_id = (SELECT min(beneficiario_id) FROM beneficiario WHERE parentesco = 'CONY')$q$);
PERFORM pg_temp.debe_fallar('Subsecuente que no empieza al día siguiente de que termina otra incapacidad de su ramo',
  $q$UPDATE incapacidad SET fecha_inicio = fecha_inicio + 5
      WHERE incapacidad_id = (SELECT min(i.incapacidad_id) FROM v_incapacidad i
                               WHERE i.tipo = 'SUB' AND NOT EXISTS (SELECT 1 FROM v_incapacidad x
                                       WHERE x.derechohabiente_id = i.derechohabiente_id AND x.fecha_inicio > i.fecha_inicio))$q$);
PERFORM pg_temp.debe_fallar('Cita sin ingreso hospitalario con más de una incapacidad',
  $q$INSERT INTO incapacidad (cita_id, ramo_seguro, tipo, fecha_expedicion, fecha_inicio, dias_autorizados)
    SELECT i.cita_id, i.ramo_seguro, 'SUB', i.fecha_expedicion, i.fecha_fin + 1, 3
      FROM incapacidad i
     WHERE NOT EXISTS (SELECT 1 FROM ingreso h WHERE h.cita_id = i.cita_id)
       AND NOT EXISTS (SELECT 1 FROM incapacidad x JOIN cita cx USING (cita_id) JOIN cita ci ON ci.cita_id = i.cita_id
                        WHERE cx.derechohabiente_id = ci.derechohabiente_id AND x.fecha_inicio > i.fecha_fin)
     ORDER BY i.incapacidad_id LIMIT 1$q$);

-- ---- Disparadores automáticos: flujos de captura a mano que entran completos
PERFORM pg_temp.debe_cumplir('Alta de derechohabiente: se abre su expediente',
  $q$INSERT INTO derechohabiente (nss, agregado_medico, curp, nombres, primer_apellido, sexo, fecha_nacimiento,
                                 fecha_alta, calle, numero_exterior, colonia, codigo_postal, municipio, estado)
    SELECT '99999999990', agregado_medico, 'ZZZZ' || substr(curp, 5, 13) || fn_curp_digito('ZZZZ' || substr(curp, 5, 13)),
           nombres, primer_apellido, sexo, fecha_nacimiento,
           fecha_alta, calle, numero_exterior, colonia, codigo_postal, municipio, estado
      FROM derechohabiente WHERE derechohabiente_id = 1$q$,
  $q$SELECT EXISTS (SELECT 1 FROM expediente x JOIN derechohabiente d USING (derechohabiente_id) WHERE d.nss = '99999999990')$q$);
PERFORM pg_temp.debe_cumplir('Consulta: al empezar la atención se crea la nota médica; se completa y la cita queda atendida',
  $q$DO $d$
    DECLARE c integer;
    BEGIN
        SELECT min(cita_id) INTO c FROM v_cita WHERE estatus = 'programada' AND tipo IN ('medicina_familiar', 'especialidad') AND fecha_hora <= LOCALTIMESTAMP
                                    AND empleado_id IS NOT NULL;
        UPDATE cita SET motivo = 'PRUEBA consulta', estatus = 'en_atencion' WHERE cita_id = c;
        UPDATE nota_medica SET diagnostico = 'J00 Rinofaringitis aguda [resfriado común]' WHERE cita_id = c;
        UPDATE cita SET estatus = 'atendida' WHERE cita_id = c;
    END $d$$q$,
  $q$SELECT EXISTS (SELECT 1 FROM cita c JOIN nota_medica n USING (cita_id)
                       JOIN expediente x ON x.expediente_id = n.expediente_id AND x.derechohabiente_id = c.derechohabiente_id
                     WHERE c.motivo = 'PRUEBA consulta' AND c.estatus = 'atendida' AND n.diagnostico LIKE 'J00%'
                       AND n.empleado_id = c.empleado_id AND n.sintomas = 'PRUEBA consulta')$q$);
PERFORM pg_temp.debe_cumplir('Nota capturada a mano solo con su cita: queda en el expediente del paciente',
  $q$INSERT INTO nota_medica (cita_id, empleado_id, tipo, fecha_hora, sintomas, diagnostico)
    SELECT cita_id, empleado_id, 'evolucion', fecha_hora, 'PRUEBA nota a mano', 'J00 Rinofaringitis aguda [resfriado común]'
      FROM v_cita WHERE estatus = 'atendida' AND tipo <> 'urgencia' ORDER BY cita_id LIMIT 1$q$,
  $q$SELECT EXISTS (SELECT 1 FROM nota_medica n JOIN cita c USING (cita_id) JOIN expediente x USING (expediente_id)
                     WHERE n.sintomas = 'PRUEBA nota a mano' AND x.derechohabiente_id = c.derechohabiente_id)$q$);
PERFORM pg_temp.debe_cumplir('Urgencia: al empezar se crea su nota inicial, y con el egreso la cita queda atendida',
  $q$DO $d$
    DECLARE area integer; medico integer; paciente integer; c integer;
            t timestamp := date_trunc('minute', LOCALTIMESTAMP) - INTERVAL '2 hours';
    BEGIN
        SELECT au.area_unidad_id, e.empleado_id INTO area, medico
          FROM area_unidad au JOIN area_medica am USING (area_medica_id)
          JOIN empleado e ON e.puesto = 'medico' AND fn_unidad_empleado(e.empleado_id) = au.unidad_medica_id
         WHERE am.categoria = 'urgencias' ORDER BY 1, 2 LIMIT 1;
        SELECT d.derechohabiente_id INTO paciente FROM derechohabiente d
         WHERE d.fecha_defuncion IS NULL AND fn_tiene_derecho(d.derechohabiente_id, t::date)
           AND NOT EXISTS (SELECT 1 FROM cita c WHERE c.derechohabiente_id = d.derechohabiente_id
                              AND c.estatus <> 'programada' AND c.fecha_hora >= t::date)
         ORDER BY 1 LIMIT 1;
        INSERT INTO cita (derechohabiente_id, area_unidad_id, empleado_id, fecha_hora, motivo, estatus)
        VALUES (paciente, area, medico, t, 'PRUEBA urgencia', 'en_atencion') RETURNING cita_id INTO c;
        UPDATE nota_medica SET diagnostico = 'R07.4 Dolor en el pecho, no especificado' WHERE cita_id = c;
        INSERT INTO triage (cita_id, fecha_hora_inicio, fecha_hora_fin, color) VALUES (c, t, t + INTERVAL '10 minutes', 'amarillo');
        UPDATE cita SET fecha_hora_egreso_urgencias = t + INTERVAL '1 hour', destino_urgencias = 'alta_domicilio' WHERE cita_id = c;
    END $d$$q$,
  $q$SELECT EXISTS (SELECT 1 FROM cita c JOIN nota_medica n USING (cita_id)
                     WHERE c.motivo = 'PRUEBA urgencia' AND c.estatus = 'atendida' AND c.destino_urgencias = 'alta_domicilio'
                       AND n.tipo = 'inicial')$q$);
PERFORM pg_temp.debe_cumplir('Hospitalización: el ingreso cierra la urgencia, el cambio de cama cierra la anterior y el egreso por defunción libera camas y médicos y da de baja a la persona',
  $q$DO $d$
    DECLARE cama1 integer; cama2 integer; area integer; medico integer; paciente integer; c integer; i integer;
            t timestamp := date_trunc('minute', LOCALTIMESTAMP) - INTERVAL '6 hours';
    BEGIN
        SELECT k1.cama_id, k2.cama_id, au.area_unidad_id, e.empleado_id INTO cama1, cama2, area, medico
          FROM cama k1 JOIN area_unidad a1 ON a1.area_unidad_id = k1.area_unidad_id
          JOIN cama k2 ON k2.area_unidad_id = k1.area_unidad_id AND k2.cama_id > k1.cama_id
          JOIN area_unidad au ON au.unidad_medica_id = a1.unidad_medica_id
          JOIN area_medica am ON am.area_medica_id = au.area_medica_id AND am.categoria = 'urgencias'
          JOIN empleado e ON e.puesto = 'medico' AND fn_unidad_empleado(e.empleado_id) = a1.unidad_medica_id
         WHERE k1.censable AND k2.censable AND k1.estatus = 'disponible' AND k2.estatus = 'disponible'
           AND NOT EXISTS (SELECT 1 FROM asigna x WHERE x.cama_id IN (k1.cama_id, k2.cama_id) AND x.fecha_hora_fin IS NULL)
         ORDER BY 1, 2, 3, 4 LIMIT 1;
        SELECT d.derechohabiente_id INTO paciente FROM derechohabiente d
         WHERE d.fecha_defuncion IS NULL AND fn_tiene_derecho(d.derechohabiente_id, t::date)
           AND NOT EXISTS (SELECT 1 FROM cita c JOIN incapacidad x USING (cita_id)
                            WHERE c.derechohabiente_id = d.derechohabiente_id AND x.fecha_inicio > CURRENT_DATE - 1)
           AND NOT EXISTS (SELECT 1 FROM cita c WHERE c.derechohabiente_id = d.derechohabiente_id
                              AND c.estatus <> 'programada' AND c.fecha_hora >= t::date)
         ORDER BY 1 LIMIT 1;
        INSERT INTO cita (derechohabiente_id, area_unidad_id, empleado_id, fecha_hora, motivo, estatus)
        VALUES (paciente, area, medico, t, 'PRUEBA hospital', 'en_atencion') RETURNING cita_id INTO c;
        UPDATE nota_medica SET diagnostico = 'I21.9 Infarto agudo del miocardio, sin otra especificación' WHERE cita_id = c;
        INSERT INTO ingreso (cita_id, fecha_hora_ingreso, via_procedencia, diagnostico_ingreso)
        VALUES (c, t + INTERVAL '1 hour', 'urgencias', 'I21.9 Infarto agudo del miocardio, sin otra especificación')
        RETURNING ingreso_id INTO i;
        INSERT INTO asigna (ingreso_id, cama_id, fecha_hora_inicio) VALUES (i, cama1, t + INTERVAL '1 hour');
        INSERT INTO medico_trata (ingreso_id, empleado_id, rol, fecha_hora_inicio) VALUES (i, medico, 'tratante', t + INTERVAL '1 hour');
        INSERT INTO asigna (ingreso_id, cama_id, fecha_hora_inicio, motivo_cambio)
        VALUES (i, cama2, t + INTERVAL '3 hours', 'Cambio de cama');
        INSERT INTO egreso (ingreso_id, fecha_hora_egreso, tipo_egreso, diagnostico_egreso)
        VALUES (i, t + INTERVAL '5 hours', 'defuncion', 'I21.9 Infarto agudo del miocardio, sin otra especificación');
    END $d$$q$,
  $q$SELECT c.destino_urgencias = 'hospitalizacion' AND c.estatus = 'atendida'
            AND (SELECT count(*) FROM asigna a WHERE a.ingreso_id = i.ingreso_id) = 2
            AND NOT EXISTS (SELECT 1 FROM asigna a WHERE a.ingreso_id = i.ingreso_id AND a.fecha_hora_fin IS NULL)
            AND NOT EXISTS (SELECT 1 FROM medico_trata m WHERE m.ingreso_id = i.ingreso_id AND m.fecha_hora_fin IS NULL)
            AND d.fecha_defuncion IS NOT NULL
            AND NOT EXISTS (SELECT 1 FROM afiliacion a WHERE a.derechohabiente_id = d.derechohabiente_id AND a.fecha_baja IS NULL)
            AND NOT EXISTS (SELECT 1 FROM adscripcion a WHERE a.derechohabiente_id = d.derechohabiente_id AND a.fecha_fin IS NULL)
       FROM cita c JOIN ingreso i USING (cita_id) JOIN derechohabiente d USING (derechohabiente_id)
      WHERE c.motivo = 'PRUEBA hospital'$q$);
PERFORM pg_temp.debe_cumplir('Cambio de consultorio: la adscripción nueva cierra la anterior',
  $q$INSERT INTO adscripcion (derechohabiente_id, consultorio_id, turno, fecha_inicio)
    SELECT a.derechohabiente_id, a.consultorio_id, a.turno, CURRENT_DATE
      FROM adscripcion a JOIN derechohabiente d USING (derechohabiente_id)
     WHERE a.fecha_fin IS NULL AND a.fecha_inicio < CURRENT_DATE AND d.fecha_defuncion IS NULL ORDER BY 1 LIMIT 1$q$,
  $q$SELECT EXISTS (SELECT 1 FROM adscripcion a JOIN adscripcion b USING (derechohabiente_id)
                     WHERE b.fecha_inicio = CURRENT_DATE AND b.fecha_fin IS NULL AND a.fecha_fin = CURRENT_DATE - 1)$q$);
PERFORM pg_temp.debe_cumplir('Solicitud de estudios: el estatus se calcula; cancelar una sin admitir la deja cancelada',
  $q$UPDATE solicitud_estudio SET fecha_hora_cancelacion = fecha_orden + TIME '23:59'
      WHERE solicitud_estudio_id = (SELECT min(solicitud_estudio_id) FROM solicitud_estudio
                                     WHERE fecha_hora_admision IS NULL AND fecha_hora_cancelacion IS NULL)$q$,
  $q$SELECT EXISTS (SELECT 1 FROM v_solicitud_estudio WHERE estatus = 'cancelada' AND fecha_hora_cancelacion = fecha_orden + TIME '23:59')
            AND NOT EXISTS (SELECT 1 FROM v_solicitud_estudio s
                             WHERE s.estatus = 'recibida'
                               AND EXISTS (SELECT 1 FROM detalle_solicitud d WHERE d.solicitud_estudio_id = s.solicitud_estudio_id
                                              AND d.fecha_hora_realizacion IS NOT NULL))$q$);
PERFORM pg_temp.debe_cumplir('Una persona como asegurado y como beneficiario: dos registros, dos expedientes, y un cambio de nombre se copia al otro',
  $q$DO $d$
    DECLARE x derechohabiente; t derechohabiente;
    BEGIN
        -- un asegurado adulto que no es beneficiario de nadie, y un titular cuya modalidad admite beneficiarios
        SELECT d.* INTO x FROM derechohabiente d
         WHERE d.fecha_defuncion IS NULL AND d.fecha_nacimiento < CURRENT_DATE - INTERVAL '25 years'
           AND EXISTS (SELECT 1 FROM afiliacion a WHERE a.derechohabiente_id = d.derechohabiente_id AND a.fecha_baja IS NULL)
           AND NOT EXISTS (SELECT 1 FROM beneficiario b WHERE b.familiar_id = d.derechohabiente_id)
           AND NOT EXISTS (SELECT 1 FROM derechohabiente y WHERE y.curp = d.curp AND y.derechohabiente_id <> d.derechohabiente_id)
         ORDER BY 1 LIMIT 1;
        SELECT d.* INTO t FROM derechohabiente d
         WHERE d.fecha_defuncion IS NULL AND d.derechohabiente_id <> x.derechohabiente_id AND d.nss <> x.nss
           AND EXISTS (SELECT 1 FROM afiliacion a JOIN modalidad m ON m.modalidad_id = a.modalidad_id
                        WHERE a.derechohabiente_id = d.derechohabiente_id AND a.fecha_baja IS NULL AND m.permite_beneficiarios)
           AND NOT EXISTS (SELECT 1 FROM beneficiario b WHERE b.titular_id = d.derechohabiente_id
                            AND b.parentesco IN ('CONY', 'CONC', 'UCIV') AND coalesce(b.fecha_baja, 'infinity') > CURRENT_DATE)
           AND NOT EXISTS (SELECT 1 FROM afiliacion a JOIN modalidad m ON m.modalidad_id = a.modalidad_id
                            WHERE a.derechohabiente_id = d.derechohabiente_id AND a.fecha_baja IS NULL AND NOT m.permite_beneficiarios)
         ORDER BY 1 LIMIT 1;
        INSERT INTO derechohabiente (nss, agregado_medico, curp, nombres, primer_apellido, segundo_apellido,
                                     sexo, fecha_nacimiento, fecha_alta, tipo_sangre, calle, numero_exterior, colonia,
                                     codigo_postal, municipio, estado)
        VALUES (t.nss, '9' || substr(x.agregado_medico, 2, 5) || 'CONY', x.curp, x.nombres, x.primer_apellido,
                x.segundo_apellido, x.sexo, x.fecha_nacimiento, CURRENT_DATE, x.tipo_sangre, x.calle, x.numero_exterior,
                x.colonia, x.codigo_postal, x.municipio, x.estado);
        INSERT INTO beneficiario (titular_id, familiar_id, parentesco)
        SELECT t.derechohabiente_id, derechohabiente_id, 'CONY' FROM derechohabiente
         WHERE curp = x.curp AND derechohabiente_id <> x.derechohabiente_id;
        UPDATE derechohabiente SET nombres = 'PRUEBA' WHERE derechohabiente_id = x.derechohabiente_id;
    END $d$$q$,
  $q$SELECT (SELECT count(*) FROM expediente e JOIN derechohabiente d USING (derechohabiente_id) WHERE d.nombres = 'PRUEBA') = 2
            AND (SELECT count(DISTINCT curp) FROM derechohabiente WHERE nombres = 'PRUEBA') = 1$q$);
-- R12: la base ya no recalcula el NSS ni el agregado del beneficiario: si el alta con otro titular no los trae, la revisión en bloque lo señala
PERFORM pg_temp.debe_detectar('Registro de beneficiario sin el NSS del titular o el parentesco de su registro más reciente',
  $q$DO $d$
    DECLARE f derechohabiente; t derechohabiente;
    BEGIN
        -- un registro de beneficiario adulto con su registro vigente, y otro titular cuya modalidad admite beneficiarios
        SELECT d.* INTO f FROM derechohabiente d JOIN beneficiario b ON b.familiar_id = d.derechohabiente_id
         WHERE NOT fn_es_asegurado(d.agregado_medico) AND d.fecha_defuncion IS NULL AND b.fecha_baja IS NULL
           AND b.fecha_alta < CURRENT_DATE AND d.fecha_nacimiento < CURRENT_DATE - INTERVAL '25 years'
           AND NOT EXISTS (SELECT 1 FROM beneficiario o WHERE o.familiar_id = d.derechohabiente_id
                            AND (o.fecha_alta >= CURRENT_DATE OR o.fecha_baja > CURRENT_DATE))
         ORDER BY 1 LIMIT 1;
        SELECT d.* INTO t FROM derechohabiente d
         WHERE fn_es_asegurado(d.agregado_medico) AND d.fecha_defuncion IS NULL AND d.nss <> f.nss AND d.curp <> f.curp
           AND EXISTS (SELECT 1 FROM afiliacion a JOIN modalidad m ON m.modalidad_id = a.modalidad_id
                        WHERE a.derechohabiente_id = d.derechohabiente_id AND a.fecha_baja IS NULL AND m.permite_beneficiarios)
           AND NOT EXISTS (SELECT 1 FROM afiliacion a JOIN modalidad m ON m.modalidad_id = a.modalidad_id
                            WHERE a.derechohabiente_id = d.derechohabiente_id AND a.fecha_baja IS NULL AND NOT m.permite_beneficiarios)
           AND NOT EXISTS (SELECT 1 FROM beneficiario b WHERE b.titular_id = d.derechohabiente_id
                            AND b.parentesco IN ('CONY', 'CONC', 'UCIV') AND coalesce(b.fecha_baja, 'infinity') > CURRENT_DATE)
         ORDER BY 1 LIMIT 1;
        UPDATE beneficiario SET fecha_baja = CURRENT_DATE WHERE familiar_id = f.derechohabiente_id AND fecha_baja IS NULL;
        INSERT INTO beneficiario (titular_id, familiar_id, parentesco) VALUES (t.derechohabiente_id, f.derechohabiente_id, 'CONC');
    END $d$$q$);
PERFORM pg_temp.debe_fallar('Dos registros de beneficiario de la misma persona (a lo más uno de cada tipo)',
  $q$INSERT INTO derechohabiente (nss, agregado_medico, curp, nombres, primer_apellido, segundo_apellido,
                               sexo, fecha_nacimiento, fecha_alta, tipo_sangre, calle, numero_exterior, colonia,
                               codigo_postal, municipio, estado)
    SELECT d.nss, '8' || substr(d.agregado_medico, 2), d.curp, d.nombres, d.primer_apellido, d.segundo_apellido, d.sexo,
           d.fecha_nacimiento, d.fecha_alta, d.tipo_sangre, d.calle, d.numero_exterior, d.colonia, d.codigo_postal,
           d.municipio, d.estado
      FROM derechohabiente d WHERE NOT fn_es_asegurado(d.agregado_medico) ORDER BY 1 LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Segundo registro de una persona con otros datos personales',
  $q$INSERT INTO derechohabiente (nss, agregado_medico, curp, nombres, primer_apellido, sexo, fecha_nacimiento,
                               fecha_alta, calle, numero_exterior, colonia, codigo_postal, municipio, estado)
    SELECT d.nss, '9' || substr(d.agregado_medico, 2, 5) || 'CONY', d.curp, 'OTRO NOMBRE', d.primer_apellido, d.sexo,
           d.fecha_nacimiento, d.fecha_alta, d.calle, d.numero_exterior, d.colonia, d.codigo_postal, d.municipio, d.estado
      FROM derechohabiente d WHERE fn_es_asegurado(d.agregado_medico) AND d.fecha_nacimiento < CURRENT_DATE - INTERVAL '25 years'
     ORDER BY 1 LIMIT 1$q$);

-- ---- Cardinalidad, coherencia y políticas: entran (el disparador no las ve), pero la revisión las detecta
PERFORM pg_temp.debe_detectar('Detalla (1:N): receta sin medicamentos',
  $q$DELETE FROM detalle_receta WHERE receta_id = (SELECT min(r.receta_id) FROM receta r WHERE NOT EXISTS (
         SELECT 1 FROM surtido s JOIN detalle_receta d USING (detalle_receta_id) WHERE d.receta_id = r.receta_id))$q$);
PERFORM pg_temp.debe_detectar('Desglosa (1:N): solicitud de estudios sin estudios',
  $q$DELETE FROM detalle_solicitud WHERE solicitud_estudio_id =
      (SELECT min(s.solicitud_estudio_id) FROM solicitud_estudio s WHERE NOT EXISTS (
         SELECT 1 FROM detalle_solicitud d JOIN resultado r USING (detalle_solicitud_id)
          WHERE d.solicitud_estudio_id = s.solicitud_estudio_id))$q$);
PERFORM pg_temp.debe_detectar('Asigna: estancia con huecos o traslapes de cama (las camas cubren del ingreso al egreso)',
  $q$UPDATE asigna SET fecha_hora_inicio = fecha_hora_inicio + INTERVAL '1 minute'
      WHERE asigna_id = (SELECT min(asigna_id) FROM asigna WHERE fecha_hora_fin > fecha_hora_inicio + INTERVAL '1 hour')$q$);
PERFORM pg_temp.debe_detectar('Parámetro con dos rangos de referencia para el mismo sexo y edad',
  $q$UPDATE parametro SET sexo = 'A' WHERE parametro_id = (SELECT min(parametro_id) FROM parametro WHERE sexo = 'H')$q$);
PERFORM pg_temp.debe_detectar('Arroja: estudio de laboratorio liberado al que le faltan resultados de sus parámetros',
  $q$DELETE FROM resultado WHERE resultado_id = (SELECT min(resultado_id) FROM resultado)$q$);
PERFORM pg_temp.debe_detectar('Asignación de una cama no censable',
  $q$UPDATE cama SET censable = false WHERE cama_id = (SELECT cama_id FROM asigna WHERE asigna_id = 1)$q$);
PERFORM pg_temp.debe_detectar('Ingreso sin cama',
  $q$DELETE FROM asigna WHERE ingreso_id = (SELECT min(ingreso_id) FROM asigna)$q$);
PERFORM pg_temp.debe_detectar('Llaves: número de consultorio repetido en la misma unidad médica',
  $q$INSERT INTO consultorio (consultorio_id, area_unidad_id, numero)
    SELECT 2000000000, a2.area_unidad_id, k.numero FROM consultorio k JOIN area_unidad a USING (area_unidad_id)
      JOIN area_unidad a2 ON a2.unidad_medica_id = a.unidad_medica_id AND a2.area_unidad_id <> a.area_unidad_id
     ORDER BY k.consultorio_id, a2.area_unidad_id LIMIT 1$q$);
PERFORM pg_temp.revision_detecta('Incapacidad sin un empleo vigente al iniciar', ARRAY['afiliacion'::regclass],
  $q$UPDATE afiliacion SET modalidad_id = 45
      WHERE derechohabiente_id = (SELECT derechohabiente_id FROM v_incapacidad ORDER BY incapacidad_id LIMIT 1)$q$);

-- ---- Afiliación y registro patronal (modalidad del registro, giro del patrón, puesto, facultativo y continuación)
PERFORM pg_temp.debe_fallar('Registro patronal que no tiene el formato del IMSS (letra y 10 dígitos)',
  $q$UPDATE registro_patronal SET numero_registro = 'X123' WHERE registro_patronal_id = (SELECT min(registro_patronal_id) FROM registro_patronal)$q$);
PERFORM pg_temp.debe_fallar('Registro patronal con una modalidad que no está en el catálogo (posiciones 9 y 10)',
  $q$UPDATE registro_patronal SET numero_registro = left(numero_registro, 8) || '99' || right(numero_registro, 1)
      WHERE registro_patronal_id = (SELECT min(registro_patronal_id) FROM registro_patronal)$q$);
PERFORM pg_temp.debe_fallar('Fracción con otra clase de riesgo que la de sus demás registros',
  $q$UPDATE registro_patronal SET clase = CASE clase WHEN 1 THEN 2 ELSE 1 END
      WHERE registro_patronal_id = (SELECT min(registro_patronal_id) FROM registro_patronal
              WHERE fraccion IN (SELECT fraccion FROM registro_patronal GROUP BY 1 HAVING count(*) > 1))$q$);
PERFORM pg_temp.debe_fallar('Prefijo de municipio que ya es de otra subdelegación',
  $q$UPDATE registro_patronal SET subdelegacion_id = (SELECT min(subdelegacion_id) FROM subdelegacion
                                                     WHERE subdelegacion_id <> registro_patronal.subdelegacion_id)
      WHERE registro_patronal_id = (SELECT min(registro_patronal_id) FROM registro_patronal
              WHERE left(numero_registro, 3) IN (SELECT left(numero_registro, 3) FROM registro_patronal GROUP BY 1 HAVING count(*) > 1))$q$);
PERFORM pg_temp.debe_fallar('Universidad con un registro de empresa (modalidad 10)',
  $q$INSERT INTO registro_patronal (patron_id, subdelegacion_id, numero_registro, clase, fraccion, prima, estatus)
    SELECT patron_id, 1, 'Z9999999109', 1, '921', 0.00544, 'vigente' FROM patron WHERE razon_social LIKE 'Universidad%' LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Empresa con un registro de seguro facultativo (modalidad 32)',
  $q$INSERT INTO registro_patronal (patron_id, subdelegacion_id, numero_registro, clase, fraccion, prima, estatus)
    SELECT patron_id, 1, 'Z9899999329', 1, '841', 0.00544, 'vigente' FROM patron
     WHERE fn_grupo_patron(rfc, razon_social) IS NULL ORDER BY patron_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Patrón que deja de ser institución educativa y conserva registros de facultativo',
  $q$UPDATE patron SET razon_social = 'Comercializadora de Prueba, S.A. de C.V.'
      WHERE patron_id = (SELECT min(r.patron_id) FROM registro_patronal r WHERE fn_modalidad_registro(r.numero_registro) = '32')$q$);
PERFORM pg_temp.debe_fallar('Patrón con un código postal de otro estado',
  $q$UPDATE patron SET codigo_postal = '01000' WHERE patron_id = (SELECT min(patron_id) FROM patron WHERE estado <> 'Ciudad de México')$q$);
PERFORM pg_temp.debe_fallar('Unidad médica con un código postal de otro estado',
  $q$UPDATE unidad_medica SET codigo_postal = '01000'
      WHERE unidad_medica_id = (SELECT min(unidad_medica_id) FROM unidad_medica WHERE estado <> 'Ciudad de México')$q$);
PERFORM pg_temp.debe_fallar('Derechohabiente con un código postal de otro estado',
  $q$UPDATE derechohabiente SET codigo_postal = '01000'
      WHERE derechohabiente_id = (SELECT min(derechohabiente_id) FROM derechohabiente WHERE estado <> 'Ciudad de México')$q$);
PERFORM pg_temp.debe_fallar('Empleo (modalidad 10) en el registro de una universidad',
  $q$UPDATE afiliacion SET registro_patronal_id = (SELECT min(registro_patronal_id) FROM registro_patronal
                                                  WHERE fn_modalidad_registro(numero_registro) = '32')
      WHERE afiliacion_id = (SELECT min(afiliacion_id) FROM afiliacion WHERE modalidad_id = 10 AND fecha_baja IS NOT NULL)$q$);
PERFORM pg_temp.debe_fallar('Seguro facultativo (32) en el registro de una empresa',
  $q$UPDATE afiliacion SET registro_patronal_id = (SELECT min(registro_patronal_id) FROM registro_patronal
                                                  WHERE fn_modalidad_registro(numero_registro) = '10' AND estatus = 'vigente')
      WHERE afiliacion_id = (SELECT min(afiliacion_id) FROM afiliacion WHERE modalidad_id = 32)$q$);
PERFORM pg_temp.debe_fallar('Pensionado (modalidad 45) en un registro que no es del IMSS',
  $q$UPDATE afiliacion SET registro_patronal_id = (SELECT min(registro_patronal_id) FROM registro_patronal
                                                  WHERE fn_modalidad_registro(numero_registro) = '10' AND estatus = 'vigente')
      WHERE afiliacion_id = (SELECT min(afiliacion_id) FROM afiliacion WHERE modalidad_id = 45)$q$);
PERFORM pg_temp.debe_fallar('Puesto que no es de la actividad del patrón (docente en una constructora)',
  $q$UPDATE afiliacion SET puesto_trabajo = 'Docente'
      WHERE afiliacion_id = (SELECT min(a.afiliacion_id) FROM afiliacion a JOIN registro_patronal r USING (registro_patronal_id)
                              WHERE a.modalidad_id = 10 AND r.fraccion LIKE '4%')$q$);
PERFORM pg_temp.debe_fallar('Seguro facultativo con un puesto que no es «Estudiante»',
  $q$UPDATE afiliacion SET puesto_trabajo = 'Chofer' WHERE afiliacion_id = (SELECT min(afiliacion_id) FROM afiliacion WHERE modalidad_id = 32)$q$);
PERFORM pg_temp.debe_fallar('Seguro de Salud para la Familia (33) con puesto de trabajo',
  $q$UPDATE afiliacion SET puesto_trabajo = 'Chofer' WHERE afiliacion_id = (SELECT min(afiliacion_id) FROM afiliacion WHERE modalidad_id = 33)$q$);
PERFORM pg_temp.debe_fallar('Seguro facultativo sin fin de vigencia (ciclo escolar)',
  $q$UPDATE afiliacion SET fecha_fin_vigencia = NULL WHERE afiliacion_id = (SELECT min(afiliacion_id) FROM afiliacion WHERE modalidad_id = 32)$q$);
PERFORM pg_temp.debe_fallar('Seguro facultativo a la vez que un empleo',
  $q$INSERT INTO afiliacion (derechohabiente_id, registro_patronal_id, modalidad_id, puesto_trabajo, fecha_alta)
    SELECT a.derechohabiente_id, (SELECT min(registro_patronal_id) FROM registro_patronal
                                   WHERE fn_modalidad_registro(numero_registro) = '10' AND estatus = 'vigente'),
           10, 'Chofer', a.fecha_alta + 30
      FROM afiliacion a WHERE a.modalidad_id = 32 AND a.fecha_baja IS NULL ORDER BY a.afiliacion_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Continuación voluntaria (40) sin 52 semanas en el régimen obligatorio (LSS art. 218)',
  $q$INSERT INTO afiliacion (derechohabiente_id, registro_patronal_id, modalidad_id, fecha_alta, fecha_baja)
    SELECT a.derechohabiente_id, a.registro_patronal_id, 40, a.fecha_alta, a.fecha_alta + 30
      FROM afiliacion a WHERE a.modalidad_id = 33
       AND NOT EXISTS (SELECT 1 FROM afiliacion b WHERE b.derechohabiente_id = a.derechohabiente_id AND b.modalidad_id <> 33)
     ORDER BY a.afiliacion_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Empleo durante una continuación voluntaria (40)',
  $q$INSERT INTO afiliacion (derechohabiente_id, registro_patronal_id, modalidad_id, puesto_trabajo, fecha_alta, fecha_baja)
    SELECT a.derechohabiente_id, (SELECT min(registro_patronal_id) FROM registro_patronal
                                   WHERE fn_modalidad_registro(numero_registro) = '10' AND estatus = 'vigente'),
           10, 'Chofer', a.fecha_alta + 10, a.fecha_alta + 20
      FROM afiliacion a WHERE a.modalidad_id = 40 ORDER BY a.afiliacion_id LIMIT 1$q$);
PERFORM pg_temp.debe_aceptar('Continuación voluntaria (40) después de una baja con 52 semanas cotizadas',
  $q$UPDATE afiliacion SET fecha_baja = fecha_baja - 1
      WHERE afiliacion_id = (SELECT min(afiliacion_id) FROM afiliacion WHERE modalidad_id = 40)$q$);
PERFORM pg_temp.debe_aceptar('Empleo en una empresa con un puesto general (auxiliar administrativo)',
  $q$UPDATE afiliacion SET puesto_trabajo = 'Auxiliar administrativo'
      WHERE afiliacion_id = (SELECT min(afiliacion_id) FROM afiliacion WHERE modalidad_id = 10)$q$);
-- la misma regla, en bloque (carga masiva, sin disparadores)
PERFORM pg_temp.revision_detecta('Registro patronal con un número que no es del formato del IMSS o una fracción que no es de tres dígitos',
  ARRAY['registro_patronal'::regclass],
  $q$UPDATE registro_patronal SET fraccion = '11' WHERE registro_patronal_id = (SELECT min(registro_patronal_id) FROM registro_patronal)$q$);
PERFORM pg_temp.revision_detecta('Fracción con registros patronales de distinta clase de riesgo', ARRAY['registro_patronal'::regclass],
  $q$UPDATE registro_patronal SET clase = CASE clase WHEN 1 THEN 2 ELSE 1 END
      WHERE registro_patronal_id = (SELECT min(registro_patronal_id) FROM registro_patronal
              WHERE fraccion IN (SELECT fraccion FROM registro_patronal GROUP BY 1 HAVING count(*) > 1))$q$);
PERFORM pg_temp.revision_detecta('Prefijo de registro patronal (municipio) en más de una subdelegación', ARRAY['registro_patronal'::regclass],
  $q$UPDATE registro_patronal SET subdelegacion_id = (SELECT min(subdelegacion_id) FROM subdelegacion
                                                     WHERE subdelegacion_id <> registro_patronal.subdelegacion_id)
      WHERE registro_patronal_id = (SELECT min(registro_patronal_id) FROM registro_patronal
              WHERE left(numero_registro, 3) IN (SELECT left(numero_registro, 3) FROM registro_patronal GROUP BY 1 HAVING count(*) > 1))$q$);
PERFORM pg_temp.revision_detecta('Registro patronal de una modalidad que no corresponde a su patrón (institución educativa, IMSS, gobierno o empresa)',
  ARRAY['patron'::regclass],
  $q$UPDATE patron SET razon_social = 'Comercializadora de Prueba, S.A. de C.V.'
      WHERE patron_id = (SELECT min(r.patron_id) FROM registro_patronal r WHERE fn_modalidad_registro(r.numero_registro) = '32')$q$);
PERFORM pg_temp.revision_detecta('Afiliación con una modalidad que no corresponde a su registro patronal', ARRAY['afiliacion'::regclass],
  $q$UPDATE afiliacion SET registro_patronal_id = (SELECT min(registro_patronal_id) FROM registro_patronal
                                                  WHERE fn_modalidad_registro(numero_registro) = '10' AND estatus = 'vigente')
      WHERE afiliacion_id = (SELECT min(afiliacion_id) FROM afiliacion WHERE modalidad_id = 45)$q$);
PERFORM pg_temp.revision_detecta('Seguro facultativo sin fin de vigencia, o a la vez que otra afiliación de la persona',
  ARRAY['afiliacion'::regclass],
  $q$UPDATE afiliacion SET fecha_fin_vigencia = NULL WHERE afiliacion_id = (SELECT min(afiliacion_id) FROM afiliacion WHERE modalidad_id = 32)$q$);
PERFORM pg_temp.revision_detecta('Continuación voluntaria (40) sin 52 semanas cotizadas en los 5 años previos a la baja, o junto con un empleo o pensión',
  ARRAY['afiliacion'::regclass],
  $q$UPDATE afiliacion SET fecha_alta = fecha_alta - 4000
      WHERE afiliacion_id = (SELECT min(afiliacion_id) FROM afiliacion WHERE modalidad_id = 40)$q$);

PERFORM pg_temp.debe_fallar('Afiliación en la modalidad 34, que ya no existe (trabajadoras del hogar: modalidad 10 desde 2022)',
  $q$UPDATE afiliacion SET modalidad_id = 34 WHERE afiliacion_id = (SELECT min(afiliacion_id) FROM afiliacion)$q$);

-- ---- El estudio es de un subtipo, no de un área: el área que lo realiza sale de su cita (reunión del 8 de diciembre)
PERFORM pg_temp.debe_fallar('Estudio de laboratorio que también es de gabinete',
  $q$INSERT INTO estudio_gabinete (estudio_id, modalidad, medio_contraste) SELECT min(estudio_id), 'Prueba', false FROM estudio_laboratorio$q$);
PERFORM pg_temp.debe_fallar('Estudio de gabinete que también es de laboratorio',
  $q$INSERT INTO estudio_laboratorio (estudio_id, grupo, muestra) SELECT min(estudio_id), 'Prueba', 'sangre' FROM estudio_gabinete$q$);
PERFORM pg_temp.debe_aceptar('El mismo estudio de laboratorio se realiza en otra área de laboratorio (Microbiología Clínica)',
  $q$UPDATE cita c SET area_unidad_id = (SELECT x.area_unidad_id FROM area_unidad x JOIN area_medica m USING (area_medica_id)
                                          WHERE x.unidad_medica_id = a.unidad_medica_id AND m.nombre = 'Microbiología Clínica')
      FROM area_unidad a
     WHERE a.area_unidad_id = c.area_unidad_id
       AND c.cita_id = (SELECT min(r.cita_id) FROM cita r JOIN area_unidad y USING (area_unidad_id) JOIN area_medica m USING (area_medica_id)
                         WHERE m.nombre = 'Laboratorio Clínico'
                           AND EXISTS (SELECT 1 FROM detalle_solicitud d WHERE d.cita_id = r.cita_id)
                           AND EXISTS (SELECT 1 FROM area_unidad z JOIN area_medica w USING (area_medica_id)
                                        WHERE z.unidad_medica_id = y.unidad_medica_id AND w.nombre = 'Microbiología Clínica'))$q$);
PERFORM pg_temp.debe_fallar('Estudio de gabinete en una cita de laboratorio',
  $q$UPDATE detalle_solicitud d
        SET estudio_id = (SELECT min(estudio_id) FROM estudio_gabinete WHERE true
                           AND estudio_id NOT IN (SELECT x.estudio_id FROM detalle_solicitud x
                                                   WHERE x.solicitud_estudio_id = d.solicitud_estudio_id)),
            interpretacion = CASE WHEN d.fecha_hora_liberacion IS NULL THEN NULL ELSE 'PRUEBA' END
      WHERE d.detalle_solicitud_id = (SELECT min(x.detalle_solicitud_id) FROM detalle_solicitud x JOIN v_cita c ON c.cita_id = x.cita_id
                                       JOIN area_unidad a ON a.area_unidad_id = c.area_unidad_id
                                       JOIN area_medica m ON m.area_medica_id = a.area_medica_id
                                      WHERE m.nombre = 'Laboratorio Clínico')$q$);
PERFORM pg_temp.debe_detectar('Cita de consulta o de urgencias fuera del turno de su médico',
  $q$UPDATE cita SET fecha_hora = fecha_hora::date + TIME '22:30'
      WHERE cita_id = (SELECT min(c.cita_id) FROM v_cita c JOIN empleado e ON e.empleado_id = c.empleado_id
                        WHERE c.tipo = 'medicina_familiar' AND e.turno = 'matutino')$q$);
PERFORM pg_temp.debe_detectar('Consulta de medicina familiar o de especialidad en sábado o domingo',
  $q$UPDATE cita SET fecha_hora = fecha_hora + (6 - extract(isodow FROM fecha_hora)::int) * INTERVAL '1 day'
      WHERE cita_id = (SELECT min(cita_id) FROM v_cita WHERE tipo = 'medicina_familiar' AND extract(isodow FROM fecha_hora) = 2)$q$);
PERFORM pg_temp.debe_detectar('Estudio agendado en una cita que no es de su tipo (laboratorio o gabinete) ni la que lo pidió',
  $q$UPDATE cita SET area_unidad_id = (SELECT g.area_unidad_id FROM area_unidad g JOIN area_medica m USING (area_medica_id)
                                        JOIN area_unidad a ON a.unidad_medica_id = g.unidad_medica_id
                                       WHERE m.categoria = 'gabinete' AND a.area_unidad_id = cita.area_unidad_id LIMIT 1)
      WHERE cita_id = (SELECT min(d.cita_id) FROM detalle_solicitud d JOIN v_cita c ON c.cita_id = d.cita_id
                        JOIN estudio_laboratorio e ON e.estudio_id = d.estudio_id
                        JOIN solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id
                       WHERE c.tipo = 'estudio' AND c.cita_id <> s.cita_id
                         AND EXISTS (SELECT 1 FROM area_unidad g JOIN area_medica m USING (area_medica_id)
                                      WHERE m.categoria = 'gabinete' AND g.unidad_medica_id = c.unidad_medica_id))$q$);

-- ---- La cita en que se realiza un estudio (detalle_solicitud.cita_id; reunión del 8 de diciembre)
PERFORM pg_temp.debe_aceptar('Cita de laboratorio o gabinete atendida sin médico (y sin nota médica)',
  $q$INSERT INTO cita (derechohabiente_id, area_unidad_id, fecha_hora, motivo, estatus)
    SELECT derechohabiente_id, area_unidad_id, fecha_hora + INTERVAL '2 minutes', 'PRUEBA toma de muestras', 'atendida'
      FROM v_cita WHERE tipo = 'estudio' AND estatus = 'atendida' ORDER BY cita_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Cita de consulta atendida sin médico',
  $q$UPDATE cita SET empleado_id = NULL
      WHERE cita_id = (SELECT min(cita_id) FROM v_cita WHERE tipo = 'medicina_familiar' AND estatus = 'atendida')$q$);
PERFORM pg_temp.debe_fallar('Cita de laboratorio o gabinete con médico',
  $q$UPDATE cita SET empleado_id = (SELECT min(empleado_id) FROM empleado WHERE puesto = 'medico')
      WHERE cita_id = (SELECT min(cita_id) FROM v_cita WHERE tipo = 'estudio')$q$);
PERFORM pg_temp.debe_fallar('Nota médica en una cita de laboratorio o gabinete',
  $q$INSERT INTO nota_medica (cita_id, empleado_id, tipo, fecha_hora, sintomas, diagnostico)
    SELECT cita_id, (SELECT min(empleado_id) FROM empleado WHERE puesto = 'medico'), 'evolucion', fecha_hora, 'PRUEBA',
           'J00 Rinofaringitis aguda [resfriado común]'
      FROM v_cita WHERE tipo = 'estudio' AND estatus = 'atendida' ORDER BY cita_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Receta en una cita de laboratorio o gabinete',
  $q$INSERT INTO receta (cita_id, fecha_expedicion, fecha_vencimiento)
    SELECT cita_id, fecha_hora, fecha_hora::date + 15 FROM v_cita WHERE tipo = 'estudio' AND estatus = 'atendida' ORDER BY cita_id LIMIT 1$q$);
PERFORM pg_temp.debe_fallar('Estudio realizado sin la cita en que se realizó',
  $q$UPDATE detalle_solicitud SET cita_id = NULL
      WHERE detalle_solicitud_id = (SELECT min(detalle_solicitud_id) FROM detalle_solicitud WHERE fecha_hora_realizacion IS NOT NULL)$q$);
PERFORM pg_temp.debe_fallar('Estudio agendado en una cita de otro paciente',
  $q$UPDATE detalle_solicitud d
        SET cita_id = (SELECT min(x.cita_id) FROM v_cita x JOIN derechohabiente px USING (derechohabiente_id),
                              solicitud_estudio s JOIN cita o ON o.cita_id = s.cita_id
                              JOIN derechohabiente po ON po.derechohabiente_id = o.derechohabiente_id
                        WHERE s.solicitud_estudio_id = d.solicitud_estudio_id AND x.tipo = 'estudio' AND px.curp <> po.curp)
      WHERE d.detalle_solicitud_id = (SELECT min(detalle_solicitud_id) FROM detalle_solicitud WHERE cita_id IS NOT NULL)$q$);
PERFORM pg_temp.debe_fallar('Estudio agendado en una consulta que no es de laboratorio o gabinete ni la que lo pidió',
  $q$WITH x AS (SELECT d.detalle_solicitud_id, min(c2.cita_id) AS otra
                 FROM detalle_solicitud d JOIN solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id
                 JOIN cita o ON o.cita_id = s.cita_id
                 JOIN v_cita c2 ON c2.derechohabiente_id = o.derechohabiente_id AND c2.cita_id <> o.cita_id
                               AND c2.tipo = 'medicina_familiar'
                GROUP BY d.detalle_solicitud_id ORDER BY 1 LIMIT 1)
    UPDATE detalle_solicitud d SET cita_id = x.otra FROM x WHERE d.detalle_solicitud_id = x.detalle_solicitud_id$q$);
PERFORM pg_temp.debe_fallar('Estudio realizado en una cita que todavía está programada',
  $q$UPDATE detalle_solicitud d
        SET empleado_realiza_id = (SELECT min(empleado_id) FROM empleado WHERE puesto = 'laboratorista'),
            fecha_hora_realizacion = (SELECT fecha_hora FROM cita WHERE cita_id = d.cita_id)
      WHERE d.detalle_solicitud_id = (SELECT min(x.detalle_solicitud_id) FROM detalle_solicitud x JOIN cita c ON c.cita_id = x.cita_id
                                       WHERE c.estatus = 'programada')$q$);
PERFORM pg_temp.debe_detectar('Estudio realizado antes de su cita, o en una cita que no está en atención ni atendida',
  $q$UPDATE cita SET fecha_hora = fecha_hora + INTERVAL '1 day'
      WHERE cita_id = (SELECT min(d.cita_id) FROM detalle_solicitud d JOIN v_cita c ON c.cita_id = d.cita_id
                        WHERE c.tipo = 'estudio' AND d.fecha_hora_realizacion IS NOT NULL)$q$);
PERFORM pg_temp.debe_detectar('Realiza (1:N): cita de laboratorio o gabinete sin estudios agendados',
  $q$UPDATE detalle_solicitud SET cita_id = NULL
      WHERE cita_id = (SELECT min(c.cita_id) FROM v_cita c WHERE c.tipo = 'estudio' AND c.estatus = 'programada')$q$);
PERFORM pg_temp.debe_cumplir('Reprogramar un estudio: la cita que se cancela se queda sin estudios y la revisión no la señala',
  $q$WITH x AS (SELECT c.cita_id FROM v_cita c WHERE c.tipo = 'estudio' AND c.estatus = 'programada'
                 ORDER BY c.cita_id LIMIT 1),
         d AS (UPDATE detalle_solicitud SET cita_id = NULL WHERE cita_id IN (SELECT cita_id FROM x) RETURNING cita_id)
    UPDATE cita SET estatus = 'cancelada' WHERE cita_id IN (SELECT cita_id FROM x)$q$,
  $q$SELECT EXISTS (SELECT 1 FROM v_cita c WHERE c.tipo = 'estudio' AND c.estatus = 'cancelada'
                     AND NOT EXISTS (SELECT 1 FROM detalle_solicitud d WHERE d.cita_id = c.cita_id))
        AND NOT EXISTS (SELECT 1 FROM fn_revisar_cardinalidad() r WHERE r.violaciones > 0)$q$);
PERFORM pg_temp.debe_cumplir('Solicitud de estudios: con todos sus estudios en una cita queda agendada; si uno pierde su cita, vuelve a solicitada',
  $q$UPDATE detalle_solicitud SET cita_id = NULL
      WHERE detalle_solicitud_id = (SELECT min(d.detalle_solicitud_id) FROM detalle_solicitud d
                                      JOIN v_solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id
                                     WHERE s.estatus = 'agendada')$q$,
  $q$SELECT EXISTS (SELECT 1 FROM v_solicitud_estudio s JOIN detalle_solicitud d ON d.solicitud_estudio_id = s.solicitud_estudio_id
                    WHERE d.cita_id IS NULL AND s.estatus = 'solicitada')$q$);

-- ---- Coherencia clínica y de contenido (datos/reglas)
PERFORM pg_temp.debe_detectar_clinica('Receta que repite un principio activo o junta dos antiinflamatorios',
  $q$INSERT INTO detalle_receta
    SELECT 2000000000, d.receta_id, m2.medicamento_id, d.dosis, d.frecuencia, d.duracion_dias, d.cantidad
      FROM detalle_receta d JOIN receta r ON r.receta_id = d.receta_id JOIN medicamento m USING (medicamento_id)
      JOIN medicamento m2 ON m2.nombre = m.nombre AND m2.medicamento_id <> m.medicamento_id
     WHERE TRUE ORDER BY d.detalle_receta_id LIMIT 1$q$);
PERFORM pg_temp.debe_detectar_clinica('Talla de un adulto que cambia más de lo admitido entre mediciones',
  $q$UPDATE signos_vitales SET talla = talla + 0.20
      WHERE signos_vitales_id = (SELECT min(x.signos_vitales_id) FROM signos_vitales x JOIN cita c USING (cita_id)
              JOIN derechohabiente d USING (derechohabiente_id)
             WHERE c.fecha_hora >= d.fecha_nacimiento + INTERVAL '20 years'
               AND (SELECT count(*) FROM signos_vitales x2 JOIN cita c2 USING (cita_id)
                     WHERE c2.derechohabiente_id = c.derechohabiente_id) > 1)$q$);
PERFORM pg_temp.debe_detectar_clinica('Diagnóstico fuera de la edad en que se admite',
  $q$UPDATE nota_medica SET diagnostico = 'F10.1 Trastorno por consumo perjudicial de alcohol'
      WHERE nota_medica_id = (SELECT min(n.nota_medica_id) FROM nota_medica n JOIN cita c USING (cita_id) JOIN derechohabiente d USING (derechohabiente_id)
             WHERE n.fecha_hora < d.fecha_nacimiento + INTERVAL '10 years')$q$);
PERFORM pg_temp.debe_detectar_clinica('Consulta de especialidad en un área que no corresponde a la edad o al sexo',
  $q$UPDATE cita SET area_unidad_id = x.area
      FROM (SELECT c.cita_id, a.area_unidad_id AS area
              FROM v_cita c JOIN derechohabiente d USING (derechohabiente_id)
              JOIN area_unidad a ON a.unidad_medica_id = c.unidad_medica_id
              JOIN area_medica m ON m.area_medica_id = a.area_medica_id AND m.nombre = 'Medicina Interna'
             WHERE c.tipo = 'especialidad' AND c.fecha_hora < d.fecha_nacimiento + INTERVAL '10 years'
             ORDER BY 1, 2 LIMIT 1) x
     WHERE cita.cita_id = x.cita_id$q$);
PERFORM pg_temp.debe_detectar_clinica('Medicamento recetado por debajo de su edad mínima',
  $q$INSERT INTO detalle_receta
    SELECT 2000000000, r.receta_id, (SELECT min(medicamento_id) FROM medicamento WHERE nombre = 'Tramadol'),
           '1', 'cada 8 horas', 3, 1
      FROM receta r JOIN cita c USING (cita_id) JOIN derechohabiente d USING (derechohabiente_id)
     WHERE r.fecha_expedicion < d.fecha_nacimiento + INTERVAL '10 years' ORDER BY r.receta_id LIMIT 1$q$);
PERFORM pg_temp.debe_detectar_clinica('Medicamento con una frecuencia que no le corresponde',
  $q$INSERT INTO detalle_receta
    SELECT 2000000000, r.receta_id, (SELECT min(medicamento_id) FROM medicamento WHERE nombre = 'Metotrexato'),
           '1', 'cada 8 horas', 3, 1
      FROM receta r JOIN cita c USING (cita_id) JOIN derechohabiente d USING (derechohabiente_id)
     WHERE TRUE ORDER BY r.receta_id LIMIT 1$q$);
PERFORM pg_temp.debe_detectar_clinica('Medicamento recetado sin el diagnóstico que lo justifica',
  $q$INSERT INTO detalle_receta
    SELECT 2000000000, r.receta_id, (SELECT min(medicamento_id) FROM medicamento WHERE nombre = 'Insulina glargina'),
           '1', 'cada 24 horas', 3, 1
      FROM receta r JOIN cita c USING (cita_id) JOIN derechohabiente d USING (derechohabiente_id)
     WHERE NOT EXISTS (SELECT 1 FROM nota_medica n WHERE n.cita_id = r.cita_id AND n.diagnostico ~ '^(E1|O24)') ORDER BY r.receta_id LIMIT 1$q$);
PERFORM pg_temp.debe_detectar_clinica('Medicamento recetado con un diagnóstico que lo contraindica',
  $q$INSERT INTO detalle_receta
    SELECT 2000000000, r.receta_id, (SELECT min(medicamento_id) FROM medicamento WHERE nombre = 'Ibuprofeno'),
           '1 tableta', 'cada 8 horas', 3, 1
      FROM receta r
     WHERE EXISTS (SELECT 1 FROM nota_medica n WHERE n.cita_id = r.cita_id AND n.diagnostico ~ '^(O|I2[0-5])')
       AND NOT EXISTS (SELECT 1 FROM detalle_receta d JOIN medicamento m USING (medicamento_id)
                        WHERE d.receta_id = r.receta_id AND m.nombre = 'Ibuprofeno') ORDER BY r.receta_id LIMIT 1$q$);
PERFORM pg_temp.debe_detectar_clinica('Medicamento con una dosis o una duración fuera de su posología',
  $q$INSERT INTO detalle_receta
    SELECT 2000000000, r.receta_id, (SELECT min(medicamento_id) FROM medicamento WHERE nombre = 'Paracetamol'),
           '9 tabletas', 'cada 8 horas', 3, 1
      FROM receta r
     WHERE TRUE
       AND NOT EXISTS (SELECT 1 FROM detalle_receta d JOIN medicamento m USING (medicamento_id)
                        WHERE d.receta_id = r.receta_id AND m.nombre = 'Paracetamol') ORDER BY r.receta_id LIMIT 1$q$);
PERFORM pg_temp.debe_detectar_clinica('Diagnóstico de un solo sexo en una persona del otro',
  $q$UPDATE nota_medica SET diagnostico = 'N40 Hiperplasia de la próstata'
      WHERE nota_medica_id = (SELECT min(n.nota_medica_id) FROM nota_medica n JOIN cita c USING (cita_id)
              JOIN derechohabiente d USING (derechohabiente_id) WHERE d.sexo = 'M')$q$);
PERFORM pg_temp.debe_detectar_clinica('Menor con presión o frecuencia cardiaca fuera de lo normal para su edad en consulta',
  $q$UPDATE signos_vitales SET frecuencia_cardiaca = 55
      WHERE signos_vitales_id = (SELECT min(x.signos_vitales_id) FROM signos_vitales x JOIN v_cita c USING (cita_id)
              JOIN derechohabiente d USING (derechohabiente_id)
             WHERE c.tipo <> 'urgencia' AND c.fecha_hora < d.fecha_nacimiento + INTERVAL '1 year')$q$);
PERFORM pg_temp.debe_detectar_clinica('Persona con diagnósticos que se excluyen o repetidos cuando ocurren una sola vez',
  $q$UPDATE nota_medica SET diagnostico = 'E10.9 Diabetes mellitus tipo 1 sin complicaciones'
      WHERE nota_medica_id = (SELECT min(n.nota_medica_id) FROM nota_medica n JOIN cita c USING (cita_id)
              WHERE n.diagnostico NOT LIKE 'E1%' AND EXISTS (SELECT 1 FROM nota_medica o JOIN cita co USING (cita_id)
                     WHERE co.derechohabiente_id = c.derechohabiente_id AND o.diagnostico LIKE 'E11%'))$q$);
PERFORM pg_temp.debe_detectar_clinica('Defunción por un diagnóstico que no la explica',
  $q$UPDATE egreso SET diagnostico_egreso = 'E78.2 Hiperlipidemia mixta'
      WHERE egreso_id = (SELECT min(egreso_id) FROM egreso WHERE tipo_egreso = 'defuncion')$q$);
PERFORM pg_temp.debe_detectar_clinica('Hospitalización o triage rojo por un padecimiento ambulatorio',
  $q$UPDATE ingreso SET diagnostico_ingreso = 'K02.1 Caries de la dentina'
      WHERE ingreso_id = (SELECT min(ingreso_id) FROM ingreso)$q$);
PERFORM pg_temp.debe_detectar_clinica('Incapacidad por enfermedad general con un motivo que no incapacita',
  $q$UPDATE nota_medica SET diagnostico = 'Z00.0 Examen médico general'
      WHERE nota_medica_id = (SELECT min(n.nota_medica_id) FROM nota_medica n
              JOIN incapacidad i USING (cita_id) WHERE i.ramo_seguro = 'EG')$q$);
PERFORM pg_temp.debe_detectar_clinica('Grupo sanguíneo o factor Rh distinto al registrado de la persona',
  $q$UPDATE resultado SET valor_texto = 'A, B, AB u O'
      WHERE resultado_id = (SELECT min(r.resultado_id) FROM resultado r JOIN parametro p USING (parametro_id)
             WHERE p.nombre = 'Grupo Sanguíneo ABO')$q$);
PERFORM pg_temp.debe_detectar_clinica('Prueba de embarazo que contradice el diagnóstico',
  $q$UPDATE resultado SET valor_texto = 'Positivo'
      WHERE resultado_id = (SELECT min(r.resultado_id) FROM resultado r JOIN parametro p USING (parametro_id)
              JOIN detalle_solicitud ds USING (detalle_solicitud_id)
              JOIN solicitud_estudio s ON s.solicitud_estudio_id = ds.solicitud_estudio_id
             WHERE p.nombre = 'Prueba Inmunológica de Embarazo en Orina' AND r.valor_texto = 'Negativo'
               AND s.diagnostico_presuntivo !~ '^(O|Z3)')$q$);
-- Beta-hCG alta: con un diagnóstico que no es de embarazo se detecta; con el de un tumor de testículo (C62) es un marcador
-- y se admite. La carga básica no trae ninguna Beta-hCG, así que cada prueba arma su caso.
PERFORM pg_temp.revision_detecta('Prueba de embarazo que contradice el diagnóstico',
  ARRAY['resultado'::regclass, 'solicitud_estudio'::regclass],
  $q$WITH t AS (SELECT r.resultado_id, ds.solicitud_estudio_id AS solicitud
                  FROM resultado r JOIN detalle_solicitud ds USING (detalle_solicitud_id)
                 WHERE r.valor_numerico IS NOT NULL ORDER BY r.resultado_id LIMIT 1),
          s AS (UPDATE solicitud_estudio SET diagnostico_presuntivo = 'J00 Rinofaringitis aguda [resfriado común]'
                 WHERE solicitud_estudio_id = (SELECT solicitud FROM t) RETURNING solicitud_estudio_id)
     UPDATE resultado SET parametro_id = (SELECT min(parametro_id) FROM parametro WHERE nombre = 'Fracción Beta-hCG Cuantitativa'),
                          valor_numerico = 1500
      WHERE resultado_id = (SELECT resultado_id FROM t)$q$);
PERFORM pg_temp.no_debe_detectar_clinica('Prueba de embarazo que contradice el diagnóstico',
  $q$WITH t AS (SELECT r.resultado_id, ds.solicitud_estudio_id AS solicitud
                  FROM resultado r JOIN detalle_solicitud ds USING (detalle_solicitud_id)
                 WHERE r.valor_numerico IS NOT NULL ORDER BY r.resultado_id LIMIT 1),
          s AS (UPDATE solicitud_estudio SET diagnostico_presuntivo = 'C62.9 Tumor maligno del testículo, sin otra especificación'
                 WHERE solicitud_estudio_id = (SELECT solicitud FROM t) RETURNING solicitud_estudio_id)
     UPDATE resultado SET parametro_id = (SELECT min(parametro_id) FROM parametro WHERE nombre = 'Fracción Beta-hCG Cuantitativa'),
                          valor_numerico = 1500
      WHERE resultado_id = (SELECT resultado_id FROM t)$q$,
  ARRAY['resultado'::regclass, 'solicitud_estudio'::regclass]);
PERFORM pg_temp.debe_detectar_clinica('Estudio de laboratorio con un método distinto al suyo',
  $q$UPDATE detalle_solicitud SET metodo = 'Microscopía'
      WHERE detalle_solicitud_id = (SELECT min(d.detalle_solicitud_id) FROM detalle_solicitud d
              JOIN estudio e USING (estudio_id) WHERE e.nombre LIKE 'Antígeno Prostático%')$q$);
PERFORM pg_temp.debe_detectar_clinica('Indicación impropia de la edad o de lo que padece la persona',
  $q$UPDATE nota_medica SET recomendaciones = 'Lactancia materna exclusiva.'
      WHERE nota_medica_id = (SELECT min(n.nota_medica_id) FROM nota_medica n JOIN cita c USING (cita_id) JOIN derechohabiente d USING (derechohabiente_id)
             WHERE n.fecha_hora >= d.fecha_nacimiento + INTERVAL '20 years')$q$);
PERFORM pg_temp.debe_detectar_clinica('Hermanos nacidos con pocos meses de diferencia sin ser gemelos',
  $q$WITH hijo AS (SELECT r.titular_id, h.derechohabiente_id AS id, h.fecha_nacimiento AS f
              FROM beneficiario r JOIN derechohabiente h ON h.derechohabiente_id = r.familiar_id WHERE r.parentesco = 'HIJO'),
         -- la fecha nueva queda en el mismo siglo que la vieja: el carácter 17 de la CURP depende de él (ck_derechohabiente_curp_siglo)
         par AS (SELECT a.f, b.id FROM hijo a JOIN hijo b ON b.titular_id = a.titular_id AND b.f > a.f
                                   AND (a.f + 100 < DATE '2000-01-01') = (b.f < DATE '2000-01-01')
                  ORDER BY b.id LIMIT 1)
    UPDATE derechohabiente d SET fecha_nacimiento = par.f + 100,
           curp = left(overlay(d.curp PLACING to_char(par.f + 100, 'YYMMDD') FROM 5 FOR 6), 17)
                  || fn_curp_digito(overlay(d.curp PLACING to_char(par.f + 100, 'YYMMDD') FROM 5 FOR 6)),
           agregado_medico = '9' || substr(d.agregado_medico, 2, 1) || to_char(par.f + 100, 'YYYY') || substr(d.agregado_medico, 7)
      FROM par WHERE d.derechohabiente_id = par.id$q$);
PERFORM pg_temp.revision_detecta('Incapacidad por maternidad de quien no es mujer',
  ARRAY['incapacidad'::regclass],
  $q$UPDATE incapacidad SET ramo_seguro = 'MAT'
      WHERE incapacidad_id = (SELECT min(i.incapacidad_id) FROM v_incapacidad i JOIN derechohabiente d USING (derechohabiente_id)
                            WHERE d.sexo = 'H' AND i.tipo = 'INI')$q$);
PERFORM pg_temp.revision_detecta('Puesto de trabajo que no corresponde a la modalidad o a la actividad del patrón',
  ARRAY['afiliacion'::regclass],
  $q$UPDATE afiliacion SET puesto_trabajo = 'Abogado'
      WHERE afiliacion_id = (SELECT min(afiliacion_id) FROM afiliacion WHERE modalidad_id = 32)$q$);
PERFORM pg_temp.revision_detecta('Estudio pedido para un paciente fuera del sexo o la edad del estudio',
  ARRAY['detalle_solicitud'::regclass],
  $q$UPDATE detalle_solicitud SET estudio_id = (SELECT estudio_id FROM estudio WHERE nombre = 'Citología cervical (Papanicolaou)')
      WHERE detalle_solicitud_id = (SELECT min(ds.detalle_solicitud_id)
                                      FROM detalle_solicitud ds JOIN solicitud_estudio s ON s.solicitud_estudio_id = ds.solicitud_estudio_id
                                      JOIN cita c ON c.cita_id = s.cita_id JOIN derechohabiente d USING (derechohabiente_id)
                                     WHERE d.sexo = 'H')$q$);
PERFORM pg_temp.revision_detecta('Código postal que no corresponde al estado del domicilio (derechohabiente, patrón o unidad médica)',
  ARRAY['derechohabiente'::regclass],
  $q$UPDATE derechohabiente SET codigo_postal = '01000'
      WHERE derechohabiente_id = (SELECT min(derechohabiente_id) FROM derechohabiente
              WHERE estado <> 'Ciudad de México')$q$);

PERFORM pg_temp.debe_detectar_clinica('Triage con un Glasgow que no corresponde a su color',
  $q$UPDATE triage SET apertura_ocular = 1, respuesta_verbal = 1, respuesta_motora = 1
      WHERE triage_id = (SELECT min(triage_id) FROM triage WHERE color = 'azul')$q$);
-- ---- Las reglas de datos/reglas contra los catálogos: si un catálogo cambia de nombre o clave, la revisión lo señala
PERFORM pg_temp.debe_detectar_clinica('Regla de áreas (areas.csv) con un área que no está en el catálogo',
  $q$UPDATE area_medica SET nombre = nombre || ' (otro nombre)' WHERE nombre = (SELECT min(area) FROM regla_areas)$q$);
PERFORM pg_temp.debe_detectar_clinica('Regla de estudios (estudios.csv) con un estudio que no está en el catálogo',
  $q$UPDATE estudio SET nombre = nombre || ' (otro nombre)' WHERE nombre = (SELECT min(estudio) FROM regla_estudios)$q$);
PERFORM pg_temp.debe_detectar_clinica('Regla de métodos (metodos.csv) con un estudio que no está en el catálogo',
  $q$UPDATE estudio SET nombre = nombre || ' (otro nombre)' WHERE nombre = (SELECT min(estudio) FROM regla_metodos)$q$);
PERFORM pg_temp.debe_detectar_clinica('Estudio de laboratorio sin método en metodos.csv',
  $q$UPDATE estudio SET nombre = nombre || ' (otro nombre)' WHERE nombre = (SELECT min(estudio) FROM regla_metodos)$q$);
PERFORM pg_temp.debe_detectar_clinica('Regla de resultados (resultados.csv) con un parámetro que no está en el catálogo',
  $q$UPDATE parametro SET nombre = nombre || ' (otro nombre)' WHERE nombre = (SELECT min(parametro) FROM regla_resultados)$q$);
PERFORM pg_temp.debe_detectar_clinica('Regla de medicamentos (medicamentos.csv) que no toca ningún medicamento del catálogo',
  $q$UPDATE medicamento SET nombre = 'Sin regla ' || medicamento_id, presentacion = 'Sin regla'$q$);
PERFORM pg_temp.debe_detectar_clinica('Regla de modalidad (modalidad_registro.csv o puestos.csv) con una modalidad que no está en el catálogo',
  -- una regla con una modalidad inexistente (renombrar una del catálogo no sirve: toda modalidad tiene afiliaciones)
  $q$CREATE OR REPLACE VIEW regla_modalidad_registro AS
       SELECT n, modalidad, registro FROM (VALUES (1, 999, '10'::text)) t(n, modalidad, registro)$q$);

-- ---- Carga masiva: sin llaves foráneas ni disparadores mientras copia, y aun así no guarda datos inválidos
PERFORM pg_temp.carga_debe_fallar('Carga masiva: UNIQUE activo al copiar (dos expedientes del mismo derechohabiente)',
  'expediente',
  $q$INSERT INTO expediente SELECT 2000000000, derechohabiente_id, fecha_apertura FROM expediente LIMIT 1$q$,
  'uq_expediente_derechohabiente');
PERFORM pg_temp.carga_debe_fallar('Carga masiva: llave foránea revisada al reponerla (detalle de una receta inexistente)',
  'detalle_receta',
  $q$INSERT INTO detalle_receta VALUES (2000000000, 2000000000, 1, 'x', 'x', 1, 1)$q$, 'fk_detalle_receta_receta');
PERFORM pg_temp.carga_debe_fallar('Carga masiva: índice único parcial revisado al reponerlo (dos adscripciones vigentes)',
  'adscripcion',
  $q$INSERT INTO adscripcion SELECT 2000000000, derechohabiente_id, consultorio_id, turno, fecha_inicio
      FROM adscripcion WHERE fecha_fin IS NULL LIMIT 1$q$, 'uq_adscripcion_vigente');
PERFORM pg_temp.carga_debe_fallar('Carga masiva: cardinalidad exigida antes del COMMIT (receta sin medicamentos)',
  'receta',
  $q$INSERT INTO receta (cita_id, fecha_expedicion, fecha_vencimiento)
      SELECT cita_id, fecha_hora, fecha_hora::date + 15 FROM cita c WHERE estatus = 'atendida'
        AND NOT EXISTS (SELECT 1 FROM receta r WHERE r.cita_id = c.cita_id) ORDER BY cita_id LIMIT 1$q$,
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
