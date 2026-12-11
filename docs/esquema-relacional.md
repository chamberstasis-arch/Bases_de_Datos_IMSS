# Esquema relacional (generado desde la base instalada)

Notación: **PK** subrayada como `PK`, `FK→tabla`, `?` admite nulo.

## Organización y unidades médicas

- **organo_desconcentrado** [ENTIDAD] (organo_desconcentrado_id `PK`, tipo, nombre, nombre_director ?, telefono ?, estado ?, especialidad_principal ?)
- **subdelegacion** [ENTIDAD] (subdelegacion_id `PK`, organo_desconcentrado_id `FK→organo_desconcentrado`, nombre, municipio, telefono ?)
- **tipo_unidad_medica** [ENTIDAD] (tipo_unidad_medica_id `PK`, nombre, nivel_atencion)
- **unidad_medica** [ENTIDAD] (unidad_medica_id `PK`, tipo_unidad_medica_id `FK→tipo_unidad_medica`, organo_desconcentrado_id `FK→organo_desconcentrado`, numero_unidad, nombre, hora_apertura ?, hora_cierre ?, calle, numero_exterior, colonia, codigo_postal, ciudad ?, municipio, estado, telefono ?)
- **area_medica** [ENTIDAD] (area_medica_id `PK`, nombre, descripcion ?, categoria, admite_camas)
- **area_unidad** [ASOCIATIVA] (area_unidad_id `PK`, unidad_medica_id `FK→unidad_medica`, area_medica_id `FK→area_medica`, piso_ala ?, estatus)
- **consultorio** [ENTIDAD] (consultorio_id `PK`, area_unidad_id `FK→area_unidad`, numero)

## Laboratorio y gabinete

- **solicitud_estudio** [ENTIDAD] (solicitud_estudio_id `PK`, cita_id `FK→cita`, fecha_orden, diagnostico_presuntivo, fecha_hora_admision ?, fecha_hora_cancelacion ?)
- **detalle_solicitud** [ASOCIATIVA] (detalle_solicitud_id `PK`, solicitud_estudio_id `FK→solicitud_estudio`, estudio_id `FK→estudio`, cita_id `FK→cita` ?, empleado_realiza_id `FK→empleado` ?, empleado_libera_id `FK→empleado` ?, metodo ?, fecha_hora_realizacion ?, fecha_hora_liberacion ?, fecha_hora_entrega ?, interpretacion ?, archivo ?)
- **resultado** [ASOCIATIVA] (resultado_id `PK`, detalle_solicitud_id `FK→detalle_solicitud`, parametro_id `FK→parametro`, valor_numerico ?, valor_texto ?)
- **estudio** [ENTIDAD] (estudio_id `PK`, clave, nombre, nivel_atencion_minimo, preparacion)
- **detalle_estudio** [ASOCIATIVA] (detalle_estudio_id `PK`, estudio_id `FK→estudio_laboratorio`, parametro_id `FK→parametro`)
- **parametro** [ENTIDAD] (parametro_id `PK`, nombre, unidad_medida ?, sexo, edad_min, edad_max ?, valor_ref_min ?, valor_ref_max ?, valor_ref_texto ?)
- **estudio_laboratorio** [ENTIDAD] (estudio_id `PK` `FK→estudio`, grupo, muestra)
- **estudio_gabinete** [ENTIDAD] (estudio_id `PK` `FK→estudio`, modalidad, medio_contraste)

## Afiliación

- **patron** [ENTIDAD] (patron_id `PK`, rfc, razon_social, calle, numero_exterior, colonia, codigo_postal, ciudad ?, municipio, estado, telefono ?, correo_electronico ?)
- **registro_patronal** [ENTIDAD] (registro_patronal_id `PK`, patron_id `FK→patron`, subdelegacion_id `FK→subdelegacion`, numero_registro, clase, fraccion, prima, estatus)
- **modalidad** [ENTIDAD] (modalidad_id `PK`, regimen, descripcion ?, permite_beneficiarios)
- **afiliacion** [ASOCIATIVA] (afiliacion_id `PK`, derechohabiente_id `FK→derechohabiente`, registro_patronal_id `FK→registro_patronal`, modalidad_id `FK→modalidad`, puesto_trabajo ?, fecha_alta, fecha_fin_vigencia ?, fecha_baja ?)

## Derechohabiencia

- **derechohabiente** [ENTIDAD] (derechohabiente_id `PK`, nss, agregado_medico, curp, nombres, primer_apellido, segundo_apellido ?, sexo, fecha_nacimiento, lugar_nacimiento ?, fecha_alta, fecha_defuncion ?, tipo_sangre ?, calle, numero_exterior, numero_interior ?, colonia, codigo_postal, ciudad ?, municipio, estado, telefono ?, correo_electronico ?)
- **beneficiario** [ASOCIATIVA] (beneficiario_id `PK`, titular_id `FK→derechohabiente`, familiar_id `FK→derechohabiente`, parentesco, fecha_alta, fecha_baja ?)
- **adscripcion** [ASOCIATIVA] (adscripcion_id `PK`, derechohabiente_id `FK→derechohabiente`, consultorio_id `FK→consultorio`, turno, fecha_inicio, fecha_fin ?)

## Consulta y urgencias

- **cita** [ENTIDAD] (cita_id `PK`, derechohabiente_id `FK→derechohabiente`, area_unidad_id `FK→area_unidad`, empleado_id `FK→empleado` ?, fecha_hora, motivo ?, estatus, fecha_hora_egreso_urgencias ?, destino_urgencias ?)
- **triage** [ENTIDAD] (triage_id `PK`, cita_id `FK→cita`, fecha_hora_inicio, fecha_hora_fin ?, color, apertura_ocular ?, respuesta_verbal ?, respuesta_motora ?)

## Farmacia

- **medicamento** [ENTIDAD] (medicamento_id `PK`, nombre, presentacion, via_administracion)
- **farmacia** [ENTIDAD] (farmacia_id `PK`, area_unidad_id `FK→area_unidad`, nombre)
- **receta** [ENTIDAD] (receta_id `PK`, cita_id `FK→cita`, fecha_expedicion, fecha_vencimiento)
- **detalle_receta** [ASOCIATIVA] (detalle_receta_id `PK`, receta_id `FK→receta`, medicamento_id `FK→medicamento`, dosis, frecuencia, duracion_dias, cantidad)
- **surtido** [ASOCIATIVA] (surtido_id `PK`, detalle_receta_id `FK→detalle_receta`, farmacia_id `FK→farmacia`, fecha_hora, cantidad)

## Personal

- **especialidad** [ENTIDAD] (especialidad_id `PK`, nombre)
- **empleado** [ENTIDAD] (empleado_id `PK`, consultorio_id `FK→consultorio` ?, especialidad_id `FK→especialidad` ?, curp, nombres, primer_apellido, segundo_apellido ?, puesto, tipo_contrato, turno, cedula_profesional ?, cedula_especialidad ?, telefono ?, correo_electronico ?)

## Expediente clínico

- **expediente** [ENTIDAD] (expediente_id `PK`, derechohabiente_id `FK→derechohabiente`, fecha_apertura)
- **nota_medica** [ENTIDAD] (nota_medica_id `PK`, cita_id `FK→cita`, expediente_id `FK→expediente`, empleado_id `FK→empleado`, tipo, fecha_hora, sintomas ?, diagnostico, pronostico ?, recomendaciones ?)
- **signos_vitales** [ENTIDAD] (signos_vitales_id `PK`, cita_id `FK→cita`, fecha_hora, peso ?, talla ?, presion_sistolica ?, presion_diastolica ?, temperatura ?, frecuencia_cardiaca ?, frecuencia_respiratoria ?, glucosa ?, saturacion_oxigeno ?, imc ?)

## Hospitalización

- **ingreso** [ENTIDAD] (ingreso_id `PK`, cita_id `FK→cita`, fecha_hora_ingreso, via_procedencia, diagnostico_ingreso)
- **egreso** [ENTIDAD] (egreso_id `PK`, ingreso_id `FK→ingreso`, fecha_hora_egreso, tipo_egreso, diagnostico_egreso, condicion_clinica ?, indicaciones ?, persona_recibe ?)
- **asigna** [ASOCIATIVA] (asigna_id `PK`, ingreso_id `FK→ingreso`, cama_id `FK→cama`, fecha_hora_inicio, fecha_hora_fin ?, motivo_cambio ?)
- **medico_trata** [ASOCIATIVA] (medico_trata_id `PK`, ingreso_id `FK→ingreso`, empleado_id `FK→empleado`, rol, fecha_hora_inicio, fecha_hora_fin ?)
- **cama** [ENTIDAD] (cama_id `PK`, area_unidad_id `FK→area_unidad`, numero, censable, estatus)

## Incapacidades

- **incapacidad** [ENTIDAD] (incapacidad_id `PK`, cita_id `FK→cita`, ramo_seguro, tipo, fecha_expedicion, fecha_inicio, dias_autorizados, fecha_fin ?)
