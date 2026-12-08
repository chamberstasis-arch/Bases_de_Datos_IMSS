-- Reglas de la página «Constraints y checks» que necesitan disparadores.
-- Las reglas de participación total son disparadores DIFERIDOS: se comprueban al hacer COMMIT.
-- Limitación: se validan al escribir en la tabla que dispara; modificar después el registro
-- referido (por ejemplo, el puesto de un médico) no vuelve a validar.

CREATE FUNCTION public.fn_rechazar(mensaje text) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '%', mensaje USING ERRCODE = 'check_violation';
END $$;

CREATE FUNCTION personal.fn_es_medico(id integer) RETURNS boolean LANGUAGE sql STABLE AS $$
    SELECT EXISTS (SELECT 1 FROM personal.empleado WHERE empleado_id = id AND puesto = 'medico')
$$;

-- ---------------------------------------------------------------- Organización
CREATE FUNCTION organizacion.fn_organo_disjunto() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_TABLE_NAME = 'ooad' AND EXISTS (SELECT 1 FROM organizacion.umae WHERE organo_id = NEW.organo_id)
       OR TG_TABLE_NAME = 'umae' AND EXISTS (SELECT 1 FROM organizacion.ooad WHERE organo_id = NEW.organo_id) THEN
        PERFORM public.fn_rechazar(format('El órgano %s no puede ser OOAD y UMAE a la vez', NEW.organo_id));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_disjunto BEFORE INSERT OR UPDATE ON organizacion.ooad
    FOR EACH ROW EXECUTE FUNCTION organizacion.fn_organo_disjunto();
CREATE TRIGGER tg_disjunto BEFORE INSERT OR UPDATE ON organizacion.umae
    FOR EACH ROW EXECUTE FUNCTION organizacion.fn_organo_disjunto();

-- ---------------------------------------------------------------- Derechohabiencia
-- Quien no está identificado (registro provisional de urgencias) no tiene que ser asegurado ni beneficiario
CREATE FUNCTION derechohabiencia.fn_con_subtipo() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM derechohabiencia.derechohabiente WHERE derechohabiente_id = NEW.derechohabiente_id AND identificado)
       AND NOT EXISTS (SELECT 1 FROM derechohabiencia.asegurado WHERE derechohabiente_id = NEW.derechohabiente_id)
       AND NOT EXISTS (SELECT 1 FROM derechohabiencia.beneficiario WHERE derechohabiente_id = NEW.derechohabiente_id) THEN
        PERFORM public.fn_rechazar(format('El derechohabiente %s debe ser asegurado o beneficiario', NEW.derechohabiente_id));
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER tg_total AFTER INSERT ON derechohabiencia.derechohabiente
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION derechohabiencia.fn_con_subtipo();

CREATE FUNCTION derechohabiencia.fn_modalidad_permite() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE vigentes integer; permiten integer;
BEGIN
    SELECT count(*), count(*) FILTER (WHERE m.permite_beneficiarios) INTO vigentes, permiten
      FROM afiliacion.afiliacion a JOIN afiliacion.modalidad m USING (modalidad_id)
     WHERE a.asegurado_id = NEW.asegurado_id AND a.fecha_baja IS NULL;
    IF vigentes > 0 AND permiten = 0 AND NEW.fecha_fin_vigencia IS NULL THEN
        PERFORM public.fn_rechazar(format('La modalidad del asegurado %s no permite beneficiarios', NEW.asegurado_id));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_modalidad BEFORE INSERT OR UPDATE ON derechohabiencia.registro_beneficiario
    FOR EACH ROW EXECUTE FUNCTION derechohabiencia.fn_modalidad_permite();

-- ---------------------------------------------------------------- Consulta y urgencias
CREATE FUNCTION consulta.fn_cita() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.empleado_id IS NOT NULL AND NOT personal.fn_es_medico(NEW.empleado_id) THEN
        PERFORM public.fn_rechazar('La cita solo la atiende un médico');
    END IF;
    IF NEW.consultorio_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM organizacion.consultorio
            WHERE consultorio_id = NEW.consultorio_id AND area_unidad_id = NEW.area_unidad_id) THEN
        PERFORM public.fn_rechazar('El consultorio no pertenece al área de la cita');
    END IF;
    IF NEW.tipo <> 'urgencia' AND EXISTS (SELECT 1 FROM consulta.urgencia WHERE cita_id = NEW.cita_id) THEN
        PERFORM public.fn_rechazar('La cita tiene una urgencia registrada; no puede cambiar de tipo');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_valida BEFORE INSERT OR UPDATE ON consulta.cita
    FOR EACH ROW EXECUTE FUNCTION consulta.fn_cita();

CREATE FUNCTION consulta.fn_urgencia() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE c consulta.cita;
BEGIN
    SELECT * INTO c FROM consulta.cita WHERE cita_id = NEW.cita_id;
    IF c.tipo <> 'urgencia' THEN
        PERFORM public.fn_rechazar(format('La cita %s no es de tipo urgencia', NEW.cita_id));
    END IF;
    IF NEW.fecha_hora_egreso < c.fecha_hora THEN
        PERFORM public.fn_rechazar('El egreso de urgencias es anterior a la cita');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_valida BEFORE INSERT OR UPDATE ON consulta.urgencia
    FOR EACH ROW EXECUTE FUNCTION consulta.fn_urgencia();

-- ---------------------------------------------------------------- Farmacia
CREATE FUNCTION farmacia.fn_surte_lo_que_almacena() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE r integer := NEW.receta_id;
BEGIN
    IF EXISTS (SELECT 1 FROM farmacia.receta x JOIN farmacia.detalle_receta d USING (receta_id)
                WHERE x.receta_id = r AND x.farmacia_id IS NOT NULL
                  AND NOT EXISTS (SELECT 1 FROM farmacia.almacena a
                                   WHERE a.farmacia_id = x.farmacia_id AND a.medicamento_id = d.medicamento_id)) THEN
        PERFORM public.fn_rechazar(format('La farmacia no almacena todos los medicamentos de la receta %s', r));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_almacena AFTER INSERT OR UPDATE ON farmacia.receta
    FOR EACH ROW EXECUTE FUNCTION farmacia.fn_surte_lo_que_almacena();
CREATE TRIGGER tg_almacena AFTER INSERT OR UPDATE ON farmacia.detalle_receta
    FOR EACH ROW EXECUTE FUNCTION farmacia.fn_surte_lo_que_almacena();

-- ---------------------------------------------------------------- Laboratorio y gabinete
CREATE FUNCTION laboratorio.fn_estudio_area() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF (SELECT categoria FROM organizacion.area_medica WHERE area_medica_id = NEW.area_medica_id) <> NEW.tipo THEN
        PERFORM public.fn_rechazar(format('El tipo del estudio %s no coincide con la categoría de su área', NEW.nombre));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_area BEFORE INSERT OR UPDATE ON laboratorio.estudio
    FOR EACH ROW EXECUTE FUNCTION laboratorio.fn_estudio_area();

CREATE FUNCTION laboratorio.fn_solicitud_area() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF (SELECT m.categoria FROM organizacion.area_unidad a JOIN organizacion.area_medica m USING (area_medica_id)
         WHERE a.area_unidad_id = NEW.area_unidad_id) <> NEW.tipo_solicitud THEN
        PERFORM public.fn_rechazar('El área que recibe no es de la categoría de la solicitud');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_area BEFORE INSERT OR UPDATE ON laboratorio.solicitud_estudio
    FOR EACH ROW EXECUTE FUNCTION laboratorio.fn_solicitud_area();

CREATE FUNCTION laboratorio.fn_detalle_solicitud() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE e laboratorio.estudio; tipo_s text; destino organizacion.area_unidad; unidad_recibe integer;
BEGIN
    SELECT * INTO e FROM laboratorio.estudio WHERE estudio_id = NEW.estudio_id;
    SELECT s.tipo_solicitud, a.unidad_medica_id INTO tipo_s, unidad_recibe
      FROM laboratorio.solicitud_estudio s JOIN organizacion.area_unidad a USING (area_unidad_id)
     WHERE s.solicitud_estudio_id = NEW.solicitud_estudio_id;
    SELECT * INTO destino FROM organizacion.area_unidad WHERE area_unidad_id = NEW.area_unidad_id;
    IF e.tipo <> tipo_s THEN
        PERFORM public.fn_rechazar('El tipo del estudio no coincide con el de la solicitud');
    END IF;
    IF destino.area_medica_id <> e.area_medica_id THEN
        PERFORM public.fn_rechazar('El área que procesa no realiza ese estudio');
    END IF;
    IF destino.unidad_medica_id <> unidad_recibe THEN
        PERFORM public.fn_rechazar('El área que procesa debe ser de la unidad que recibió la solicitud');
    END IF;
    IF NEW.empleado_libera_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM personal.empleado
            WHERE empleado_id = NEW.empleado_libera_id AND puesto IN ('laboratorista', 'tecnico_radiologo', 'quimico')) THEN
        PERFORM public.fn_rechazar('Libera un laboratorista, técnico radiólogo o químico');
    END IF;
    IF NEW.empleado_realiza_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM personal.empleado
            WHERE empleado_id = NEW.empleado_realiza_id AND puesto IN ('laboratorista', 'tecnico_radiologo', 'quimico')) THEN
        PERFORM public.fn_rechazar('Realiza el estudio un laboratorista, técnico radiólogo o químico');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_valida BEFORE INSERT OR UPDATE ON laboratorio.detalle_solicitud
    FOR EACH ROW EXECUTE FUNCTION laboratorio.fn_detalle_solicitud();

CREATE FUNCTION laboratorio.fn_detalle_subtipo() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE esperado text := CASE TG_TABLE_NAME WHEN 'detalle_laboratorio' THEN 'laboratorio' ELSE 'gabinete' END;
BEGIN
    IF (SELECT e.tipo FROM laboratorio.detalle_solicitud d JOIN laboratorio.estudio e USING (estudio_id)
         WHERE d.detalle_solicitud_id = NEW.detalle_solicitud_id) <> esperado THEN
        PERFORM public.fn_rechazar(format('El detalle %s no corresponde a un estudio de %s', NEW.detalle_solicitud_id, esperado));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_subtipo BEFORE INSERT OR UPDATE ON laboratorio.detalle_laboratorio
    FOR EACH ROW EXECUTE FUNCTION laboratorio.fn_detalle_subtipo();
CREATE TRIGGER tg_subtipo BEFORE INSERT OR UPDATE ON laboratorio.detalle_gabinete
    FOR EACH ROW EXECUTE FUNCTION laboratorio.fn_detalle_subtipo();

CREATE FUNCTION laboratorio.fn_detalle_total() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM laboratorio.detalle_solicitud WHERE detalle_solicitud_id = NEW.detalle_solicitud_id)
       AND NOT EXISTS (SELECT 1 FROM laboratorio.detalle_laboratorio WHERE detalle_solicitud_id = NEW.detalle_solicitud_id)
       AND NOT EXISTS (SELECT 1 FROM laboratorio.detalle_gabinete WHERE detalle_solicitud_id = NEW.detalle_solicitud_id) THEN
        PERFORM public.fn_rechazar(format('El detalle %s no tiene subtipo', NEW.detalle_solicitud_id));
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER tg_total AFTER INSERT ON laboratorio.detalle_solicitud
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION laboratorio.fn_detalle_total();

CREATE FUNCTION laboratorio.fn_resultado_estudio() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF (SELECT estudio_id FROM laboratorio.detalle_solicitud WHERE detalle_solicitud_id = NEW.detalle_solicitud_id)
       <> (SELECT estudio_id FROM laboratorio.detalle_estudio WHERE detalle_estudio_id = NEW.detalle_estudio_id) THEN
        PERFORM public.fn_rechazar('El parámetro del resultado no pertenece al estudio solicitado');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_estudio BEFORE INSERT OR UPDATE ON laboratorio.resultado
    FOR EACH ROW EXECUTE FUNCTION laboratorio.fn_resultado_estudio();

-- ---------------------------------------------------------------- Hospitalización
CREATE FUNCTION hospitalizacion.fn_ingreso_total() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE paciente integer;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM hospitalizacion.ingreso WHERE ingreso_id = NEW.ingreso_id) THEN
        RETURN NULL;
    END IF;
    SELECT derechohabiente_id INTO paciente FROM consulta.cita WHERE cita_id = NEW.cita_id;
    IF (SELECT count(*) FROM consulta.cita c JOIN hospitalizacion.ingreso i USING (cita_id)
         WHERE c.derechohabiente_id = paciente
           AND NOT EXISTS (SELECT 1 FROM hospitalizacion.egreso e WHERE e.ingreso_id = i.ingreso_id)) > 1 THEN
        PERFORM public.fn_rechazar(format('El derechohabiente %s ya tiene un ingreso sin egreso', paciente));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM hospitalizacion.asigna WHERE ingreso_id = NEW.ingreso_id) THEN
        PERFORM public.fn_rechazar(format('El ingreso %s no tiene cama asignada', NEW.ingreso_id));
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER tg_total AFTER INSERT OR UPDATE ON hospitalizacion.ingreso
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION hospitalizacion.fn_ingreso_total();

CREATE FUNCTION hospitalizacion.fn_egreso_fecha() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.fecha_hora < (SELECT fecha_hora_ingreso FROM hospitalizacion.ingreso WHERE ingreso_id = NEW.ingreso_id) THEN
        PERFORM public.fn_rechazar('El egreso es anterior al ingreso');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_fecha BEFORE INSERT OR UPDATE ON hospitalizacion.egreso
    FOR EACH ROW EXECUTE FUNCTION hospitalizacion.fn_egreso_fecha();

CREATE FUNCTION hospitalizacion.fn_cama_area() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT (SELECT m.admite_camas FROM organizacion.area_unidad a JOIN organizacion.area_medica m USING (area_medica_id)
             WHERE a.area_unidad_id = NEW.area_unidad_id) THEN
        PERFORM public.fn_rechazar(format('El área %s no admite camas', NEW.area_unidad_id));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_area BEFORE INSERT OR UPDATE ON hospitalizacion.cama
    FOR EACH ROW EXECUTE FUNCTION hospitalizacion.fn_cama_area();

CREATE FUNCTION hospitalizacion.fn_asigna_censable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT (SELECT censable FROM hospitalizacion.cama WHERE cama_id = NEW.cama_id) THEN
        PERFORM public.fn_rechazar(format('La cama %s no es censable', NEW.cama_id));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_censable BEFORE INSERT OR UPDATE ON hospitalizacion.asigna
    FOR EACH ROW EXECUTE FUNCTION hospitalizacion.fn_asigna_censable();

CREATE FUNCTION hospitalizacion.fn_trata_medico() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT personal.fn_es_medico(NEW.empleado_id) THEN
        PERFORM public.fn_rechazar('Solo un médico puede tratar un ingreso');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_medico BEFORE INSERT OR UPDATE ON hospitalizacion.medico_trata
    FOR EACH ROW EXECUTE FUNCTION hospitalizacion.fn_trata_medico();

-- ---------------------------------------------------------------- Expediente clínico
CREATE FUNCTION expediente.fn_nota_medico() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT personal.fn_es_medico(NEW.empleado_id) THEN
        PERFORM public.fn_rechazar('La nota médica la redacta un médico');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_medico BEFORE INSERT OR UPDATE ON expediente.nota_medica
    FOR EACH ROW EXECUTE FUNCTION expediente.fn_nota_medico();

CREATE FUNCTION expediente.fn_nota_subtipo() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE esperado text; ctx text; paciente integer; otra boolean;
BEGIN
    IF TG_TABLE_NAME = 'nota_consulta' THEN
        esperado := 'consulta';
        otra := EXISTS (SELECT 1 FROM expediente.nota_urgencia WHERE nota_medica_id = NEW.nota_medica_id);
    ELSE
        esperado := 'urgencias';
        otra := EXISTS (SELECT 1 FROM expediente.nota_consulta WHERE nota_medica_id = NEW.nota_medica_id);
    END IF;
    SELECT t.contexto, e.derechohabiente_id INTO ctx, paciente
      FROM expediente.nota_medica n JOIN expediente.tipo_nota t USING (tipo_nota_id)
      JOIN expediente.expediente e USING (expediente_id)
     WHERE n.nota_medica_id = NEW.nota_medica_id;
    IF otra THEN
        PERFORM public.fn_rechazar(format('La nota %s ya tiene otro subtipo', NEW.nota_medica_id));
    END IF;
    IF ctx <> esperado THEN
        PERFORM public.fn_rechazar(format('El tipo de nota es de contexto %s', ctx));
    END IF;
    IF (SELECT derechohabiente_id FROM consulta.cita WHERE cita_id = NEW.cita_id) <> paciente THEN
        PERFORM public.fn_rechazar('El expediente de la nota no es del paciente de la cita');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_subtipo BEFORE INSERT OR UPDATE ON expediente.nota_consulta
    FOR EACH ROW EXECUTE FUNCTION expediente.fn_nota_subtipo();
CREATE TRIGGER tg_subtipo BEFORE INSERT OR UPDATE ON expediente.nota_urgencia
    FOR EACH ROW EXECUTE FUNCTION expediente.fn_nota_subtipo();

CREATE FUNCTION expediente.fn_nota_total() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM expediente.nota_medica WHERE nota_medica_id = NEW.nota_medica_id)
       AND NOT EXISTS (SELECT 1 FROM expediente.nota_consulta WHERE nota_medica_id = NEW.nota_medica_id)
       AND NOT EXISTS (SELECT 1 FROM expediente.nota_urgencia WHERE nota_medica_id = NEW.nota_medica_id) THEN
        PERFORM public.fn_rechazar(format('La nota %s no es de consulta ni de urgencias', NEW.nota_medica_id));
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER tg_total AFTER INSERT ON expediente.nota_medica
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION expediente.fn_nota_total();

-- ---------------------------------------------------------------- Incapacidades
CREATE FUNCTION incapacidad.fn_incapacidad() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM consulta.cita c JOIN derechohabiencia.asegurado a USING (derechohabiente_id)
                    WHERE c.cita_id = NEW.cita_id) THEN
        PERFORM public.fn_rechazar('Solo se expide incapacidad a un asegurado');
    END IF;
    IF NEW.empleado_autoriza_id IS NOT NULL AND NOT personal.fn_es_medico(NEW.empleado_autoriza_id) THEN
        PERFORM public.fn_rechazar('La incapacidad la autoriza un médico');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_valida BEFORE INSERT OR UPDATE ON incapacidad.incapacidad
    FOR EACH ROW EXECUTE FUNCTION incapacidad.fn_incapacidad();

CREATE FUNCTION incapacidad.fn_cubre_empleo() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE paciente integer; inicio date; a afiliacion.afiliacion;
BEGIN
    SELECT c.derechohabiente_id, i.fecha_inicio INTO paciente, inicio
      FROM incapacidad.incapacidad i JOIN consulta.cita c USING (cita_id) WHERE i.incapacidad_id = NEW.incapacidad_id;
    SELECT * INTO a FROM afiliacion.afiliacion WHERE afiliacion_id = NEW.afiliacion_id;
    IF a.asegurado_id <> paciente THEN
        PERFORM public.fn_rechazar('La afiliación no es del asegurado incapacitado');
    END IF;
    IF inicio < a.fecha_inicio_vigencia OR inicio > a.fecha_baja OR inicio > a.fecha_fin_vigencia THEN
        PERFORM public.fn_rechazar('La afiliación no está vigente al iniciar la incapacidad');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER tg_propia BEFORE INSERT OR UPDATE ON incapacidad.cubre_empleo
    FOR EACH ROW EXECUTE FUNCTION incapacidad.fn_cubre_empleo();

CREATE FUNCTION incapacidad.fn_incapacidad_total() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM incapacidad.incapacidad WHERE incapacidad_id = NEW.incapacidad_id)
       AND NOT EXISTS (SELECT 1 FROM incapacidad.cubre_empleo WHERE incapacidad_id = NEW.incapacidad_id) THEN
        PERFORM public.fn_rechazar(format('La incapacidad %s no cubre ningún empleo', NEW.incapacidad_id));
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER tg_total AFTER INSERT ON incapacidad.incapacidad
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION incapacidad.fn_incapacidad_total();
