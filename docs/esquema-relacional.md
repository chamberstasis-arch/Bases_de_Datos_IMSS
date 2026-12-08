# Esquema relacional (generado desde la base instalada)

Notación: **PK** subrayada como `PK`, `FK→tabla`, `?` admite nulo.

## Organización y unidades médicas — `organizacion`

- **organo_desconcentrado** [ENTIDAD] (organo_id `PK`, nombre)
- **ooad** [SUBTIPO] (organo_id `PK` `FK→organizacion.organo_desconcentrado`, nombre, nombre_director ?, estado_ubicacion, telefono ?)
- **umae** [SUBTIPO] (organo_id `PK` `FK→organizacion.organo_desconcentrado`, nombre, director ?, telefono ?, especialidad_principal ?, calle, numero, colonia, codigo_postal, ciudad ?, municipio, estado)
- **subdelegacion** [ENTIDAD] (subdelegacion_id `PK`, ooad_id `FK→organizacion.ooad`, nombre, municipio, telefono ?)
- **tipo_unidad_medica** [ENTIDAD] (tipo_unidad_medica_id `PK`, clave, nombre, nivel_atencion)
- **unidad_medica** [ENTIDAD] (unidad_medica_id `PK`, tipo_unidad_medica_id `FK→organizacion.tipo_unidad_medica`, organo_id `FK→organizacion.organo_desconcentrado`, numero_unidad, nombre, hora_apertura ?, hora_cierre ?, calle, numero, colonia, codigo_postal, ciudad ?, municipio, estado, telefono ?)
- **area_medica** [ENTIDAD] (area_medica_id `PK`, nombre, descripcion ?, categoria, admite_camas)
- **area_unidad** [ASOCIATIVA] (area_unidad_id `PK`, unidad_medica_id `FK→organizacion.unidad_medica`, area_medica_id `FK→organizacion.area_medica`, piso_ala ?, estatus)
- **consultorio** [ENTIDAD] (consultorio_id `PK`, area_unidad_id `FK→organizacion.area_unidad`, numero)

## Laboratorio y gabinete — `laboratorio`

- **solicitud_estudio** [ENTIDAD] (solicitud_estudio_id `PK`, cita_id `FK→consulta.cita`, area_unidad_id `FK→organizacion.area_unidad`, empleado_captura_id `FK→personal.empleado` ?, folio_solicitud, fecha_orden, tipo_solicitud, diagnostico_presuntivo, complemento_diagnostico ?, fecha_hora_admision ?, estado)
- **detalle_solicitud** [ASOCIATIVA] (detalle_solicitud_id `PK`, solicitud_estudio_id `FK→laboratorio.solicitud_estudio`, estudio_id `FK→laboratorio.estudio`, area_unidad_id `FK→organizacion.area_unidad`, empleado_libera_id `FK→personal.empleado` ?, empleado_realiza_id `FK→personal.empleado` ?, metodo ?, fecha_hora_realizacion ?, fecha_hora_validacion ?, fecha_hora_entrega ?)
- **detalle_laboratorio** [SUBTIPO] (detalle_solicitud_id `PK` `FK→laboratorio.detalle_solicitud`)
- **detalle_gabinete** [SUBTIPO] (detalle_solicitud_id `PK` `FK→laboratorio.detalle_solicitud`, interpretacion ?, archivo ?)
- **resultado** [ASOCIATIVA] (resultado_id `PK`, detalle_solicitud_id `FK→laboratorio.detalle_laboratorio`, detalle_estudio_id `FK→laboratorio.detalle_estudio`, valor_numerico ?, valor_texto ?)
- **estudio** [ENTIDAD] (estudio_id `PK`, area_medica_id `FK→organizacion.area_medica`, nombre, tipo, indicaciones ?)
- **detalle_estudio** [ASOCIATIVA] (detalle_estudio_id `PK`, estudio_id `FK→laboratorio.estudio`, parametro_id `FK→laboratorio.parametro`, bloque_id `FK→laboratorio.bloque` ?)
- **parametro** [ENTIDAD] (parametro_id `PK`, nombre, unidad_medida ?, sexo, edad_min, edad_max ?, valor_ref_min ?, valor_ref_max ?, valor_ref_texto ?)
- **bloque** [ENTIDAD] (bloque_id `PK`, nombre)

## Afiliación — `afiliacion`

- **patron** [ENTIDAD] (patron_id `PK`, rfc, razon_social, calle, numero, colonia, codigo_postal, ciudad ?, municipio, estado, telefono ?, correo_electronico ?)
- **registro_patronal** [ENTIDAD] (registro_patronal_id `PK`, patron_id `FK→afiliacion.patron`, subdelegacion_id `FK→organizacion.subdelegacion`, numero_registro, clase, fraccion, prima, estado)
- **modalidad** [ENTIDAD] (modalidad_id `PK`, clave, regimen, descripcion ?, permite_beneficiarios)
- **afiliacion** [ASOCIATIVA] (afiliacion_id `PK`, asegurado_id `FK→derechohabiencia.asegurado`, registro_patronal_id `FK→afiliacion.registro_patronal`, modalidad_id `FK→afiliacion.modalidad`, puesto_trabajo ?, fecha_inicio_vigencia, fecha_fin_vigencia ?, fecha_baja ?)

## Derechohabiencia — `derechohabiencia`

- **derechohabiente** [ENTIDAD] (derechohabiente_id `PK`, identificado, curp ?, nombres ?, primer_apellido ?, segundo_apellido ?, sexo, fecha_nacimiento ?, lugar_nacimiento ?, estatus, calle ?, numero_exterior ?, numero_interior ?, colonia ?, codigo_postal ?, ciudad ?, municipio ?, estado ?, telefono ?, correo_electronico ?, senas_particulares ?)
- **asegurado** [SUBTIPO] (derechohabiente_id `PK` `FK→derechohabiencia.derechohabiente`, nss)
- **beneficiario** [SUBTIPO] (derechohabiente_id `PK` `FK→derechohabiencia.derechohabiente`)
- **registro_beneficiario** [ASOCIATIVA] (registro_beneficiario_id `PK`, asegurado_id `FK→derechohabiencia.asegurado`, beneficiario_id `FK→derechohabiencia.beneficiario`, parentesco, fecha_alta, fecha_fin_vigencia ?)
- **adscripcion** [ASOCIATIVA] (adscripcion_id `PK`, derechohabiente_id `FK→derechohabiencia.derechohabiente`, consultorio_id `FK→organizacion.consultorio`, turno, fecha_inicio, fecha_fin ?)

## Consulta y urgencias — `consulta`

- **cita** [ENTIDAD] (cita_id `PK`, derechohabiente_id `FK→derechohabiencia.derechohabiente`, area_unidad_id `FK→organizacion.area_unidad`, consultorio_id `FK→organizacion.consultorio` ?, empleado_id `FK→personal.empleado` ?, cita_origen_id `FK→consulta.cita` ?, fecha_hora, tipo, motivo ?, estado)
- **urgencia** [SUBTIPO] (cita_id `PK` `FK→consulta.cita`, fecha_hora_egreso ?, destino ?)
- **triage** [ENTIDAD] (triage_id `PK`, cita_id `FK→consulta.urgencia`, fecha_hora_inicio, fecha_hora_fin ?, motivo_atencion, color, apertura_ocular ?, respuesta_verbal ?, respuesta_motora ?, peso ?, talla ?, presion_arterial ?, temperatura ?, frecuencia_cardiaca ?, glucosa ?, saturacion_oxigeno ?)

## Farmacia — `farmacia`

- **farmacia** [ENTIDAD] (farmacia_id `PK`, unidad_medica_id `FK→organizacion.unidad_medica` ?, nombre, horario ?)
- **almacena** [PUENTE] (farmacia_id `PK` `FK→farmacia.farmacia`, medicamento_id `PK` `FK→farmacia.medicamento`)
- **medicamento** [ENTIDAD] (medicamento_id `PK`, nombre, presentacion, via_administracion)
- **receta** [ENTIDAD] (receta_id `PK`, cita_id `FK→consulta.cita`, farmacia_id `FK→farmacia.farmacia` ?, folio, fecha_expedicion, horas_limite, fecha_hora_limite ?, fecha_surtido ?)
- **detalle_receta** [ASOCIATIVA] (detalle_receta_id `PK`, receta_id `FK→farmacia.receta`, medicamento_id `FK→farmacia.medicamento`, dosis, frecuencia, duracion_dias, cantidad, cantidad_surtida)

## Personal — `personal`

- **especialidad** [ENTIDAD] (especialidad_id `PK`, nombre)
- **empleado** [ENTIDAD] (empleado_id `PK`, area_unidad_id `FK→organizacion.area_unidad` ?, especialidad_id `FK→personal.especialidad` ?, consultorio_id `FK→organizacion.consultorio` ?, turno ?, matricula, curp, nombres, primer_apellido, segundo_apellido ?, puesto, tipo_contrato, cedula_profesional ?, cedula_especialidad ?, telefono ?, correo_electronico ?)

## Expediente clínico — `expediente`

- **expediente** [ENTIDAD] (expediente_id `PK`, derechohabiente_id `FK→derechohabiencia.derechohabiente`, fecha_apertura, tipo_sangre ?)
- **alergia_expediente** [MULTIVALUADO] (expediente_id `PK` `FK→expediente.expediente`, alergia `PK`)
- **padecimiento_expediente** [MULTIVALUADO] (expediente_id `PK` `FK→expediente.expediente`, padecimiento `PK`)
- **nota_medica** [ENTIDAD] (nota_medica_id `PK`, expediente_id `FK→expediente.expediente`, tipo_nota_id `FK→expediente.tipo_nota`, empleado_id `FK→personal.empleado`, fecha_hora, sintomas ?, diagnostico, pronostico ?, recomendaciones ?)
- **tipo_nota** [ENTIDAD] (tipo_nota_id `PK`, nombre, contexto)
- **nota_consulta** [SUBTIPO] (nota_medica_id `PK` `FK→expediente.nota_medica`, cita_id `FK→consulta.cita`, peso ?, talla ?, presion_arterial ?, temperatura ?, frecuencia_cardiaca ?, glucosa ?, saturacion_oxigeno ?, imc ?)
- **nota_urgencia** [SUBTIPO] (nota_medica_id `PK` `FK→expediente.nota_medica`, cita_id `FK→consulta.urgencia`)

## Hospitalización — `hospitalizacion`

- **ingreso** [ENTIDAD] (ingreso_id `PK`, cita_id `FK→consulta.cita`, fecha_hora_ingreso, via_procedencia, motivo_ingreso, diagnostico_ingreso)
- **egreso** [ENTIDAD] (egreso_id `PK`, ingreso_id `FK→hospitalizacion.ingreso`, fecha_hora, tipo_egreso, diagnostico_egreso, condicion_clinica, indicaciones ?, persona_recibe ?)
- **asigna** [ASOCIATIVA] (asigna_id `PK`, ingreso_id `FK→hospitalizacion.ingreso`, cama_id `FK→hospitalizacion.cama`, fecha_hora_inicio, fecha_hora_fin ?, motivo_cambio ?)
- **medico_trata** [ASOCIATIVA] (medico_trata_id `PK`, ingreso_id `FK→hospitalizacion.ingreso`, empleado_id `FK→personal.empleado`, rol, fecha_hora_inicio, fecha_hora_fin ?)
- **cama** [ENTIDAD] (cama_id `PK`, area_unidad_id `FK→organizacion.area_unidad`, numero, ubicacion ?, censable, estado_operativo)

## Incapacidades — `incapacidad`

- **incapacidad** [ENTIDAD] (incapacidad_id `PK`, cita_id `FK→consulta.cita`, empleado_autoriza_id `FK→personal.empleado`, ramo_seguro_id `FK→incapacidad.ramo_seguro`, tipo_incapacidad_id `FK→incapacidad.tipo_incapacidad`, incapacidad_inicial_id `FK→incapacidad.incapacidad` ?, serie_folio, fecha_expedicion, fecha_inicio, dias_autorizados, fecha_fin ?, documento_identificacion ?, numero_identificacion ?)
- **cubre_empleo** [PUENTE] (incapacidad_id `PK` `FK→incapacidad.incapacidad`, afiliacion_id `PK` `FK→afiliacion.afiliacion`)
- **ramo_seguro** [ENTIDAD] (ramo_seguro_id `PK`, clave, nombre, descripcion ?)
- **tipo_incapacidad** [ENTIDAD] (tipo_incapacidad_id `PK`, clave, nombre, descripcion ?)
