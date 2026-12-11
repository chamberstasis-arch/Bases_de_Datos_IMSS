-- Disparadores. Lo que hace cada uno, por qué y cómo se usa al capturar a mano: docs/disparadores.md.
--
-- Dos clases:
--   tg_validar    (BEFORE) rechaza la fila que rompe una regla del negocio o del modelo. Cada regla es la versión
--                 fila por fila de una revisión en bloque de 13_revision.sql, así que la carga masiva (que apaga los
--                 disparadores para copiar rápido) se revisa con las mismas reglas al final.
--   tg_automatico (AFTER, o BEFORE cuando debe ocurrir antes de validar) hace por el usuario lo que el negocio
--                 exige siempre: abrir el expediente, crear la nota médica, dar por atendida la urgencia al
--                 registrar su egreso, cerrar la cama anterior, admitir la solicitud al realizar un estudio…
-- y una revisión diferida, tg_cierre de cita, que se hace al COMMIT: lo que una cita debe tener cuando termina la
-- transacción (su nota; si es de urgencias, su egreso al quedar atendida).
--
-- Modo carga: SET LOCAL imss.carga = 'on' (lo ponen sql/21 y los scripts de SQL puro). Los CSV ya traen las filas
-- que los automáticos crearían (expedientes, notas…), así que los automáticos y la revisión diferida se
-- apagan; las validaciones siguen activas. Al final, fn_exigir_reglas revisa todo en bloque.
-- Limitación: se valida al escribir en la tabla que dispara; cambiar después la fila referida (por ejemplo, el
-- puesto de un empleado) no vuelve a validar las filas que ya la usan. Eso lo encuentra la revisión en bloque.

CREATE FUNCTION fn_rechazar(mensaje text) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '%', mensaje USING ERRCODE = 'check_violation';
END $$;

CREATE FUNCTION fn_en_carga() RETURNS boolean LANGUAGE sql STABLE AS $$
    SELECT coalesce(current_setting('imss.carga', true), '') = 'on'
$$;

-- Texto de la nota que se crea sola al atender una cita: el médico la completa antes de dar la cita por atendida
CREATE FUNCTION fn_diagnostico_pendiente() RETURNS text LANGUAGE sql IMMUTABLE AS $$
    SELECT 'Pendiente de diagnóstico'::text
$$;

-- Derecho a servicio médico en un día: afiliación propia, o ser beneficiario de quien la tiene, con las ocho
-- semanas de conservación de derechos (Ley del Seguro Social, art. 109). La modalidad 40 (continuación voluntaria)
-- cotiza para la pensión, pero no da servicio médico; la 17 (reversión de cuotas) tampoco: el patrón da el servicio con
-- sus propios medios (D11).
CREATE FUNCTION fn_tiene_derecho(paciente integer, dia date) RETURNS boolean LANGUAGE sql STABLE AS $$
SELECT EXISTS (SELECT 1 FROM afiliacion a
                WHERE a.derechohabiente_id = paciente AND a.fecha_alta <= dia AND a.modalidad_clave NOT IN ('40', '17')
                  AND (a.fecha_baja IS NULL OR a.fecha_baja + 56 >= dia)
                  AND (a.fecha_fin_vigencia IS NULL OR a.fecha_fin_vigencia >= dia))
    OR EXISTS (SELECT 1 FROM beneficiario r JOIN afiliacion a ON a.derechohabiente_id = r.titular_id
                WHERE r.familiar_id = paciente AND (r.fecha_baja IS NULL OR r.fecha_baja >= dia)
                  AND a.fecha_alta <= dia AND a.modalidad_clave NOT IN ('40', '17')
                  AND (a.fecha_baja IS NULL OR a.fecha_baja + 56 >= dia)
                  AND (a.fecha_fin_vigencia IS NULL OR a.fecha_fin_vigencia >= dia))
$$;

-- Unidad médica donde trabaja un empleado: la del área de su consultorio (NULL si no tiene consultorio)
CREATE FUNCTION fn_unidad_empleado(empleado varchar) RETURNS integer LANGUAGE sql STABLE AS $$
    SELECT a.unidad_medica_id
      FROM empleado e JOIN consultorio k USING (consultorio_id) JOIN area_unidad a ON a.area_unidad_id = k.area_unidad_id
     WHERE e.matricula = empleado
$$;

-- Modalidad de un registro patronal: sus posiciones 9 y 10. El número tiene 11: letra y dos dígitos del municipio,
-- cinco del consecutivo de la subdelegación, dos de la modalidad y el dígito verificador.
CREATE FUNCTION fn_modalidad_registro(numero text) RETURNS text LANGUAGE sql IMMUTABLE AS $$
    SELECT substr(numero, 9, 2)
$$;

-- ¿El código postal es del estado? Sus dos primeros dígitos (SEPOMEX) están en el rango del estado (fn_regla_cp_estados).
-- Un estado que no está en la regla (nombre no oficial) no se admite.
CREATE FUNCTION fn_cp_del_estado(cp text, entidad text) RETURNS boolean LANGUAGE plpgsql STABLE AS $$
BEGIN
    RETURN coalesce((SELECT left(cp, 2)::int BETWEEN x.cp_min AND x.cp_max FROM fn_regla_cp_estados() x WHERE x.estado = entidad),
                    false);
END $$;

-- Grupo de un patrón por su razón social o su RFC (fn_regla_registros): imss, educativa o gobierno. NULL: una empresa, que no
-- pertenece a ningún grupo con nombre.
CREATE FUNCTION fn_grupo_patron(rfc_ text, razon_social_ text) RETURNS text LANGUAGE plpgsql STABLE AS $$
BEGIN
    RETURN (SELECT x.grupo FROM fn_regla_registros() x
             WHERE x.rfc = rfc_ OR razon_social_ ~ x.razon_social ORDER BY x.n LIMIT 1);
END $$;

-- ¿Un patrón de ese grupo puede tener un registro de esa modalidad? Cada grupo admite las modalidades que le asigna
-- fn_regla_registros (imss 33 y 40; educativa 32 y 17; gobierno 36, 38 y 42); las empresas, las del grupo «empresa».
CREATE FUNCTION fn_registro_del_grupo(grupo_ text, modalidad text) RETURNS boolean LANGUAGE plpgsql STABLE AS $$
BEGIN
    RETURN EXISTS (SELECT 1 FROM fn_regla_registros() x WHERE x.grupo = coalesce(grupo_, 'empresa') AND x.registro = modalidad);
END $$;

-- Fin del periodo en que una afiliación da cobertura: la baja o, si es antes, el fin de vigencia (cuotas pagadas o
-- ciclo escolar). Sin ninguna de las dos, sigue abierta.
CREATE FUNCTION fn_fin_afiliacion(baja date, fin_vigencia date) RETURNS date LANGUAGE sql IMMUTABLE AS $$
    SELECT LEAST(coalesce(baja, 'infinity'), coalesce(fin_vigencia, 'infinity'))
$$;

-- ¿El puesto de trabajo corresponde a la afiliación? (fn_regla_puestos) Si la modalidad tiene puestos propios, uno de
-- ellos (vacío = sin puesto: Seguro de Salud para la Familia y continuación voluntaria); si es un empleo, uno general
-- o uno de la actividad del patrón: la regla da el inicio de la fracción del registro (Catálogo de Actividades del
-- RACERF, art. 196: un dígito es la división económica, dos el grupo, tres la fracción).
CREATE FUNCTION fn_puesto_valido(modalidad text, fraccion text, puesto text) RETURNS boolean LANGUAGE plpgsql STABLE AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM fn_regla_puestos() x WHERE x.modalidad = fn_puesto_valido.modalidad) THEN
        RETURN EXISTS (SELECT 1 FROM fn_regla_puestos() x
                        WHERE x.modalidad = fn_puesto_valido.modalidad AND x.puesto IS NOT DISTINCT FROM fn_puesto_valido.puesto);
    END IF;
    RETURN EXISTS (SELECT 1 FROM fn_regla_puestos() x
                    WHERE x.modalidad IS NULL AND (x.actividad IS NULL OR fraccion LIKE x.actividad || '%')
                      AND x.puesto = fn_puesto_valido.puesto);
END $$;

-- Continuación voluntaria (modalidad 40, LSS art. 218): al ser dado de baja del régimen obligatorio, con al menos 52
-- cotizaciones semanales en los cinco años anteriores a la baja. Se cuentan los días con alguna afiliación propia de
-- régimen obligatorio (sin la de pensionado) en esos cinco años, sin contar dos veces los días con dos empleos.
CREATE FUNCTION fn_continuacion_permitida(persona integer, alta date) RETURNS boolean LANGUAGE plpgsql STABLE AS $$
DECLARE baja date; semanas numeric; anios numeric;
BEGIN
    SELECT valor INTO semanas FROM fn_regla_parametros() WHERE nombre = 'continuacion_semanas_minimas';
    SELECT valor INTO anios FROM fn_regla_parametros() WHERE nombre = 'continuacion_anios';
    SELECT max(a.fecha_baja) INTO baja
      FROM afiliacion a JOIN modalidad m ON m.clave = a.modalidad_clave
     WHERE a.derechohabiente_id = persona AND m.regimen = 'obligatorio' AND a.modalidad_clave <> 'PE'
       AND a.fecha_baja <= alta;
    IF baja IS NULL THEN
        RETURN false;
    END IF;
    RETURN (SELECT count(DISTINCT d)
              FROM afiliacion a JOIN modalidad m ON m.clave = a.modalidad_clave,
                   generate_series(GREATEST(a.fecha_alta, (baja - make_interval(years => anios::int))::date),
                                   LEAST(a.fecha_baja, baja) - 1, INTERVAL '1 day') d
             WHERE a.derechohabiente_id = persona AND m.regimen = 'obligatorio' AND a.modalidad_clave <> 'PE'
               AND a.fecha_alta < baja) >= semanas * 7;
END $$;

-- ======================================== Organización
CREATE FUNCTION fn_subdelegacion_validar() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF (SELECT tipo FROM organo_desconcentrado WHERE organo_id = NEW.ooad_id) <> 'OOAD' THEN
        PERFORM fn_rechazar(format('La subdelegación depende de una delegación (OOAD); el órgano %s es una UMAE', NEW.ooad_id));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON subdelegacion FOR EACH ROW EXECUTE FUNCTION fn_subdelegacion_validar();

CREATE FUNCTION fn_unidad_medica_validar() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT fn_cp_del_estado(NEW.codigo_postal, NEW.estado) THEN
        PERFORM fn_rechazar(format('El código postal %s de la unidad «%s» no es del estado %s', NEW.codigo_postal, NEW.nombre, NEW.estado));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON unidad_medica FOR EACH ROW EXECUTE FUNCTION fn_unidad_medica_validar();

CREATE FUNCTION fn_cama_validar() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT (SELECT m.admite_camas FROM area_unidad a JOIN area_medica m USING (area_medica_id)
             WHERE a.area_unidad_id = NEW.area_unidad_id) THEN
        PERFORM fn_rechazar(format('El área %s no admite camas', NEW.area_unidad_id));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON cama FOR EACH ROW EXECUTE FUNCTION fn_cama_validar();


-- ======================================== Derechohabiencia
CREATE FUNCTION fn_derechohabiente_validar() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    -- agregado médico: número, sexo (M/F), año de nacimiento y tipo de asegurado (registro de asegurado) o
    -- parentesco (registro de beneficiario)
    IF NEW.agregado_medico !~ '^[0-9][MF][0-9]{4}(OR|ES|PE|FA|VO|CONY|CONC|UCIV|HIJO|HEST|HINC|PADR|MADR)$'
       OR substr(NEW.agregado_medico, 2, 1) <> (CASE NEW.sexo WHEN 'H' THEN 'M' ELSE 'F' END)
       OR substr(NEW.agregado_medico, 3, 4) <> to_char(NEW.fecha_nacimiento, 'YYYY') THEN
        PERFORM fn_rechazar(format('El agregado médico %s no corresponde al sexo ni al año de nacimiento, o no termina en un tipo de asegurado ni en un parentesco',
                                   NEW.agregado_medico));
    END IF;
    IF NOT fn_cp_del_estado(NEW.codigo_postal, NEW.estado) THEN
        PERFORM fn_rechazar(format('El código postal %s no es del estado %s', NEW.codigo_postal, NEW.estado));
    END IF;
    IF TG_OP = 'UPDATE' AND fn_es_asegurado(NEW.agregado_medico) <> fn_es_asegurado(OLD.agregado_medico) THEN
        PERFORM fn_rechazar('Un registro de asegurado no pasa a beneficiario ni al revés: la persona puede tener otro registro de la otra clase');
    END IF;
    -- el segundo registro de una persona (CURP) lleva sus mismos datos personales; al cambiarlos en uno, el
    -- automático los copia al otro
    IF TG_OP = 'INSERT' AND EXISTS (
           SELECT 1 FROM derechohabiente o
            WHERE o.curp = NEW.curp AND o.derechohabiente_id <> NEW.derechohabiente_id
              AND (o.nombres, o.primer_apellido, o.segundo_apellido, o.sexo, o.fecha_nacimiento, o.tipo_sangre, o.fecha_defuncion)
                  IS DISTINCT FROM (NEW.nombres, NEW.primer_apellido, NEW.segundo_apellido, NEW.sexo, NEW.fecha_nacimiento,
                                    NEW.tipo_sangre, NEW.fecha_defuncion)) THEN
        PERFORM fn_rechazar(format('La CURP %s ya está registrada con otros datos personales', NEW.curp));
    END IF;
    IF TG_OP = 'UPDATE' AND NEW.fecha_defuncion IS NOT NULL AND NEW.fecha_defuncion IS DISTINCT FROM OLD.fecha_defuncion THEN
        IF EXISTS (SELECT 1 FROM cita c WHERE c.derechohabiente_id = NEW.derechohabiente_id
                      AND c.estatus <> 'programada' AND c.fecha_hora::date > NEW.fecha_defuncion)
           OR EXISTS (SELECT 1 FROM incapacidad i JOIN cita c USING (cita_id)
                       WHERE c.derechohabiente_id = NEW.derechohabiente_id AND i.fecha_inicio > NEW.fecha_defuncion) THEN
            PERFORM fn_rechazar(format('La persona %s tiene atenciones o incapacidades posteriores al %s',
                                       NEW.derechohabiente_id, NEW.fecha_defuncion));
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON derechohabiente FOR EACH ROW EXECUTE FUNCTION fn_derechohabiente_validar();

-- Alta: se abre su expediente (uno por registro; una persona con dos registros tiene dos). Defunción: se cierra lo
-- que seguía abierto a su nombre. Datos personales y defunción se copian al otro registro de la misma persona.
CREATE FUNCTION fn_derechohabiente_automatico() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE muerte date := NEW.fecha_defuncion;
BEGIN
    IF fn_en_carga() THEN
        RETURN NULL;
    END IF;
    IF TG_OP = 'INSERT' THEN
        INSERT INTO expediente (derechohabiente_id, fecha_apertura)
        VALUES (NEW.derechohabiente_id, LEAST(NEW.fecha_alta, CURRENT_DATE));
    ELSE
        UPDATE derechohabiente o
           SET nombres = NEW.nombres, primer_apellido = NEW.primer_apellido, segundo_apellido = NEW.segundo_apellido,
               sexo = NEW.sexo, fecha_nacimiento = NEW.fecha_nacimiento, tipo_sangre = NEW.tipo_sangre,
               fecha_defuncion = NEW.fecha_defuncion
         WHERE o.curp = NEW.curp AND o.derechohabiente_id <> NEW.derechohabiente_id
           AND (o.nombres, o.primer_apellido, o.segundo_apellido, o.sexo, o.fecha_nacimiento, o.tipo_sangre, o.fecha_defuncion)
               IS DISTINCT FROM (NEW.nombres, NEW.primer_apellido, NEW.segundo_apellido, NEW.sexo, NEW.fecha_nacimiento,
                                 NEW.tipo_sangre, NEW.fecha_defuncion);
    END IF;
    IF TG_OP = 'UPDATE' AND muerte IS NOT NULL AND muerte IS DISTINCT FROM OLD.fecha_defuncion THEN
        DELETE FROM cita
         WHERE derechohabiente_id = NEW.derechohabiente_id AND estatus = 'programada' AND fecha_hora::date > muerte;
        UPDATE afiliacion SET fecha_baja = muerte
         WHERE derechohabiente_id = NEW.derechohabiente_id AND coalesce(fecha_baja, 'infinity') > muerte;
        UPDATE beneficiario SET fecha_baja = muerte
         WHERE NEW.derechohabiente_id IN (titular_id, familiar_id) AND coalesce(fecha_baja, 'infinity') > muerte;
        UPDATE adscripcion SET fecha_fin = muerte
         WHERE derechohabiente_id = NEW.derechohabiente_id AND coalesce(fecha_fin, 'infinity') > muerte;
    END IF;
    RETURN NULL;
END $$;
CREATE TRIGGER tg_automatico AFTER INSERT OR UPDATE OF fecha_defuncion, nombres, primer_apellido, segundo_apellido, sexo,
                                         fecha_nacimiento, tipo_sangre ON derechohabiente
    FOR EACH ROW EXECUTE FUNCTION fn_derechohabiente_automatico();

CREATE FUNCTION fn_beneficiario_validar() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE b derechohabiente; t derechohabiente; baja date := coalesce(NEW.fecha_baja, 'infinity');
BEGIN
    SELECT * INTO b FROM derechohabiente WHERE derechohabiente_id = NEW.familiar_id;
    SELECT * INTO t FROM derechohabiente WHERE derechohabiente_id = NEW.titular_id;
    -- parentesco: hijos al menos 12 años menores; HIJO hasta los 16, HEST de 16 a 25; padres 12 años mayores y del
    -- sexo que dice el parentesco; parejas mayores de edad al darse de alta
    IF (NEW.parentesco IN ('HIJO', 'HEST', 'HINC') AND b.fecha_nacimiento < t.fecha_nacimiento + INTERVAL '12 years')
       OR (NEW.parentesco = 'HIJO' AND baja >= b.fecha_nacimiento + INTERVAL '16 years')
       OR (NEW.parentesco = 'HEST' AND (baja < b.fecha_nacimiento + INTERVAL '16 years'
                                        OR baja > b.fecha_nacimiento + INTERVAL '25 years'))
       OR (NEW.parentesco IN ('PADR', 'MADR') AND (b.fecha_nacimiento > t.fecha_nacimiento - INTERVAL '12 years'
                                                   OR b.sexo <> CASE NEW.parentesco WHEN 'PADR' THEN 'H' ELSE 'M' END))
       OR (NEW.parentesco IN ('CONY', 'CONC', 'UCIV') AND b.fecha_nacimiento > NEW.fecha_alta - INTERVAL '18 years') THEN
        PERFORM fn_rechazar(format('El parentesco %s no corresponde a la edad o al sexo del beneficiario %s',
                                   NEW.parentesco, NEW.familiar_id));
    END IF;
    IF NEW.fecha_baja IS NULL
       AND EXISTS (SELECT 1 FROM afiliacion a WHERE a.derechohabiente_id = NEW.titular_id AND a.fecha_baja IS NULL)
       AND NOT EXISTS (SELECT 1 FROM afiliacion a JOIN modalidad m ON m.clave = a.modalidad_clave
                        WHERE a.derechohabiente_id = NEW.titular_id AND a.fecha_baja IS NULL AND m.permite_beneficiarios) THEN
        PERFORM fn_rechazar(format('La modalidad del titular %s no admite beneficiarios', NEW.titular_id));
    END IF;
    IF baja > LEAST(b.fecha_defuncion, t.fecha_defuncion) THEN
        PERFORM fn_rechazar('El beneficiario sigue vigente después de la defunción del titular o del familiar');
    END IF;
    IF NOT fn_es_asegurado(t.agregado_medico) THEN
        PERFORM fn_rechazar(format('El titular %s es un registro de beneficiario: el titular es un registro de asegurado',
                                   NEW.titular_id));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON beneficiario FOR EACH ROW EXECUTE FUNCTION fn_beneficiario_validar();

-- El NSS y el agregado médico de un registro de beneficiario ya no se recalculan aquí (R12): los captura quien carga los
-- datos (el NSS es el de su titular) y la base solo los valida: fn_derechohabiente_validar (formato, sexo y año) y, en bloque,
-- sql/13 («Registro de beneficiario sin el NSS del titular o el parentesco de su registro más reciente»).

-- Cambio de consultorio: la adscripción nueva cierra la vigente el día anterior
CREATE FUNCTION fn_adscripcion_automatico() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT fn_en_carga() AND NEW.fecha_fin IS NULL THEN
        UPDATE adscripcion SET fecha_fin = NEW.fecha_inicio - 1
         WHERE derechohabiente_id = NEW.derechohabiente_id AND fecha_fin IS NULL AND fecha_inicio < NEW.fecha_inicio;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_automatico BEFORE INSERT ON adscripcion FOR EACH ROW EXECUTE FUNCTION fn_adscripcion_automatico();

CREATE FUNCTION fn_adscripcion_validar() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM adscripcion a
                WHERE a.derechohabiente_id = NEW.derechohabiente_id AND a.adscripcion_id <> NEW.adscripcion_id
                  AND a.fecha_inicio <= coalesce(NEW.fecha_fin, 'infinity')
                  AND NEW.fecha_inicio <= coalesce(a.fecha_fin, 'infinity')) THEN
        PERFORM fn_rechazar(format('El derechohabiente %s ya tiene una adscripción en ese periodo', NEW.derechohabiente_id));
    END IF;
    IF coalesce(NEW.fecha_fin, 'infinity') > (SELECT fecha_defuncion FROM derechohabiente
                                               WHERE derechohabiente_id = NEW.derechohabiente_id) THEN
        PERFORM fn_rechazar('La adscripción sigue vigente después de la defunción');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON adscripcion FOR EACH ROW EXECUTE FUNCTION fn_adscripcion_validar();

-- ======================================== Afiliación
CREATE FUNCTION fn_patron_validar() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT fn_cp_del_estado(NEW.codigo_postal, NEW.estado) THEN
        PERFORM fn_rechazar(format('El código postal %s del patrón %s no es del estado %s', NEW.codigo_postal, NEW.rfc, NEW.estado));
    END IF;
    -- cambiar la razón social o el RFC no puede dejar registros de una modalidad que el patrón ya no puede tener
    IF TG_OP = 'UPDATE' AND EXISTS (
           SELECT 1 FROM registro_patronal r
            WHERE r.patron_id = NEW.patron_id
              AND NOT fn_registro_del_grupo(fn_grupo_patron(NEW.rfc, NEW.razon_social), fn_modalidad_registro(r.numero_registro))) THEN
        PERFORM fn_rechazar(format('El patrón %s tiene registros patronales de una modalidad que no corresponde a «%s»',
                                   NEW.rfc, NEW.razon_social));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON patron FOR EACH ROW EXECUTE FUNCTION fn_patron_validar();

CREATE FUNCTION fn_registro_patronal_validar() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE pat patron; otra smallint; sub integer;
BEGIN
    -- número: letra y dos dígitos del municipio, consecutivo de cinco, modalidad de dos y dígito verificador
    IF NEW.numero_registro !~ '^[A-Z][0-9]{10}$'
       OR NOT EXISTS (SELECT 1 FROM modalidad WHERE clave = fn_modalidad_registro(NEW.numero_registro)) THEN
        PERFORM fn_rechazar(format('El registro patronal %s no tiene el formato del IMSS (letra, 10 dígitos y, en las '
                                   'posiciones 9 y 10, una modalidad del catálogo)', NEW.numero_registro));
    END IF;
    -- la fracción es de tres dígitos y determina la clase de riesgo (Catálogo de Actividades, RACERF art. 196)
    IF NEW.fraccion !~ '^[0-9]{3}$' THEN
        PERFORM fn_rechazar(format('La fracción %s no es de tres dígitos', NEW.fraccion));
    END IF;
    SELECT r.clase INTO otra FROM registro_patronal r
     WHERE r.fraccion = NEW.fraccion AND r.clase <> NEW.clase AND r.registro_patronal_id <> NEW.registro_patronal_id LIMIT 1;
    IF FOUND THEN
        PERFORM fn_rechazar(format('La fracción %s es de clase %s; el registro %s dice clase %s', NEW.fraccion, otra,
                                   NEW.numero_registro, NEW.clase));
    END IF;
    -- el prefijo (municipio) pertenece a una sola subdelegación
    SELECT r.subdelegacion_id INTO sub FROM registro_patronal r
     WHERE left(r.numero_registro, 3) = left(NEW.numero_registro, 3) AND r.subdelegacion_id <> NEW.subdelegacion_id
       AND r.registro_patronal_id <> NEW.registro_patronal_id LIMIT 1;
    IF FOUND THEN
        PERFORM fn_rechazar(format('El prefijo %s del registro %s es de la subdelegación %s, no de la %s',
                                   left(NEW.numero_registro, 3), NEW.numero_registro, sub, NEW.subdelegacion_id));
    END IF;
    -- la modalidad del registro corresponde al patrón: estudiantes en instituciones educativas (32), el IMSS (33),
    -- gobiernos (38) y empresas (las demás)
    SELECT * INTO pat FROM patron WHERE patron_id = NEW.patron_id;
    IF NOT fn_registro_del_grupo(fn_grupo_patron(pat.rfc, pat.razon_social), fn_modalidad_registro(NEW.numero_registro)) THEN
        PERFORM fn_rechazar(format('El registro %s es de la modalidad %s, que no corresponde al patrón «%s»',
                                   NEW.numero_registro, fn_modalidad_registro(NEW.numero_registro), pat.razon_social));
    END IF;
    IF TG_OP = 'UPDATE' AND NEW.estatus <> 'vigente'
       AND EXISTS (SELECT 1 FROM afiliacion a WHERE a.registro_patronal_id = NEW.registro_patronal_id AND a.fecha_baja IS NULL) THEN
        PERFORM fn_rechazar(format('El registro patronal %s tiene afiliaciones vigentes: primero se dan de baja', NEW.numero_registro));
    END IF;
    -- cambiar el número (su modalidad) o la fracción no puede dejar afiliaciones que ya no le corresponden
    IF TG_OP = 'UPDATE' AND (NEW.numero_registro, NEW.fraccion) IS DISTINCT FROM (OLD.numero_registro, OLD.fraccion)
       AND EXISTS (SELECT 1 FROM afiliacion a
                    WHERE a.registro_patronal_id = NEW.registro_patronal_id
                      AND (NOT EXISTS (SELECT 1 FROM fn_regla_modalidad_registro() x
                                        WHERE x.modalidad = a.modalidad_clave AND x.registro = fn_modalidad_registro(NEW.numero_registro))
                           OR NOT fn_puesto_valido(a.modalidad_clave, NEW.fraccion, a.puesto_trabajo))) THEN
        PERFORM fn_rechazar(format('El registro %s tiene afiliaciones de otra modalidad o con puestos de otra actividad',
                                   NEW.numero_registro));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON registro_patronal FOR EACH ROW EXECUTE FUNCTION fn_registro_patronal_validar();

CREATE FUNCTION fn_afiliacion_validar() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE p derechohabiente; reg registro_patronal; fin date := fn_fin_afiliacion(NEW.fecha_baja, NEW.fecha_fin_vigencia);
BEGIN
    SELECT * INTO p FROM derechohabiente WHERE derechohabiente_id = NEW.derechohabiente_id;
    SELECT * INTO reg FROM registro_patronal WHERE registro_patronal_id = NEW.registro_patronal_id;
    IF NOT fn_es_asegurado(p.agregado_medico) THEN
        PERFORM fn_rechazar(format('El derechohabiente %s es un registro de beneficiario: la afiliación va en su registro de asegurado',
                                   NEW.derechohabiente_id));
    END IF;
    IF NEW.fecha_alta < p.fecha_nacimiento + INTERVAL '15 years' THEN
        PERFORM fn_rechazar('Afiliación antes de los 15 años del asegurado');
    END IF;
    IF NEW.fecha_baja IS NULL AND reg.estatus <> 'vigente' THEN
        PERFORM fn_rechazar(format('El registro patronal %s no está vigente', NEW.registro_patronal_id));
    END IF;
    IF coalesce(NEW.fecha_baja, 'infinity') > p.fecha_defuncion THEN
        PERFORM fn_rechazar('La afiliación sigue vigente después de la defunción');
    END IF;
    -- la modalidad es la del registro patronal (posiciones 9 y 10 de su número); los registros del IMSS (33) también
    -- admiten pensionados (PE) y continuación voluntaria (40)
    IF NOT EXISTS (SELECT 1 FROM fn_regla_modalidad_registro() x
                    WHERE x.modalidad = NEW.modalidad_clave AND x.registro = fn_modalidad_registro(reg.numero_registro)) THEN
        PERFORM fn_rechazar(format('La modalidad %s no corresponde al registro patronal %s, que es de la modalidad %s',
                                   NEW.modalidad_clave, reg.numero_registro, fn_modalidad_registro(reg.numero_registro)));
    END IF;
    IF NOT fn_puesto_valido(NEW.modalidad_clave, reg.fraccion, NEW.puesto_trabajo) THEN
        PERFORM fn_rechazar(format('El puesto «%s» no corresponde a la modalidad %s ni a la actividad del patrón (fracción %s)',
                                   coalesce(NEW.puesto_trabajo, '(sin puesto)'), NEW.modalidad_clave, reg.fraccion));
    END IF;
    -- seguro facultativo: vence con el ciclo escolar y es para quien no tiene otra seguridad social propia
    IF NEW.modalidad_clave = '32' AND NEW.fecha_fin_vigencia IS NULL THEN
        PERFORM fn_rechazar('El seguro facultativo vence con el ciclo escolar: falta la fecha de fin de vigencia');
    END IF;
    IF NEW.modalidad_clave <> '40' AND EXISTS (
           SELECT 1 FROM afiliacion a
            WHERE a.derechohabiente_id = NEW.derechohabiente_id AND a.afiliacion_id <> NEW.afiliacion_id
              AND a.modalidad_clave <> '40' AND '32' IN (a.modalidad_clave, NEW.modalidad_clave)
              AND a.fecha_alta < fin AND NEW.fecha_alta < fn_fin_afiliacion(a.fecha_baja, a.fecha_fin_vigencia)) THEN
        PERFORM fn_rechazar(format('El seguro facultativo es para quien no tiene otra seguridad social: el asegurado %s '
                                   'tendría el facultativo y otra afiliación a la vez', NEW.derechohabiente_id));
    END IF;
    -- continuación voluntaria (LSS art. 218): después de la baja del régimen obligatorio, sin traslaparse con él
    IF NEW.modalidad_clave = '40' AND NOT fn_continuacion_permitida(NEW.derechohabiente_id, NEW.fecha_alta) THEN
        PERFORM fn_rechazar(format('Continuación voluntaria sin 52 semanas en el régimen obligatorio en los cinco años '
                                   'anteriores a la baja (asegurado %s)', NEW.derechohabiente_id));
    END IF;
    IF EXISTS (SELECT 1 FROM afiliacion a JOIN modalidad m ON m.clave = a.modalidad_clave
                WHERE a.derechohabiente_id = NEW.derechohabiente_id AND a.afiliacion_id <> NEW.afiliacion_id
                  AND ((NEW.modalidad_clave = '40' AND m.regimen = 'obligatorio')
                       OR (a.modalidad_clave = '40' AND (SELECT regimen FROM modalidad WHERE clave = NEW.modalidad_clave) = 'obligatorio'))
                  AND a.fecha_alta < fin AND NEW.fecha_alta < fn_fin_afiliacion(a.fecha_baja, a.fecha_fin_vigencia)) THEN
        PERFORM fn_rechazar(format('La continuación voluntaria es para quien dejó el régimen obligatorio: el asegurado %s '
                                   'la tendría junto con un empleo o una pensión', NEW.derechohabiente_id));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON afiliacion FOR EACH ROW EXECUTE FUNCTION fn_afiliacion_validar();

-- ======================================== Consulta y urgencias
-- Al registrar el egreso de urgencias la cita queda atendida (antes de que la revisen sus CHECK)
CREATE FUNCTION fn_cita_egreso_urgencias() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT fn_en_carga() AND NEW.fecha_hora_egreso_urgencias IS NOT NULL AND NEW.estatus = 'en_atencion' THEN
        NEW.estatus := 'atendida';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_egreso_urgencias BEFORE INSERT OR UPDATE ON cita FOR EACH ROW EXECUTE FUNCTION fn_cita_egreso_urgencias();

CREATE FUNCTION fn_cita_validar() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE p derechohabiente; unidad integer; puesto text; categoria text;
BEGIN
    SELECT * INTO p FROM derechohabiente WHERE derechohabiente_id = NEW.derechohabiente_id;
    SELECT a.unidad_medica_id, m.categoria INTO unidad, categoria
      FROM area_unidad a JOIN area_medica m USING (area_medica_id) WHERE a.area_unidad_id = NEW.area_unidad_id;
    -- egreso y destino de urgencias: que vayan juntos, después de la cita y solo en una atendida lo exigen los CHECK
    IF categoria <> 'urgencias' AND (NEW.fecha_hora_egreso_urgencias IS NOT NULL OR NEW.destino_urgencias IS NOT NULL) THEN
        PERFORM fn_rechazar(format('La cita %s no es de un área de urgencias: no lleva egreso ni destino de urgencias', NEW.cita_id));
    END IF;
    IF NEW.destino_urgencias = 'defuncion' AND p.fecha_defuncion <> NEW.fecha_hora_egreso_urgencias::date THEN
        PERFORM fn_rechazar(format('La persona ya tiene registrada otra fecha de defunción (%s)', p.fecha_defuncion));
    END IF;
    IF TG_OP = 'UPDATE' AND NEW.fecha_hora_egreso_urgencias IS DISTINCT FROM OLD.fecha_hora_egreso_urgencias
       AND (EXISTS (SELECT 1 FROM triage t WHERE t.cita_id = NEW.cita_id AND t.fecha_hora_inicio > NEW.fecha_hora_egreso_urgencias)
            OR EXISTS (SELECT 1 FROM nota_medica n WHERE n.cita_id = NEW.cita_id AND n.fecha_hora > NEW.fecha_hora_egreso_urgencias)) THEN
        PERFORM fn_rechazar('El egreso de urgencias es anterior a un triage o a una nota de la misma urgencia');
    END IF;
    -- ciclo de vida: programada → en_atencion → atendida; programada → cancelada | no_asistio
    IF TG_OP = 'UPDATE' AND NEW.estatus <> OLD.estatus
       AND NOT ((OLD.estatus = 'programada' AND NEW.estatus IN ('en_atencion', 'atendida', 'cancelada', 'no_asistio'))
                OR (OLD.estatus = 'en_atencion' AND NEW.estatus = 'atendida')) THEN
        PERFORM fn_rechazar(format('Una cita %s no puede pasar a %s', OLD.estatus, NEW.estatus));
    END IF;
    -- cita de laboratorio o gabinete: no la atiende un médico; quién realiza cada estudio queda en detalle_solicitud
    IF categoria IN ('laboratorio', 'gabinete') AND NEW.empleado_matricula IS NOT NULL THEN
        PERFORM fn_rechazar('Una cita de laboratorio o gabinete no lleva médico: quién realiza cada estudio va en detalle_solicitud');
    END IF;
    IF NEW.estatus IN ('en_atencion', 'atendida') AND NEW.empleado_matricula IS NULL
       AND categoria NOT IN ('laboratorio', 'gabinete') THEN
        PERFORM fn_rechazar('Una cita en atención o atendida necesita al médico que la atiende');
    END IF;
    IF NEW.estatus IN ('en_atencion', 'atendida', 'no_asistio') AND NEW.fecha_hora > LOCALTIMESTAMP THEN
        PERFORM fn_rechazar('Una cita futura no puede estar en atención, atendida ni con inasistencia');
    END IF;
    IF NEW.empleado_matricula IS NOT NULL THEN
        SELECT e.puesto INTO puesto FROM empleado e WHERE e.matricula = NEW.empleado_matricula;
        IF puesto <> 'medico' THEN
            PERFORM fn_rechazar(format('La cita la atiende un médico: el empleado %s es %s', NEW.empleado_matricula, puesto));
        END IF;
        IF fn_unidad_empleado(NEW.empleado_matricula) <> unidad THEN
            PERFORM fn_rechazar(format('El médico %s trabaja en otra unidad médica', NEW.empleado_matricula));
        END IF;
    END IF;
    IF NEW.fecha_hora::date < p.fecha_nacimiento OR NEW.fecha_hora::date > p.fecha_defuncion THEN
        PERFORM fn_rechazar('La cita es anterior al nacimiento o posterior a la defunción del paciente');
    END IF;
    IF TG_OP = 'INSERT' OR NEW.fecha_hora <> OLD.fecha_hora OR NEW.derechohabiente_id <> OLD.derechohabiente_id
       OR NEW.empleado_matricula IS DISTINCT FROM OLD.empleado_matricula THEN
        IF NOT fn_tiene_derecho(NEW.derechohabiente_id, NEW.fecha_hora::date) THEN
            PERFORM fn_rechazar(format('El derechohabiente %s no tiene derecho a servicio médico el %s',
                                       NEW.derechohabiente_id, NEW.fecha_hora::date));
        END IF;
        -- dos consultas separadas, cada una con su índice (derechohabiente_id, fecha_hora) y (empleado_matricula, fecha_hora)
        IF EXISTS (SELECT 1 FROM derechohabiente o JOIN cita c ON c.derechohabiente_id = o.derechohabiente_id
                    WHERE o.curp = p.curp AND c.cita_id <> NEW.cita_id AND c.fecha_hora = NEW.fecha_hora)
           OR (NEW.empleado_matricula IS NOT NULL
               AND EXISTS (SELECT 1 FROM cita c WHERE c.empleado_matricula = NEW.empleado_matricula
                              AND c.cita_id <> NEW.cita_id AND c.fecha_hora = NEW.fecha_hora)) THEN
            PERFORM fn_rechazar(format('El paciente o el médico ya tiene otra cita el %s', NEW.fecha_hora));
        END IF;
    END IF;
    IF TG_OP = 'UPDATE' AND NEW.derechohabiente_id <> OLD.derechohabiente_id
       AND EXISTS (SELECT 1 FROM nota_medica n WHERE n.cita_id = NEW.cita_id) THEN
        PERFORM fn_rechazar(format('La cita %s ya tiene notas en el expediente de su paciente: no cambia de paciente',
                                   NEW.cita_id));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON cita FOR EACH ROW EXECUTE FUNCTION fn_cita_validar();

-- Una cita que empieza a atenderse trae su nota médica (salvo la de laboratorio o gabinete); una urgencia que termina en defunción la registra en la persona
CREATE FUNCTION fn_cita_automatico() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE categoria text; expediente integer;
BEGIN
    IF fn_en_carga() THEN
        RETURN NULL;
    END IF;
    SELECT m.categoria INTO categoria
      FROM area_unidad a JOIN area_medica m USING (area_medica_id) WHERE a.area_unidad_id = NEW.area_unidad_id;
    IF NEW.estatus IN ('en_atencion', 'atendida') AND categoria NOT IN ('laboratorio', 'gabinete')
       AND NOT EXISTS (SELECT 1 FROM nota_medica n WHERE n.cita_id = NEW.cita_id) THEN
        SELECT x.expediente_id INTO expediente FROM expediente x WHERE x.derechohabiente_id = NEW.derechohabiente_id;
        INSERT INTO nota_medica (expediente_id, cita_id, empleado_matricula, tipo, fecha_hora, sintomas, diagnostico)
        VALUES (expediente, NEW.cita_id, NEW.empleado_matricula,
                CASE WHEN categoria = 'urgencias' THEN 'inicial'
                     WHEN NOT EXISTS (SELECT 1 FROM nota_medica n WHERE n.expediente_id = expediente) THEN 'historia_clinica'
                     ELSE 'evolucion' END,
                NEW.fecha_hora, NEW.motivo, fn_diagnostico_pendiente());
    END IF;
    IF NEW.destino_urgencias = 'defuncion' THEN
        UPDATE derechohabiente SET fecha_defuncion = NEW.fecha_hora_egreso_urgencias::date
         WHERE derechohabiente_id = NEW.derechohabiente_id AND fecha_defuncion IS NULL;
    END IF;
    RETURN NULL;
END $$;
CREATE TRIGGER tg_automatico AFTER INSERT OR UPDATE OF estatus, destino_urgencias ON cita
    FOR EACH ROW EXECUTE FUNCTION fn_cita_automatico();

-- Diferido (al COMMIT): lo que una cita debe tener cuando termina la transacción
CREATE FUNCTION fn_cita_cierre() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE c record;
BEGIN
    IF fn_en_carga() THEN
        RETURN NULL;
    END IF;
    SELECT ct.*, CASE m.categoria WHEN 'urgencias' THEN 'urgencia' WHEN 'medicina_familiar' THEN 'medicina_familiar'
                                WHEN 'laboratorio' THEN 'estudio' WHEN 'gabinete' THEN 'estudio' ELSE 'especialidad' END AS tipo,
           a.unidad_medica_id
      INTO c
      FROM cita ct JOIN area_unidad a USING (area_unidad_id) JOIN area_medica m USING (area_medica_id)
     WHERE ct.cita_id = NEW.cita_id;
    IF NOT FOUND THEN
        RETURN NULL;                                                    -- se borró en la misma transacción
    END IF;
    IF c.estatus IN ('en_atencion', 'atendida') AND c.tipo <> 'estudio'
       AND NOT EXISTS (SELECT 1 FROM nota_medica n WHERE n.cita_id = c.cita_id) THEN
        PERFORM fn_rechazar(format('La cita %s está %s y no tiene nota médica', c.cita_id, c.estatus));
    END IF;
    IF c.estatus = 'atendida'
       AND EXISTS (SELECT 1 FROM nota_medica n WHERE n.cita_id = c.cita_id AND n.diagnostico = fn_diagnostico_pendiente()) THEN
        PERFORM fn_rechazar(format('La cita %s quedó atendida con su nota médica sin diagnóstico', c.cita_id));
    END IF;
    IF c.tipo = 'urgencia' AND (c.fecha_hora_egreso_urgencias IS NULL) <> (c.estatus = 'en_atencion') THEN
        PERFORM fn_rechazar(format('Urgencia %s: sigue en atención mientras no tenga egreso, y queda atendida al tenerlo',
                                   c.cita_id));
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER tg_cierre AFTER INSERT OR UPDATE ON cita
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION fn_cita_cierre();

CREATE FUNCTION fn_triage_validar() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE c record;
BEGIN
    SELECT ct.*, CASE m.categoria WHEN 'urgencias' THEN 'urgencia' WHEN 'medicina_familiar' THEN 'medicina_familiar'
                                WHEN 'laboratorio' THEN 'estudio' WHEN 'gabinete' THEN 'estudio' ELSE 'especialidad' END AS tipo,
           a.unidad_medica_id
      INTO c
      FROM cita ct JOIN area_unidad a USING (area_unidad_id) JOIN area_medica m USING (area_medica_id)
     WHERE ct.cita_id = NEW.cita_id;
    IF c.tipo <> 'urgencia' THEN
        PERFORM fn_rechazar(format('La cita %s no es de un área de urgencias: no lleva triage', NEW.cita_id));
    END IF;
    IF NEW.fecha_hora_inicio < c.fecha_hora OR NEW.fecha_hora_inicio > c.fecha_hora_egreso_urgencias THEN
        PERFORM fn_rechazar('El triage queda fuera del periodo de la urgencia');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON triage FOR EACH ROW EXECUTE FUNCTION fn_triage_validar();

-- ======================================== Expediente clínico
CREATE FUNCTION fn_expediente_validar() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        PERFORM fn_rechazar('El expediente clínico no se borra (NOM-004: se conserva al menos cinco años)');
    END IF;
    IF TG_OP = 'UPDATE' AND NEW.derechohabiente_id <> OLD.derechohabiente_id THEN
        PERFORM fn_rechazar('El expediente es de una sola persona: no cambia de derechohabiente');
    END IF;
    IF NEW.fecha_apertura < (SELECT fecha_nacimiento FROM derechohabiente WHERE derechohabiente_id = NEW.derechohabiente_id) THEN
        PERFORM fn_rechazar('El expediente no puede abrirse antes del nacimiento');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE OR DELETE ON expediente FOR EACH ROW EXECUTE FUNCTION fn_expediente_validar();

CREATE FUNCTION fn_nota_medica_validar() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE c record; puesto text; dueno integer;
BEGIN
    IF TG_OP = 'DELETE' THEN
        PERFORM fn_rechazar('Una nota médica no se borra: se corrige con otra nota (NOM-004)');
    END IF;
    SELECT ct.*, CASE m.categoria WHEN 'urgencias' THEN 'urgencia' WHEN 'medicina_familiar' THEN 'medicina_familiar'
                                WHEN 'laboratorio' THEN 'estudio' WHEN 'gabinete' THEN 'estudio' ELSE 'especialidad' END AS tipo,
           a.unidad_medica_id
      INTO c
      FROM cita ct JOIN area_unidad a USING (area_unidad_id) JOIN area_medica m USING (area_medica_id)
     WHERE ct.cita_id = NEW.cita_id;
    IF NEW.expediente_id IS NULL THEN                                   -- captura a mano: basta con la cita
        SELECT x.expediente_id INTO NEW.expediente_id FROM expediente x WHERE x.derechohabiente_id = c.derechohabiente_id;
    END IF;
    SELECT x.derechohabiente_id INTO dueno FROM expediente x WHERE x.expediente_id = NEW.expediente_id;
    IF dueno <> c.derechohabiente_id THEN
        PERFORM fn_rechazar(format('La nota va al expediente del paciente de la cita %s, no al de otra persona', c.cita_id));
    END IF;
    SELECT e.puesto INTO puesto FROM empleado e WHERE e.matricula = NEW.empleado_matricula;
    IF puesto <> 'medico' THEN
        PERFORM fn_rechazar(format('La nota médica la firma un médico: el empleado %s es %s', NEW.empleado_matricula, puesto));
    END IF;
    IF c.estatus NOT IN ('en_atencion', 'atendida') THEN
        PERFORM fn_rechazar(format('La cita %s está %s: solo una cita en atención o atendida lleva nota', c.cita_id, c.estatus));
    END IF;
    IF c.tipo = 'estudio' THEN
        PERFORM fn_rechazar(format('La cita %s es de laboratorio o gabinete: no lleva nota médica', c.cita_id));
    END IF;
    IF NEW.fecha_hora < c.fecha_hora THEN
        PERFORM fn_rechazar('La nota médica es anterior a su cita');
    END IF;
    IF c.tipo <> 'urgencia' THEN
        IF NEW.fecha_hora::date <> c.fecha_hora::date THEN
            PERFORM fn_rechazar('La nota de consulta se escribe el día de la cita');
        END IF;
        IF NEW.empleado_matricula IS DISTINCT FROM c.empleado_matricula THEN
            PERFORM fn_rechazar('La nota de consulta la firma el médico que atendió la cita');
        END IF;
        IF NEW.tipo IN ('choque_reanimacion', 'observacion', 'egreso') THEN
            PERFORM fn_rechazar(format('El tipo de nota %s es solo de urgencias', NEW.tipo));
        END IF;
    ELSE
        IF fn_unidad_empleado(NEW.empleado_matricula) <> c.unidad_medica_id THEN
            PERFORM fn_rechazar('La nota de urgencias la firma un médico de la misma unidad');
        END IF;
        IF NEW.tipo NOT IN ('inicial', 'evolucion', 'referencia_traslado', 'choque_reanimacion', 'observacion', 'egreso') THEN
            PERFORM fn_rechazar(format('El tipo de nota %s no es de urgencias', NEW.tipo));
        END IF;
        IF NEW.fecha_hora > c.fecha_hora_egreso_urgencias THEN
            PERFORM fn_rechazar('La nota de urgencias es posterior al egreso de urgencias');
        END IF;
    END IF;
    IF TG_OP = 'UPDATE' AND NEW.diagnostico = fn_diagnostico_pendiente() AND c.estatus = 'atendida' THEN
        PERFORM fn_rechazar('La nota de una cita atendida necesita diagnóstico');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE OR DELETE ON nota_medica FOR EACH ROW EXECUTE FUNCTION fn_nota_medica_validar();

-- Si la nota es anterior a la apertura del expediente, el expediente se abrió ese día
CREATE FUNCTION fn_nota_medica_automatico() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT fn_en_carga() THEN
        UPDATE expediente SET fecha_apertura = NEW.fecha_hora::date
         WHERE expediente_id = NEW.expediente_id AND fecha_apertura > NEW.fecha_hora::date;
    END IF;
    RETURN NULL;
END $$;
CREATE TRIGGER tg_automatico AFTER INSERT ON nota_medica FOR EACH ROW EXECUTE FUNCTION fn_nota_medica_automatico();

CREATE FUNCTION fn_signos_vitales_validar() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.fecha_hora < (SELECT fecha_hora FROM cita WHERE cita_id = NEW.cita_id) THEN
        PERFORM fn_rechazar('La toma de signos vitales es anterior a su cita');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON signos_vitales FOR EACH ROW EXECUTE FUNCTION fn_signos_vitales_validar();

-- ======================================== Documentos de una cita: receta, solicitud de estudios, ingreso, incapacidad
-- Se emiten en una cita en atención o atendida (no en una de laboratorio o gabinete), y no antes de ella
CREATE FUNCTION fn_documento_validar() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE c record; cuando timestamp;
BEGIN
    SELECT ct.*, CASE m.categoria WHEN 'urgencias' THEN 'urgencia' WHEN 'medicina_familiar' THEN 'medicina_familiar'
                                WHEN 'laboratorio' THEN 'estudio' WHEN 'gabinete' THEN 'estudio' ELSE 'especialidad' END AS tipo,
           a.unidad_medica_id
      INTO c
      FROM cita ct JOIN area_unidad a USING (area_unidad_id) JOIN area_medica m USING (area_medica_id)
     WHERE ct.cita_id = NEW.cita_id;
    cuando := CASE TG_TABLE_NAME
                  WHEN 'receta' THEN (to_jsonb(NEW) ->> 'fecha_expedicion')::timestamp
                  WHEN 'solicitud_estudio' THEN (to_jsonb(NEW) ->> 'fecha_orden')::date + INTERVAL '1 day' - INTERVAL '1 second'
                  WHEN 'ingreso' THEN (to_jsonb(NEW) ->> 'fecha_hora_ingreso')::timestamp
                  ELSE (to_jsonb(NEW) ->> 'fecha_expedicion')::date + INTERVAL '1 day' - INTERVAL '1 second' END;
    IF c.estatus NOT IN ('en_atencion', 'atendida') THEN
        PERFORM fn_rechazar(format('La cita %s está %s: no puede emitir %s', c.cita_id, c.estatus, TG_TABLE_NAME));
    END IF;
    IF c.tipo = 'estudio' THEN
        PERFORM fn_rechazar(format('La cita %s es de laboratorio o gabinete: no emite %s', c.cita_id, TG_TABLE_NAME));
    END IF;
    IF cuando < c.fecha_hora THEN
        PERFORM fn_rechazar(format('%s anterior a su cita', initcap(replace(TG_TABLE_NAME, '_', ' '))));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_documento BEFORE INSERT OR UPDATE ON receta FOR EACH ROW EXECUTE FUNCTION fn_documento_validar();
CREATE TRIGGER tg_documento BEFORE INSERT OR UPDATE ON solicitud_estudio FOR EACH ROW EXECUTE FUNCTION fn_documento_validar();
CREATE TRIGGER tg_documento BEFORE INSERT OR UPDATE ON ingreso FOR EACH ROW EXECUTE FUNCTION fn_documento_validar();
CREATE TRIGGER tg_documento BEFORE INSERT OR UPDATE ON incapacidad FOR EACH ROW EXECUTE FUNCTION fn_documento_validar();

-- ======================================== Farmacia
-- La farmacia de una unidad es su área de categoría 'farmacia' (M2)
CREATE FUNCTION fn_farmacia_validar() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM area_unidad au JOIN area_medica m USING (area_medica_id)
                    WHERE au.area_unidad_id = NEW.area_unidad_id AND m.categoria = 'farmacia') THEN
        PERFORM fn_rechazar(format('El área %s no es de categoría farmacia', NEW.area_unidad_id));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON farmacia FOR EACH ROW EXECUTE FUNCTION fn_farmacia_validar();

-- Un surtido (M7): no entrega más de lo recetado entre todos los de su renglón; cae dentro del plazo de la receta (M8:
-- desde que se expide hasta su vencimiento) y no después de la defunción del paciente; es de una cita atendida; y la
-- farmacia es la de la unidad de la cita o la de la UMF de adscripción vigente del paciente ese día. El horario de la
-- farmacia y la regla de nivel del medicamento se revisan en bloque (sql/13).
CREATE FUNCTION fn_surtido_validar() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE x record; unidad_farmacia integer; dia date := NEW.fecha_hora::date;
BEGIN
    SELECT dr.cantidad, r.fecha_expedicion, r.fecha_vencimiento, c.estatus, c.derechohabiente_id AS paciente,
           au.unidad_medica_id AS unidad_cita, p.fecha_defuncion
      INTO x
      FROM detalle_receta dr JOIN receta r USING (receta_id) JOIN cita c USING (cita_id)
      JOIN area_unidad au ON au.area_unidad_id = c.area_unidad_id
      JOIN derechohabiente p ON p.derechohabiente_id = c.derechohabiente_id
     WHERE dr.detalle_receta_id = NEW.detalle_receta_id;
    IF NEW.cantidad + coalesce((SELECT sum(s.cantidad) FROM surtido s WHERE s.detalle_receta_id = NEW.detalle_receta_id
                                   AND s.surtido_id IS DISTINCT FROM NEW.surtido_id), 0) > x.cantidad THEN
        PERFORM fn_rechazar('Los surtidos de un renglón no pueden entregar más piezas de las recetadas');
    END IF;
    IF NEW.fecha_hora < x.fecha_expedicion THEN
        PERFORM fn_rechazar('Surtido anterior a la expedición de la receta');
    END IF;
    IF dia > x.fecha_vencimiento THEN
        PERFORM fn_rechazar('Surtido después del vencimiento de la receta');
    END IF;
    IF dia > x.fecha_defuncion THEN
        PERFORM fn_rechazar('Surtido después de la defunción del paciente');
    END IF;
    IF x.estatus <> 'atendida' THEN
        PERFORM fn_rechazar('Solo se surte la receta de una cita atendida');
    END IF;
    SELECT au.unidad_medica_id INTO unidad_farmacia
      FROM farmacia f JOIN area_unidad au USING (area_unidad_id) WHERE f.farmacia_id = NEW.farmacia_id;
    IF unidad_farmacia <> x.unidad_cita AND NOT EXISTS (
           SELECT 1 FROM adscripcion s JOIN consultorio k USING (consultorio_id) JOIN area_unidad a2 ON a2.area_unidad_id = k.area_unidad_id
            WHERE s.derechohabiente_id = x.paciente AND a2.unidad_medica_id = unidad_farmacia
              AND s.fecha_inicio <= dia AND coalesce(s.fecha_fin, 'infinity') >= dia) THEN
        PERFORM fn_rechazar('La farmacia que surte es la de la unidad de la cita o la de la UMF de adscripción del paciente');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON surtido FOR EACH ROW EXECUTE FUNCTION fn_surtido_validar();

-- Cambiar el vencimiento de una receta no deja fuera del plazo un surtido ya hecho
CREATE FUNCTION fn_receta_vencimiento() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM surtido s JOIN detalle_receta d USING (detalle_receta_id)
                WHERE d.receta_id = NEW.receta_id AND s.fecha_hora::date > NEW.fecha_vencimiento) THEN
        PERFORM fn_rechazar('El nuevo vencimiento deja fuera del plazo un surtido ya hecho');
    END IF;
    RETURN NULL;
END $$;
CREATE TRIGGER tg_vencimiento AFTER UPDATE OF fecha_vencimiento ON receta FOR EACH ROW EXECUTE FUNCTION fn_receta_vencimiento();

-- ======================================== Laboratorio y gabinete
-- Sin discriminador, la estructura no garantiza que un estudio sea de un solo subtipo (exclusividad: un disparador en
-- cada subtipo) ni de alguno (totalidad: disparador diferido sobre los tres, que se revisa al cerrar la transacción;
-- en la carga masiva lo revisa en bloque fn_exigir_reglas).
CREATE FUNCTION fn_estudio_exclusivo() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF (TG_TABLE_NAME = 'estudio_laboratorio' AND EXISTS (SELECT 1 FROM estudio_gabinete WHERE estudio_id = NEW.estudio_id))
       OR (TG_TABLE_NAME = 'estudio_gabinete' AND EXISTS (SELECT 1 FROM estudio_laboratorio WHERE estudio_id = NEW.estudio_id)) THEN
        PERFORM fn_rechazar(format('El estudio %s ya es del otro subtipo: es de laboratorio o de gabinete, no de los dos', NEW.estudio_id));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_exclusivo BEFORE INSERT OR UPDATE ON estudio_laboratorio FOR EACH ROW EXECUTE FUNCTION fn_estudio_exclusivo();
CREATE TRIGGER tg_exclusivo BEFORE INSERT OR UPDATE ON estudio_gabinete FOR EACH ROW EXECUTE FUNCTION fn_estudio_exclusivo();

CREATE FUNCTION fn_estudio_total() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE id integer := CASE WHEN TG_OP = 'DELETE' THEN OLD.estudio_id ELSE NEW.estudio_id END;
BEGIN
    IF fn_en_carga() THEN
        RETURN NULL;
    END IF;
    IF EXISTS (SELECT 1 FROM estudio WHERE estudio_id = id)
       AND NOT EXISTS (SELECT 1 FROM estudio_laboratorio WHERE estudio_id = id UNION ALL
                       SELECT 1 FROM estudio_gabinete WHERE estudio_id = id) THEN
        PERFORM fn_rechazar(format('El estudio %s no es de laboratorio ni de gabinete', id));
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER tg_total AFTER INSERT OR UPDATE ON estudio DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION fn_estudio_total();
CREATE CONSTRAINT TRIGGER tg_total AFTER DELETE ON estudio_laboratorio DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION fn_estudio_total();
CREATE CONSTRAINT TRIGGER tg_total AFTER DELETE ON estudio_gabinete DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION fn_estudio_total();

-- Realizar un estudio admite la solicitud si aún no lo estaba
CREATE FUNCTION fn_detalle_solicitud_antes() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT fn_en_carga() AND NEW.fecha_hora_realizacion IS NOT NULL THEN
        UPDATE solicitud_estudio SET fecha_hora_admision = NEW.fecha_hora_realizacion
         WHERE solicitud_estudio_id = NEW.solicitud_estudio_id AND fecha_hora_admision IS NULL;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_automatico BEFORE INSERT OR UPDATE ON detalle_solicitud
    FOR EACH ROW EXECUTE FUNCTION fn_detalle_solicitud_antes();

-- La cita en que se realiza (cita_id) es de la misma persona que la que lo pidió, no anterior a la orden, y es una
-- cita de laboratorio o gabinete del tipo del estudio, o la misma cita que lo pidió (estudios en urgencias). Un estudio
-- realizado tiene cita (CHECK), en atención o atendida, no se realiza antes de su hora agendada y lo realiza personal
-- de la unidad de esa cita.
CREATE FUNCTION fn_detalle_solicitud_validar() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE categoria text; s record; r record;
BEGIN
    IF (SELECT puesto FROM empleado WHERE matricula = NEW.empleado_realiza_matricula) NOT IN ('laboratorista', 'tecnico_radiologo', 'quimico')
       OR (SELECT puesto FROM empleado WHERE matricula = NEW.empleado_libera_matricula) NOT IN ('laboratorista', 'tecnico_radiologo', 'quimico') THEN
        PERFORM fn_rechazar('Un estudio lo realizan y liberan laboratoristas, técnicos radiólogos o químicos');
    END IF;
    IF fn_unidad_empleado(NEW.empleado_realiza_matricula) <> fn_unidad_empleado(NEW.empleado_libera_matricula) THEN
        PERFORM fn_rechazar('Quien realiza y quien libera un estudio trabajan en la misma unidad');
    END IF;
    IF NEW.fecha_hora_realizacion < (SELECT fecha_hora_admision FROM solicitud_estudio
                                      WHERE solicitud_estudio_id = NEW.solicitud_estudio_id) THEN
        PERFORM fn_rechazar('El estudio se realizó antes de admitir la solicitud');
    END IF;
    IF NEW.fecha_hora_realizacion IS NOT NULL
       AND (SELECT fecha_hora_cancelacion FROM solicitud_estudio WHERE solicitud_estudio_id = NEW.solicitud_estudio_id) IS NOT NULL THEN
        PERFORM fn_rechazar('No se realiza un estudio de una solicitud cancelada');
    END IF;
    categoria := CASE WHEN EXISTS (SELECT 1 FROM estudio_gabinete g WHERE g.estudio_id = NEW.estudio_id) THEN 'gabinete' ELSE 'laboratorio' END;
    IF (categoria = 'gabinete' AND (NEW.fecha_hora_liberacion IS NULL) <> (NEW.interpretacion IS NULL))
       OR (categoria <> 'gabinete' AND (NEW.interpretacion IS NOT NULL OR NEW.archivo IS NOT NULL)) THEN
        PERFORM fn_rechazar('Un estudio de gabinete se libera con su interpretación; uno de laboratorio no la lleva');
    END IF;
    IF NEW.cita_id IS NOT NULL THEN
        SELECT x.cita_id, x.fecha_orden, c.derechohabiente_id INTO s
          FROM solicitud_estudio x JOIN cita c USING (cita_id) WHERE x.solicitud_estudio_id = NEW.solicitud_estudio_id;
        SELECT ct.*, CASE m.categoria WHEN 'urgencias' THEN 'urgencia' WHEN 'medicina_familiar' THEN 'medicina_familiar'
                                WHEN 'laboratorio' THEN 'estudio' WHEN 'gabinete' THEN 'estudio' ELSE 'especialidad' END AS tipo,
           a.unidad_medica_id
      INTO r
      FROM cita ct JOIN area_unidad a USING (area_unidad_id) JOIN area_medica m USING (area_medica_id)
     WHERE ct.cita_id = NEW.cita_id;
        -- otro paciente es otra persona (otra CURP): quien deja de ser beneficiario entre la orden y el estudio se
        -- realiza el estudio con su registro de asegurado
        IF (SELECT curp FROM derechohabiente WHERE derechohabiente_id = r.derechohabiente_id)
           <> (SELECT curp FROM derechohabiente WHERE derechohabiente_id = s.derechohabiente_id) THEN
            PERFORM fn_rechazar(format('La cita %s es de otro paciente que la solicitud %s', NEW.cita_id, NEW.solicitud_estudio_id));
        END IF;
        IF r.cita_id <> s.cita_id AND (SELECT m.categoria FROM area_unidad a JOIN area_medica m USING (area_medica_id)
                                        WHERE a.area_unidad_id = r.area_unidad_id) IS DISTINCT FROM categoria THEN
            PERFORM fn_rechazar(format('El estudio de %s se realiza en una cita de %s (o en la misma cita que lo pidió)',
                                       categoria, categoria));
        END IF;
        IF r.cita_id <> s.cita_id AND r.fecha_hora::date < s.fecha_orden THEN
            PERFORM fn_rechazar('La cita para realizar el estudio es anterior a la orden');
        END IF;
        IF NEW.fecha_hora_realizacion IS NOT NULL THEN
            IF r.estatus NOT IN ('en_atencion', 'atendida') THEN
                PERFORM fn_rechazar(format('El estudio se realiza en una cita en atención o atendida; la %s está %s',
                                           r.cita_id, r.estatus));
            END IF;
            IF NEW.fecha_hora_realizacion < r.fecha_hora THEN
                PERFORM fn_rechazar('El estudio se realizó antes de la hora de su cita');
            END IF;
            IF fn_unidad_empleado(NEW.empleado_realiza_matricula) <> r.unidad_medica_id THEN
                PERFORM fn_rechazar('Quien realiza el estudio trabaja en otra unidad que la de su cita');
            END IF;
            -- nivel de atención: el primer nivel no hace tomografía ni resonancia
            IF (SELECT t.nivel_atencion FROM unidad_medica u JOIN tipo_unidad_medica t ON t.clave = u.tipo_unidad_medica_clave
                 WHERE u.unidad_medica_id = r.unidad_medica_id)
               < (SELECT nivel_atencion_minimo FROM estudio WHERE estudio_id = NEW.estudio_id) THEN
                PERFORM fn_rechazar('La unidad de la cita no tiene el nivel de atención que pide el estudio');
            END IF;
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON detalle_solicitud FOR EACH ROW EXECUTE FUNCTION fn_detalle_solicitud_validar();

CREATE FUNCTION fn_resultado_validar() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM detalle_solicitud d JOIN detalle_estudio e ON e.estudio_id = d.estudio_id
                    WHERE d.detalle_solicitud_id = NEW.detalle_solicitud_id AND e.parametro_id = NEW.parametro_id) THEN
        PERFORM fn_rechazar('El parámetro del resultado no pertenece al estudio solicitado');
    END IF;
    IF NOT (SELECT fn_parametro_aplica(p.sexo, p.edad_min, p.edad_max, h.sexo, h.fecha_nacimiento, s.fecha_orden)
              FROM parametro p, detalle_solicitud d
              JOIN solicitud_estudio s ON s.solicitud_estudio_id = d.solicitud_estudio_id JOIN cita c ON c.cita_id = s.cita_id
              JOIN derechohabiente h USING (derechohabiente_id)
             WHERE p.parametro_id = NEW.parametro_id AND d.detalle_solicitud_id = NEW.detalle_solicitud_id) THEN
        PERFORM fn_rechazar('El rango del parámetro no corresponde al sexo o a la edad del paciente');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON resultado FOR EACH ROW EXECUTE FUNCTION fn_resultado_validar();

-- ======================================== Hospitalización
-- Ingreso por urgencias: si la urgencia sigue abierta, se cierra con destino hospitalización (y la cita queda atendida)
CREATE FUNCTION fn_ingreso_validar() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT fn_en_carga() AND NEW.via_procedencia = 'urgencias' THEN
        UPDATE cita SET destino_urgencias = 'hospitalizacion', fecha_hora_egreso_urgencias = NEW.fecha_hora_ingreso
         WHERE cita_id = NEW.cita_id AND fecha_hora_egreso_urgencias IS NULL;
    END IF;
    IF (NEW.via_procedencia = 'urgencias')
       <> EXISTS (SELECT 1 FROM cita c WHERE c.cita_id = NEW.cita_id AND c.destino_urgencias = 'hospitalizacion') THEN
        PERFORM fn_rechazar('Un ingreso por urgencias viene de una urgencia con destino hospitalización, y solo ese');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON ingreso FOR EACH ROW EXECUTE FUNCTION fn_ingreso_validar();

-- Diferido: se comprueba al COMMIT, así en una transacción se puede registrar el ingreso y su egreso en cualquier orden
CREATE FUNCTION fn_ingreso_unico_abierto() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE paciente integer;
BEGIN
    SELECT derechohabiente_id INTO paciente FROM cita WHERE cita_id = NEW.cita_id;
    IF (SELECT count(*) FROM cita c JOIN ingreso i USING (cita_id)              -- cualquiera de sus registros (CURP)
         WHERE c.derechohabiente_id IN (SELECT o.derechohabiente_id FROM derechohabiente o
                                         WHERE o.curp = (SELECT curp FROM derechohabiente WHERE derechohabiente_id = paciente))
           AND NOT EXISTS (SELECT 1 FROM egreso e WHERE e.ingreso_id = i.ingreso_id)) > 1 THEN
        PERFORM fn_rechazar(format('El derechohabiente %s ya tiene un ingreso sin egreso', paciente));
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER tg_unico_abierto AFTER INSERT OR UPDATE ON ingreso
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION fn_ingreso_unico_abierto();

-- Cambio de cama: la asignación nueva cierra la anterior a la misma hora
CREATE FUNCTION fn_asigna_automatico() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT fn_en_carga() THEN
        UPDATE asigna SET fecha_hora_fin = NEW.fecha_hora_inicio
         WHERE ingreso_id = NEW.ingreso_id AND fecha_hora_fin IS NULL AND fecha_hora_inicio < NEW.fecha_hora_inicio;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_automatico BEFORE INSERT ON asigna FOR EACH ROW EXECUTE FUNCTION fn_asigna_automatico();

CREATE FUNCTION fn_asigna_validar() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE k cama; i ingreso; salida timestamp;
BEGIN
    SELECT * INTO k FROM cama WHERE cama_id = NEW.cama_id;
    SELECT * INTO i FROM ingreso WHERE ingreso_id = NEW.ingreso_id;
    SELECT fecha_hora_egreso INTO salida FROM egreso WHERE ingreso_id = NEW.ingreso_id;
    IF NOT k.censable THEN
        PERFORM fn_rechazar(format('La cama %s no es censable: no se asigna a un internamiento', k.numero));
    END IF;
    IF NEW.fecha_hora_fin IS NULL AND k.estatus <> 'disponible' THEN
        PERFORM fn_rechazar(format('La cama %s está en %s', k.numero, k.estatus));
    END IF;
    IF (SELECT unidad_medica_id FROM area_unidad WHERE area_unidad_id = k.area_unidad_id)
       <> (SELECT a.unidad_medica_id FROM cita c JOIN area_unidad a USING (area_unidad_id) WHERE c.cita_id = i.cita_id) THEN
        PERFORM fn_rechazar('La cama es de otra unidad que la del ingreso');
    END IF;
    IF NEW.fecha_hora_inicio < i.fecha_hora_ingreso THEN
        PERFORM fn_rechazar('La cama se asignó antes del ingreso');
    END IF;
    IF salida IS NOT NULL AND (NEW.fecha_hora_fin IS NULL OR NEW.fecha_hora_fin > salida) THEN
        PERFORM fn_rechazar('La asignación de cama sigue después del egreso');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON asigna FOR EACH ROW EXECUTE FUNCTION fn_asigna_validar();

CREATE FUNCTION fn_medico_trata_validar() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE i ingreso; salida timestamp;
BEGIN
    SELECT * INTO i FROM ingreso WHERE ingreso_id = NEW.ingreso_id;
    SELECT fecha_hora_egreso INTO salida FROM egreso WHERE ingreso_id = NEW.ingreso_id;
    IF (SELECT puesto FROM empleado WHERE matricula = NEW.empleado_matricula) <> 'medico' THEN
        PERFORM fn_rechazar(format('El empleado %s no es médico', NEW.empleado_matricula));
    END IF;
    IF fn_unidad_empleado(NEW.empleado_matricula)
       <> (SELECT a.unidad_medica_id FROM cita c JOIN area_unidad a USING (area_unidad_id) WHERE c.cita_id = i.cita_id) THEN
        PERFORM fn_rechazar('El médico tratante es de otra unidad que la del ingreso');
    END IF;
    IF NEW.fecha_hora_inicio < i.fecha_hora_ingreso
       OR (salida IS NOT NULL AND (NEW.fecha_hora_fin IS NULL OR NEW.fecha_hora_fin > salida)) THEN
        PERFORM fn_rechazar('El médico tratante queda fuera del periodo de la estancia');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON medico_trata FOR EACH ROW EXECUTE FUNCTION fn_medico_trata_validar();

CREATE FUNCTION fn_egreso_validar() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE muerte date;
BEGIN
    IF NEW.fecha_hora_egreso < (SELECT fecha_hora_ingreso FROM ingreso WHERE ingreso_id = NEW.ingreso_id) THEN
        PERFORM fn_rechazar('El egreso es anterior al ingreso');
    END IF;
    SELECT d.fecha_defuncion INTO muerte
      FROM ingreso i JOIN cita c USING (cita_id) JOIN derechohabiente d USING (derechohabiente_id)
     WHERE i.ingreso_id = NEW.ingreso_id;
    IF NEW.tipo_egreso = 'defuncion' AND muerte <> NEW.fecha_hora_egreso::date THEN
        PERFORM fn_rechazar(format('La persona ya tiene registrada otra fecha de defunción (%s)', muerte));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON egreso FOR EACH ROW EXECUTE FUNCTION fn_egreso_validar();

-- Al egresar se liberan la cama y los médicos; si fue defunción, se registra en la persona
CREATE FUNCTION fn_egreso_automatico() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF fn_en_carga() THEN
        RETURN NULL;
    END IF;
    UPDATE asigna SET fecha_hora_fin = NEW.fecha_hora_egreso WHERE ingreso_id = NEW.ingreso_id AND fecha_hora_fin IS NULL;
    UPDATE medico_trata SET fecha_hora_fin = NEW.fecha_hora_egreso WHERE ingreso_id = NEW.ingreso_id AND fecha_hora_fin IS NULL;
    IF NEW.tipo_egreso = 'defuncion' THEN
        UPDATE derechohabiente SET fecha_defuncion = NEW.fecha_hora_egreso::date
         WHERE derechohabiente_id = (SELECT c.derechohabiente_id FROM ingreso i JOIN cita c USING (cita_id)
                                      WHERE i.ingreso_id = NEW.ingreso_id)
           AND fecha_defuncion IS NULL;
    END IF;
    RETURN NULL;
END $$;
CREATE TRIGGER tg_automatico AFTER INSERT ON egreso FOR EACH ROW EXECUTE FUNCTION fn_egreso_automatico();

-- ======================================== Incapacidades
CREATE FUNCTION fn_incapacidad_validar() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE paciente integer; muerte date; fin date := NEW.fecha_inicio + NEW.dias_autorizados - 1;
        propia integer;     -- ID con el que ya está guardada la fila que se actualiza (nulo al insertar)
BEGIN
    IF TG_OP = 'UPDATE' THEN propia := OLD.incapacidad_id; END IF;
    SELECT c.derechohabiente_id, d.fecha_defuncion INTO paciente, muerte
      FROM cita c JOIN derechohabiente d USING (derechohabiente_id) WHERE c.cita_id = NEW.cita_id;
    IF NOT EXISTS (SELECT 1 FROM afiliacion a JOIN modalidad m ON m.clave = a.modalidad_clave
                    WHERE a.derechohabiente_id = paciente AND m.clave NOT IN ('PE', '40', '32', '33') AND a.fecha_alta <= NEW.fecha_inicio
                      AND (a.fecha_baja IS NULL OR a.fecha_baja > NEW.fecha_inicio)
                      AND (a.fecha_fin_vigencia IS NULL OR a.fecha_fin_vigencia >= NEW.fecha_inicio)) THEN
        PERFORM fn_rechazar('Solo un asegurado con empleo vigente al iniciar recibe incapacidad (ni pensionados, ni 40, ni 32 ni 33: sin subsidio, D4)');
    END IF;
    IF NEW.fecha_inicio > muerte THEN
        PERFORM fn_rechazar('La incapacidad empieza después de la defunción');
    END IF;
    IF NEW.ramo_seguro = 'MAT' AND (SELECT sexo FROM derechohabiente WHERE derechohabiente_id = paciente) <> 'M' THEN
        PERFORM fn_rechazar('La incapacidad por maternidad es solo para mujeres');
    END IF;
    IF EXISTS (SELECT 1 FROM incapacidad i JOIN cita c USING (cita_id) JOIN derechohabiente o USING (derechohabiente_id)
                WHERE o.curp = (SELECT curp FROM derechohabiente WHERE derechohabiente_id = paciente)
                  AND i.incapacidad_id IS DISTINCT FROM propia
                  AND i.fecha_inicio <= fin AND NEW.fecha_inicio <= i.fecha_fin) THEN
        PERFORM fn_rechazar('La incapacidad se traslapa con otra de la misma persona');
    END IF;
    IF NEW.tipo = 'SUB' AND NOT EXISTS (SELECT 1 FROM incapacidad i JOIN cita c USING (cita_id)
                                         WHERE c.derechohabiente_id = paciente AND i.ramo_seguro = NEW.ramo_seguro
                                           AND i.fecha_fin = NEW.fecha_inicio - 1 AND i.incapacidad_id IS DISTINCT FROM propia) THEN
        PERFORM fn_rechazar('Una subsecuente empieza al día siguiente de que termina otra incapacidad de su ramo');
    END IF;
    IF NEW.tipo = 'REC' AND NOT EXISTS (SELECT 1 FROM incapacidad i JOIN cita c USING (cita_id)
                                         WHERE c.derechohabiente_id = paciente AND i.ramo_seguro = NEW.ramo_seguro
                                           AND i.fecha_fin < NEW.fecha_inicio AND i.incapacidad_id IS DISTINCT FROM propia) THEN
        PERFORM fn_rechazar('Una recaída necesita una incapacidad anterior de su ramo');
    END IF;
    IF EXISTS (SELECT 1 FROM incapacidad i WHERE i.cita_id = NEW.cita_id AND i.incapacidad_id IS DISTINCT FROM propia)
       AND NOT EXISTS (SELECT 1 FROM ingreso h WHERE h.cita_id = NEW.cita_id) THEN
        PERFORM fn_rechazar('Una cita sin hospitalización expide una sola incapacidad');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_validar BEFORE INSERT OR UPDATE ON incapacidad FOR EACH ROW EXECUTE FUNCTION fn_incapacidad_validar();
