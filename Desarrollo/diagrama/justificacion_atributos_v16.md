# Justificación de atributos del modelo v16

7 de diciembre de 2026. Para cada tabla:

- qué es cada atributo que **no** se entiende solo con su nombre;
- quién lo registra y cuándo;
- por qué se llama así y no de otra forma.

Los atributos evidentes se listan juntos en una sola línea. Al final de cada módulo va lo que podría faltar. Tipos,
llaves y restricciones están en la sección 6 de [`../04_guia_relacional_v16.md`](../04_guia_relacional_v16.md).

Convenciones de nombres que sigue todo el modelo:

| Patrón | Significa | Ejemplos |
|---|---|---|
| `<tabla>_id` | Llave de esa tabla | `cita_id`, `empleado_id` |
| `<papel>_id` | Llave a otra tabla con un papel distinto | `titular_id`, `familiar_id`, `ooad_id`, `empleado_libera_id` |
| `fecha_…` | Solo el día | `fecha_alta`, `fecha_nacimiento` |
| `fecha_hora_…` | Día y hora, cuando la hora importa | `fecha_hora_ingreso`, `fecha_hora_liberacion` |
| `fecha_alta` / `fecha_baja` | Inicio y fin de una inscripción ante el IMSS (palabras del propio IMSS) | `afiliacion`, `derechohabiente`, `beneficiario` |
| `fecha_inicio` / `fecha_fin` | Inicio y fin de un periodo cualquiera | `adscripcion`, `incapacidad` |
| `estatus` | Etapa en que está un registro | `cita`, `cama`, `solicitud_estudio` |
| `estado` | Solo la entidad federativa | domicilios, `organo_desconcentrado` |
| `numero_exterior` / `numero_interior` | Números del domicilio | domicilios |
| `folio` / `serie_folio` | Número del documento impreso | `receta`, `solicitud_estudio`, `incapacidad` |

## Organización

### `organo_desconcentrado`

| Atributo | Qué es | Por qué así |
|---|---|---|
| `tipo` | `OOAD` (Órgano de Operación Administrativa Desconcentrada: la delegación de un estado) o `UMAE` (Unidad Médica de Alta Especialidad) | Las dos son «órganos desconcentrados» en la estructura del IMSS. Una columna en vez de dos tablas, porque cada subtipo se quedaba con una sola columna |
| `nombre_director` | Titular del órgano | Antes `ooad.nombre_director` y `umae.director`: dos nombres para lo mismo. En las UMAE de los datos está vacío |
| `estado` | Solo OOAD: la entidad que atiende | Antes `estado_ubicacion`. En una UMAE va vacío porque su ubicación es la de su unidad médica |
| `especialidad_principal` | Solo UMAE: en qué se especializa | Es de la UMAE, no de la delegación; por eso el `CHECK` |

Evidentes: `nombre`, `telefono`.

### `subdelegacion`

| Atributo | Qué es | Por qué así |
|---|---|---|
| `ooad_id` | Delegación a la que pertenece | Apunta a `organo_desconcentrado`, pero el nombre dice el papel: solo las OOAD tienen subdelegaciones |
| `municipio` | Sede de la oficina | Basta para ubicarla; el domicilio completo no se usa |

Evidentes: `nombre`, `telefono`. Es donde los patrones se registran (`registro_patronal`): es del lado de la
afiliación, no de la atención.

### `tipo_unidad_medica`

| Atributo | Qué es | Por qué así |
|---|---|---|
| `clave` | Siglas del tipo: UMF, HGZ, HGR… | Es como el IMSS nombra sus unidades |
| `nivel_atencion` | 1, 2 o 3 | Primer nivel = medicina familiar, segundo = hospital general, tercero = alta especialidad. Con 36 tipos y un dato propio, sí es catálogo |

### `unidad_medica`

| Atributo | Qué es | Por qué así |
|---|---|---|
| `numero_unidad` | El número oficial («UMF No. 20») | Distinto del número de la calle; por eso la calle es `numero_exterior` |
| `hora_apertura`, `hora_cierre` | Horario de atención | Vacíos en unidades de 24 horas (hospitales) |

Evidentes: `nombre`, domicilio, `telefono`.

### `area_medica`, `area_unidad`, `consultorio`

| Atributo | Qué es | Por qué así |
|---|---|---|
| `area_medica.categoria` | A qué grupo pertenece el servicio | Con el valor nuevo `medicina_familiar`, el tipo de cita sale de aquí y no se guarda en `cita` |
| `area_medica.admite_camas` | Si el servicio tiene camas | Es un dato del servicio, no una política: Radio-Oncología y Hemodiálisis son de hospitalización y no tienen camas |
| `area_unidad.piso_ala` | Dónde está el servicio dentro del edificio | Por eso `cama.ubicacion` sobraba |
| `area_unidad.estatus` | `activa`, `inactiva` o `en_remodelacion` | Un servicio se cierra sin borrar su historia |
| `consultorio.numero` | Número en la puerta | Único dentro de su servicio. El turno no es del consultorio, es de la adscripción |

### Podría faltar

- Nada esencial.

## Personal

### `empleado`

| Atributo | Qué es | Por qué así |
|---|---|---|
| `area_unidad_id` | Servicio donde trabaja | Vacío solo si no está en un servicio (por ejemplo, oficinas) |
| `especialidad_id`, `cedula_especialidad` | Especialidad y su cédula | Los dos o ninguno (`CHECK`) |
| `matricula` | Número de trabajador del IMSS | Identifica al empleado dentro del Instituto; la CURP lo identifica ante el país |
| `puesto` | Qué hace: médico, enfermería, químico… | De él depende qué puede hacer, pero eso lo cuida la aplicación |
| `tipo_contrato` | Base, confianza, eventual, sustituto, residente | Situación laboral; un residente atiende distinto de un médico de base |
| `cedula_profesional` | Cédula de la profesión | Obligatoria para médicos (`CHECK` en la misma fila) |

Evidentes: `curp`, `nombres`, apellidos, `telefono`, `correo_electronico`.

### Podría faltar

- **El consultorio y el turno del médico familiar** (decisión 1 de la guía).

## Derechohabiencia

### `derechohabiente`

| Atributo | Qué es | Quién y cuándo | Por qué así |
|---|---|---|---|
| `nss` | Número de Seguridad Social, 11 dígitos | Lo asigna el IMSS | El beneficiario lleva **el del titular**, como en la constancia de vigencia. Lo pidió el profesor |
| `agregado_medico` | Código que distingue a cada familiar dentro de un mismo NSS | Al registrar a la persona en su UMF | Campo normal, no calculado: lo pidió el profesor, porque los datos no permiten calcularlo. Las constancias reales se ven así: «1M1987OR» |
| `curp` | Clave Única de Registro de Población | La trae la persona | Única: una fila por persona |
| `sexo`, `fecha_nacimiento` | — | — | La CURP ya los trae (coinciden en 5,000 de 5,000), pero se guardan aparte: sacarlos de la CURP es frágil (el siglo del año) y las consultas los usan siempre |
| `lugar_nacimiento` | Entidad donde nació | — | La CURP también la trae (posiciones 12 y 13). Sería más claro llamarlo `entidad_nacimiento` |
| `fecha_alta` | Día en que la persona quedó registrada como derechohabiente | Asistente médica, al registrarla en su UMF | El profesor: «la fecha de alta es del derechohabiente». No es la fecha de su empleo: esa es `afiliacion.fecha_alta` |
| `fecha_defuncion` | Día en que murió | Médico (egreso o urgencias) o al recibir el acta | Vacía mientras vive. Ver abajo por qué no es `fecha_baja` ni `estatus` |
| `tipo_sangre` | Grupo y factor | Laboratorio o el propio paciente | Es de la persona, no del expediente (lo dijo el profesor). Puede no saberse |

Evidentes: `nombres`, `primer_apellido`, `segundo_apellido` (vacío si tiene un solo apellido), domicilio,
`telefono`, `correo_electronico`.

#### ¿Por qué `fecha_defuncion` y no `fecha_baja` ni `estatus`?

| Opción | Problema |
|---|---|
| `estatus` (vigente, no vigente, baja) | Junta tres cosas distintas: si hoy tiene derecho, si alguna vez lo tuvo y si murió. Además cambia solo: al perder el empleo conserva ocho semanas de derechos (Ley del Seguro Social, art. 109), y cuando su patrón deja de pagar, la pierde. Guardado, obliga a actualizarlo todos los días; calculado, siempre es correcto. En los datos, de 441 «baja» solo 52 tienen una defunción: las otras 389 no dicen por qué |
| `fecha_baja` | En el IMSS **la baja no es de la persona**. El patrón da de baja la afiliación (`afiliacion.fecha_baja`) y el titular da de baja a un beneficiario (`beneficiario.fecha_baja`). La persona sigue existiendo: puede volver a tener derecho con otro empleo, y su expediente se conserva al menos cinco años (NOM-004, 5.4). Una `fecha_baja` en `derechohabiente` no diría de qué se dio de baja |
| `fecha_baja` + `motivo_baja` | El único motivo que termina a la persona es la muerte; los demás terminan una afiliación o un vínculo, que ya tienen su propia fecha. Quedaría un `motivo` con un solo valor |
| **`fecha_defuncion`** | Es un hecho, con fecha, que no cambia. Con ella, la vista de vigencia sabe que alguien ya no tiene derecho aunque su patrón no haya dado el aviso de baja |

### `beneficiario`

| Atributo | Qué es | Por qué así |
|---|---|---|
| `titular_id` | Quien da el derecho (asegurado o pensionado) | El papel en el nombre: las dos llaves van a `derechohabiente` |
| `familiar_id` | Quien lo recibe | No es `beneficiario_id`, porque así se llama la llave de esta tabla |
| `parentesco` | `CONY` cónyuge, `CONC` concubinato, `UCIV` unión civil, `HIJO`, `HEST`, `HINC`, `PADR`, `MADR` | Lista fija con `CHECK` (lo pidió el profesor). Ojo: `HIJO`, `HEST` y `HINC` mezclan el parentesco con la condición del hijo (menor de 16, estudiante, con incapacidad). Cuando cambia la condición se cambia el valor y no queda historia |
| `fecha_baja` | Fin del vínculo: divorcio, el hijo deja de estudiar | Es un hecho, no la vigencia. Que hoy tenga derecho depende además de la afiliación del titular, y eso se calcula. El inicio es `derechohabiente.fecha_alta` |

### `adscripcion`

| Atributo | Qué es | Por qué así |
|---|---|---|
| `consultorio_id`, `turno` | «UMF 20, consultorio 5, turno matutino»: lo que dice la constancia de vigencia | El turno es de la persona, no del consultorio: el mismo cuarto atiende en dos turnos |
| `fecha_inicio`, `fecha_fin` | Periodo en que estuvo adscrita ahí | Cambia de UMF si se muda; se conserva la historia (507 personas tienen dos adscripciones). No se usa alta y baja porque no es un trámite de afiliación |

### Podría faltar

- Nada esencial. Alergias y padecimientos quedan fuera del alcance.

## Afiliación

### `patron`, `registro_patronal`

| Atributo | Qué es | Por qué así |
|---|---|---|
| `patron.rfc` | Registro Federal de Contribuyentes | Identifica al patrón ante el SAT; es la llave natural |
| `registro_patronal.numero_registro` | El registro patronal que asigna el IMSS, 11 caracteres | Un patrón puede tener varios, uno por centro de trabajo o subdelegación |
| `clase`, `fraccion`, `prima` | Clase de riesgo (I a V), actividad económica y prima del seguro de riesgos de trabajo | Describen el riesgo del centro de trabajo. ¿Están en el alcance? Solo si se van a usar con las incapacidades por riesgo de trabajo |
| `estatus` | `vigente`, `suspendido` o `baja` | Antes `estado`: se confundía con la entidad federativa |

Evidentes: `razon_social`, domicilio, `telefono`, `correo_electronico`.

### `modalidad`

| Atributo | Qué es | Por qué así |
|---|---|---|
| `clave` | Número oficial de la modalidad (10, 13, 32, 40…) | `UNIQUE` porque **es** la modalidad: dos filas con la misma clave serían la misma, duplicada. Podría ser la llave primaria |
| `regimen` | Obligatorio o voluntario | Lo fija la ley para cada modalidad |
| `permite_beneficiarios` | Si cubre a la familia | Es un dato de la ley (la 32 y la 40 no). La base lo guarda pero no impone la regla: eso es de la aplicación |

Podría faltar: si la modalidad da servicio médico. La 40 no lo da, y la vista de vigencia lo necesita.

### `afiliacion`

| Atributo | Qué es | Quién y cuándo | Por qué así |
|---|---|---|---|
| `derechohabiente_id` | El asegurado | — | Antes `asegurado_id`: asegurado es quien tiene afiliaciones |
| `fecha_alta` | Inicio de la relación | El patrón presenta el aviso de alta | Antes `fecha_inicio_vigencia`. «Alta» y «baja» son las palabras de los avisos del IMSS |
| `fecha_baja` | Fin de la relación | El patrón presenta el aviso de baja | Desde aquí corren las ocho semanas de conservación de derechos |
| `fecha_fin_vigencia` | Hasta cuándo están pagadas las cuotas (modalidades voluntarias) | IMSS | Es distinta de la baja. Sospechoso: en los datos siempre es 2027-07-31 (decisión 10 de la guía) |
| `puesto_trabajo` | Qué hace en ese empleo | Patrón | Descriptivo; en pensionados dice «Pensionado», lo que delata el parche de la modalidad `PE` |

Podría faltar: el **salario base de cotización**. De él depende el subsidio de una incapacidad, pero mientras no
se calculen subsidios, queda fuera del alcance.

## Consulta y urgencias

### `cita`

| Atributo | Qué es | Por qué así |
|---|---|---|
| `derechohabiente_id` | De quién es la atención | Obligatorio: toda atención es de alguien |
| `area_unidad_id` | Servicio donde se atiende | El tipo de cita (familiar, especialidad, urgencia) sale de aquí |
| `empleado_id` | Médico que atiende | Vacío mientras la cita está programada |
| `motivo` | Por qué viene, con las palabras de la consulta | Lo usan el triage y el ingreso; por eso ellos ya no lo repiten |
| `estatus` | `programada` → `en_atencion` → `atendida`, o `cancelada` / `no_asistio` | Antes `estado` |

Evidente: `fecha_hora`. El nombre `cita` no es exacto para urgencias, donde nadie agenda: es una «atención».
Cambiarlo tocaría toda la base, así que se deja.

### `urgencia`, `triage`

| Atributo | Qué es | Por qué así |
|---|---|---|
| `urgencia.fecha_hora_egreso` | Cuándo salió de urgencias | No es el egreso hospitalario: ese está en `egreso` |
| `urgencia.destino` | Alta a domicilio, hospitalización, traslado, alta voluntaria o defunción | Cómo terminó la atención de urgencias |
| `triage.color` | Prioridad en la escala del IMSS: rojo, naranja, amarillo, verde, azul | Lista fija de cinco: `CHECK` |
| `apertura_ocular`, `respuesta_verbal`, `respuesta_motora` | Escala de Glasgow | Se guardan las tres partes; el total es su suma y se calcula |
| `fecha_hora_inicio`, `fecha_hora_fin` | Duración de la clasificación | Sirve para medir la espera |

Podría faltar: quién hizo el triage (enfermería o médico). Agregarlo cerraría un circuito con `empleado`.

## Expediente clínico

### `expediente`

| Atributo | Qué es | Por qué así |
|---|---|---|
| `derechohabiente_id` | De quién es | `UNIQUE`: uno por persona |
| `fecha_apertura` | Cuándo se abrió | El profesor la aprobó. La NOM-004 (5.4) obliga a conservarlo al menos cinco años desde el último acto médico |

### `nota_medica`

| Atributo | Qué es | Quién y cuándo | Por qué así |
|---|---|---|---|
| `cita_id` | Atención de la que resulta | — | La nota es el resultado de la cita |
| `expediente_id` | Expediente que la guarda | — | El expediente guarda las notas médicas del paciente (reglas de negocio, NOM-004). Debe ser el del paciente de la cita |
| `empleado_id` | Quien la escribe y la firma | El médico | NOM-004 (5.10). En interconsulta o en un cambio de turno no es el médico de la cita |
| `tipo` | Historia clínica, inicial, evolución, interconsulta… (13) | — | Lista fija de la norma y de los programas del IMSS |
| `fecha_hora` | Cuándo se escribió | — | Puede ser horas después de la cita (1,078 notas son de otro día) |
| `sintomas` | Lo que cuenta el paciente: padecimiento actual e interrogatorio | Médico | El nombre que aprobó el profesor |
| `diagnostico` | Diagnósticos o problemas clínicos | Médico | Obligatorio: una nota sin diagnóstico no sirve |
| `pronostico` | Cómo se espera que evolucione | Médico | Lo piden la mayoría de las notas de la NOM-004 |
| `recomendaciones` | Tratamiento e indicaciones | Médico | La norma lo llama «tratamiento e indicaciones médicas» |

Podría faltar: `exploracion_fisica`. La NOM-004 la pide en la historia clínica y en la nota inicial de
urgencias (sección 1.4 de las observaciones).

### `signos_vitales`

| Atributo | Unidad | Por qué |
|---|---|---|
| `fecha_hora` | — | Cada toma es un momento: así caben varias por atención |
| `peso`, `talla`, `imc` | kg, m, kg/m² | Somatometría; el IMC se calcula en la misma fila |
| `presion_sistolica`, `presion_diastolica` | mmHg | Antes «120/80» en un texto: eran dos datos. FHIR también los guarda como dos componentes |
| `temperatura` | °C | |
| `frecuencia_cardiaca` | latidos por minuto | |
| `frecuencia_respiratoria` | respiraciones por minuto | **Faltaba**: es uno de los cuatro signos vitales y la NOM-004 la pide (6.1.2) |
| `glucosa` | mg/dL | Glucosa capilar: no es un signo vital, pero se toma en el triage y en el control de diabetes |
| `saturacion_oxigeno` | % | |

## Farmacia

| Atributo | Qué es | Por qué así |
|---|---|---|
| `medicamento.presentacion` | «Tabletas de 500 mg, caja con 20» | Con el nombre forma la identidad del medicamento |
| `receta.folio` | Número impreso de la receta | Único |
| `receta.fecha_expedicion` | Cuándo se emitió | Desde aquí corren las 72 horas para surtirla. Es política y la cuida la aplicación |
| `receta.fecha_surtido` | Cuándo la surtió la farmacia | Vacía si no se ha surtido |
| `detalle_receta.dosis`, `frecuencia`, `duracion_dias` | «1 tableta, cada 8 horas, 7 días» | Lo que debe tomar el paciente |
| `detalle_receta.cantidad`, `cantidad_surtida` | Piezas recetadas y piezas entregadas | La farmacia puede surtir en parte; por eso son dos |

Podría faltar: la clave del cuadro básico del medicamento, que es como el IMSS lo identifica.

## Laboratorio y gabinete

| Atributo | Qué es | Por qué así |
|---|---|---|
| `estudio.area_medica_id` | Servicio que lo hace (laboratorio clínico, rayos X…) | De ahí sale si es de laboratorio o de gabinete |
| `estudio.preparacion` | Lo que hace el paciente antes: ayuno, suspender ejercicio | Antes `indicaciones`: en `egreso`, «indicaciones» son órdenes médicas |
| `parametro.sexo`, `edad_min`, `edad_max` | Para quién vale el rango | La NOM-007 (4.8) pide imprimir el rango según sexo y edad. Por eso un parámetro se repite por rango |
| `parametro.valor_ref_min`, `valor_ref_max`, `valor_ref_texto` | Rango normal | Numérico, o en texto si es cualitativo («Negativo») |
| `bloque.nombre` | Sección del informe: Fórmula Roja, Química Sanguínea… | Tabla y no texto: 12 bloques se usan en varios estudios |
| `solicitud_estudio.folio` | Número de la orden | Antes `folio_solicitud` |
| `solicitud_estudio.fecha_orden` | Día de la orden | Casi siempre el de la cita (16 de 4,067 no lo son) |
| `solicitud_estudio.diagnostico_presuntivo` | Sospecha que motiva el estudio | Se sabe al pedirlo; lo confirmado va después en la nota. La NOM-004 (9.2.4) pide el «problema clínico en estudio» |
| `solicitud_estudio.fecha_hora_admision` | Cuándo llegó el paciente o la muestra | Separa la espera de la cita de la espera del laboratorio |
| `detalle_solicitud.empleado_realiza_id` | Quien hizo el estudio | NOM-004 (9.2.7) |
| `detalle_solicitud.empleado_libera_id` | Quien valida y firma el resultado | NOM-004 (9.2.8) y NOM-007 (5.1.8). En gabinete debe ser médico: los datos tienen técnicos |
| `detalle_solicitud.metodo` | Técnica de análisis | El rango de referencia depende del método (NOM-007, 4.8) |
| `fecha_hora_realizacion`, `fecha_hora_liberacion`, `fecha_hora_entrega` | Los tres pasos | Cada uno exige el anterior (`CHECK` en la fila) |
| `detalle_solicitud.interpretacion` | Informe del médico que interpreta la imagen | Solo gabinete; en laboratorio los valores van en `resultado` |
| `detalle_solicitud.archivo` | Ruta de la imagen (DICOM) o del informe (PDF) | Se guarda la ruta, no el archivo |
| `resultado.valor_numerico`, `valor_texto` | El valor obtenido | Uno de los dos, según el parámetro |

Podría faltar: un `orden` en `detalle_estudio` para imprimir el informe, y los «incidentes y accidentes» del
estudio (NOM-004, 9.2.6).

## Hospitalización

Todavía sin revisión del profesor.

| Atributo | Qué es | Por qué así |
|---|---|---|
| `ingreso.cita_id` | Atención que originó el ingreso (urgencias o consulta) | Así se sabe de quién es y de dónde vino |
| `ingreso.via_procedencia` | Urgencias, consulta externa, traslado, programado | En parte se deduce de la cita; `traslado` y `programado` no |
| `ingreso.diagnostico_ingreso` | Diagnóstico al ingresar | El motivo ya está en `cita.motivo` |
| `egreso.tipo_egreso` | Curación, mejoría, traslado, alta voluntaria, fuga, defunción | Es el «motivo del egreso» de la NOM-004 (8.9.2) |
| `egreso.condicion_clinica` | Cómo sale: mejorado, estable, delicado, grave | Vacía si fue defunción; antes había un `'fallecido'` que repetía el tipo |
| `egreso.indicaciones` | Plan y recomendaciones al salir | NOM-004 (8.9.7 y 8.9.8) |
| `egreso.persona_recibe` | Quién se lleva al paciente | Texto: puede no ser derechohabiente |
| `cama.censable` | Si la cama cuenta en la estadística de egresos hospitalarios | Las de urgencias no son censables (en los datos, 64 de 64), como en las estadísticas oficiales |
| `cama.estatus` | Disponible, mantenimiento, bloqueada | Antes `estado_operativo`. «Ocupada» no se guarda: sale de `asigna` |
| `asigna.motivo_cambio` | Por qué la cambiaron de cama | Solo si hubo cambio |
| `medico_trata.rol` | Tratante, residente, interconsultante | Un ingreso tiene varios médicos a lo largo del tiempo |

## Incapacidades

| Atributo | Qué es | Por qué así |
|---|---|---|
| `serie_folio` | Identificador impreso del certificado | Así lo llama el IMSS: «serie y folio» |
| `ramo_seguro` | `EG` enfermedad general, `RT` riesgo de trabajo, `MAT` maternidad | Lista fija de tres. Antes era un catálogo |
| `tipo` | `INI` inicial, `SUB` subsecuente, `REC` recaída | Es un dato del certificado, aunque ya no se liga al anterior (lo pidió el profesor). La recaída aplica a riesgos de trabajo |
| `fecha_expedicion`, `fecha_inicio`, `dias_autorizados` | Cuándo se emitió, desde cuándo cuenta y cuántos días | El profesor: «guardar dos y calcular la tercera» |
| `fecha_fin` | `fecha_inicio + dias_autorizados - 1` | Columna generada |
| `documento_identificacion`, `numero_identificacion` | Identificación que mostró la persona al recibir el certificado | Dudosa: ¿es de la persona o del trámite? Si nadie la pide, sobra |

Los empleos que ampara no se guardan: son las afiliaciones vigentes en `fecha_inicio` (1,000 de 1,000).
