# Guía del modelo relacional v20

Parte de la v19 (la v18 más la cita en que se realiza cada estudio, `detalle_solicitud.cita_id`; su guía quedó en el historial de git, hasta el commit 6f46c72)
y de la observación del profesor del 8 de diciembre sobre `estudio.area_medica_id`: «este no va aquí» ([09](09_reunion_08_dic.md)
§ 2.1). Cambia una sola cosa: **el estudio guarda su tipo, no un área**. Es el modelo que se queda, salvo lo que decida el
profesor (ver «Lo que sigue abierto»). Además, el diagrama se dibuja de otra forma (ver «El diagrama»).

| Tabla | Cambio |
|---|---|
| `estudio` | Se quita `area_medica_id` (FK → `area_medica`) y vuelve `tipo` (`laboratorio` o `gabinete`), con un `CHECK` |

## Qué cambia en el modelo

- **El estudio no es de un área.** Un examen general de orina lo pueden pedir urología, ginecología o medicina familiar, y
  lo puede hacer más de un laboratorio. El área que **pide** sale de la cita de la solicitud
  (`solicitud_estudio.cita_id` → `cita.area_unidad_id`); la que lo **realiza**, de su cita de realización
  (`detalle_solicitud.cita_id`).
- **`tipo` sirve para lo que la base ya hacía con el área:** cómo se libera un estudio (el de gabinete, con su
  interpretación; el de laboratorio, sin ella) y en qué citas se puede agendar (uno de gabinete no va a una cita de
  laboratorio). El zip de catálogos trae el área del estudio; al cargarlo se guarda la categoría de esa área como `tipo`.
- **Sale una llave foránea y, con ella, dos circuitos** (los que pasaban por `estudio → area_medica`), y la justificación
  «catálogo de estudios contra el lugar de la atención». Quedan 47 llaves y 12 circuitos, todos justificados.
- **El disparador de `estudio` ya no hace falta:** lo cubre el `CHECK`. `v_estudio` se conserva (ahora es `SELECT e.*`) para
  las consultas que la usan, y `v_solicitud_estudio.tipo_solicitud` toma el tipo de la columna.
- **Los datos no cambian:** el generador sigue leyendo del zip el área habitual de cada estudio para agendar su cita.

## El diagrama

El v20 se dibuja con otras reglas que el v19 (y que el v15–v18), pensadas para poder moverlo y leerlo:

- **Las líneas están pegadas a las filas.** Cada una sale de la fila de su llave foránea y llega a la fila de la llave
  primaria que referencia, así que al mover una tabla la línea la sigue. En el v19 las líneas eran poligonales, con 110
  puntos fijos entre las 48, y se quedaban atrás al mover una tabla; en el v20 solo 10 de las 47 llevan puntos (los justos
  para rodear las tablas que draw.io atravesaría) y las otras 37 no llevan ninguno.
- **Son ortogonales** (solo horizontales y verticales), sin los saltos en arco que el v19 dibujaba donde dos líneas se
  cruzaban. Para cambiar el camino de una se arrastra su segmento.
- **Cada línea dice su cardinalidad**, «tabla referenciada : tabla con la llave foránea» (`1 : 0..N`, `0..1 : 0..N`,
  `1 : 0..1`), y trae la pata de gallo en los extremos.
- **El color de la línea es el del módulo** de la tabla que lleva la llave foránea.
- **El acomodo es el del v19**: los módulos y las tablas de cada módulo están en el mismo lugar que en el v19, para no tener
  que reaprender el dibujo. Con ese acomodo, 10 líneas atravesarían una tabla si draw.io las trazara solo; esas llevan
  puntos de ayuda y, medido con el motor de draw.io, ninguna de las 47 atraviesa una tabla.
- **Se genera con `Desarrollo/diagrama/modelo_v20.py`**, que prevé el camino que dibuja draw.io para escoger el lado por
  el que sale cada línea y, solo cuando ese camino atravesaría una tabla, calcula uno con puntos que la rodea.

Lo que no se puede evitar: sin puntos fijos draw.io no esquiva las tablas, así que si se mueve una tabla de lugar una línea
puede pasar por encima de otra (y las 10 con puntos no siguen a su tabla); se arregla arrastrando su segmento o volviendo a
generar el dibujo. Varias líneas de una misma tabla que salen por el mismo lado comparten unos píxeles, y las que llegan a
una misma llave (`cita_id`, `matricula`) se juntan en un tronco.

## A tener en cuenta

- **Reprogramar.** Si el paciente falta, la cita queda `no_asistio` (o `cancelada`) y el estudio apunta a la nueva: la
  anterior se queda sin estudios. No es error (la revisión «cita de laboratorio sin estudios» solo exige estudios a las
  citas vigentes). Se pierde el rastro de que esa cita era para eso; si importara, haría falta un historial.
- **Un estudio, una cita.** Un estudio en varias sesiones (orina de 24 horas) solo guarda una.
- **Qué área hace qué estudio.** La base exige que la cita sea de laboratorio o de gabinete según el tipo del estudio; no
  exige un área en particular, porque el estudio ya no pertenece a ninguna.

## Lo que sigue abierto (no cambia en v20)

Todo esto espera al profesor o al equipo; el modelo no se tocó para no adelantarlo.

| Tema | Hoy | Dónde está |
|---|---|---|
| Signos vitales en el módulo de consulta | la llave a la cita es correcta; la tabla está en el módulo de expediente | [09](09_reunion_08_dic.md) § 2 |
| Regla de las 72 horas para surtir | `receta.fecha_surtido >= fecha_expedicion`, sin tope | [09](09_reunion_08_dic.md) § 2 |
| Sustancias activas del medicamento | solo en `medicamento.nombre`, separadas por « / » (la comparación con el Cuadro Básico está en [09](09_reunion_08_dic.md) § 2.6) | [09](09_reunion_08_dic.md) § 2 |
| Confirmar con el profesor `detalle_solicitud.cita_id` y `estudio.tipo` | aplicados según lo dicho en la reunión; falta su visto bueno | [09](09_reunion_08_dic.md) § 2.2 |

## Tamaño

<!-- CONTEO -->
| | Tablas | Columnas | Llaves foráneas | Circuitos |
|---|---|---|---|---|
| v17 | 36 | 266 | 47 | 12 |
| v18 | 36 | 262 | 47 | 12 |
| v19 | 36 | 263 | 48 | 13 |
| v20 | 36 | 264 | 47 | 12 |
| **v20 + estudios (R11)** | **40** | **279** | **52** | **13** |
<!-- /CONTEO -->

> **Módulo de estudios (R11).** El v20 de arriba y las fichas de abajo son anteriores al módulo del usuario; el dibujo
> (`modelo/IMSS_relacional_v20.drawio`) y `docs/esquema-relacional.md` ya lo traen. `estudio` pierde `tipo` y gana `clave`,
> `nivel_atencion_minimo` y `preparacion` (obligatoria); nacen `estudio_laboratorio` (`grupo`, `muestra`) y `estudio_gabinete`
> (`modalidad`, `medio_contraste`), con `estudio_id` como PK y FK a `estudio`; `detalle_estudio` apunta a `estudio_laboratorio`;
> `solicitud_estudio` usa `solicitud_estudio_id` como PK (el `folio` queda `UNIQUE`) y `detalle_solicitud.solicitud_estudio_id`
> es su FK. Dos tablas y cinco llaves más que el v20; los circuitos pasan a 13.

## Tablas

En negritas, las columnas que cambian en v20.

<!-- TABLAS -->
### Organización y unidades médicas

#### `organo_desconcentrado`

**Responsabilidad:** De quién depende una unidad médica: una delegación (OOAD) o una UMAE.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `organo_id` | SERIAL | PK | no |  |
| `tipo` | VARCHAR(4) |  | no | 'OOAD' o 'UMAE'; sustituye a las tablas ooad y umae |
| `nombre` | VARCHAR(120) | UQ | no |  |
| `nombre_director` | VARCHAR(120) |  | sí | viene de ooad.nombre_director y umae.director |
| `telefono` | VARCHAR(15) |  | sí | viene de ooad y umae |
| `estado` | VARCHAR(40) |  | sí | solo OOAD: entidad que atiende (antes ooad.estado_ubicacion) |
| `especialidad_principal` | VARCHAR(80) |  | sí | solo UMAE (antes umae.especialidad_principal) |

Restricciones: `tipo IN ('OOAD', 'UMAE')` · `(tipo = 'OOAD') = (estado IS NOT NULL)` · `tipo = 'UMAE' OR especialidad_principal IS NULL` · `telefono ~ '^[0-9]{10}$'`

Cambios: Sin cambios respecto a v19.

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

Cambios: Sin cambios respecto a v19.

#### `tipo_unidad_medica`

**Responsabilidad:** Clase de unidad médica y su nivel de atención.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `clave` | VARCHAR(10) | PK | no | sustituye a tipo_unidad_medica_id |
| `nombre` | VARCHAR(80) |  | no |  |
| `nivel_atencion` | SMALLINT |  | no | 1, 2 o 3 |

Restricciones: `nivel_atencion IN (1, 2, 3)`

Cambios: Sin cambios respecto a v19.

#### `unidad_medica`

**Responsabilidad:** Un lugar del IMSS que atiende pacientes.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `unidad_medica_id` | SERIAL | PK | no |  |
| `tipo_unidad_medica_clave` | VARCHAR(10) | FK → `tipo_unidad_medica` | no | antes tipo_unidad_medica_id |
| `organo_id` | INTEGER | FK → `organo_desconcentrado` | no |  |
| `numero_unidad` | VARCHAR(10) | UQ | no |  |
| `nombre` | VARCHAR(120) |  | no |  |
| `hora_apertura` | TIME |  | sí |  |
| `hora_cierre` | TIME |  | sí |  |
| `calle` | VARCHAR(120) |  | no |  |
| `numero_exterior` | VARCHAR(10) |  | no | antes «numero» |
| `colonia` | VARCHAR(80) |  | no |  |
| `codigo_postal` | CHAR(5) |  | no |  |
| `ciudad` | VARCHAR(80) |  | sí |  |
| `municipio` | VARCHAR(80) |  | no |  |
| `estado` | VARCHAR(40) |  | no |  |
| `telefono` | VARCHAR(15) |  | sí |  |

Restricciones: `hora_cierre IS NULL OR hora_cierre > hora_apertura` · `codigo_postal ~ '^[0-9]{5}$'` · `telefono ~ '^[0-9]{10}$'`

Cambios: Sin cambios respecto a v19.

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

Cambios: Sin cambios respecto a v19.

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

Cambios: Sin cambios respecto a v19.

#### `consultorio`

**Responsabilidad:** Cuarto de consulta o de trabajo dentro de un servicio.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `consultorio_id` | SERIAL | PK | no |  |
| `area_unidad_id` | INTEGER | FK → `area_unidad` | no |  |
| `numero` | VARCHAR(10) |  | no |  |

Restricciones: `UNIQUE (area_unidad_id, numero)`

Cambios: Sin cambios respecto a v19.

### Personal

#### `especialidad`

**Responsabilidad:** Especialidad médica.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `especialidad_id` | SERIAL | PK | no |  |
| `nombre` | VARCHAR(80) | UQ | no |  |

Cambios: Sin cambios respecto a v19.

#### `empleado`

**Responsabilidad:** Persona que trabaja en el IMSS.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `matricula` | VARCHAR(12) | PK | no | sustituye a empleado_id |
| `consultorio_id` | INTEGER | FK → `consultorio` | sí | donde está adscrito; su área y su unidad son las del consultorio |
| `especialidad_id` | INTEGER | FK → `especialidad` | sí |  |
| `curp` | CHAR(18) | UQ | no |  |
| `nombres` | VARCHAR(80) |  | no |  |
| `primer_apellido` | VARCHAR(60) |  | no |  |
| `segundo_apellido` | VARCHAR(60) |  | sí |  |
| `puesto` | VARCHAR(40) |  | no |  |
| `tipo_contrato` | VARCHAR(20) |  | no |  |
| `turno` | VARCHAR(10) |  | no | los de adscripcion.turno, más el nocturno (urgencias y hospital) |
| `cedula_profesional` | VARCHAR(10) | UQ | sí |  |
| `cedula_especialidad` | VARCHAR(10) | UQ | sí |  |
| `telefono` | VARCHAR(15) |  | sí |  |
| `correo_electronico` | VARCHAR(100) |  | sí |  |

Restricciones: `curp ~ '^[A-Z]{4}[0-9]{6}[HM][A-Z]{5}[A-Z0-9][0-9]$'` · `puesto IN ('medico', 'enfermeria', 'laboratorista', 'tecnico_radiologo', 'quimico', 'farmaceutico', 'asistente_medica', 'trabajo_social', 'administrativo')` · `tipo_contrato IN ('base', 'confianza', 'eventual', 'sustituto', 'residente')` · `turno IN ('matutino', 'vespertino', 'nocturno')` · `puesto <> 'medico' OR cedula_profesional IS NOT NULL` · `especialidad_id IS NULL OR cedula_especialidad IS NOT NULL` · `telefono ~ '^[0-9]{10}$'` · `correo_electronico ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'` · `right(curp, 1) = fn_curp_digito(curp)` · `btrim(nombres) <> '' AND btrim(primer_apellido) <> ''`

Cambios: Sin cambios respecto a v19. Restricciones nuevas (PR del equipo, 10 de diciembre): el dígito verificador de la CURP y nombre no vacío.

### Derechohabiencia

#### `derechohabiente`

**Responsabilidad:** Persona con derecho a atención médica.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `derechohabiente_id` | SERIAL | PK | no |  |
| `nss` | CHAR(11) |  | no | el beneficiario lleva el NSS de su titular |
| `agregado_medico` | VARCHAR(10) |  | no | solo aquí; en un registro de beneficiario se recalcula con cada registro nuevo en beneficiario |
| `curp` | CHAR(18) |  | no | sin UNIQUE de la columna: hasta dos registros por persona, uno de cada clase (el índice único usa la clase del agregado médico) |
| `nombres` | VARCHAR(80) |  | no |  |
| `primer_apellido` | VARCHAR(60) |  | no |  |
| `segundo_apellido` | VARCHAR(60) |  | sí |  |
| `sexo` | CHAR(1) |  | no |  |
| `fecha_nacimiento` | DATE |  | no |  |
| `lugar_nacimiento` | VARCHAR(40) |  | sí |  |
| `fecha_alta` | DATE |  | no | alta en el IMSS (antes registro_beneficiario.fecha_alta) |
| `fecha_defuncion` | DATE |  | sí | faltaba |
| `tipo_sangre` | VARCHAR(3) |  | sí | viene de expediente |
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

Restricciones: `UNIQUE (nss, agregado_medico)` · `UNIQUE (curp, fn_es_asegurado(agregado_medico))  (índice con expresión: a lo más un registro de asegurado y uno de beneficiario por persona)` · `nss ~ '^[0-9]{11}$'` · `curp ~ '^[A-Z]{4}[0-9]{6}[HM][A-Z]{5}[A-Z0-9][0-9]$'` · `sexo IN ('H', 'M')` · `fecha_nacimiento <= CURRENT_DATE` · `fecha_alta >= fecha_nacimiento` · `fecha_defuncion IS NULL OR fecha_defuncion >= fecha_nacimiento` · `tipo_sangre IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')` · `codigo_postal ~ '^[0-9]{5}$'` · `telefono ~ '^[0-9]{10}$'` · `correo_electronico ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'` · `right(nss, 1) = fn_nss_digito(nss)  (Luhn)` · `right(curp, 1) = fn_curp_digito(curp)` · `substr(curp, 5, 6) = to_char(fecha_nacimiento, 'YYMMDD') AND substr(curp, 11, 1) = sexo` · `(substr(curp, 17, 1) ~ '[0-9]') = (fecha_nacimiento < DATE '2000-01-01')  (la posición 17 es dígito antes del 2000 y letra desde el 2000)` · `btrim(nombres) <> '' AND btrim(primer_apellido) <> '' AND btrim(calle) <> '' AND btrim(numero_exterior) <> '' AND btrim(colonia) <> '' AND btrim(municipio) <> '' AND btrim(estado) <> ''`

Cambios: M4 (11 de diciembre): se quita `tipo_registro`. Era redundante: el final del agregado médico ya dice si el registro es de asegurado (OR, ES, PE, FA, VO) o de beneficiario (el parentesco). La UNIQUE (curp, tipo_registro) pasa a un índice único sobre la CURP y esa clase (`fn_es_asegurado(agregado_medico)`), así que sigue habiendo a lo más dos registros por persona, uno de cada clase. Restricciones nuevas (PR del equipo, 10 de diciembre): los dígitos verificadores del NSS (Luhn) y de la CURP, la CURP con la fecha de nacimiento, el siglo (posición 17) y el sexo de la persona, y nombre y domicilio no vacíos.

#### `beneficiario`

**Responsabilidad:** Quién es beneficiario de quién y con qué parentesco, con historial.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `beneficiario_id` | SERIAL | PK | no |  |
| `titular_id` | INTEGER | FK → `derechohabiente` | no | quien da el derecho (antes asegurado_id) |
| `familiar_id` | INTEGER | FK → `derechohabiente` | no | quien lo recibe (antes beneficiario_id) |
| `parentesco` | VARCHAR(4) |  | no |  |
| `fecha_alta` | DATE |  | no | alta del registro; el más reciente da NSS y agregado al familiar |
| `fecha_baja` | DATE |  | sí | fin del vínculo (antes fecha_fin_vigencia) |

Restricciones: `UNIQUE (titular_id, familiar_id) WHERE fecha_baja IS NULL  (índice parcial: un registro vigente por pareja)` · `titular_id <> familiar_id` · `fecha_baja IS NULL OR fecha_baja >= fecha_alta` · `parentesco IN ('CONY', 'CONC', 'UCIV', 'HIJO', 'HEST', 'HINC', 'PADR', 'MADR')` · `EXCLUDE USING gist (titular_id WITH =, daterange(fecha_alta, fecha_baja) WITH &&) WHERE (parentesco IN ('CONY', 'CONC', 'UCIV'))` · `EXCLUDE USING gist (titular_id WITH =, parentesco WITH =, daterange(fecha_alta, fecha_baja) WITH &&) WHERE (parentesco IN ('PADR', 'MADR'))`

Cambios: Sin cambios respecto a v19. Restricciones nuevas (PR del equipo, 10 de diciembre): a lo más una pareja, un padre y una madre a la vez por titular, también en el historial (exclusión de periodos que se traslapan).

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

Cambios: Sin cambios respecto a v19.

### Afiliación

#### `patron`

**Responsabilidad:** Quien paga cuotas por sus trabajadores.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `patron_id` | SERIAL | PK | no |  |
| `rfc` | VARCHAR(13) | UQ | no |  |
| `razon_social` | VARCHAR(150) |  | no |  |
| `calle` | VARCHAR(120) |  | no |  |
| `numero_exterior` | VARCHAR(10) |  | no | antes «numero» |
| `colonia` | VARCHAR(80) |  | no |  |
| `codigo_postal` | CHAR(5) |  | no |  |
| `ciudad` | VARCHAR(80) |  | sí |  |
| `municipio` | VARCHAR(80) |  | no |  |
| `estado` | VARCHAR(40) |  | no |  |
| `telefono` | VARCHAR(15) |  | sí |  |
| `correo_electronico` | VARCHAR(100) |  | sí |  |

Restricciones: `rfc ~ '^[A-ZÑ&]{3,4}[0-9]{6}[A-Z0-9]{3}$'` · `codigo_postal ~ '^[0-9]{5}$'` · `telefono ~ '^[0-9]{10}$'` · `correo_electronico ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'`

Cambios: Sin cambios respecto a v19.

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
| `estatus` | VARCHAR(12) |  | no | antes «estado» |

Restricciones: `clase BETWEEN 1 AND 5` · `prima BETWEEN 0.00500 AND 0.15000` · `estatus IN ('vigente', 'suspendido', 'baja')`

Cambios: Sin cambios respecto a v19.

#### `modalidad`

**Responsabilidad:** Tipo de aseguramiento (10, 13, 40…).

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `clave` | VARCHAR(5) | PK | no | sustituye a modalidad_id |
| `regimen` | VARCHAR(20) |  | no |  |
| `descripcion` | TEXT |  | sí |  |
| `permite_beneficiarios` | BOOLEAN |  | no | dato de la ley; no genera disparador |

Restricciones: `regimen IN ('obligatorio', 'voluntario')`

Cambios: Sin cambios respecto a v19.

#### `afiliacion`

**Responsabilidad:** Relación laboral (o voluntaria) que da el derecho.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `afiliacion_id` | SERIAL | PK | no |  |
| `derechohabiente_id` | INTEGER | FK → `derechohabiente` | no | antes asegurado_id |
| `registro_patronal_id` | INTEGER | FK → `registro_patronal` | no |  |
| `modalidad_clave` | VARCHAR(5) | FK → `modalidad` | no | antes modalidad_id |
| `puesto_trabajo` | VARCHAR(80) |  | sí |  |
| `fecha_alta` | DATE |  | no | aviso de alta; antes fecha_inicio_vigencia |
| `fecha_fin_vigencia` | DATE |  | sí | cuotas pagadas hasta (voluntarios) |
| `fecha_baja` | DATE |  | sí | aviso de baja |

Restricciones: `fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= fecha_alta` · `fecha_baja IS NULL OR fecha_baja >= fecha_alta` · `UNIQUE (derechohabiente_id, registro_patronal_id) WHERE fecha_baja IS NULL  (índice parcial)`

Cambios: Sin cambios respecto a v19.

### Consulta y urgencias

#### `cita`

**Responsabilidad:** Una atención a una persona en un servicio.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `cita_id` | SERIAL | PK | no |  |
| `derechohabiente_id` | INTEGER | FK → `derechohabiente` | no | de quién es la atención |
| `area_unidad_id` | INTEGER | FK → `area_unidad` | no | servicio donde se atiende |
| `empleado_matricula` | VARCHAR(12) | FK → `empleado` | sí | médico que atiende; vacío en las citas de laboratorio y gabinete |
| `fecha_hora` | TIMESTAMP |  | no |  |
| `motivo` | TEXT |  | sí |  |
| `estatus` | VARCHAR(12) |  | no |  |
| `fecha_hora_egreso_urgencias` | TIMESTAMP |  | sí | solo urgencias: salida del servicio (antes urgencia) |
| `destino_urgencias` | VARCHAR(20) |  | sí | solo urgencias: a dónde salió (antes urgencia.destino) |

Restricciones: `estatus IN ('programada', 'en_atencion', 'atendida', 'cancelada', 'no_asistio')` · `destino_urgencias IN ('alta_domicilio', 'hospitalizacion', 'traslado', 'alta_voluntaria', 'defuncion')` · `(fecha_hora_egreso_urgencias IS NULL) = (destino_urgencias IS NULL)` · `fecha_hora_egreso_urgencias IS NULL OR fecha_hora_egreso_urgencias >= fecha_hora` · `fecha_hora_egreso_urgencias IS NULL OR estatus = 'atendida'` · `egreso y destino solo en citas de urgencias (disparador: el tipo sale del área)`

Cambios: Sin cambios respecto a v19.

#### `triage`

**Responsabilidad:** Clasificación de gravedad al llegar a urgencias.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `triage_id` | SERIAL | PK | no |  |
| `cita_id` | INTEGER | FK → `cita` | no | antes apuntaba a urgencia; 0..N por cita de urgencias |
| `fecha_hora_inicio` | TIMESTAMP |  | no |  |
| `fecha_hora_fin` | TIMESTAMP |  | sí |  |
| `color` | VARCHAR(8) |  | no |  |
| `apertura_ocular` | SMALLINT |  | sí | Glasgow |
| `respuesta_verbal` | SMALLINT |  | sí | Glasgow |
| `respuesta_motora` | SMALLINT |  | sí | Glasgow |

Restricciones: `color IN ('rojo', 'naranja', 'amarillo', 'verde', 'azul')` · `apertura_ocular BETWEEN 1 AND 4` · `respuesta_verbal BETWEEN 1 AND 5` · `respuesta_motora BETWEEN 1 AND 6` · `fecha_hora_fin IS NULL OR fecha_hora_fin >= fecha_hora_inicio` · `num_nulls(apertura_ocular, respuesta_verbal, respuesta_motora) IN (0, 3)  (Glasgow completo o sin Glasgow)`

Cambios: Sin cambios respecto a v19. Restricciones nuevas (PR del equipo, 10 de diciembre): la escala de Glasgow va completa o no va.

### Expediente clínico

#### `expediente`

**Responsabilidad:** Carpeta clínica de una persona: se abre una vez y se conserva.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `expediente_id` | SERIAL | PK | no |  |
| `derechohabiente_id` | INTEGER | FK → `derechohabiente` UQ | no | uno por persona |
| `fecha_apertura` | DATE |  | no |  |

Restricciones: `fecha_apertura <= CURRENT_DATE`

Cambios: Sin cambios respecto a v19.

#### `nota_medica`

**Responsabilidad:** Lo que el médico escribe de una atención.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `nota_medica_id` | SERIAL | PK | no |  |
| `cita_id` | INTEGER | FK → `cita` | no | antes en nota_consulta y nota_urgencia |
| `expediente_id` | INTEGER | FK → `expediente` | no | el expediente que la guarda |
| `empleado_matricula` | VARCHAR(12) | FK → `empleado` | no | quien la elabora y firma |
| `tipo` | VARCHAR(20) |  | no | antes tipo_nota_id |
| `fecha_hora` | TIMESTAMP |  | no |  |
| `sintomas` | TEXT |  | sí |  |
| `diagnostico` | TEXT |  | no |  |
| `pronostico` | TEXT |  | sí |  |
| `recomendaciones` | TEXT |  | sí |  |

Restricciones: `tipo IN ('historia_clinica', 'inicial', 'evolucion', 'interconsulta', 'referencia_traslado', 'contrarreferencia', 'control_prenatal', 'control_nino_sano', 'control_cronico', 'salud_trabajo', 'choque_reanimacion', 'observacion', 'egreso')` · `btrim(diagnostico) <> ''`

Cambios: Sin cambios respecto a v19. Restricciones nuevas (PR del equipo, 10 de diciembre): diagnóstico no vacío.

#### `signos_vitales`

**Responsabilidad:** Una toma de signos vitales y somatometría durante una atención.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `signos_vitales_id` | SERIAL | PK | no |  |
| `cita_id` | INTEGER | FK → `cita` | no |  |
| `fecha_hora` | TIMESTAMP |  | no |  |
| `peso` | NUMERIC(5,2) |  | sí | kg |
| `talla` | NUMERIC(3,2) |  | sí | m |
| `presion_sistolica` | SMALLINT |  | sí | mmHg; antes presion_arterial «120/80» |
| `presion_diastolica` | SMALLINT |  | sí | mmHg |
| `temperatura` | NUMERIC(4,1) |  | sí | °C |
| `frecuencia_cardiaca` | SMALLINT |  | sí | lpm |
| `frecuencia_respiratoria` | SMALLINT |  | sí | rpm; faltaba (NOM-004 6.1.2) |
| `glucosa` | SMALLINT |  | sí | mg/dL |
| `saturacion_oxigeno` | SMALLINT |  | sí | % |
| `imc` | NUMERIC(5,2) |  | generada | peso / talla² |

Restricciones: `peso > 0 AND peso <= 400` · `talla BETWEEN 0.30 AND 2.50` · `presion_sistolica BETWEEN 50 AND 300` · `presion_diastolica BETWEEN 20 AND 200` · `presion_diastolica < presion_sistolica` · `temperatura BETWEEN 30 AND 45` · `frecuencia_cardiaca BETWEEN 20 AND 250` · `frecuencia_respiratoria BETWEEN 4 AND 80` · `glucosa BETWEEN 10 AND 1000` · `saturacion_oxigeno BETWEEN 0 AND 100` · `(presion_sistolica IS NULL) = (presion_diastolica IS NULL)` · `num_nonnulls(peso, talla, presion_sistolica, presion_diastolica, temperatura, frecuencia_cardiaca, frecuencia_respiratoria, glucosa, saturacion_oxigeno) > 0  (al menos una medida)` · `imc GENERATED ALWAYS AS (CASE WHEN talla > 0 THEN round(peso / (talla * talla), 2) END) STORED`

Cambios: Sin cambios respecto a v19. Restricciones nuevas (PR del equipo, 10 de diciembre): la presión se toma completa y cada toma lleva al menos una medida.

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

Cambios: Sin cambios respecto a v19.

#### `receta`

**Responsabilidad:** Prescripción emitida en una atención.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| **`receta_id`** | SERIAL | PK | no | vuelve a ser la llave (M1); antes lo era el folio |
| **`folio`** | VARCHAR(20) | UQ | no | el que se imprime en el documento |
| `cita_id` | INTEGER | FK → `cita` | no |  |
| `fecha_expedicion` | TIMESTAMP |  | no |  |
| `fecha_surtido` | TIMESTAMP |  | sí |  |

Restricciones: `fecha_expedicion::date <= CURRENT_DATE` · `fecha_surtido IS NULL OR fecha_surtido >= fecha_expedicion`

Cambios: M1 (11 de diciembre): `receta_id` (SERIAL) vuelve a ser la llave y el `folio` pasa a UNIQUE NOT NULL. El folio identifica al documento y es lo que se muestra; el ID es la llave para ligar tablas, y evita que el detalle repita un texto de hasta 20 caracteres en cada renglón.

#### `detalle_receta`

**Responsabilidad:** Un medicamento recetado y cuánto se surtió.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `detalle_receta_id` | SERIAL | PK | no |  |
| **`receta_id`** | INTEGER | FK → `receta` | no | M1: apunta al ID de la receta, no a su folio |
| `medicamento_id` | INTEGER | FK → `medicamento` | no |  |
| `dosis` | VARCHAR(40) |  | no |  |
| `frecuencia` | VARCHAR(40) |  | no |  |
| `duracion_dias` | SMALLINT |  | no |  |
| `cantidad` | SMALLINT |  | no |  |
| `cantidad_surtida` | SMALLINT |  | no |  |

Restricciones: `UNIQUE (receta_id, medicamento_id)` · `duracion_dias > 0` · `cantidad > 0` · `cantidad_surtida BETWEEN 0 AND cantidad` · `btrim(dosis) <> '' AND btrim(frecuencia) <> ''`

Cambios: M1: `receta_id` (INTEGER) sustituye a `receta_folio` como llave foránea de `receta`. Restricciones nuevas (PR del equipo, 10 de diciembre): dosis y frecuencia no vacías.

### Laboratorio y gabinete

#### `estudio`

**Responsabilidad:** Estudio de laboratorio o gabinete que se puede pedir.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `estudio_id` | SERIAL | PK | no |  |
| **`tipo`** | VARCHAR(12) |  | no | laboratorio o gabinete |
| `nombre` | VARCHAR(120) | UQ | no |  |
| `preparacion` | TEXT |  | sí | qué hace el paciente antes (ayuno…); antes «indicaciones» |

Restricciones: `tipo IN ('laboratorio', 'gabinete')`

Cambios: Vuelve `tipo` (laboratorio o gabinete) y se quita `area_medica_id` (reunión del 8 de diciembre, «este no va aquí»): el estudio no pertenece a un área. El área que lo pide sale de la cita de la solicitud, y la que lo realiza, de su cita de realización. Se va una llave foránea y, con ella, dos circuitos.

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

Restricciones: `UNIQUE (nombre, sexo, edad_min)` · `sexo IN ('H', 'M', 'A')` · `edad_min >= 0` · `edad_max IS NULL OR edad_max >= edad_min` · `valor_ref_min IS NULL OR valor_ref_max IS NULL OR valor_ref_min <= valor_ref_max` · `num_nonnulls(valor_ref_min, valor_ref_max, valor_ref_texto) > 0  (algún valor de referencia)`

Cambios: Sin cambios respecto a v19. Restricciones nuevas (PR del equipo, 10 de diciembre): cada parámetro lleva algún valor de referencia.

#### `detalle_estudio`

**Responsabilidad:** Qué parámetros lleva un estudio.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `detalle_estudio_id` | SERIAL | PK | no |  |
| `estudio_id` | INTEGER | FK → `estudio` | no |  |
| `parametro_id` | INTEGER | FK → `parametro` | no |  |

Restricciones: `UNIQUE (estudio_id, parametro_id)`

Cambios: Sin cambios respecto a v19.

#### `solicitud_estudio`

**Responsabilidad:** Orden de estudios emitida en una atención.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `folio` | VARCHAR(20) | PK | no | sustituye a solicitud_estudio_id |
| `cita_id` | INTEGER | FK → `cita` | no |  |
| `fecha_orden` | DATE |  | no |  |
| `diagnostico_presuntivo` | TEXT |  | no | sospecha que motiva el estudio |
| `fecha_hora_admision` | TIMESTAMP |  | sí | primera admisión: la hora del primer estudio que se realiza; la llegada de cada cita es su estatus |
| `fecha_hora_cancelacion` | TIMESTAMP |  | sí | cuándo se canceló; el estatus se calcula (v_solicitud_estudio) |

Restricciones: `fecha_hora_cancelacion IS NULL OR fecha_hora_admision IS NULL  (no se cancela una solicitud admitida)` · `fecha_hora_cancelacion IS NULL OR fecha_hora_cancelacion::date >= fecha_orden` · `btrim(diagnostico_presuntivo) <> ''`

Cambios: Sin cambios respecto a v19. Restricciones nuevas (PR del equipo, 10 de diciembre): diagnóstico presuntivo no vacío.

#### `detalle_solicitud`

**Responsabilidad:** Un estudio pedido, quién lo hizo y su avance.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `detalle_solicitud_id` | SERIAL | PK | no |  |
| `solicitud_estudio_folio` | VARCHAR(20) | FK → `solicitud_estudio` | no | antes solicitud_estudio_id |
| `estudio_id` | INTEGER | FK → `estudio` | no |  |
| `cita_id` | INTEGER | FK → `cita` | sí | cita en que se realiza (vacía mientras no se agenda) |
| `empleado_realiza_matricula` | VARCHAR(12) | FK → `empleado` | sí | antes empleado_realiza_id |
| `empleado_libera_matricula` | VARCHAR(12) | FK → `empleado` | sí | antes empleado_libera_id |
| `metodo` | VARCHAR(80) |  | sí |  |
| `fecha_hora_realizacion` | TIMESTAMP |  | sí |  |
| `fecha_hora_liberacion` | TIMESTAMP |  | sí | antes «fecha_hora_validacion» |
| `fecha_hora_entrega` | TIMESTAMP |  | sí |  |
| `interpretacion` | TEXT |  | sí | informe de gabinete; lo escribe quien libera |
| `archivo` | VARCHAR(255) |  | sí | ruta de la imagen (DICOM) o del informe (PDF) |

Restricciones: `UNIQUE (solicitud_estudio_folio, estudio_id)` · `fecha_hora_realizacion IS NULL OR cita_id IS NOT NULL  (un estudio realizado tiene cita)` · `(empleado_realiza_matricula IS NULL) = (fecha_hora_realizacion IS NULL)` · `(empleado_libera_matricula IS NULL) = (fecha_hora_liberacion IS NULL)` · `(fecha_hora_liberacion IS NULL OR (fecha_hora_realizacion IS NOT NULL AND fecha_hora_liberacion >= fecha_hora_realizacion)) AND (fecha_hora_entrega IS NULL OR (fecha_hora_liberacion IS NOT NULL AND fecha_hora_entrega >= fecha_hora_liberacion))`

Cambios: Sin cambios respecto a v19: `cita_id` es de v19 (la cita de laboratorio o gabinete en que se realiza el estudio, o la misma urgencia que lo pidió).

#### `resultado`

**Responsabilidad:** Valor obtenido de un parámetro en un estudio pedido.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `resultado_id` | SERIAL | PK | no |  |
| `detalle_solicitud_id` | INTEGER | FK → `detalle_solicitud` | no |  |
| `parametro_id` | INTEGER | FK → `parametro` | no | antes detalle_estudio_id |
| `valor_numerico` | NUMERIC(10,3) |  | sí |  |
| `valor_texto` | VARCHAR(80) |  | sí |  |

Restricciones: `UNIQUE (detalle_solicitud_id, parametro_id)` · `valor_numerico IS NOT NULL OR valor_texto IS NOT NULL`

Cambios: Sin cambios respecto a v19.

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

Restricciones: `via_procedencia IN ('urgencias', 'consulta_externa', 'traslado', 'programado')` · `btrim(diagnostico_ingreso) <> ''`

Cambios: Sin cambios respecto a v19. Restricciones nuevas (PR del equipo, 10 de diciembre): diagnóstico de ingreso no vacío.

#### `egreso`

**Responsabilidad:** Salida de hospitalización.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `egreso_id` | SERIAL | PK | no |  |
| `ingreso_id` | INTEGER | FK → `ingreso` UQ | no |  |
| `fecha_hora_egreso` | TIMESTAMP |  | no | antes «fecha_hora» |
| `tipo_egreso` | VARCHAR(20) |  | no |  |
| `diagnostico_egreso` | TEXT |  | no |  |
| `condicion_clinica` | VARCHAR(20) |  | sí | vacía si fue defunción |
| `indicaciones` | TEXT |  | sí |  |
| `persona_recibe` | VARCHAR(120) |  | sí |  |

Restricciones: `tipo_egreso IN ('curacion', 'mejoria', 'traslado', 'alta_voluntaria', 'fuga', 'defuncion')` · `condicion_clinica IN ('mejorado', 'estable', 'delicado', 'grave')` · `(tipo_egreso = 'defuncion') = (condicion_clinica IS NULL)` · `btrim(diagnostico_egreso) <> ''`

Cambios: Sin cambios respecto a v19. Restricciones nuevas (PR del equipo, 10 de diciembre): diagnóstico de egreso no vacío.

#### `cama`

**Responsabilidad:** Cama de un servicio.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `cama_id` | SERIAL | PK | no |  |
| `area_unidad_id` | INTEGER | FK → `area_unidad` | no |  |
| `numero` | VARCHAR(10) |  | no |  |
| `censable` | BOOLEAN |  | no |  |
| `estatus` | VARCHAR(15) |  | no | antes «estado_operativo»; ocupada se calcula |

Restricciones: `UNIQUE (area_unidad_id, numero)` · `estatus IN ('disponible', 'mantenimiento', 'bloqueada')`

Cambios: Sin cambios respecto a v19.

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

Cambios: Sin cambios respecto a v19.

#### `medico_trata`

**Responsabilidad:** Médicos que atienden un ingreso y en qué papel.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `medico_trata_id` | SERIAL | PK | no |  |
| `ingreso_id` | INTEGER | FK → `ingreso` | no |  |
| `empleado_matricula` | VARCHAR(12) | FK → `empleado` | no | antes empleado_id |
| `rol` | VARCHAR(20) |  | no |  |
| `fecha_hora_inicio` | TIMESTAMP |  | no |  |
| `fecha_hora_fin` | TIMESTAMP |  | sí |  |

Restricciones: `rol IN ('tratante', 'residente', 'interconsultante')` · `fecha_hora_fin IS NULL OR fecha_hora_fin >= fecha_hora_inicio` · `EXCLUDE USING gist (ingreso_id WITH =, tsrange(fecha_hora_inicio, fecha_hora_fin) WITH &&) WHERE (rol = 'tratante')`

Cambios: Sin cambios respecto a v19. Restricciones nuevas (PR del equipo, 10 de diciembre): un solo médico tratante a la vez en cada ingreso (exclusión, como las camas de `asigna`).

### Incapacidades

#### `incapacidad`

**Responsabilidad:** Días de reposo autorizados en una atención.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| **`incapacidad_id`** | SERIAL | PK | no | vuelve a ser la llave (M1); antes lo era la serie y folio |
| **`serie_folio`** | VARCHAR(20) | UQ | no | el que se imprime en el certificado |
| `cita_id` | INTEGER | FK → `cita` | no |  |
| `ramo_seguro` | VARCHAR(3) |  | no | antes ramo_seguro_id |
| `tipo` | VARCHAR(3) |  | no | antes tipo_incapacidad_id |
| `fecha_expedicion` | DATE |  | no |  |
| `fecha_inicio` | DATE |  | no |  |
| `dias_autorizados` | SMALLINT |  | no |  |
| `fecha_fin` | DATE |  | generada | fecha_inicio + dias - 1 |

Restricciones: `ramo_seguro IN ('EG', 'RT', 'MAT')` · `tipo IN ('INI', 'SUB', 'REC')` · `fecha_expedicion <= CURRENT_DATE` · `dias_autorizados > 0` · `fecha_fin GENERATED ALWAYS AS (fecha_inicio + dias_autorizados - 1) STORED` · `ramo_seguro <> 'MAT' OR tipo <> 'REC'  (la maternidad no tiene recaída)`

Cambios: M1 (11 de diciembre): `incapacidad_id` (SERIAL) vuelve a ser la llave y `serie_folio` pasa a UNIQUE NOT NULL. Nadie la referencia, pero los disparadores y las vistas comparaban por folio; el folio se muestra, el ID liga. Restricciones nuevas (PR del equipo, 10 de diciembre): la maternidad no tiene recaída, y solo la recibe una mujer (disparador).
<!-- /TABLAS -->

## Orden de creación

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
18. `triage`
19. `expediente`
20. `nota_medica`
21. `signos_vitales`
22. `medicamento`
23. `receta`
24. `detalle_receta`
25. `estudio`
26. `parametro`
27. `detalle_estudio`
28. `solicitud_estudio`
29. `detalle_solicitud`
30. `resultado`
31. `ingreso`
32. `egreso`
33. `cama`
34. `asigna`
35. `medico_trata`
36. `incapacidad`
<!-- /ORDEN -->
