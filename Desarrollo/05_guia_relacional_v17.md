# Guía del modelo relacional v17

v17 parte de v16 ([04_guia_relacional_v16.md](04_guia_relacional_v16.md)) y cambia cuatro cosas. Lo demás queda igual.

- **Diagrama:** [diagrama/IMSS_relacional_v17.drawio](diagrama/IMSS_relacional_v17.drawio). La página 1 es el
  relacional, con lo nuevo en verde; la página 2, las restricciones, los cálculos y los circuitos.
- **Fuente:** [diagrama/modelo_v17.py](diagrama/modelo_v17.py). Genera el diagrama y las secciones 5 a 7 de esta
  guía.
- **Copia vigente:** [`modelo/IMSS_relacional_v17.drawio`](../modelo/IMSS_relacional_v17.drawio), contra la que
  `construir.py` compara la base en cada construcción.

## 1. Resumen

| Cambio | v16 | v17 | Por qué |
|---|---|---|---|
| El empleado está adscrito a un consultorio | `empleado.area_unidad_id` | `empleado.consultorio_id` | Si hace falta el área del empleado, es la de su consultorio. Se quita el triángulo empleado–consultorio–área, y se sabe qué médico atiende el consultorio de cada derechohabiente |
| Turno del empleado | no estaba | `empleado.turno`, `CHECK` matutino, vespertino o nocturno | Junto con el consultorio, dice qué médico le toca a cada derechohabiente. El turno del derechohabiente sigue en `adscripcion.turno`, con su `CHECK` (matutino o vespertino) |
| Urgencia | tabla `urgencia` (subtipo 1:1 de `cita`) | `cita.fecha_hora_egreso_urgencias` y `cita.destino_urgencias`, opcionales; `triage.cita_id` apunta a `cita` | La tabla solo guardaba dos datos de la cita. Desaparece una tabla y una llave |
| Estatus de la solicitud de estudios | `solicitud_estudio.estatus`, que un disparador recalculaba | `solicitud_estudio.fecha_hora_cancelacion` | El estatus sale de la cancelación, la admisión y el avance de los estudios. Lo único que no se podía calcular era la cancelación |

Además se corrigió la nota «Convenciones» de la página 2. Decía que las políticas las cuida la aplicación «sin
disparadores», y la base sí los usa: los `CHECK` cuidan lo que cabe en una fila, los disparadores validan al
capturar y una revisión en bloque revisa al cargar.

Laboratorio y gabinete se siguen distinguiendo por la categoría del área del estudio (`area_medica.categoria`). Esa
duda quedó aclarada y no requiere cambios.

## 2. Empleado y consultorio

- `empleado.consultorio_id` apunta al consultorio donde trabaja. Su área y su unidad son las del consultorio; la
  vista `v_empleado` las da ya resueltas, y las reglas «de la misma unidad» las toman de ahí.
- **Servicios sin consulta.** También son consultorios los cuartos de trabajo de laboratorio, gabinete, farmacia y
  oficinas, para que todo empleado tenga área y unidad. La llave se dejó opcional para el personal sin un lugar
  fijo, pero en los datos todos tienen consultorio.
- **Médico del derechohabiente.** Es el del consultorio y turno de su adscripción vigente; lo muestra la consulta 23
  de `sql/32_consultas.sql`. En los datos ficticios, las 16,021 consultas de medicina familiar atendidas de la carga
  básica las dio ese médico.
- **Sin `UNIQUE (consultorio_id, turno)`.** `empleado` guarda también al personal que ya dejó la plaza, y no tiene
  fecha de baja. Por eso en un consultorio y turno hay varios médicos a lo largo de los años: en la carga básica, 633
  de 633 combinaciones. Si se quisiera la regla «un médico por consultorio y turno», haría falta registrar cuándo
  ocupa cada uno la plaza.
- **Turnos en los datos.**
  - Medicina familiar: un médico matutino y uno vespertino por consultorio, como antes.
  - Urgencias: reparte sus consultorios entre los tres turnos.
  - Enfermería: matutino y vespertino en las UMF; también nocturno en los hospitales.
  - El resto del personal: matutino.

## 3. Urgencia dentro de la cita

Las reglas que eran de la tabla `urgencia` quedan así.

**`CHECK` de `cita`:**
- El egreso y el destino van juntos.
- El egreso no es anterior a la cita.
- Solo una cita atendida tiene egreso.

**Disparadores de `cita` y `triage`:**
- El egreso y el destino solo se registran en citas de urgencias. El tipo de cita sale del área, por eso no cabe en un
  `CHECK`.
- El triage, que puede ser cero o más por cita, solo se registra en citas de urgencias.
- Al registrar el egreso, la cita en atención queda atendida. Lo hace `tg_egreso_urgencias` antes de escribir, así que
  el `CHECK` «solo atendida» ya lo ve cumplido.
- El ingreso hospitalario por urgencias cierra la urgencia con destino hospitalización, y la cita queda atendida.
- Una defunción en urgencias se registra en la persona.

**Revisión en bloque (`sql/13`):**
- «Egreso o destino de urgencias en una cita que no es de urgencias».
- «Triage en una cita que no es de urgencias».
- «Cita de urgencias: sin egreso solo mientras sigue en atención».
- «Clasificada (1:N): cita de urgencias sin triage».

Se revisó en la carga básica: ningún caso viola los `CHECK`. **Conviene confirmarlo con el profesor.**

## 4. Estatus calculado de la solicitud

`v_solicitud_estudio.estatus`:

| Estatus | Cuándo |
|---|---|
| `cancelada` | tiene `fecha_hora_cancelacion` |
| `solicitada` | no se ha admitido |
| `recibida` | se admitió y no hay estudios realizados |
| `en_proceso` | hay estudios realizados, pero no todos se han entregado |
| `completada` | todos sus estudios se entregaron |

Las reglas de la cancelación:
- **`CHECK`:** una solicitud admitida no se cancela, y la cancelación no es anterior a la fecha de la orden.
- **Disparador y revisión en bloque:** no se realiza un estudio de una solicitud cancelada.
- **Lo que se quita:** el disparador que recalculaba el estatus (`tg_estatus`) y la regla en bloque que lo comparaba.

## 4b. Correcciones posteriores a la primera versión de v17

| Cambio | Antes | Ahora | Por qué |
|---|---|---|---|
| CURP | `NOT NULL UNIQUE`: una fila por persona | `NOT NULL` y `CHECK`, sin `UNIQUE`; índice `uq_derechohabiente_curp_registro (curp, agregado_medico ~ parentesco)` | Una persona física puede estar registrada como asegurado (su NSS) y como beneficiario (el NSS de su titular), y tener hasta dos expedientes. El índice permite un registro de cada tipo, nunca un tercero |
| Datos de la persona | — | disparador: el segundo registro trae los mismos datos personales; un cambio o la defunción se copian al otro | Los dos registros repiten nombre, sexo, nacimiento, tipo de sangre y defunción: no deben contradecirse |
| Reglas de la persona | por registro (`derechohabiente_id`) | por CURP: citas a la misma hora, un ingreso abierto, incapacidades sin traslape | Con dos registros, una persona podría estar internada dos veces a la vez |
| `incapacidad.documento_identificacion`, `numero_identificacion` | opcionales, con CHECK | se quitan | La identificación que mostró la persona no es responsabilidad del certificado: la persona ya está identificada por su registro |
| Diagrama | la página 1 solo mostraba NN y UQ | también CK, U1/U2… (UNIQUE de varias columnas), UQ* (parcial o con expresión) y EX; la regla de fechas de `detalle_solicitud` se escribe literal | `verificar_modelo.py` compara ahora todas esas marcas con la base |

Los datos ficticios siguen teniendo un registro por persona: el modelo admite el segundo, y las pruebas de reglas
registran uno a mano (dos expedientes, un tercero rechazado, datos distintos rechazados).

**¿Hace falta `bloque`?** Es la sección del informe de resultados (Fórmula Roja, Química Sanguínea…). Ninguna regla
la usa. Solo agrupa los parámetros al imprimir el informe. 12 de sus 34 nombres se repiten en varios estudios; como
columna de texto en `detalle_estudio`, esos nombres se escribirían una vez por renglón (187), con riesgo de
variantes. Se queda como catálogo: es opcional para el negocio, pero evita repetir texto.

## 5. Tablas y columnas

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

Cambios: Sin cambios respecto a v16.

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

Cambios: Sin cambios respecto a v16.

#### `tipo_unidad_medica`

**Responsabilidad:** Clase de unidad médica y su nivel de atención.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `tipo_unidad_medica_id` | SERIAL | PK | no |  |
| `clave` | VARCHAR(10) | UQ | no |  |
| `nombre` | VARCHAR(80) |  | no |  |
| `nivel_atencion` | SMALLINT |  | no | 1, 2 o 3 |

Restricciones: `nivel_atencion IN (1, 2, 3)`

Cambios: Sin cambios respecto a v16.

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
| `numero_exterior` | VARCHAR(10) |  | no | antes «numero» |
| `colonia` | VARCHAR(80) |  | no |  |
| `codigo_postal` | CHAR(5) |  | no |  |
| `ciudad` | VARCHAR(80) |  | sí |  |
| `municipio` | VARCHAR(80) |  | no |  |
| `estado` | VARCHAR(40) |  | no |  |
| `telefono` | VARCHAR(15) |  | sí |  |

Restricciones: `hora_cierre IS NULL OR hora_cierre > hora_apertura` · `codigo_postal ~ '^[0-9]{5}$'` · `telefono ~ '^[0-9]{10}$'`

Cambios: Sin cambios respecto a v16.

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

Cambios: Sin cambios respecto a v16.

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

Cambios: Sin cambios respecto a v16.

#### `consultorio`

**Responsabilidad:** Cuarto de consulta o de trabajo dentro de un servicio.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `consultorio_id` | SERIAL | PK | no |  |
| `area_unidad_id` | INTEGER | FK → `area_unidad` | no |  |
| `numero` | VARCHAR(10) |  | no |  |

Restricciones: `UNIQUE (area_unidad_id, numero)`

Cambios: Lo usan `adscripcion` (el consultorio de la persona) y `empleado` (donde trabaja): con el turno, dicen qué médico atiende a cada derechohabiente. También son consultorios los cuartos de trabajo de los servicios sin consulta (laboratorio, gabinete, farmacia, oficinas): así todo empleado tiene área y unidad.

### Personal

#### `especialidad`

**Responsabilidad:** Especialidad médica.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `especialidad_id` | SERIAL | PK | no |  |
| `nombre` | VARCHAR(80) | UQ | no |  |

Cambios: Sin cambios respecto a v16.

#### `empleado`

**Responsabilidad:** Persona que trabaja en el IMSS.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `empleado_id` | SERIAL | PK | no |  |
| **`consultorio_id`** | INTEGER | FK → `consultorio` | sí | donde está adscrito; su área y su unidad son las del consultorio |
| `especialidad_id` | INTEGER | FK → `especialidad` | sí |  |
| `matricula` | VARCHAR(12) | UQ | no |  |
| `curp` | CHAR(18) | UQ | no |  |
| `nombres` | VARCHAR(80) |  | no |  |
| `primer_apellido` | VARCHAR(60) |  | no |  |
| `segundo_apellido` | VARCHAR(60) |  | sí |  |
| `puesto` | VARCHAR(40) |  | no |  |
| `tipo_contrato` | VARCHAR(20) |  | no |  |
| **`turno`** | VARCHAR(10) |  | no | los de adscripcion.turno, más el nocturno (urgencias y hospital) |
| `cedula_profesional` | VARCHAR(10) | UQ | sí |  |
| `cedula_especialidad` | VARCHAR(10) | UQ | sí |  |
| `telefono` | VARCHAR(15) |  | sí |  |
| `correo_electronico` | VARCHAR(100) |  | sí |  |

Restricciones: `curp ~ '^[A-Z]{4}[0-9]{6}[HM][A-Z]{5}[A-Z0-9][0-9]$'` · `puesto IN ('medico', 'enfermeria', 'laboratorista', 'tecnico_radiologo', 'quimico', 'farmaceutico', 'asistente_medica', 'trabajo_social', 'administrativo')` · `tipo_contrato IN ('base', 'confianza', 'eventual', 'sustituto', 'residente')` · `turno IN ('matutino', 'vespertino', 'nocturno')` · `puesto <> 'medico' OR cedula_profesional IS NOT NULL` · `especialidad_id IS NULL OR cedula_especialidad IS NOT NULL` · `telefono ~ '^[0-9]{10}$'` · `correo_electronico ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'`

Cambios: `area_unidad_id` se cambia por `consultorio_id`: el empleado está adscrito a un consultorio y su área es la del consultorio. Así no queda el triángulo empleado–consultorio–área. `turno` vuelve, con CHECK. El médico familiar de un derechohabiente es el del consultorio y turno de su adscripción vigente. Sin UNIQUE (consultorio_id, turno): la tabla guarda también al personal que ya dejó la plaza (no tiene fecha de baja), así que en un consultorio y turno hay varios médicos a lo largo de los años.

### Derechohabiencia

#### `derechohabiente`

**Responsabilidad:** Persona con derecho a atención médica.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `derechohabiente_id` | SERIAL | PK | no |  |
| `nss` | CHAR(11) |  | no | el beneficiario lleva el NSS de su titular |
| `agregado_medico` | VARCHAR(10) |  | no | campo normal, no calculado |
| **`curp`** | CHAR(18) |  | no | sin UNIQUE: hasta dos registros por persona (asegurado y beneficiario) |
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

Restricciones: `UNIQUE (nss, agregado_medico)` · `UNIQUE (curp, agregado_medico ~ '(CONY|CONC|UCIV|HIJO|HEST|HINC|PADR|MADR)$')  (índice: a lo más un registro de asegurado y uno de beneficiario por persona)` · `nss ~ '^[0-9]{11}$'` · `curp ~ '^[A-Z]{4}[0-9]{6}[HM][A-Z]{5}[A-Z0-9][0-9]$'` · `sexo IN ('H', 'M')` · `fecha_nacimiento <= CURRENT_DATE` · `fecha_alta >= fecha_nacimiento` · `fecha_defuncion IS NULL OR fecha_defuncion >= fecha_nacimiento` · `tipo_sangre IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')` · `codigo_postal ~ '^[0-9]{5}$'` · `telefono ~ '^[0-9]{10}$'` · `correo_electronico ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'`

Cambios: Absorbe `asegurado` (NSS) y el subtipo vacío `beneficiario`. Se quitan `identificado` y `senas_particulares` (el paciente sin identificar queda fuera del alcance) y `estatus` (la vigencia se calcula). Recibe `tipo_sangre` de `expediente`. Todo lo que era obligatorio «si está identificado» vuelve a ser `NOT NULL`. v17: `curp` deja de ser UNIQUE. Una persona física puede tener dos registros, uno como asegurado (su NSS) y otro como beneficiario (el NSS de su titular), cada uno con su expediente: hasta dos expedientes. Un índice único sobre la CURP y el tipo de registro (el final del agregado médico) impide un tercero. Los datos personales de los dos registros coinciden (disparador), y las reglas de una persona (citas a la misma hora, un ingreso abierto, incapacidades sin traslape) se revisan por CURP.

#### `beneficiario`

**Responsabilidad:** Quién es beneficiario de quién y con qué parentesco.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `beneficiario_id` | SERIAL | PK | no |  |
| `titular_id` | INTEGER | FK → `derechohabiente` | no | quien da el derecho (antes asegurado_id) |
| `familiar_id` | INTEGER | FK → `derechohabiente` | no | quien lo recibe (antes beneficiario_id) |
| `parentesco` | VARCHAR(4) |  | no |  |
| `fecha_baja` | DATE |  | sí | fin del vínculo (antes fecha_fin_vigencia) |

Restricciones: `UNIQUE (titular_id, familiar_id)` · `titular_id <> familiar_id` · `parentesco IN ('CONY', 'CONC', 'UCIV', 'HIJO', 'HEST', 'HINC', 'PADR', 'MADR')`

Cambios: Sin cambios respecto a v16.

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

Cambios: Sin cambios respecto a v16.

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

Cambios: Sin cambios respecto a v16.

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

Cambios: Sin cambios respecto a v16.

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

Cambios: Sin cambios respecto a v16.

#### `afiliacion`

**Responsabilidad:** Relación laboral (o voluntaria) que da el derecho.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `afiliacion_id` | SERIAL | PK | no |  |
| `derechohabiente_id` | INTEGER | FK → `derechohabiente` | no | antes asegurado_id |
| `registro_patronal_id` | INTEGER | FK → `registro_patronal` | no |  |
| `modalidad_id` | INTEGER | FK → `modalidad` | no |  |
| `puesto_trabajo` | VARCHAR(80) |  | sí |  |
| `fecha_alta` | DATE |  | no | aviso de alta; antes fecha_inicio_vigencia |
| `fecha_fin_vigencia` | DATE |  | sí | cuotas pagadas hasta (voluntarios) |
| `fecha_baja` | DATE |  | sí | aviso de baja |

Restricciones: `fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= fecha_alta` · `fecha_baja IS NULL OR fecha_baja >= fecha_alta` · `UNIQUE (derechohabiente_id, registro_patronal_id) WHERE fecha_baja IS NULL  (índice parcial)`

Cambios: Sin cambios respecto a v16.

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
| `estatus` | VARCHAR(12) |  | no |  |
| **`fecha_hora_egreso_urgencias`** | TIMESTAMP |  | sí | solo urgencias: salida del servicio (antes urgencia) |
| **`destino_urgencias`** | VARCHAR(20) |  | sí | solo urgencias: a dónde salió (antes urgencia.destino) |

Restricciones: `estatus IN ('programada', 'en_atencion', 'atendida', 'cancelada', 'no_asistio')` · `destino_urgencias IN ('alta_domicilio', 'hospitalizacion', 'traslado', 'alta_voluntaria', 'defuncion')` · `(fecha_hora_egreso_urgencias IS NULL) = (destino_urgencias IS NULL)` · `fecha_hora_egreso_urgencias IS NULL OR fecha_hora_egreso_urgencias >= fecha_hora` · `fecha_hora_egreso_urgencias IS NULL OR estatus = 'atendida'` · `egreso y destino solo en citas de urgencias (disparador: el tipo sale del área)`

Cambios: Absorbe la tabla `urgencia`: `fecha_hora_egreso_urgencias` y `destino_urgencias`, opcionales, con CHECK (van juntos, el egreso no es anterior a la cita y solo una cita atendida tiene egreso). Que solo las citas de urgencias los lleven lo cuida un disparador.

#### `triage`

**Responsabilidad:** Clasificación de gravedad al llegar a urgencias.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `triage_id` | SERIAL | PK | no |  |
| **`cita_id`** | INTEGER | FK → `cita` | no | antes apuntaba a urgencia; 0..N por cita de urgencias |
| `fecha_hora_inicio` | TIMESTAMP |  | no |  |
| `fecha_hora_fin` | TIMESTAMP |  | sí |  |
| `color` | VARCHAR(8) |  | no |  |
| `apertura_ocular` | SMALLINT |  | sí | Glasgow |
| `respuesta_verbal` | SMALLINT |  | sí | Glasgow |
| `respuesta_motora` | SMALLINT |  | sí | Glasgow |

Restricciones: `color IN ('rojo', 'naranja', 'amarillo', 'verde', 'azul')` · `apertura_ocular BETWEEN 1 AND 4` · `respuesta_verbal BETWEEN 1 AND 5` · `respuesta_motora BETWEEN 1 AND 6` · `fecha_hora_fin IS NULL OR fecha_hora_fin >= fecha_hora_inicio`

Cambios: `cita_id` apunta a `cita` (ya no existe `urgencia`). Que la cita sea de urgencias lo cuida un disparador.

### Expediente clínico

#### `expediente`

**Responsabilidad:** Carpeta clínica de una persona: se abre una vez y se conserva.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `expediente_id` | SERIAL | PK | no |  |
| `derechohabiente_id` | INTEGER | FK → `derechohabiente` UQ | no | uno por persona |
| `fecha_apertura` | DATE |  | no |  |

Restricciones: `fecha_apertura <= CURRENT_DATE`

Cambios: Sin cambios respecto a v16.

#### `nota_medica`

**Responsabilidad:** Lo que el médico escribe de una atención.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `nota_medica_id` | SERIAL | PK | no |  |
| `cita_id` | INTEGER | FK → `cita` | no | antes en nota_consulta y nota_urgencia |
| `expediente_id` | INTEGER | FK → `expediente` | no | el expediente que la guarda |
| `empleado_id` | INTEGER | FK → `empleado` | no | quien la elabora y firma |
| `tipo` | VARCHAR(20) |  | no | antes tipo_nota_id |
| `fecha_hora` | TIMESTAMP |  | no |  |
| `sintomas` | TEXT |  | sí |  |
| `diagnostico` | TEXT |  | no |  |
| `pronostico` | TEXT |  | sí |  |
| `recomendaciones` | TEXT |  | sí |  |

Restricciones: `tipo IN ('historia_clinica', 'inicial', 'evolucion', 'interconsulta', 'referencia_traslado', 'contrarreferencia', 'control_prenatal', 'control_nino_sano', 'control_cronico', 'salud_trabajo', 'choque_reanimacion', 'observacion', 'egreso')`

Cambios: Sin cambios respecto a v16.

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

Restricciones: `peso > 0 AND peso <= 400` · `talla BETWEEN 0.30 AND 2.50` · `presion_sistolica BETWEEN 50 AND 300` · `presion_diastolica BETWEEN 20 AND 200` · `presion_diastolica < presion_sistolica` · `temperatura BETWEEN 30 AND 45` · `frecuencia_cardiaca BETWEEN 20 AND 250` · `frecuencia_respiratoria BETWEEN 4 AND 80` · `glucosa BETWEEN 10 AND 1000` · `saturacion_oxigeno BETWEEN 0 AND 100` · `imc GENERATED ALWAYS AS (CASE WHEN talla > 0 THEN round(peso / (talla * talla), 2) END) STORED`

Cambios: Sin cambios respecto a v16.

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

Cambios: Sin cambios respecto a v16.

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

Cambios: Sin cambios respecto a v16.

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

Cambios: Sin cambios respecto a v16.

### Laboratorio y gabinete

#### `estudio`

**Responsabilidad:** Estudio de laboratorio o gabinete que se puede pedir.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `estudio_id` | SERIAL | PK | no |  |
| `area_medica_id` | INTEGER | FK → `area_medica` | no | laboratorio o gabinete |
| `nombre` | VARCHAR(120) | UQ | no |  |
| `preparacion` | TEXT |  | sí | qué hace el paciente antes (ayuno…); antes «indicaciones» |

Cambios: Sin cambios respecto a v16.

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

Cambios: Sin cambios respecto a v16.

#### `bloque`

**Responsabilidad:** Sección de un informe de resultados (Fórmula Roja, Química Sanguínea…).

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `bloque_id` | SERIAL | PK | no |  |
| `nombre` | VARCHAR(80) | UQ | no |  |

Cambios: Sin cambios respecto a v16.

#### `detalle_estudio`

**Responsabilidad:** Qué parámetros lleva un estudio y en qué sección del informe.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `detalle_estudio_id` | SERIAL | PK | no |  |
| `estudio_id` | INTEGER | FK → `estudio` | no |  |
| `parametro_id` | INTEGER | FK → `parametro` | no |  |
| `bloque_id` | INTEGER | FK → `bloque` | sí | sección del informe |

Restricciones: `UNIQUE (estudio_id, parametro_id)`

Cambios: Sin cambios respecto a v16.

#### `solicitud_estudio`

**Responsabilidad:** Orden de estudios emitida en una atención.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `solicitud_estudio_id` | SERIAL | PK | no |  |
| `cita_id` | INTEGER | FK → `cita` | no |  |
| `folio` | VARCHAR(20) | UQ | no | antes «folio_solicitud» |
| `fecha_orden` | DATE |  | no |  |
| `diagnostico_presuntivo` | TEXT |  | no | sospecha que motiva el estudio |
| `fecha_hora_admision` | TIMESTAMP |  | sí | llegada del paciente al laboratorio |
| **`fecha_hora_cancelacion`** | TIMESTAMP |  | sí | cuándo se canceló; el estatus se calcula (v_solicitud_estudio) |

Restricciones: `fecha_hora_cancelacion IS NULL OR fecha_hora_admision IS NULL  (no se cancela una solicitud admitida)` · `fecha_hora_cancelacion IS NULL OR fecha_hora_cancelacion::date >= fecha_orden`

Cambios: `estatus` se cambia por `fecha_hora_cancelacion`: el estatus sale de la cancelación, la admisión y el avance de sus estudios, y se calcula en `v_solicitud_estudio`. Lo único que no se podía calcular era la cancelación.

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
| `fecha_hora_liberacion` | TIMESTAMP |  | sí | antes «fecha_hora_validacion» |
| `fecha_hora_entrega` | TIMESTAMP |  | sí |  |
| `interpretacion` | TEXT |  | sí | informe de gabinete; lo escribe quien libera |
| `archivo` | VARCHAR(255) |  | sí | ruta de la imagen (DICOM) o del informe (PDF) |

Restricciones: `UNIQUE (solicitud_estudio_id, estudio_id)` · `(empleado_realiza_id IS NULL) = (fecha_hora_realizacion IS NULL)` · `(empleado_libera_id IS NULL) = (fecha_hora_liberacion IS NULL)` · `(fecha_hora_liberacion IS NULL OR (fecha_hora_realizacion IS NOT NULL AND fecha_hora_liberacion >= fecha_hora_realizacion)) AND (fecha_hora_entrega IS NULL OR (fecha_hora_liberacion IS NOT NULL AND fecha_hora_entrega >= fecha_hora_liberacion))`

Cambios: Sin cambios respecto a v16.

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

Cambios: Sin cambios respecto a v16.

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

Cambios: Sin cambios respecto a v16.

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

Restricciones: `tipo_egreso IN ('curacion', 'mejoria', 'traslado', 'alta_voluntaria', 'fuga', 'defuncion')` · `condicion_clinica IN ('mejorado', 'estable', 'delicado', 'grave')` · `(tipo_egreso = 'defuncion') = (condicion_clinica IS NULL)`

Cambios: Sin cambios respecto a v16.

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

Cambios: Sin cambios respecto a v16.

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

Cambios: Sin cambios respecto a v16.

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

Cambios: Sin cambios respecto a v16.

### Incapacidades

#### `incapacidad`

**Responsabilidad:** Días de reposo autorizados en una atención.

| Columna | Tipo | Llave | Nulo | Nota |
|---|---|---|---|---|
| `incapacidad_id` | SERIAL | PK | no |  |
| `cita_id` | INTEGER | FK → `cita` | no |  |
| `serie_folio` | VARCHAR(20) | UQ | no |  |
| `ramo_seguro` | VARCHAR(3) |  | no | antes ramo_seguro_id |
| `tipo` | VARCHAR(3) |  | no | antes tipo_incapacidad_id |
| `fecha_expedicion` | DATE |  | no |  |
| `fecha_inicio` | DATE |  | no |  |
| `dias_autorizados` | SMALLINT |  | no |  |
| `fecha_fin` | DATE |  | generada | fecha_inicio + dias - 1 |

Restricciones: `ramo_seguro IN ('EG', 'RT', 'MAT')` · `tipo IN ('INI', 'SUB', 'REC')` · `fecha_expedicion <= CURRENT_DATE` · `dias_autorizados > 0` · `fecha_fin GENERATED ALWAYS AS (fecha_inicio + dias_autorizados - 1) STORED`

Cambios: `ramo_seguro` y `tipo_incapacidad` pasan a columnas con CHECK (3 valores cada una). Se quitan `incapacidad_inicial_id` (flujo del negocio) y `empleado_autoriza_id` (es el médico de la cita: 1,000 de 1,000). `cubre_empleo` se quita: los empleos amparados son las afiliaciones vigentes al inicio (1,000 de 1,000). v17: se quitan `documento_identificacion` y `numero_identificacion`: la identificación que mostró la persona no es responsabilidad del certificado de incapacidad (la persona ya está identificada por su registro).
<!-- /TABLAS -->

## 6. Orden de creación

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
27. `bloque`
28. `detalle_estudio`
29. `solicitud_estudio`
30. `detalle_solicitud`
31. `resultado`
32. `ingreso`
33. `egreso`
34. `cama`
35. `asigna`
36. `medico_trata`
37. `incapacidad`
<!-- /ORDEN -->

## 7. Conteos

<!-- CONTEO -->
| | Tablas | Columnas | Llaves foráneas | Circuitos |
|---|---|---|---|---|
| v16 | 38 | 271 | 49 | 12 |
| **v17** | **37** | **269** | **48** | **12** |
<!-- /CONTEO -->

Los 12 circuitos están justificados en la página 2 del diagrama. Ninguno es nuevo: el que pasaba por el área del
empleado ahora pasa por su consultorio (cita → empleado → consultorio → area_unidad ← cita).
