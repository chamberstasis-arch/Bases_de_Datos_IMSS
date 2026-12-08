# Responsabilidad de cada tabla y atributos que no tienen sentido

7 de diciembre de 2026. Parte del documento `02_…`. **Propuesta: no se cambió el SQL, los datos ni el diagrama.**

Por qué se escaparon: las validaciones comparaban la base con el diagrama y la coherencia de los datos. Ninguna
preguntaba si el atributo era de su tabla. Para eso quedó la skill `revisar-diseno`.

## 1. Atributos y tablas sin sentido

### Claros

| # | Dónde | Problema | Arreglo |
|---|---|---|---|
| 1 | `expediente.tipo_sangre`, `alergia_expediente`, `padecimiento_expediente` | son de la persona | pasan a `derechohabiente` |
| 2 | `derechohabiente.identificado`, `senas_particulares` | no son del registro | pasan a `cita` |
| 3 | `triage.motivo_atencion` | igual a `cita.motivo` en 4,114 de 4,114 | quitar |
| 4 | Signos vitales en `triage` y `nota_consulta` | siete columnas repetidas | un solo lugar |
| 5 | `presion_arterial` (`120/80`) | dos datos en un texto | sistólica y diastólica |
| 6 | `umae.nombre`, `ooad.nombre` | repiten el del órgano | quitar |
| 7 | `umae` y su `unidad_medica` | las 25 UMAE están descritas dos veces (5 con el mismo domicilio) | domicilio solo en `unidad_medica` |
| 8 | `umae.director` | siempre vacío; `ooad` lo llama `nombre_director` | un solo nombre, o quitar |
| 9 | `cama.ubicacion` | siempre «Sala 1»; ya existe `area_unidad.piso_ala` | quitar |
| 10 | `solicitud_estudio.complemento_diagnostico` | nunca se llena | quitar |
| 11 | `detalle_laboratorio` | tabla sin ningún dato | quitar |
| 12 | `derechohabiente.estatus` | la vigencia depende de las cuotas (afiliación) | calcular |
| 13 | `estudio.tipo`, `solicitud_estudio.tipo_solicitud` | salen del área del estudio | quitar |
| 14 | `cama.estado_operativo = 'ocupada'` | sale de `asigna` | quitar ese valor |
| 15 | `egreso.tipo_egreso` y `condicion_clinica` | «defunción» y «fallecido» obligados a coincidir | un solo lugar |
| 16 | `registro_patronal.estado` | es estatus; en las demás tablas «estado» es la entidad federativa | renombrar a `estatus` |

### Por decidir

| Dónde | Duda |
|---|---|
| `afiliacion.fecha_fin_vigencia` y `fecha_baja` | dos finales: 6,958 filas solo con baja, 149 solo con fin, 3 con ambos |
| `receta.horas_limite` | siempre 72: es política |
| `area_medica.admite_camas`, `modalidad.permite_beneficiarios` | políticas guardadas como dato |
| `registro_patronal.clase`, `fraccion`, `prima` | datos de cuotas; ¿entran en el alcance? |
| `incapacidad.documento_identificacion`, `numero_identificacion` | ¿son de la persona o del certificado? |
| Fecha de defunción | **falta** en `derechohabiente`; hoy solo se ve en urgencias o egreso |

`area_unidad.estatus` es siempre «activa» en los datos, pero el atributo sí tiene sentido.

## 2. Responsabilidad de cada tabla

✅ queda · ✏️ queda con cambios · ➡️ se une a otra · ❌ se quita · ❓ preguntar

| Tabla actual | Responsabilidad | | Destino o motivo |
|---|---|---|---|
| `organo_desconcentrado` | de quién depende una unidad | ✏️ | absorbe `ooad` y `umae`, con columna `tipo` |
| `ooad` | datos de una delegación | ➡️ | `organo_desconcentrado` |
| `umae` | datos de una unidad de alta especialidad | ➡️ | órgano y `unidad_medica` |
| `subdelegacion` | oficina de trámites de una delegación | ✅ | |
| `tipo_unidad_medica` | clase de unidad y su nivel | ✅ | 36 valores con datos propios |
| `unidad_medica` | un lugar que atiende | ✅ | |
| `area_medica` | tipo de servicio | ✅ | |
| `area_unidad` | servicio instalado en una unidad | ✅ | |
| `consultorio` | cuarto donde se consulta | ✅ | |
| `especialidad` | especialidad médica | ✅ | 75 valores: demasiados para un `CHECK` |
| `empleado` | persona que trabaja en el IMSS | ✅ | |
| `derechohabiente` | persona con derecho a atención | ✏️ | recibe NSS, agregado, sangre |
| `asegurado` | | ➡️ | `derechohabiente` |
| `beneficiario` | | ❌ | sin datos |
| `registro_beneficiario` | quién es beneficiario de quién | ✏️ | se llama `beneficiario` |
| `adscripcion` | consultorio asignado a la persona | ✅ | |
| `patron` | quien paga cuotas | ✅ | |
| `registro_patronal` | alta de un patrón ante una subdelegación | ✅ | |
| `modalidad` | tipo de aseguramiento | ✅ | |
| `afiliacion` | relación laboral que da el derecho | ✅ | |
| `cita` | una atención a una persona | ✏️ | sin cita de origen |
| `urgencia` | cómo terminó una urgencia | ✅ | |
| `triage` | clasificación de gravedad | ✏️ | sin motivo repetido |
| `farmacia` | farmacia de una unidad | ❓ | ya existe como área (`area_unidad`) |
| `almacena` | qué medicamentos tiene | ❓ | sin existencias no sirve como inventario |
| `medicamento` | catálogo de medicamentos | ✅ | |
| `receta` | prescripción de una cita | ✏️ | sin `farmacia_id` |
| `detalle_receta` | un medicamento recetado | ✅ | |
| `estudio` | estudio que se puede pedir | ✏️ | sin `tipo` |
| `parametro` | valor que se mide y su rango | ✅ | simplificación del equipo |
| `bloque` | encabezado de agrupación | ➡️ | columna de `detalle_estudio` |
| `detalle_estudio` | qué parámetros lleva un estudio | ✅ | |
| `solicitud_estudio` | orden de estudios de una cita | ✏️ | |
| `detalle_solicitud` | un estudio pedido y su avance | ✏️ | recibe interpretación y archivo |
| `detalle_laboratorio` | | ❌ | sin datos |
| `detalle_gabinete` | | ➡️ | `detalle_solicitud` |
| `resultado` | valor de un parámetro | ✅ | |
| `ingreso` | entrada a hospitalización | ✅ | falta revisión del profesor |
| `egreso` | salida de hospitalización | ✅ | igual |
| `cama` | cama de un área | ✅ | igual |
| `asigna` | qué cama ocupó y cuándo | ✅ | igual |
| `medico_trata` | médicos de un ingreso | ✅ | igual |
| `expediente` | carpeta clínica de la persona | ❓ | queda solo con la fecha de apertura |
| `alergia_expediente` | alergias | ✏️ | `alergia`, de la persona |
| `padecimiento_expediente` | padecimientos crónicos | ✏️ | `padecimiento`, de la persona |
| `tipo_nota` | | ➡️ | columna con `CHECK` (16 valores) |
| `nota_medica` | lo que el médico escribe de una atención | ✏️ | con `cita_id` |
| `nota_consulta`, `nota_urgencia` | | ➡️ | `nota_medica` |
| `incapacidad` | días de reposo autorizados | ✏️ | |
| `ramo_seguro`, `tipo_incapacidad` | | ➡️ | columnas con `CHECK` (3 valores cada una) |
| `cubre_empleo` | qué empleos ampara | ✅ | |

## 3. Cómo queda

Cuenta `farmacia` y `almacena` como quitadas y `expediente` como conservado.

| Modelo | Tablas | Llaves | Circuitos |
|---|---|---|---|
| Hoy | 53 | 76 | 22 |
| Con esta depuración | 39 | 54 | 16 |
| Más los 4 cortes de llaves con pérdida (`02_…`, §4 C) | 39 | 50 | 12 |

Los circuitos que quedan se justifican o se cortan uno por uno (`02_…`, §4).

## 4. Orden sugerido

1. Preguntar lo pendiente (`02_…`, §5, y los ❓ de aquí).
2. Dibujar el relacional propuesto y revisarlo con el profesor, **antes** de tocar el SQL.
3. Aplicar los cambios con la skill `cambiar-modelo`.
