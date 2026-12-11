# Arquitectura de la BD — relacional v20

Fuente que manda: [`modelo/IMSS_relacional_v20.drawio`](../modelo/IMSS_relacional_v20.drawio), páginas «Relacional
v20» y «Constraints y checks v20». Lo genera `Desarrollo/diagrama/modelo_v20.py`, y los cambios respecto a v19 están
en `Desarrollo/12_guia_relacional_v20.md`. Para construir y ejecutar, ver la [guía avanzada](guia-avanzada.md).

## 1. Resumen

**40 tablas, 276 columnas, 52 llaves foráneas y 13 circuitos**, todas en el esquema `public`. Los módulos solo agrupan el diagrama;
el de cada tabla queda en su comentario, entre llaves (`[ENTIDAD] {consulta} …`). `datos/verificar_modelo.py` compara
la base con el diagrama en cada construcción y no admite diferencias.

El diagrama v20 no trae el E-R. El último, el del v15 (página 3 de `modelo/IMSS_relacional_v15.drawio`), quedó en el
historial de git (hasta el commit 6f46c72) y no está actualizado.

### Llaves enteras (11 de diciembre)

Toda llave primaria es `tabla_id`, entera y autoincremental (en `estudio_laboratorio` y `estudio_gabinete`, el ID del
estudio). Sustituye a las llaves de código de v18 (abajo):

| Tabla | Antes | Ahora |
|---|---|---|
| `empleado` | `matricula` (`F0000123`) | `empleado_id` (123); sus FK: `empleado_id`, `empleado_realiza_id`, `empleado_libera_id` |
| `modalidad` | `clave` (`'10'`, `'PE'`) | `modalidad_id`: el número oficial del IMSS; pensionados, 45 |
| `tipo_unidad_medica` | `clave` (`'UMF'`) | `tipo_unidad_medica_id` (1 a 33, en el orden de su catálogo; UMF es 30) |
| `organo_desconcentrado` | `organo_id` | `organo_desconcentrado_id`; `subdelegacion.ooad_id` también toma ese nombre |
| `receta`, `solicitud_estudio` | `folio` (UNIQUE) | se quita: el folio es el ID |
| `incapacidad` | `serie_folio` (UNIQUE) | se quita: el folio es `incapacidad_id` |

Quedan 40 tablas, 276 columnas y 52 llaves foráneas. Los apartados siguientes describen cada cambio como se hizo en su
momento, con los nombres de entonces.

### Cambios del módulo de estudios (R11)

`estudio` pierde `tipo` y gana `clave` (única), `nivel_atencion_minimo` (1 a 3) y `preparacion` (obligatoria). El tipo ahora
lo da la tabla en que está el estudio: `estudio_laboratorio` (`grupo`, `muestra`) o `estudio_gabinete` (`modalidad`,
`medio_contraste`), cada una con `estudio_id` como PK y FK a `estudio`. `detalle_estudio` (los parámetros) apunta a
`estudio_laboratorio`, porque solo el laboratorio lleva parámetros; `detalle_solicitud` sigue apuntando a `estudio`, porque
una orden mezcla los dos tipos. `solicitud_estudio` pasa a `solicitud_estudio_id` (SERIAL) como PK y el `folio` queda
`UNIQUE`; `detalle_solicitud.solicitud_estudio_id` lo reemplaza como FK. Son 4 tablas y llaves más: 40 tablas, 279
columnas, 52 llaves y 13 circuitos. Como sin `tipo` la estructura ya no impide que un estudio esté en los dos subtipos o en
ninguno, lo cuidan los disparadores (exclusividad y totalidad diferida; ver [`disparadores.md`](disparadores.md)). Un
estudio solo se realiza en una unidad cuyo `tipo_unidad_medica.nivel_atencion` sea mayor o igual que su
`nivel_atencion_minimo`. El catálogo trae los 631 estudios oficiales (469 de laboratorio y 162 de gabinete).

### Cambios de v20

Una columna por otra en `estudio`: se quita `area_medica_id` y vuelve `tipo` (`laboratorio` o `gabinete`), con un `CHECK`
(observación del profesor, «este no va aquí»: el estudio no pertenece a un área). El área que lo pide sale de la cita de
la solicitud, y la que lo realiza, de su cita de realización. Se va una llave foránea (47) y dos circuitos (12), y el
disparador de `estudio`, que cubre el `CHECK`. El diagrama se dibuja con líneas pegadas a las filas, ortogonales y con su
cardinalidad, con el acomodo del v19 y puntos fijos solo en unas pocas de las 52 líneas (ver la guía).
Detalle y lo que sigue abierto: [`Desarrollo/12_guia_relacional_v20.md`](../Desarrollo/12_guia_relacional_v20.md).

### Cambios de v19

Una sola columna: `detalle_solicitud.cita_id`, la cita en que se realiza cada estudio (reunión del 8 de diciembre).
La solicitud sigue apuntando a la cita que la pide; el estudio apunta a la que lo hace, de laboratorio o gabinete (en
urgencias, la misma urgencia). Esa cita no lleva médico ni nota, y `v_solicitud_estudio` agrega el estatus `agendada`.
Detalle: `Desarrollo/10_guia_relacional_v19.md`, en el historial de git (hasta el commit 6f46c72).

### Cambios de v20: M1 (11 de diciembre)

`receta` e `incapacidad` vuelven a tener un ID numérico como llave (`receta_id`, `incapacidad_id`, SERIAL); el folio de
la receta y la serie y folio de la incapacidad pasan a UNIQUE NOT NULL. El folio identifica al documento y es lo que se
muestra; el ID es la llave para ligar tablas: `detalle_receta` apunta a `receta_id`, y los disparadores, las vistas y las
revisiones comparan por ID. `solicitud_estudio` conserva su folio como llave hasta el módulo de estudios.

### Cambios de v20: M6 (11 de diciembre)

`medicamento` queda con `medicamento_id`, `nombre`, `presentacion` y `via_administracion`. La dosis máxima, el uso y el riesgo en el embarazo
(que v20 había añadido) se quitaron porque ninguna regla de la base las leía: solo vivían en `datos/reglas/medicamentos.csv`, de donde el
generador las toma, y llegan a las pruebas como la vista `regla_medicamentos`.

### Cambios de v18

Seis tablas usaron su propio código como llave primaria sin ID numérico; `receta` e `incapacidad` volvieron al ID en v20 (M1, arriba):

| Tabla | Antes (v17) | Ahora | La referencian con |
|---|---|---|---|
| `tipo_unidad_medica` | `tipo_unidad_medica_id` | `clave` | `tipo_unidad_medica_clave` |
| `modalidad` | `modalidad_id` | `clave` | `modalidad_clave` |
| `empleado` | `empleado_id` | `matricula` | `empleado_matricula`, `empleado_realiza_matricula`, `empleado_libera_matricula` |
| `solicitud_estudio` | `solicitud_estudio_id` | `folio` | `solicitud_estudio_folio` |

Sin `ON UPDATE CASCADE`: un código que ya se usa en otra tabla no se puede corregir.

### Cambios de v17

| Cambio | Antes (v16) | Ahora |
|---|---|---|
| El empleado está adscrito a un consultorio | `empleado.area_unidad_id` | `empleado.consultorio_id`; su área y su unidad son las del consultorio (`v_empleado`). Sin el triángulo empleado–consultorio–área |
| Turno del empleado | no estaba | `empleado.turno` con `CHECK` (matutino, vespertino, nocturno). El del derechohabiente sigue en `adscripcion.turno` (matutino, vespertino) |
| Urgencia | tabla `urgencia` (subtipo de cita) | `cita.fecha_hora_egreso_urgencias` y `cita.destino_urgencias`, opcionales; `triage.cita_id` apunta a `cita` |
| Estatus de la solicitud de estudios | `solicitud_estudio.estatus`, que recalculaba un disparador | `solicitud_estudio.fecha_hora_cancelacion`; el estatus se calcula en `v_solicitud_estudio` |
| CURP | `UNIQUE`: una fila por persona | `NOT NULL` y `CHECK`, sin `UNIQUE`: una persona puede tener dos registros (asegurado y beneficiario), cada uno con su expediente; `UNIQUE (curp, tipo_registro)` impide un tercero |
| Identificación en la incapacidad | `documento_identificacion`, `numero_identificacion` | se quitan: no son responsabilidad del certificado |
| Restricciones en el diagrama | la página 1 solo mostraba NN y UQ | también CK, U1/U2… (UNIQUE de varias columnas), UQ* (parcial o con expresión) y EX; `verificar_modelo.py` las compara con la base |

El médico familiar de un derechohabiente es el del consultorio y turno de su adscripción vigente (consulta 23 de
`sql/32_consultas.sql`). `empleado` también guarda al personal que ya dejó su plaza, así que en un consultorio y turno
puede haber varios médicos a lo largo de los años: no hay `UNIQUE (consultorio_id, turno)`.

**Dos registros por persona.** Los dos registros de una persona (misma CURP) comparten nombre, sexo, nacimiento,
tipo de sangre y defunción: un disparador rechaza un segundo registro con otros datos y copia al otro registro
cualquier corrección o la defunción. Lo que es de la persona y no del registro se revisa por CURP: dos citas a la
misma hora, más de un ingreso abierto, incapacidades traslapadas y que la cita en que se realiza un estudio sea del
mismo paciente que la solicitud (quien deja de ser beneficiario entre la orden y el estudio se lo hace con su otro
registro).

## 2. Capas

| Capa | Contenido | Archivos |
|---|---|---|
| 1. Estructura | tablas, PK, FK, `CHECK`, `UNIQUE`, índices en cada FK | `sql/00–10` |
| 2. Reglas | disparadores que validan y que completan (ver [disparadores](disparadores.md)); los índices parciales y la exclusión van con su tabla | `sql/11` |
| 3. Derivados | 2 columnas generadas (`signos_vitales.imc`, `incapacidad.fecha_fin`) y las vistas | `sql/12` |
| 4. Revisión | funciones que revisan los datos en bloque | `sql/13`, `sql/14` |
| 5. Carga | catálogos depurados y datos ficticios | `sql/20`, `sql/21`, `sql/22` |
| 6. Verificación | consistencia, pruebas de rechazo, consultas de ejemplo y, en la carga completa, cobertura de los catálogos | `sql/30`–`sql/33` |

| Módulo | Tablas |
|---|---|
| organizacion | organo_desconcentrado, subdelegacion, tipo_unidad_medica, unidad_medica, area_medica, area_unidad, consultorio |
| personal | especialidad, empleado |
| derechohabiencia | derechohabiente, beneficiario, adscripcion |
| afiliacion | patron, registro_patronal, modalidad, afiliacion |
| consulta | cita, triage |
| expediente | expediente, nota_medica, signos_vitales |
| farmacia | medicamento, receta, detalle_receta |
| laboratorio | estudio, parametro, detalle_estudio, solicitud_estudio, detalle_solicitud, resultado |
| hospitalizacion | ingreso, egreso, cama, asigna, medico_trata |
| incapacidad | incapacidad |

**Ejes del modelo.** `cita` es el centro de la operación: de ella salen triage, receta, solicitud de estudio,
ingreso, incapacidad, nota médica y signos vitales; una cita de urgencias guarda además su egreso y su destino.
`area_unidad` es el punto de servicio, y `consultorio` el cuarto donde trabaja cada empleado y al que se adscribe cada
derechohabiente. Quien cotiza y quien es
beneficiario son la misma tabla, `derechohabiente`; `beneficiario` une a un titular con un familiar.

**Convenciones.** snake_case en singular; llaves `SERIAL`; nombres `pk_`, `fk_`, `uq_`, `ck_`, `ix_`;
`ON DELETE CASCADE` solo en `detalle_receta` y `detalle_estudio` (hacia su estudio).

## 3. Qué cuida la base y qué no

La base cuida:

- los dominios y la coherencia dentro de la fila (`CHECK`: por ejemplo, el egreso y el destino de urgencias van
  juntos, y una solicitud admitida no se cancela), las llaves y la unicidad;
- que dos pacientes no ocupen la misma cama;
- con disparadores, las reglas del negocio que cruzan filas o tablas: quién puede atender, firmar o liberar, el
  derecho a servicio, el ciclo de vida de la cita, el orden de las fechas y las defunciones;
- con disparadores, la afiliación según el IMSS: la modalidad es la de su registro patronal (posiciones 9 y 10 del
  número), el patrón corresponde a esa modalidad (una universidad solo tiene registros de seguro facultativo), el
  puesto es el de la modalidad o el del giro del patrón, el facultativo no convive con otra afiliación y la
  continuación voluntaria exige 52 semanas en los cinco años previos a la baja (LSS art. 218). También el código
  postal de cada domicilio y la clase de riesgo de cada fracción. Ver
  [disparadores § Afiliación y registro patronal](disparadores.md#afiliación-y-registro-patronal).

Los disparadores también completan lo que el negocio exige siempre. Al dar de alta a una persona se abre su
expediente. Una cita que empieza a atenderse trae su nota médica, y una de urgencias queda atendida al registrar su
egreso. El egreso hospitalario libera la cama, y una defunción da de baja lo que seguía vigente.

Todo eso está en [disparadores](disparadores.md), con cómo se captura a mano. Cada validación tiene su revisión en
bloque en `sql/13`; esa revisión es la que usa la carga masiva, que copia sin disparadores.

Lo que el disparador no ve lo revisa solo `sql/13`: reglas sobre el conjunto (una estancia sin huecos de cama, todo
ingreso con médico tratante) y la coherencia clínica de `datos/reglas`.

## 4. Derivados (no se guardan)

| Dato | Vista |
|---|---|
| Tipo de cita (de la categoría del área) | `v_cita` |
| Área y unidad donde trabaja un empleado (las de su consultorio) | `v_empleado` |
| Edad y derecho a servicio médico, con las ocho semanas de conservación (LSS, art. 109) | `v_derechohabiente` |
| Situación de la afiliación | `v_afiliacion` |
| Glasgow total | `v_triage` |
| Límite de 72 horas de la receta (informativo) | `v_receta` |
| Tipo de solicitud · estatus de la solicitud (cancelación, admisión y avance) | `v_estudio`, `v_solicitud_estudio` |
| Resultado con su rango de referencia | `v_resultado` |
| Días de estancia · cama ocupada | `v_ingreso` · `v_cama` |
| Paciente y médico de la incapacidad · empleos que ampara | `v_incapacidad` · `v_incapacidad_empleo` |
| Notas y signos de un expediente | `v_expediente` |

## 5. Datos

### 5.1 Catálogos

La única fuente de catálogos es `datos/fuentes/` (las entregas del equipo, `Parte-*.zip`, y los complementos escritos
a mano). `datos/depurar_catalogos.py` los depura con reglas con nombre, los valida y los escribe en `datos/catalogos/`
con un manifiesto; de ese manifiesto sale `sql/20_carga_catalogos.sql`, que carga las 17 tablas de catálogo (31,099
filas). El generador de datos ficticios lee los mismos CSV (apoyo y reglas). Todo está en [catálogos](catalogos.md).

Las plantillas de los estudios de gabinete (método e interpretación) se conservan en `datos/plantillas_gabinete.csv`.
Parentesco, tipo de nota, ramo de seguro y tipo de incapacidad son claves con `CHECK`, no tablas.

Las 15 modalidades del catálogo tienen al menos un registro patronal que las admite (una modalidad sin ninguno no se
podría usar y la cobertura de la carga completa no la contaría). La 34 (personas trabajadoras del hogar) se aparta: el número no está en la LSS ni en el RACERF (pendiente, ver `Desarrollo/11`).

### 5.2 Datos desde v16

`datos/csv_basica` y `datos/csv_masiva` se generan sobre `datos/catalogos/`, con las mismas reglas en las dos cargas.
Lo que cambió respecto a v15:

| Dato | Regla |
|---|---|
| `nss` | el propio si cotiza; si no, el de su titular |
| `agregado_medico` | número + sexo (`M`/`F`) + año de nacimiento + tipo de asegurado (OR, ES, PE, FA, VO) o parentesco. **Formato supuesto** |
| `fecha_defuncion` | la de la defunción en urgencias o en el egreso |
| `tipo_sangre` | pasa del expediente a la persona |
| `signos_vitales` | una toma por consulta y por triage, con frecuencia respiratoria |
| Alergias y padecimientos | no están en v16 |
| Afiliación (catálogos v18) | cada afiliación en un registro de su modalidad: los empleos (10) en registros de empresas, con un puesto general o del giro del patrón; los estudiantes (32, seguro facultativo) en el de una institución educativa de su estado, con fin de vigencia y sin otra afiliación; pensionados (45), Seguro de Salud para la Familia (33) y continuación voluntaria (40) en un registro del IMSS; trabajadores del gobierno (38) donde hay registros de esa modalidad (Veracruz); y un 1.5 % de titulares en las otras nueve modalidades con registro (13, 14, 17, 30, 35, 36, 42, 43 y 44: campo, cañeros, reversión de cuotas, incorporación voluntaria de patrones, gobiernos, ejidatarios e independientes), en un registro de su modalidad, con el puesto de la modalidad o de la actividad del patrón |
| Modalidad 40 (continuación voluntaria) | cotiza para la pensión, pero no da servicio médico ni admite beneficiarios: no cuenta para el derecho a servicio (`fn_tiene_derecho`, `v_derechohabiente`) ni como empleo para una incapacidad. En los datos, algunos asegurados la usan después de su último empleo, si tienen 52 semanas cotizadas en los cinco años previos; la mitad sigue vigente al corte cuando el titular no tiene beneficiarios |
| Modalidad 17 (reversión de cuotas) | el patrón da el servicio médico con sus propios medios (LSS art. 89): igual que la 40, no cuenta para el derecho a servicio ni para las citas, y sus beneficiarios tampoco las tienen (su derecho sale del titular). Sí admite beneficiarios y cotiza. En el catálogo, `servicio_medico = false` sale de `datos/fuentes/complementos/modalidad_sin_servicio.csv` (D11, 11 de diciembre) |
| Cobertura (carga completa) | cada dato de los catálogos se usa al menos una vez: todo servicio de toda unidad tiene personal; las 75 especialidades, las modalidades que tienen registro patronal, los 805 registros (en la masiva, cada registro de un estado recibe al menos una afiliación antes de sortear los demás), los 187 medicamentos (cada uno con al menos un diagnóstico en `datos/reglas/medicamentos_diagnostico.csv` o en urgencias, ninguno solo por el respaldo oral genérico; los inyectables, en urgencias), los 74 estudios y sus parámetros aparecen en los datos. Lo exige `sql/33_cobertura.sql`, que no cuenta lo que el catálogo hace imposible: los 7 renglones del Perfil Prenatal con rangos de hombres o de niños (`datos/reglas/estudios.csv`) y las 4 áreas médicas que ninguna unidad tiene en `area_unidad` (61 a 64, pendientes en [catálogos](catalogos.md)) |
| Cifras del millón | base del 11 de diciembre de 2026, ya con las llaves enteras: 1,000,000 de derechohabientes en 1,079,371 registros, 38,153,357 filas ficticias (38,184,456 con los catálogos) y 6.9 GB de base. La corrida del 10 de diciembre tomó unos 40 minutos con 2 núcleos y unos 16 GB de disco al construir |
| Adscripción y domicilio | en la masiva, todas las UMF de cada estado tienen pacientes, en proporción a su capacidad (áreas en `area_unidad`, con un piso del 30 % del promedio del estado); en la básica, una muestra de UMF. El domicilio se toma del catálogo de direcciones solo en el municipio de la UMF de adscripción, nunca en otro estado. Por eso nadie vive en un municipio sin UMF: el catálogo no trae coordenadas para calcular la UMF más cercana a un domicilio |
| Modalidades ligadas a un centro de trabajo | las 13, 14, 17, 30, 35, 36, 42, 43 y 44 (campo, cañeros, reversión de cuotas, incorporación voluntaria, gobiernos, ejidos, independientes) solo se usan en estados con registros vigentes de esa modalidad: nadie cotiza en un ingenio o un ejido de otro estado. Los registros del IMSS (33, 40 y pensionados) pueden ser de otro estado, porque el catálogo trae pocos. Lo exige `sql/36` |
| Consultas y parentescos | una consulta (medicina familiar o especialidad) por persona al día; están los ocho parentescos, incluido el hijo mayor de 16 con incapacidad (`HINC`, LSS art. 84 fr. VI), que sigue de beneficiario sin límite de edad y no trabaja. Lo exige `sql/36`, que además muestra la cadena completa de una persona de cada parentesco |
| Personal (v17) | cada empleado en un consultorio: los médicos en el suyo; el resto del personal en un cuarto de trabajo de su servicio (laboratorio, farmacia, oficinas…). Medicina familiar con turno matutino y vespertino; urgencias reparte sus consultorios en los tres turnos. Cada consulta y cada urgencia cae en las horas del turno de su médico (`datos/reglas/turnos.csv`) y la consulta, en día hábil (calendario laboral); la revisión los exige |

### 5.3 Reglas de los datos ficticios

Los datos van del 1 de enero de 2000 a la fecha de corte (2 de diciembre de 2026), más citas programadas hasta mayo
de 2027. Las reglas del generador están descritas al inicio de `datos/generar_datos_inventados.py` y los criterios
clínicos en [`datos/reglas/`](../datos/reglas/README.md).

## 6. Revisión de los datos

Las cargas llaman a `fn_exigir_reglas()` antes del COMMIT: si algo no cumple, no se guarda nada.

| Función | Qué revisa | Reglas |
|---|---|---|
| `fn_revisar_reglas()` | las de los disparadores que no están en las otras funciones, sobre todas las filas | 7 |
| `fn_revisar_cardinalidad()` | llaves y cardinalidades que una FK o un `UNIQUE` no exigen | 19 |
| `fn_revisar_coherencia()` | coherencia entre módulos y políticas (la mayoría también la impide un disparador) | 70 |
| `fn_revisar_clinica()` | coherencia clínica según `datos/reglas`, y que cada regla apunte a algo del catálogo | 31 |

`sql/31_pruebas_reglas.sql` tiene 204 casos:

- 129 datos que la base rechaza y 4 casos válidos que acepta;
- 12 flujos de captura a mano que los automáticos completan;
- 41 que la revisión en bloque detecta, 28 de ellos clínicos, y 1 excepción clínica que debe admitir (Beta-hCG alta
  con tumor de testículo);
- 13 que la revisión en bloque detecta con los disparadores apagados, como en la carga masiva;
- 4 durante una carga masiva.

## 7. Pendiente de confirmar

| Tema | Qué se hizo |
|---|---|
| Formato del agregado médico | el de §5.2 |
| Quién libera y realiza estudios | laboratorista, técnico radiólogo o químico |
| Series de incapacidad | no se liga la subsecuente con su inicial: se reconocen por persona, ramo y fechas |
| Urgencia dentro de `cita` (v17) | egreso y destino como columnas opcionales de `cita`; por confirmar con el profesor |
| E-R | falta actualizarlo a v20 |
