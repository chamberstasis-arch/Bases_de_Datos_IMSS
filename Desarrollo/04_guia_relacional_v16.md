# Guía del modelo relacional v16

7 de diciembre de 2026, **segunda revisión**. **Propuesta:** no se ha cambiado el SQL, los datos ni `modelo/`. Reúne
los documentos `01` a `03`, la reunión con el profesor y la revisión del equipo. Es la base para dibujar y construir
la versión 16.

| Archivo | Qué es |
|---|---|
| Este documento | Todas las tablas y atributos de v16, por qué cambia cada cosa y cómo aplicarlo |
| [`diagrama/IMSS_relacional_v16.drawio`](diagrama/IMSS_relacional_v16.drawio) | Página 1: relacional por módulos, con el estilo de v15. Página 2: restricciones, cálculos y circuitos |
| [`diagrama/observaciones_revision_v16.md`](diagrama/observaciones_revision_v16.md) | Respuestas a la revisión del equipo, recorrido del paciente, fuentes e inconsistencias |
| [`diagrama/justificacion_atributos_v16.md`](diagrama/justificacion_atributos_v16.md) | Por qué existe cada atributo y por qué se llama así |
| [`diagrama/modelo_v16.py`](diagrama/modelo_v16.py) | Fuente única del diagrama y de la sección 6. Si cambia el modelo, se cambia ahí y se ejecuta `python3 Desarrollo/diagrama/modelo_v16.py` |

En el diagrama, las columnas en **verde** (en negritas en la sección 6) son nuevas, movidas o renombradas.

## 1. Resumen

<!-- CONTEO -->
| | Tablas | Columnas | Llaves foráneas | Circuitos |
|---|---|---|---|---|
| Hoy (v15 corregido) | 53 | 335 | 76 | 22 |
| **v16** | **38** | **271** | **49** | **12** |
<!-- /CONTEO -->

- Todas las relaciones son binarias y no hay relaciones de una tabla consigo misma.
- Los 12 circuitos que quedan están justificados uno por uno en la sección 7. Hay dos triángulos y tres cuadrados;
  los demás son vueltas largas entre papeles distintos.
- **Los módulos solo agrupan el dibujo.** En la base todas las tablas quedan en un solo esquema (sección 3).
- Organización y expediente cambian poco. Lo que más cambia es derechohabiencia (propuesta del profesor), las notas
  médicas (sección 5) y laboratorio.
- Hospitalización todavía no la revisa el profesor: solo se corrigió lo evidente.

**Qué cambió en esta revisión:**

- Se quitan del todo `alergia` y `padecimiento`: quedan fuera del alcance.
- `cita.derechohabiente_id` vuelve a ser obligatorio y el paciente sin identificar queda fuera del alcance.
- Vuelven `expediente`, `bloque` y el autor de la nota (`nota_medica.empleado_id`).
- `nota_medica.expediente_id` se conserva: el expediente guarda las notas médicas del paciente (reglas de negocio).
- `signos_vitales` gana la frecuencia respiratoria.
- Se uniforman los nombres: `estatus`, `numero_exterior`, `folio`, `fecha_alta`, `preparacion` y otros.

El detalle de cada respuesta está en las observaciones.

## 2. Reglas que sigue el diseño

Son las de la skill `revisar-diseno`, que salen de la revisión del profesor:

1. Relaciones binarias y sin circuitos. Si un circuito no se puede quitar sin perder un dato, se justifica por
   escrito.
2. No hay relaciones de una tabla consigo misma para seguir un flujo, como la cita de origen o la serie de
   incapacidades.
3. Cada tabla tiene una responsabilidad, que se dice en una frase. Solo quedan las esenciales.
4. Una lista fija y corta va como columna con `CHECK`, no como catálogo.
5. Cada atributo está en la tabla de la cosa que describe.
6. Las políticas del IMSS (plazos, quién puede hacer qué, qué se permite) las cuida la aplicación. No generan
   llaves, columnas ni disparadores.
7. Se respetan las simplificaciones que el equipo ya hizo, como `parametro`.
8. Los módulos solo agrupan el diagrama; la base va en un solo esquema.

Se quita lo que puede obtenerse de otra columna o de otra tabla, con la evidencia de los datos de
`datos/csv_basica`. **Pero no se quita lo que exige una norma o lo que vive la persona en la unidad**, aunque hoy
los datos ficticios lo repitan, como el autor de la nota o el expediente.

## 3. Esquemas: solo en el dibujo

En el relacional las tablas se agrupan por módulo, cada uno con el color de v15. En la base **no hay esquemas**:
todo va en `public` y las consultas se escriben sin prefijos (`cita`, no `consulta.cita`). El rendimiento es el
mismo; lo que se gana es escribir y leer el SQL más rápido.

Qué implica para quien lo construya:

| Punto | Qué hacer |
|---|---|
| `sql/00_esquemas.sql` | Quitar los `CREATE SCHEMA`; queda solo `CREATE EXTENSION btree_gist` (lo usa `asigna`) |
| Nombres | Quitar el prefijo de esquema en todo el SQL, las vistas, las funciones y los scripts de `datos/`. Los 38 nombres de tabla no se repiten ni son palabras reservadas |
| Restricciones e índices | Sus nombres deben ser únicos en toda la base. Con la convención `pk_`, `fk_`, `uq_`, `ck_`, `ix_` + tabla ya lo son |
| Módulo de cada tabla | Que quede en su comentario, por ejemplo `COMMENT ON TABLE cita IS '[ENTIDAD] {consulta} Una atención…'`, para no perder la agrupación |
| `modelo/generar_diagrama.py` | Hoy agrupa por `pg_namespace`: debe tomar el módulo del comentario o de su diccionario `MODULOS` |
| `datos/verificar_modelo.py`, `sql/30`, `sql/13` | Buscar en `public` en lugar de los diez esquemas |

## 4. Qué cambia

### Tablas que desaparecen o cambian de nombre

| Hoy | En v16 | Por qué |
|---|---|---|
| `ooad`, `umae` | `organo_desconcentrado` con `tipo` | Repetían el nombre del órgano y el domicilio de la UMAE es el de su unidad médica. A cada subtipo le quedaba una columna |
| `asegurado` | `derechohabiente.nss` | Propuesta del profesor. Asegurado es quien tiene afiliaciones |
| `beneficiario` (subtipo) | se quita | Solo tenía la llave. Beneficiario es quien aparece como `familiar_id` |
| `registro_beneficiario` | `beneficiario` | Propuesta del profesor: liga a dos derechohabientes, titular y familiar |
| `alergia_expediente`, `padecimiento_expediente` | se quitan | Fuera del alcance. El profesor: «el expediente no tiene alergias» |
| `tipo_nota` | `nota_medica.tipo` | Lista fija (sección 5) |
| `nota_consulta`, `nota_urgencia` | `nota_medica` y `signos_vitales` | Llevan lo mismo (sección 5) |
| `farmacia` | se quita | Ya existe como área: `area_unidad` de categoría `farmacia`. Siempre se surte en la unidad de la cita |
| `almacena` | se quita | Sin existencias no es un inventario. Que «solo se surta lo que se tiene» es operación de farmacia |
| `detalle_laboratorio` | se quita | Solo tenía la llave |
| `detalle_gabinete` | `detalle_solicitud` | Dos columnas opcionales: interpretación y archivo |
| `ramo_seguro`, `tipo_incapacidad` | columnas de `incapacidad` | Tres valores cada una |
| `cubre_empleo` | se calcula | Siempre son las afiliaciones vigentes al inicio de la incapacidad (1,000 de 1,000) |
| — | `signos_vitales` (nueva) | Un solo lugar para los signos vitales (sección 5) |

Se quedan: `expediente` (como lo aprobó el profesor, sin sangre ni alergias) y `bloque`.

### Columnas que se quitan

| Columna | Evidencia o motivo |
|---|---|
| `umae.nombre`, `ooad.nombre` | Iguales al nombre del órgano (60 de 60) |
| `umae.calle` … `umae.estado` | Es el domicilio de su unidad médica: mismo código postal en 24 de 25. Lo demás son acentos o erratas, como «Interor» |
| `umae.director` | Siempre vacía. En v16 hay un solo `nombre_director` |
| `empleado.consultorio_id`, `turno` | Cierran un triángulo: el área del consultorio es la del médico (559 de 559). **Es la decisión 1 de la sección 10** |
| `derechohabiente.identificado`, `senas_particulares` | Nadie lo pide al registrar. El paciente sin identificar queda fuera del alcance |
| `derechohabiente.estatus` | La vigencia depende de las cuotas (afiliación) y de la defunción: se calcula |
| `registro_beneficiario.fecha_alta` | Pasa a `derechohabiente.fecha_alta` |
| `expediente.tipo_sangre` | Pasa a `derechohabiente` |
| `cita.cita_origen_id` | Relación consigo misma; la ruta de atención es política |
| `cita.consultorio_id` | Triángulo con el área: el consultorio siempre es del área de la cita (25,753 de 25,753). El profesor: «si estás en urgencias no es consultorio» |
| `cita.tipo` | Cada área tiene un solo tipo de cita (26,381 citas). Sale de `area_medica.categoria` |
| `triage.motivo_atencion` | Igual a `cita.motivo` (4,114 de 4,114) |
| Siete signos vitales de `triage` y `nota_consulta` | Pasan a `signos_vitales`. `presion_arterial` («120/80») se separa en sistólica y diastólica |
| `receta.farmacia_id` | Siempre la farmacia de la unidad de la cita (10,264 de 10,264) |
| `receta.horas_limite`, `fecha_hora_limite` | Siempre 72 horas (11,980 de 11,980): es política |
| `estudio.tipo`, `solicitud_estudio.tipo_solicitud` | Es la categoría del área del estudio (74 de 74) |
| `solicitud_estudio.area_unidad_id` | Es el área del estudio en la unidad de la cita (4,067 de 4,067) |
| `solicitud_estudio.empleado_captura_id` | Quién tecleó la orden (siempre una asistente médica): no es esencial y cerraba un triángulo |
| `solicitud_estudio.complemento_diagnostico` | Nunca se llena |
| `detalle_solicitud.area_unidad_id` | Es el área del estudio en la unidad de la cita (6,365 de 6,365) |
| `resultado.detalle_estudio_id` | Cambia por `parametro_id`: el estudio se guardaba dos veces y formaba un cuadrado |
| `ingreso.motivo_ingreso` | Igual a `cita.motivo` (704 de 704) |
| `cama.ubicacion` | Siempre «Sala 1»; para eso está `area_unidad.piso_ala` |
| `incapacidad.incapacidad_inicial_id` | Relación consigo misma; la serie es del negocio |
| `incapacidad.empleado_autoriza_id` | Es el médico de la cita (1,000 de 1,000) |

Valores que se quitan:

- `cama.estatus = 'ocupada'`: sale de `asigna`.
- `egreso.condicion_clinica = 'fallecido'`: la defunción queda solo en `tipo_egreso`.

### Columnas nuevas, movidas o renombradas

| Columna | De dónde viene |
|---|---|
| `organo_desconcentrado.tipo`, `nombre_director`, `telefono`, `estado`, `especialidad_principal` | De `ooad` y `umae` |
| `derechohabiente.nss` | De `asegurado`. El beneficiario lleva el NSS de su titular (lo pidió el profesor) |
| `derechohabiente.agregado_medico` | Campo normal, no calculado (lo pidió el profesor) |
| `derechohabiente.fecha_alta` | De `registro_beneficiario`; ahora es de todos |
| `derechohabiente.fecha_defuncion` | Nueva: sin `estatus` se perdería la baja por defunción |
| `derechohabiente.tipo_sangre` | De `expediente` |
| `beneficiario.titular_id`, `familiar_id`, `fecha_baja` | Antes `asegurado_id`, `beneficiario_id`, `fecha_fin_vigencia` |
| `afiliacion.derechohabiente_id`, `fecha_alta` | Antes `asegurado_id`, `fecha_inicio_vigencia` |
| `area_medica.categoria = 'medicina_familiar'` | Valor nuevo, para que el tipo de cita salga del área |
| `nota_medica.cita_id`, `tipo` | De los subtipos y de `tipo_nota` |
| `signos_vitales.*` | De `triage` y `nota_consulta`, más `frecuencia_respiratoria`, que faltaba |
| `detalle_solicitud.interpretacion`, `archivo` | De `detalle_gabinete` |
| `resultado.parametro_id` | Antes `detalle_estudio_id` |
| `incapacidad.ramo_seguro`, `tipo` | De sus catálogos |

Renombres para que un mismo nombre signifique lo mismo en toda la base:

| Antes | v16 | Motivo |
|---|---|---|
| `cita.estado`, `solicitud_estudio.estado`, `cama.estado_operativo`, `registro_patronal.estado` | `estatus` | «estado» es la entidad federativa en los domicilios |
| `unidad_medica.numero`, `patron.numero` | `numero_exterior` | Como en `derechohabiente`; junto a `numero_unidad` se confundía |
| `solicitud_estudio.folio_solicitud` | `folio` | Como `receta.folio` |
| `detalle_solicitud.fecha_hora_validacion` | `fecha_hora_liberacion` | Para que case con `empleado_libera_id` |
| `estudio.indicaciones` | `preparacion` | Es lo que hace el paciente antes (ayuno); en `egreso`, «indicaciones» son órdenes médicas |
| `egreso.fecha_hora` | `fecha_hora_egreso` | Como `ingreso.fecha_hora_ingreso` |

## 5. Notas médicas

Hoy las notas ocupan cuatro tablas y repiten datos en otras dos:

| Problema | Evidencia |
|---|---|
| `nota_consulta` y `nota_urgencia` solo se distinguen en la llave (una apunta a `cita`, la otra a `urgencia`) y en que la de consulta guarda signos vitales | El profesor: «se pegan a la cita y van a tener exactamente lo mismo» |
| `tipo_nota.contexto` repite lo que dice el subtipo, que a su vez sale del área de la cita | Tres tipos de urgencias son tipos de consulta con otro nombre: inicial, evolución y traslado |
| Los signos vitales están en `nota_consulta` y en `triage` | Siete columnas repetidas y la presión como texto. El profesor: «ponerlo en un solo lugar» |

Propuesta: cada tabla con una responsabilidad.

| Tabla | Responsabilidad | Relación |
|---|---|---|
| `nota_medica` | Lo que un médico escribe de una atención: tipo, autor, síntomas, diagnóstico, pronóstico, recomendaciones. Es el encabezado que aprobó el profesor | Varias por cita (hoy de 1 a 4) |
| `signos_vitales` | Una medición: signos y somatometría, con su hora. **No es un catálogo** | Varias por cita: en cada triage, en la consulta y cuando se vuelven a tomar |
| `triage` | Clasificación de gravedad: color y Glasgow | Varias por urgencia (2 en 287 urgencias) |

**El autor se conserva.** La NOM-004 (5.10) pide en toda nota la fecha, la hora y el nombre de quien la elabora. La
de interconsulta (6.3) la escribe el médico consultado, no el de la cita. El profesor también lo marcó: «tipo de
nota y empleado, quien esté elaborando». Por eso queda un triángulo justificado (sección 7).

**Por qué los signos van aparte.** La NOM-004 los pide en la historia clínica (6.1.2), en la nota inicial de
urgencias (7.1.2) y en la de ingreso (8.1.1), y en la evolución solo «según se considere necesario». Además, enfermería
los grafica en su hoja (9.1.2). Se toman en momentos que no coinciden con las notas: en el triage, antes de que haya
nota; en cada revaloración; varias veces al día en hospitalización. Cada toma es una fila con su hora, ligada a la
cita, como hace el estándar HL7 FHIR con sus observaciones de signos vitales. Si hay dos triages, hay dos tomas.

Los 16 tipos de nota quedan en 13, porque «de urgencias» sale de la cita:

| Hoy (`tipo_nota.nombre`) | v16 (`nota_medica.tipo`) |
|---|---|
| Historia Clínica | `historia_clinica` |
| Nota de Primera Vez · Nota Inicial de Urgencias | `inicial` |
| Nota de Evolución · Nota de Evolución de Urgencias | `evolucion` |
| Nota de Interconsulta | `interconsulta` |
| Nota de Referencia y Traslado · Nota de Traslado de Urgencias | `referencia_traslado` |
| Nota de Contrarreferencia | `contrarreferencia` |
| Nota de Control Prenatal | `control_prenatal` |
| Nota de Control Niño Sano | `control_nino_sano` |
| Nota de Control Crónico (DiabetIMSS) | `control_cronico` |
| Nota de Salud en el Trabajo | `salud_trabajo` |
| Nota de Choque y Reanimación | `choque_reanimacion` |
| Nota de Observación de Urgencias | `observacion` |
| Nota de Egreso de Urgencias | `egreso` |

**El expediente** sigue siendo una tabla: uno por persona, con su fecha de apertura, como lo aprobó el profesor. Su
responsabilidad, según las reglas de negocio, es guardar las notas médicas del paciente: cada nota lleva
`expediente_id`. La cita no es parte del expediente; la nota es el resultado de la cita y por eso también lleva
`cita_id`. Las dos llaves forman un cuadrado (`nota_medica` → `expediente` → `derechohabiente` ← `cita` ←
`nota_medica`) que se justifica en la sección 7: un disparador exige que sean del mismo paciente.

## 6. Tablas y atributos

«Nulo: sí» significa que la columna admite `NULL`. Las columnas en negritas son nuevas, movidas o renombradas.
Los `CHECK` de formato son los de hoy: `telefono` de 10 dígitos, `codigo_postal` de 5, la expresión de la CURP y
la del correo. Las llaves foráneas son `ON DELETE RESTRICT`, salvo `CASCADE` en `urgencia`, `detalle_receta` y
`detalle_estudio`, que no existen sin su tabla padre.

<!-- TABLAS -->
### Organización y unidades médicas

#### `organo_desconcentrado`

**Responsabilidad:** De quién depende una unidad médica: una delegación (OOAD) o una UMAE.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `organo_id` | SERIAL | PK | no |  |
| **`tipo`** | VARCHAR(4) |  | no | 'OOAD' o 'UMAE'; sustituye a las tablas ooad y umae |
| `nombre` | VARCHAR(120) | UQ | no |  |
| **`nombre_director`** | VARCHAR(120) |  | sí | viene de ooad.nombre_director y umae.director |
| **`telefono`** | VARCHAR(15) |  | sí | viene de ooad y umae |
| **`estado`** | VARCHAR(40) |  | sí | solo OOAD: entidad que atiende (antes ooad.estado_ubicacion) |
| **`especialidad_principal`** | VARCHAR(80) |  | sí | solo UMAE (antes umae.especialidad_principal) |

Restricciones: `tipo IN ('OOAD', 'UMAE')` · `(tipo = 'OOAD') = (estado IS NOT NULL)` · `tipo = 'UMAE' OR especialidad_principal IS NULL` · `telefono ~ '^[0-9]{10}$'`

Cambios: Absorbe `ooad` y `umae`: sin el nombre repetido ni el domicilio de la UMAE (es el de su unidad médica), a cada subtipo le quedaba una columna.

#### `subdelegacion`

**Responsabilidad:** Oficina de trámites de una delegación.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `subdelegacion_id` | SERIAL | PK | no |  |
| `ooad_id` | INTEGER | FK → `organo_desconcentrado` | no | apunta a un órgano de tipo OOAD |
| `nombre` | VARCHAR(120) |  | no |  |
| `municipio` | VARCHAR(80) |  | no |  |
| `telefono` | VARCHAR(15) |  | sí |  |

Restricciones: `telefono ~ '^[0-9]{10}$'`

Cambios: `ooad_id` apunta a `organo_desconcentrado`. Que sea un OOAD lo cuida la aplicación.

#### `tipo_unidad_medica`

**Responsabilidad:** Clase de unidad médica y su nivel de atención.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `tipo_unidad_medica_id` | SERIAL | PK | no |  |
| `clave` | VARCHAR(10) | UQ | no |  |
| `nombre` | VARCHAR(80) |  | no |  |
| `nivel_atencion` | SMALLINT |  | no | 1, 2 o 3 |

Restricciones: `nivel_atencion IN (1, 2, 3)`

Cambios: Sin cambios: 36 clases con datos propios.

#### `unidad_medica`

**Responsabilidad:** Un lugar del IMSS que atiende pacientes.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `unidad_medica_id` | SERIAL | PK | no |  |
| `tipo_unidad_medica_id` | INTEGER | FK → `tipo_unidad_medica` | no |  |
| `organo_id` | INTEGER | FK → `organo_desconcentrado` | no |  |
| `numero_unidad` | VARCHAR(10) | UQ | no |  |
| `nombre` | VARCHAR(120) |  | no |  |
| `hora_apertura` | TIME |  | sí |  |
| `hora_cierre` | TIME |  | sí |  |
| `calle` | VARCHAR(120) |  | no |  |
| **`numero_exterior`** | VARCHAR(10) |  | no | antes «numero» |
| `colonia` | VARCHAR(80) |  | no |  |
| `codigo_postal` | CHAR(5) |  | no |  |
| `ciudad` | VARCHAR(80) |  | sí |  |
| `municipio` | VARCHAR(80) |  | no |  |
| `estado` | VARCHAR(40) |  | no |  |
| `telefono` | VARCHAR(15) |  | sí |  |

Restricciones: `hora_cierre IS NULL OR hora_cierre > hora_apertura` · `codigo_postal ~ '^[0-9]{5}$'` · `telefono ~ '^[0-9]{10}$'`

Cambios: `numero` se renombra `numero_exterior`, como en `derechohabiente`: junto a `numero_unidad` se confundía.

#### `area_medica`

**Responsabilidad:** Tipo de servicio (Medicina Familiar, Urgencias, Laboratorio…).

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `area_medica_id` | SERIAL | PK | no |  |
| `nombre` | VARCHAR(80) | UQ | no |  |
| `descripcion` | TEXT |  | sí |  |
| `categoria` | VARCHAR(20) |  | no | lista con 'medicina_familiar' nuevo |
| `admite_camas` | BOOLEAN |  | no | dato del servicio; no genera disparador |

Restricciones: `categoria IN ('medicina_familiar', 'consulta_externa', 'urgencias', 'hospitalizacion', 'laboratorio', 'gabinete', 'farmacia', 'administrativa')`

Cambios: `categoria` gana el valor `'medicina_familiar'` (el área «Medicina Familiar» deja `'consulta_externa'`). Así el tipo de cita sale del área y `cita.tipo` se quita.

#### `area_unidad`

**Responsabilidad:** Un servicio instalado en una unidad médica.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `area_unidad_id` | SERIAL | PK | no |  |
| `unidad_medica_id` | INTEGER | FK → `unidad_medica` | no |  |
| `area_medica_id` | INTEGER | FK → `area_medica` | no |  |
| `piso_ala` | VARCHAR(40) |  | sí |  |
| `estatus` | VARCHAR(15) |  | no |  |

Restricciones: `estatus IN ('activa', 'inactiva', 'en_remodelacion')` · `UNIQUE NULLS NOT DISTINCT (unidad_medica_id, area_medica_id, piso_ala)`

Cambios: Sin cambios.

#### `consultorio`

**Responsabilidad:** Cuarto de consulta dentro de un servicio.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `consultorio_id` | SERIAL | PK | no |  |
| `area_unidad_id` | INTEGER | FK → `area_unidad` | no |  |
| `numero` | VARCHAR(10) |  | no |  |

Restricciones: `UNIQUE (area_unidad_id, numero)`

Cambios: Sin cambios. Ya solo lo usa `adscripcion`.

### Personal

#### `especialidad`

**Responsabilidad:** Especialidad médica.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `especialidad_id` | SERIAL | PK | no |  |
| `nombre` | VARCHAR(80) | UQ | no |  |

Cambios: Sin cambios: 75 valores, demasiados para un CHECK.

#### `empleado`

**Responsabilidad:** Persona que trabaja en el IMSS.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `empleado_id` | SERIAL | PK | no |  |
| `area_unidad_id` | INTEGER | FK → `area_unidad` | sí | servicio donde trabaja |
| `especialidad_id` | INTEGER | FK → `especialidad` | sí |  |
| `matricula` | VARCHAR(12) | UQ | no |  |
| `curp` | CHAR(18) | UQ | no |  |
| `nombres` | VARCHAR(80) |  | no |  |
| `primer_apellido` | VARCHAR(60) |  | no |  |
| `segundo_apellido` | VARCHAR(60) |  | sí |  |
| `puesto` | VARCHAR(40) |  | no |  |
| `tipo_contrato` | VARCHAR(20) |  | no |  |
| `cedula_profesional` | VARCHAR(10) | UQ | sí |  |
| `cedula_especialidad` | VARCHAR(10) | UQ | sí |  |
| `telefono` | VARCHAR(15) |  | sí |  |
| `correo_electronico` | VARCHAR(100) |  | sí |  |

Restricciones: `curp ~ '^[A-Z]{4}[0-9]{6}[HM][A-Z]{5}[A-Z0-9][0-9]$'` · `puesto IN ('medico', 'enfermeria', 'laboratorista', 'tecnico_radiologo', 'quimico', 'farmaceutico', 'asistente_medica', 'trabajo_social', 'administrativo')` · `tipo_contrato IN ('base', 'confianza', 'eventual', 'sustituto', 'residente')` · `puesto <> 'medico' OR cedula_profesional IS NOT NULL` · `especialidad_id IS NULL OR cedula_especialidad IS NOT NULL` · `telefono ~ '^[0-9]{10}$'` · `correo_electronico ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'`

Cambios: Se quitan `consultorio_id` y `turno`: con `area_unidad_id` cerraban un triángulo (el área del consultorio es siempre la del médico, 559 de 559).

### Derechohabiencia

#### `derechohabiente`

**Responsabilidad:** Persona con derecho a atención médica.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `derechohabiente_id` | SERIAL | PK | no |  |
| **`nss`** | CHAR(11) |  | no | el beneficiario lleva el NSS de su titular |
| **`agregado_medico`** | VARCHAR(10) |  | no | campo normal, no calculado |
| `curp` | CHAR(18) | UQ | no | una fila por persona |
| `nombres` | VARCHAR(80) |  | no |  |
| `primer_apellido` | VARCHAR(60) |  | no |  |
| `segundo_apellido` | VARCHAR(60) |  | sí |  |
| `sexo` | CHAR(1) |  | no |  |
| `fecha_nacimiento` | DATE |  | no |  |
| `lugar_nacimiento` | VARCHAR(40) |  | sí |  |
| **`fecha_alta`** | DATE |  | no | alta en el IMSS (antes registro_beneficiario.fecha_alta) |
| **`fecha_defuncion`** | DATE |  | sí | faltaba |
| **`tipo_sangre`** | VARCHAR(3) |  | sí | viene de expediente |
| `calle` | VARCHAR(120) |  | no |  |
| `numero_exterior` | VARCHAR(10) |  | no |  |
| `numero_interior` | VARCHAR(10) |  | sí |  |
| `colonia` | VARCHAR(80) |  | no |  |
| `codigo_postal` | CHAR(5) |  | no |  |
| `ciudad` | VARCHAR(80) |  | sí |  |
| `municipio` | VARCHAR(80) |  | no |  |
| `estado` | VARCHAR(40) |  | no |  |
| `telefono` | VARCHAR(15) |  | sí |  |
| `correo_electronico` | VARCHAR(100) |  | sí |  |

Restricciones: `UNIQUE (nss, agregado_medico)` · `nss ~ '^[0-9]{11}$'` · `curp ~ '^[A-Z]{4}[0-9]{6}[HM][A-Z]{5}[A-Z0-9][0-9]$'` · `sexo IN ('H', 'M')` · `fecha_nacimiento <= CURRENT_DATE` · `fecha_alta >= fecha_nacimiento` · `fecha_defuncion IS NULL OR fecha_defuncion >= fecha_nacimiento` · `tipo_sangre IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')` · `codigo_postal ~ '^[0-9]{5}$'` · `telefono ~ '^[0-9]{10}$'` · `correo_electronico ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'`

Cambios: Absorbe `asegurado` (NSS) y el subtipo vacío `beneficiario`. Se quitan `identificado` y `senas_particulares` (el paciente sin identificar queda fuera del alcance) y `estatus` (la vigencia se calcula). Recibe `tipo_sangre` de `expediente`. Todo lo que era obligatorio «si está identificado» vuelve a ser `NOT NULL`.

#### `beneficiario`

**Responsabilidad:** Quién es beneficiario de quién y con qué parentesco.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `beneficiario_id` | SERIAL | PK | no |  |
| **`titular_id`** | INTEGER | FK → `derechohabiente` | no | quien da el derecho (antes asegurado_id) |
| **`familiar_id`** | INTEGER | FK → `derechohabiente` | no | quien lo recibe (antes beneficiario_id) |
| `parentesco` | VARCHAR(4) |  | no |  |
| **`fecha_baja`** | DATE |  | sí | fin del vínculo (antes fecha_fin_vigencia) |

Restricciones: `UNIQUE (titular_id, familiar_id)` · `titular_id <> familiar_id` · `parentesco IN ('CONY', 'CONC', 'UCIV', 'HIJO', 'HEST', 'HINC', 'PADR', 'MADR')`

Cambios: Es `registro_beneficiario` renombrada; sus dos llaves van a `derechohabiente`. `fecha_alta` pasa a `derechohabiente`.

#### `adscripcion`

**Responsabilidad:** Consultorio y turno asignados a la persona, con historial.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `adscripcion_id` | SERIAL | PK | no |  |
| `derechohabiente_id` | INTEGER | FK → `derechohabiente` | no |  |
| `consultorio_id` | INTEGER | FK → `consultorio` | no |  |
| `turno` | VARCHAR(10) |  | no |  |
| `fecha_inicio` | DATE |  | no |  |
| `fecha_fin` | DATE |  | sí |  |

Restricciones: `turno IN ('matutino', 'vespertino')` · `fecha_fin IS NULL OR fecha_fin >= fecha_inicio` · `UNIQUE (derechohabiente_id) WHERE fecha_fin IS NULL  (índice parcial: una adscripción vigente)`

Cambios: Sin cambios.

### Afiliación

#### `patron`

**Responsabilidad:** Quien paga cuotas por sus trabajadores.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `patron_id` | SERIAL | PK | no |  |
| `rfc` | VARCHAR(13) | UQ | no |  |
| `razon_social` | VARCHAR(150) |  | no |  |
| `calle` | VARCHAR(120) |  | no |  |
| **`numero_exterior`** | VARCHAR(10) |  | no | antes «numero» |
| `colonia` | VARCHAR(80) |  | no |  |
| `codigo_postal` | CHAR(5) |  | no |  |
| `ciudad` | VARCHAR(80) |  | sí |  |
| `municipio` | VARCHAR(80) |  | no |  |
| `estado` | VARCHAR(40) |  | no |  |
| `telefono` | VARCHAR(15) |  | sí |  |
| `correo_electronico` | VARCHAR(100) |  | sí |  |

Restricciones: `rfc ~ '^[A-ZÑ&]{3,4}[0-9]{6}[A-Z0-9]{3}$'` · `codigo_postal ~ '^[0-9]{5}$'` · `telefono ~ '^[0-9]{10}$'` · `correo_electronico ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'`

Cambios: `numero` se renombra `numero_exterior`, como en `derechohabiente`.

#### `registro_patronal`

**Responsabilidad:** Alta de un patrón ante una subdelegación.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `registro_patronal_id` | SERIAL | PK | no |  |
| `patron_id` | INTEGER | FK → `patron` | no |  |
| `subdelegacion_id` | INTEGER | FK → `subdelegacion` | no |  |
| `numero_registro` | CHAR(11) | UQ | no |  |
| `clase` | SMALLINT |  | no | clase de riesgo |
| `fraccion` | VARCHAR(5) |  | no |  |
| `prima` | NUMERIC(7,5) |  | no |  |
| **`estatus`** | VARCHAR(12) |  | no | antes «estado» |

Restricciones: `clase BETWEEN 1 AND 5` · `prima BETWEEN 0.00500 AND 0.15000` · `estatus IN ('vigente', 'suspendido', 'baja')`

Cambios: `estado` se renombra `estatus`: en las demás tablas «estado» es la entidad federativa.

#### `modalidad`

**Responsabilidad:** Tipo de aseguramiento (10, 13, 40…).

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `modalidad_id` | SERIAL | PK | no |  |
| `clave` | VARCHAR(5) | UQ | no |  |
| `regimen` | VARCHAR(20) |  | no |  |
| `descripcion` | TEXT |  | sí |  |
| `permite_beneficiarios` | BOOLEAN |  | no | dato de la ley; no genera disparador |

Restricciones: `regimen IN ('obligatorio', 'voluntario')`

Cambios: Sin cambios.

#### `afiliacion`

**Responsabilidad:** Relación laboral (o voluntaria) que da el derecho.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `afiliacion_id` | SERIAL | PK | no |  |
| **`derechohabiente_id`** | INTEGER | FK → `derechohabiente` | no | antes asegurado_id |
| `registro_patronal_id` | INTEGER | FK → `registro_patronal` | no |  |
| `modalidad_id` | INTEGER | FK → `modalidad` | no |  |
| `puesto_trabajo` | VARCHAR(80) |  | sí |  |
| **`fecha_alta`** | DATE |  | no | aviso de alta; antes fecha_inicio_vigencia |
| `fecha_fin_vigencia` | DATE |  | sí | cuotas pagadas hasta (voluntarios) |
| `fecha_baja` | DATE |  | sí | aviso de baja |

Restricciones: `fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= fecha_alta` · `fecha_baja IS NULL OR fecha_baja >= fecha_alta` · `UNIQUE (derechohabiente_id, registro_patronal_id) WHERE fecha_baja IS NULL  (índice parcial)`

Cambios: `asegurado_id` pasa a `derechohabiente_id`: asegurado es quien tiene afiliaciones. `fecha_inicio_vigencia` se renombra `fecha_alta`: el patrón presenta avisos de alta y de baja.

### Consulta y urgencias

#### `cita`

**Responsabilidad:** Una atención a una persona en un servicio.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `cita_id` | SERIAL | PK | no |  |
| `derechohabiente_id` | INTEGER | FK → `derechohabiente` | no | de quién es la atención |
| `area_unidad_id` | INTEGER | FK → `area_unidad` | no | servicio donde se atiende |
| `empleado_id` | INTEGER | FK → `empleado` | sí | médico que atiende |
| `fecha_hora` | TIMESTAMP |  | no |  |
| `motivo` | TEXT |  | sí |  |
| **`estatus`** | VARCHAR(12) |  | no | antes «estado» |

Restricciones: `estatus IN ('programada', 'en_atencion', 'atendida', 'cancelada', 'no_asistio')`

Cambios: Se quitan `cita_origen_id` (flujo del negocio), `consultorio_id` (cerraba un triángulo con el área) y `tipo` (sale del área: cada área tiene un solo tipo de cita). `derechohabiente_id` sigue siendo obligatorio: toda atención es de alguien y su nota queda en el expediente de esa persona. `estado` se renombra `estatus`.

#### `urgencia`

**Responsabilidad:** Cómo terminó una atención de urgencias.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `cita_id` | INTEGER | PK FK → `cita` | no |  |
| `fecha_hora_egreso` | TIMESTAMP |  | sí |  |
| `destino` | VARCHAR(20) |  | sí |  |

Restricciones: `destino IN ('alta_domicilio', 'hospitalizacion', 'traslado', 'alta_voluntaria', 'defuncion')`

Cambios: Sin cambios: subtipo de cita con datos propios y padre del triage.

#### `triage`

**Responsabilidad:** Clasificación de gravedad al llegar a urgencias.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `triage_id` | SERIAL | PK | no |  |
| `cita_id` | INTEGER | FK → `urgencia` | no |  |
| `fecha_hora_inicio` | TIMESTAMP |  | no |  |
| `fecha_hora_fin` | TIMESTAMP |  | sí |  |
| `color` | VARCHAR(8) |  | no |  |
| `apertura_ocular` | SMALLINT |  | sí | Glasgow |
| `respuesta_verbal` | SMALLINT |  | sí | Glasgow |
| `respuesta_motora` | SMALLINT |  | sí | Glasgow |

Restricciones: `color IN ('rojo', 'naranja', 'amarillo', 'verde', 'azul')` · `apertura_ocular BETWEEN 1 AND 4` · `respuesta_verbal BETWEEN 1 AND 5` · `respuesta_motora BETWEEN 1 AND 6` · `fecha_hora_fin IS NULL OR fecha_hora_fin >= fecha_hora_inicio`

Cambios: Se quita `motivo_atencion` (igual a `cita.motivo` en 4,114 de 4,114). Los signos vitales pasan a `signos_vitales`.

### Expediente clínico

#### `expediente`

**Responsabilidad:** Carpeta clínica de una persona: se abre una vez y se conserva.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `expediente_id` | SERIAL | PK | no |  |
| `derechohabiente_id` | INTEGER | FK → `derechohabiente` UQ | no | uno por persona |
| `fecha_apertura` | DATE |  | no |  |

Restricciones: `fecha_apertura <= CURRENT_DATE`

Cambios: Se queda, como aprobó el profesor: ligado al derechohabiente y con su fecha de apertura. Pierde `tipo_sangre` (pasa a `derechohabiente`) y las alergias y padecimientos (fuera del alcance). Su responsabilidad es guardar las notas médicas del paciente (reglas de negocio y NOM-004): cada nota lo referencia con `expediente_id`.

#### `nota_medica`

**Responsabilidad:** Lo que el médico escribe de una atención.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `nota_medica_id` | SERIAL | PK | no |  |
| **`cita_id`** | INTEGER | FK → `cita` | no | antes en nota_consulta y nota_urgencia |
| `expediente_id` | INTEGER | FK → `expediente` | no | el expediente que la guarda |
| `empleado_id` | INTEGER | FK → `empleado` | no | quien la elabora y firma |
| **`tipo`** | VARCHAR(20) |  | no | antes tipo_nota_id |
| `fecha_hora` | TIMESTAMP |  | no |  |
| `sintomas` | TEXT |  | sí |  |
| `diagnostico` | TEXT |  | no |  |
| `pronostico` | TEXT |  | sí |  |
| `recomendaciones` | TEXT |  | sí |  |

Restricciones: `tipo IN ('historia_clinica', 'inicial', 'evolucion', 'interconsulta', 'referencia_traslado', 'contrarreferencia', 'control_prenatal', 'control_nino_sano', 'control_cronico', 'salud_trabajo', 'choque_reanimacion', 'observacion', 'egreso')`

Cambios: Una sola tabla de notas: absorbe `nota_consulta` y `nota_urgencia` y se pega a la cita. Conserva `expediente_id`: el expediente guarda las notas del paciente, y la nota es el resultado de su cita (`cita_id`). Las dos deben ser de la misma persona (circuito justificado; lo exige un disparador). `empleado_id` se conserva: la NOM-004 (5.10) pide en toda nota el nombre de quien la elabora, y la de interconsulta la escribe el médico consultado, no el de la cita. `tipo_nota` pasa a la columna `tipo`: 13 valores, porque «de urgencias» sale de la cita.

#### `signos_vitales`

**Responsabilidad:** Una toma de signos vitales y somatometría durante una atención.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| **`signos_vitales_id`** | SERIAL | PK | no |  |
| **`cita_id`** | INTEGER | FK → `cita` | no |  |
| **`fecha_hora`** | TIMESTAMP |  | no |  |
| **`peso`** | NUMERIC(5,2) |  | sí | kg |
| **`talla`** | NUMERIC(3,2) |  | sí | m |
| **`presion_sistolica`** | SMALLINT |  | sí | mmHg; antes presion_arterial «120/80» |
| **`presion_diastolica`** | SMALLINT |  | sí | mmHg |
| **`temperatura`** | NUMERIC(4,1) |  | sí | °C |
| **`frecuencia_cardiaca`** | SMALLINT |  | sí | lpm |
| **`frecuencia_respiratoria`** | SMALLINT |  | sí | rpm; faltaba (NOM-004 6.1.2) |
| **`glucosa`** | SMALLINT |  | sí | mg/dL |
| **`saturacion_oxigeno`** | SMALLINT |  | sí | % |
| **`imc`** | NUMERIC(5,2) |  | generada | peso / talla² |

Restricciones: `peso > 0 AND peso <= 400` · `talla BETWEEN 0.30 AND 2.50` · `presion_sistolica BETWEEN 50 AND 300` · `presion_diastolica BETWEEN 20 AND 200` · `presion_diastolica < presion_sistolica` · `temperatura BETWEEN 30 AND 45` · `frecuencia_cardiaca BETWEEN 20 AND 250` · `frecuencia_respiratoria BETWEEN 4 AND 80` · `glucosa BETWEEN 10 AND 1000` · `saturacion_oxigeno BETWEEN 0 AND 100` · `imc GENERATED ALWAYS AS (CASE WHEN talla > 0 THEN round(peso / (talla * talla), 2) END) STORED`

Cambios: Tabla nueva: el único lugar de los signos vitales. No es un catálogo: cada fila es una medición, con su hora. Junta los 7 que estaban repetidos en `triage` y `nota_consulta`; cada triage o nota deja su propia toma. Gana `frecuencia_respiratoria`, que pide la NOM-004 y no estaba.

### Farmacia

#### `medicamento`

**Responsabilidad:** Medicamento del cuadro básico.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `medicamento_id` | SERIAL | PK | no |  |
| `nombre` | VARCHAR(120) |  | no |  |
| `presentacion` | VARCHAR(80) |  | no |  |
| `via_administracion` | VARCHAR(20) |  | no |  |

Restricciones: `UNIQUE (nombre, presentacion)` · `via_administracion IN ('oral', 'intravenosa', 'intramuscular', 'subcutanea', 'topica', 'inhalada', 'oftalmica', 'otica', 'rectal', 'sublingual')`

Cambios: Sin cambios.

#### `receta`

**Responsabilidad:** Prescripción emitida en una atención.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `receta_id` | SERIAL | PK | no |  |
| `cita_id` | INTEGER | FK → `cita` | no |  |
| `folio` | VARCHAR(20) | UQ | no |  |
| `fecha_expedicion` | TIMESTAMP |  | no |  |
| `fecha_surtido` | TIMESTAMP |  | sí |  |

Restricciones: `fecha_expedicion::date <= CURRENT_DATE` · `fecha_surtido IS NULL OR fecha_surtido >= fecha_expedicion`

Cambios: Se quitan `farmacia_id` (siempre la farmacia de la unidad de la cita: 10,264 de 10,264), `horas_limite` (siempre 72: política) y `fecha_hora_limite` (salía de ella).

#### `detalle_receta`

**Responsabilidad:** Un medicamento recetado y cuánto se surtió.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `detalle_receta_id` | SERIAL | PK | no |  |
| `receta_id` | INTEGER | FK → `receta` | no |  |
| `medicamento_id` | INTEGER | FK → `medicamento` | no |  |
| `dosis` | VARCHAR(40) |  | no |  |
| `frecuencia` | VARCHAR(40) |  | no |  |
| `duracion_dias` | SMALLINT |  | no |  |
| `cantidad` | SMALLINT |  | no |  |
| `cantidad_surtida` | SMALLINT |  | no |  |

Restricciones: `UNIQUE (receta_id, medicamento_id)` · `duracion_dias > 0` · `cantidad > 0` · `cantidad_surtida BETWEEN 0 AND cantidad`

Cambios: Sin cambios.

### Laboratorio y gabinete

#### `estudio`

**Responsabilidad:** Estudio de laboratorio o gabinete que se puede pedir.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `estudio_id` | SERIAL | PK | no |  |
| `area_medica_id` | INTEGER | FK → `area_medica` | no | laboratorio o gabinete |
| `nombre` | VARCHAR(120) | UQ | no |  |
| **`preparacion`** | TEXT |  | sí | qué hace el paciente antes (ayuno…); antes «indicaciones» |

Cambios: Se quita `tipo`: es la categoría de su área (74 de 74). `indicaciones` se renombra `preparacion`: en `egreso` «indicaciones» son órdenes médicas.

#### `parametro`

**Responsabilidad:** Valor que se mide y su rango de referencia.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `parametro_id` | SERIAL | PK | no |  |
| `nombre` | VARCHAR(80) |  | no |  |
| `unidad_medida` | VARCHAR(20) |  | sí |  |
| `sexo` | CHAR(1) |  | no | H, M o A (ambos) |
| `edad_min` | SMALLINT |  | no |  |
| `edad_max` | SMALLINT |  | sí |  |
| `valor_ref_min` | NUMERIC(10,3) |  | sí |  |
| `valor_ref_max` | NUMERIC(10,3) |  | sí |  |
| `valor_ref_texto` | VARCHAR(80) |  | sí |  |

Restricciones: `UNIQUE (nombre, sexo, edad_min)` · `sexo IN ('H', 'M', 'A')` · `edad_min >= 0` · `edad_max IS NULL OR edad_max >= edad_min` · `valor_ref_min IS NULL OR valor_ref_max IS NULL OR valor_ref_min <= valor_ref_max`

Cambios: Sin cambios (simplificación que ya hizo el equipo).

#### `bloque`

**Responsabilidad:** Sección de un informe de resultados (Fórmula Roja, Química Sanguínea…).

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `bloque_id` | SERIAL | PK | no |  |
| `nombre` | VARCHAR(80) | UQ | no |  |

Cambios: Se queda: 12 de sus 34 nombres se usan en varios estudios, y como tabla el nombre se escribe una sola vez.

#### `detalle_estudio`

**Responsabilidad:** Qué parámetros lleva un estudio y en qué sección del informe.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `detalle_estudio_id` | SERIAL | PK | no |  |
| `estudio_id` | INTEGER | FK → `estudio` | no |  |
| `parametro_id` | INTEGER | FK → `parametro` | no |  |
| `bloque_id` | INTEGER | FK → `bloque` | sí | sección del informe |

Restricciones: `UNIQUE (estudio_id, parametro_id)`

Cambios: Sin cambios.

#### `solicitud_estudio`

**Responsabilidad:** Orden de estudios emitida en una atención.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `solicitud_estudio_id` | SERIAL | PK | no |  |
| `cita_id` | INTEGER | FK → `cita` | no |  |
| **`folio`** | VARCHAR(20) | UQ | no | antes «folio_solicitud» |
| `fecha_orden` | DATE |  | no |  |
| `diagnostico_presuntivo` | TEXT |  | no | sospecha que motiva el estudio |
| `fecha_hora_admision` | TIMESTAMP |  | sí | llegada del paciente al laboratorio |
| **`estatus`** | VARCHAR(12) |  | no | antes «estado» |

Restricciones: `estatus IN ('solicitada', 'recibida', 'en_proceso', 'completada', 'cancelada')`

Cambios: Se quitan `area_unidad_id` (es el área del estudio en la unidad de la cita), `empleado_captura_id` (quién tecleó la orden), `tipo_solicitud` (sale de los estudios) y `complemento_diagnostico` (nunca se llena). `folio_solicitud` y `estado` se renombran `folio` y `estatus`, como en las demás tablas.

#### `detalle_solicitud`

**Responsabilidad:** Un estudio pedido, quién lo hizo y su avance.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `detalle_solicitud_id` | SERIAL | PK | no |  |
| `solicitud_estudio_id` | INTEGER | FK → `solicitud_estudio` | no |  |
| `estudio_id` | INTEGER | FK → `estudio` | no |  |
| `empleado_realiza_id` | INTEGER | FK → `empleado` | sí |  |
| `empleado_libera_id` | INTEGER | FK → `empleado` | sí |  |
| `metodo` | VARCHAR(80) |  | sí |  |
| `fecha_hora_realizacion` | TIMESTAMP |  | sí |  |
| **`fecha_hora_liberacion`** | TIMESTAMP |  | sí | antes «fecha_hora_validacion» |
| `fecha_hora_entrega` | TIMESTAMP |  | sí |  |
| **`interpretacion`** | TEXT |  | sí | informe de gabinete; lo escribe quien libera |
| **`archivo`** | VARCHAR(255) |  | sí | ruta de la imagen (DICOM) o del informe (PDF) |

Restricciones: `UNIQUE (solicitud_estudio_id, estudio_id)` · `(empleado_realiza_id IS NULL) = (fecha_hora_realizacion IS NULL)` · `(empleado_libera_id IS NULL) = (fecha_hora_liberacion IS NULL)` · `liberación ≥ realización y entrega ≥ liberación, cada paso exige el anterior (igual que hoy)`

Cambios: Absorbe `detalle_gabinete` (interpretación y archivo) y elimina `detalle_laboratorio`, que solo tenía la llave. Se quita `area_unidad_id`: es el área del estudio en la unidad de la cita (6,365 de 6,365). Nuevo `UNIQUE (solicitud_estudio_id, estudio_id)`: ningún estudio se repite en una orden. `fecha_hora_validacion` se renombra `fecha_hora_liberacion`, para que case con `empleado_libera_id`.

#### `resultado`

**Responsabilidad:** Valor obtenido de un parámetro en un estudio pedido.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `resultado_id` | SERIAL | PK | no |  |
| `detalle_solicitud_id` | INTEGER | FK → `detalle_solicitud` | no |  |
| **`parametro_id`** | INTEGER | FK → `parametro` | no | antes detalle_estudio_id |
| `valor_numerico` | NUMERIC(10,3) |  | sí |  |
| `valor_texto` | VARCHAR(80) |  | sí |  |

Restricciones: `UNIQUE (detalle_solicitud_id, parametro_id)` · `valor_numerico IS NOT NULL OR valor_texto IS NOT NULL`

Cambios: Apunta a `detalle_solicitud` (ya no a `detalle_laboratorio`) y a `parametro` (ya no a `detalle_estudio`): el estudio se guardaba dos veces y formaba un cuadrado.

### Hospitalización

#### `ingreso`

**Responsabilidad:** Entrada de una persona a hospitalización.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `ingreso_id` | SERIAL | PK | no |  |
| `cita_id` | INTEGER | FK → `cita` | no | atención que lo origina |
| `fecha_hora_ingreso` | TIMESTAMP |  | no |  |
| `via_procedencia` | VARCHAR(20) |  | no |  |
| `diagnostico_ingreso` | TEXT |  | no |  |

Restricciones: `via_procedencia IN ('urgencias', 'consulta_externa', 'traslado', 'programado')`

Cambios: Se quita `motivo_ingreso`: igual a `cita.motivo` en 704 de 704.

#### `egreso`

**Responsabilidad:** Salida de hospitalización.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `egreso_id` | SERIAL | PK | no |  |
| `ingreso_id` | INTEGER | FK → `ingreso` UQ | no |  |
| **`fecha_hora_egreso`** | TIMESTAMP |  | no | antes «fecha_hora» |
| `tipo_egreso` | VARCHAR(20) |  | no |  |
| `diagnostico_egreso` | TEXT |  | no |  |
| `condicion_clinica` | VARCHAR(20) |  | sí | vacía si fue defunción |
| `indicaciones` | TEXT |  | sí |  |
| `persona_recibe` | VARCHAR(120) |  | sí |  |

Restricciones: `tipo_egreso IN ('curacion', 'mejoria', 'traslado', 'alta_voluntaria', 'fuga', 'defuncion')` · `condicion_clinica IN ('mejorado', 'estable', 'delicado', 'grave')` · `(tipo_egreso = 'defuncion') = (condicion_clinica IS NULL)`

Cambios: La defunción queda solo en `tipo_egreso`: `condicion_clinica` pierde `'fallecido'` y queda vacía. `fecha_hora` se renombra `fecha_hora_egreso`, como `ingreso.fecha_hora_ingreso`.

#### `cama`

**Responsabilidad:** Cama de un servicio.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `cama_id` | SERIAL | PK | no |  |
| `area_unidad_id` | INTEGER | FK → `area_unidad` | no |  |
| `numero` | VARCHAR(10) |  | no |  |
| `censable` | BOOLEAN |  | no |  |
| **`estatus`** | VARCHAR(15) |  | no | antes «estado_operativo»; ocupada se calcula |

Restricciones: `UNIQUE (area_unidad_id, numero)` · `estatus IN ('disponible', 'mantenimiento', 'bloqueada')`

Cambios: Se quita `ubicacion` (siempre «Sala 1»; ya existe `area_unidad.piso_ala`) y el valor `'ocupada'` (sale de `asigna`). `estado_operativo` se renombra `estatus`.

#### `asigna`

**Responsabilidad:** Qué cama ocupó un ingreso y cuándo.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `asigna_id` | SERIAL | PK | no |  |
| `ingreso_id` | INTEGER | FK → `ingreso` | no |  |
| `cama_id` | INTEGER | FK → `cama` | no |  |
| `fecha_hora_inicio` | TIMESTAMP |  | no |  |
| `fecha_hora_fin` | TIMESTAMP |  | sí |  |
| `motivo_cambio` | VARCHAR(120) |  | sí |  |

Restricciones: `fecha_hora_fin IS NULL OR fecha_hora_fin > fecha_hora_inicio` · `EXCLUDE USING gist (cama_id WITH =, tsrange(fecha_hora_inicio, fecha_hora_fin) WITH &&)` · `UNIQUE (cama_id) WHERE fecha_hora_fin IS NULL` · `UNIQUE (ingreso_id) WHERE fecha_hora_fin IS NULL`

Cambios: Sin cambios.

#### `medico_trata`

**Responsabilidad:** Médicos que atienden un ingreso y en qué papel.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `medico_trata_id` | SERIAL | PK | no |  |
| `ingreso_id` | INTEGER | FK → `ingreso` | no |  |
| `empleado_id` | INTEGER | FK → `empleado` | no |  |
| `rol` | VARCHAR(20) |  | no |  |
| `fecha_hora_inicio` | TIMESTAMP |  | no |  |
| `fecha_hora_fin` | TIMESTAMP |  | sí |  |

Restricciones: `rol IN ('tratante', 'residente', 'interconsultante')` · `fecha_hora_fin IS NULL OR fecha_hora_fin >= fecha_hora_inicio`

Cambios: Sin cambios.

### Incapacidades

#### `incapacidad`

**Responsabilidad:** Días de reposo autorizados en una atención.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `incapacidad_id` | SERIAL | PK | no |  |
| `cita_id` | INTEGER | FK → `cita` | no |  |
| `serie_folio` | VARCHAR(20) | UQ | no |  |
| **`ramo_seguro`** | VARCHAR(3) |  | no | antes ramo_seguro_id |
| **`tipo`** | VARCHAR(3) |  | no | antes tipo_incapacidad_id |
| `fecha_expedicion` | DATE |  | no |  |
| `fecha_inicio` | DATE |  | no |  |
| `dias_autorizados` | SMALLINT |  | no |  |
| `fecha_fin` | DATE |  | generada | fecha_inicio + dias - 1 |
| `documento_identificacion` | VARCHAR(30) |  | sí |  |
| `numero_identificacion` | VARCHAR(30) |  | sí |  |

Restricciones: `ramo_seguro IN ('EG', 'RT', 'MAT')` · `tipo IN ('INI', 'SUB', 'REC')` · `fecha_expedicion <= CURRENT_DATE` · `dias_autorizados > 0` · `fecha_fin GENERATED ALWAYS AS (fecha_inicio + dias_autorizados - 1) STORED` · `documento_identificacion IN ('INE', 'pasaporte', 'cedula_profesional', 'licencia')` · `(documento_identificacion IS NULL) = (numero_identificacion IS NULL)`

Cambios: `ramo_seguro` y `tipo_incapacidad` pasan a columnas con CHECK (3 valores cada una). Se quitan `incapacidad_inicial_id` (flujo del negocio) y `empleado_autoriza_id` (es el médico de la cita: 1,000 de 1,000). `cubre_empleo` se quita: los empleos amparados son las afiliaciones vigentes al inicio (1,000 de 1,000).
<!-- /TABLAS -->

## 7. Relaciones y circuitos

Las 49 llaves son binarias. Se cuentan como circuitos las vueltas independientes del conjunto de llaves, igual
que en `02_…`. Pasan de 22 a 12, y cada uno guarda dos hechos distintos:

| # | Circuito | Forma | Por qué se conserva |
|---|---|---|---|
| 1 | `beneficiario` ⇉ `derechohabiente` | dos llaves | Dos papeles, titular y familiar. Es la solución del profesor |
| 2 | `detalle_solicitud` ⇉ `empleado` | dos llaves | Quien realiza y quien libera (son distintos en 2,687 estudios) |
| 3 | `cita` → `empleado` → `area_unidad` ← `cita` | triángulo | Dónde fue la atención contra dónde trabaja hoy el médico (distintos en 628 urgencias pediátricas) |
| 4 | `nota_medica` → `empleado` ← `cita` ← `nota_medica` | triángulo | Quien escribe la nota contra quien atendió: lo exige la NOM-004 (5.10) y la interconsulta la firma otro médico (6.3) |
| 5 | `detalle_solicitud` → `empleado` ← `cita` ← `solicitud_estudio` | cuadrado | Personal de laboratorio contra el médico que ordenó |
| 6 | `medico_trata` → `empleado` ← `cita` ← `ingreso` | cuadrado | Médicos del internamiento contra el de la cita (distintos en 637 de 704) |
| 7 | `resultado` → `parametro` ← `detalle_estudio` → `estudio` ← `detalle_solicitud` | 5 tablas | Medición contra catálogo. Antes era un cuadrado que guardaba el estudio dos veces |
| 8 | `adscripcion` → `consultorio` → `area_unidad` ← `cita` → `derechohabiente` | 5 tablas | Consultorio asignado contra dónde se atendió |
| 9 | `asigna` → `cama` → `area_unidad` ← `cita` ← `ingreso` | 5 tablas | Dónde está la cama contra dónde se originó el ingreso |
| 10 | `detalle_solicitud` → `estudio` → `area_medica` ← `area_unidad` ← `cita` ← `solicitud_estudio` | 6 tablas | Catálogo de estudios contra lugar de atención |
| 11 | `afiliacion` → `registro_patronal` → `subdelegacion` → `organo_desconcentrado` ← `unidad_medica` ← `area_unidad` ← `cita` → `derechohabiente` | 8 tablas | Dónde cotiza contra dónde se atiende |
| 12 | `nota_medica` → `expediente` → `derechohabiente` ← `cita` ← `nota_medica` | cuadrado | El expediente guarda las notas del paciente y la nota es el resultado de su cita. Un disparador exige que las dos llaves sean de la misma persona |

Quitar cualquiera obliga a perder un dato. Los dos triángulos (3 y 4) solo se quitarían dejando de guardar dónde
trabaja cada empleado, dónde fue cada cita o quién escribió cada nota.

Circuitos que se eliminan con v16:
- asegurado y beneficiario por dos caminos;
- cita y consultorio;
- empleado y consultorio;
- incapacidad y su médico;
- solicitud y su área, y quién capturó;
- detalle y su área;
- receta y farmacia, y farmacia y almacena;
- `cubre_empleo`;
- el cuadrado de `resultado`.

## 8. Reglas: qué cuida la base y qué la aplicación

La base cuida lo de la sección 6: llaves, `UNIQUE`, `NOT NULL`, listas y formatos con `CHECK`, coherencia dentro
de la fila, y el `EXCLUDE` de `asigna`. La página 2 del diagrama lo resume por módulo.

Disparadores de `sql/11_reglas.sql` que ya no hacen falta:

| Por qué | Reglas |
|---|---|
| Desaparece lo que vigilaban | Subtipos disjuntos de órgano, asegurado y beneficiario; toda nota y todo detalle con su subtipo; urgencia solo en citas de tipo urgencia (ya no hay `cita.tipo`) |
| Son del negocio (`02_…`, §3.2) | Quién puede atender, tratar, redactar, autorizar, realizar o liberar según su puesto; la farmacia solo surte lo que almacena; la modalidad debe admitir beneficiarios; solo un asegurado con empleo vigente recibe incapacidad; categorías de las áreas que reciben estudios; camas solo en áreas que las admiten; todo ingreso con cama |
| Política que hoy es un `CHECK` | La receta se surte dentro de 72 horas |

Siguen como preguntas (`02_…`, §3.3): que el egreso no sea anterior al ingreso, que un paciente no tenga dos
ingresos abiertos y que el parámetro del resultado sea del estudio pedido. Las tres cruzan tablas.

Lo que se calcula en vistas y no se guarda:

- Tipo de cita: `urgencias` → urgencia, `medicina_familiar` → medicina familiar, otra categoría → especialidad.
- Edad y vigencia del derechohabiente: afiliación vigente propia o de su titular, las ocho semanas de conservación
  de derechos (Ley del Seguro Social, art. 109) y la fecha de defunción.
- Cama ocupada: tiene una asignación sin `fecha_hora_fin`.
- Empleos que ampara una incapacidad: afiliaciones vigentes en `fecha_inicio`.
- Tipo de estudio y de solicitud: categoría del área del estudio.
- Glasgow total y fecha límite de la receta. El límite es política y queda solo como vista informativa.
- Contenido del expediente: sus notas, y los signos de las citas de la persona.

Columnas generadas (dependen solo de su fila): `signos_vitales.imc` e `incapacidad.fecha_fin`.

## 9. Cómo aplicarlo

Cuando el profesor apruebe, se aplica con la skill `cambiar-modelo`, que recorre todos los archivos afectados. Lo
particular de v16 es esto.

### Orden de creación

<!-- ORDEN -->
1. `organo_desconcentrado`
2. `subdelegacion`
3. `tipo_unidad_medica`
4. `unidad_medica`
5. `area_medica`
6. `area_unidad`
7. `consultorio`
8. `especialidad`
9. `empleado`
10. `derechohabiente`
11. `beneficiario`
12. `adscripcion`
13. `patron`
14. `registro_patronal`
15. `modalidad`
16. `afiliacion`
17. `cita`
18. `urgencia`
19. `triage`
20. `expediente`
21. `nota_medica`
22. `signos_vitales`
23. `medicamento`
24. `receta`
25. `detalle_receta`
26. `estudio`
27. `parametro`
28. `bloque`
29. `detalle_estudio`
30. `solicitud_estudio`
31. `detalle_solicitud`
32. `resultado`
33. `ingreso`
34. `egreso`
35. `cama`
36. `asigna`
37. `medico_trata`
38. `incapacidad`
<!-- /ORDEN -->

### De los datos de hoy a v16

| Tabla v16 | Cómo se llena |
|---|---|
| `organo_desconcentrado` | `tipo` según el subtipo; `nombre_director` de `ooad.nombre_director` (en UMAE queda vacío); `telefono` del subtipo; `estado` de `ooad.estado_ubicacion`; `especialidad_principal` de `umae` |
| `area_medica` | «Medicina Familiar» pasa a la categoría `medicina_familiar` |
| `derechohabiente` | `nss`: el propio si es asegurado; si no, el de su titular. `agregado_medico`: se guarda una vez con la fórmula de hoy (`v_asegurado`, `v_registro_beneficiario`). `fecha_alta`: la primera entre sus afiliaciones y sus registros de beneficiario. `tipo_sangre` de `expediente`. `fecha_defuncion` del egreso o la urgencia con defunción (52 personas) |
| `beneficiario` | De `registro_beneficiario`: una fila por par titular-familiar, la más reciente (hoy hay 807 pares repetidos, porque `HIJO` pasa a `HEST`). `fecha_baja` es su `fecha_fin_vigencia` |
| `afiliacion` | `derechohabiente_id` = `asegurado_id` (es el mismo número); `fecha_alta` = `fecha_inicio_vigencia` |
| `expediente` | Igual que hoy, sin `tipo_sangre` |
| `cita` | Se quitan tres columnas; `estado` pasa a `estatus` |
| `signos_vitales` | Una toma por cada `nota_consulta`, con la `fecha_hora` de la nota, y una por cada `triage`, con su `fecha_hora_inicio`. La presión se separa por la `/`. `frecuencia_respiratoria` queda vacía hasta que el generador la produzca |
| `nota_medica` | `cita_id` del subtipo, `tipo` con la tabla de la sección 5 y el mismo `empleado_id` |
| `detalle_solicitud` | `interpretacion` y `archivo` de `detalle_gabinete` |
| `resultado` | `parametro_id` es el de su `detalle_estudio` |
| `egreso`, `cama` | `'fallecido'` pasa a vacío; `'ocupada'` pasa a `'disponible'` |
| `incapacidad` | `ramo_seguro` y `tipo` son la `clave` de sus catálogos |
| Renombres | Los de la sección 4 |

Al probar `UNIQUE (nss, agregado_medico)` con los datos de hoy aparece **un choque**: dos hijas del titular con
NSS `00017900028`, nacidas en 2016, quedan con `F2016OHIJO`. Las constancias reales parecen empezar con un dígito
(«1M1987OR»), que podría distinguirlas (pregunta 2 de la sección 10).

Los datos ficticios tienen además errores que conviene corregir al migrar (ver las observaciones):
- CURP sin entidad de nacimiento;
- gabinete liberado por técnicos;
- pensionados con el IMSS como patrón;
- modalidad 34 después de 2022.

### Comprobar

1. `python3 .claude/skills/revisar-diseno/revisar.py` sobre el SQL nuevo: debe dar 38 tablas, 271 columnas, 49
   llaves y 12 circuitos.
2. `python3 Desarrollo/diagrama/modelo_v16.py` debe terminar con «0 tramos sobre tablas, 0 tramos encimados».
3. Copiar el diagrama aprobado a `modelo/IMSS_relacional_v16.drawio` y apuntar `datos/verificar_modelo.py` a él.
4. No levantar el contenedor sin permiso.

## 10. Decisiones por confirmar

El diagrama usa la primera opción de cada fila. Si se elige la alternativa, se cambia en `modelo_v16.py` y se
vuelve a generar.

| # | Tema | Propuesta (en el diagrama) | Alternativa | Qué cambia |
|---|---|---|---|---|
| 1 | Médico de cada consultorio y turno | Se quita | Recuperar `empleado.consultorio_id` y `turno`, con `UNIQUE (consultorio_id, turno)` | Es lo que la persona conoce como «su médico familiar». Cuesta +1 llave y un triángulo redundante. La consulta «médico familiar» de `sql/32` depende de esto |
| 2 | Agregado médico | `UNIQUE (nss, agregado_medico)` y un agregado que distinga a gemelos | Sin `UNIQUE` | Hay un choque en los datos de hoy |
| 3 | Misma persona como asegurado y como beneficiario (727 casos) | Una fila por persona (CURP única), con su NSS propio y su vínculo en `beneficiario` | Una fila por cada NSS, como sugirió el profesor | Con la alternativa, la CURP deja de ser única y la persona tiene dos expedientes |
| 4 | Fin del vínculo de beneficiario | `beneficiario.fecha_baja`: el divorcio o el fin de estudios son hechos | Quitarla, como sugirió el profesor | 2,971 de 3,816 registros tienen fin |
| 5 | Signos vitales | Tabla `signos_vitales`, una fila por toma | Columnas en `nota_medica` | La alternativa no tiene dónde poner las tomas del triage ni las de enfermería |
| 6 | Órganos desconcentrados | Una tabla con `tipo` | `ooad` y `umae` como subtipos, sin las columnas repetidas | +2 tablas y +2 llaves; los circuitos no cambian |
| 7 | Consultorio de la cita | Se quita | Conservarlo | +1 llave y +1 triángulo |
| 8 | Empleos amparados | Se calculan | Conservar `cubre_empleo` | +1 tabla, +2 llaves y +1 circuito |
| 9 | Tipo de cita | Sale del área (`medicina_familiar` nuevo en `categoria`) | Conservar `cita.tipo` | Sin cambio de llaves; `tipo` podría contradecir al área |
| 10 | Dos finales en `afiliacion` | Se conservan `fecha_fin_vigencia` y `fecha_baja` | Dejar solo `fecha_baja` | `fecha_fin_vigencia` está en 152 filas, siempre 2027-07-31 |
| 11 | Paciente sin identificar | Fuera del alcance: toda cita es de un derechohabiente | Registro temporal que después se une al definitivo | La alternativa obliga a que NSS, CURP y nombre admitan vacíos |
| 12 | Hospitalización | Solo correcciones evidentes | Lo que diga el profesor en la siguiente revisión | Las notas diarias de hospitalización hoy colgarían de la cita que originó el ingreso |
