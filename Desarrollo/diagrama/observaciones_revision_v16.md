# Observaciones a la revisión del modelo v16

7 de diciembre de 2026. Responde a la revisión del equipo sobre la primera versión de v16. El modelo y el diagrama
ya tienen estos cambios; la guía completa está en [`../04_guia_relacional_v16.md`](../04_guia_relacional_v16.md) y
la justificación de cada atributo en [`justificacion_atributos_v16.md`](justificacion_atributos_v16.md).

**En resumen:** la primera versión simplificó de más en cuatro puntos y aquí se corrigen.

- La cita sin derechohabiente.
- El autor de la nota.
- El expediente.
- Los bloques.

| | Primera versión | Esta revisión |
|---|---|---|
| Tablas | 38 | 38 |
| Columnas | 268 | 271 |
| Llaves foráneas | 47 | 49 |
| Circuitos | 10 | 12 (dos más, justificados: el autor de la nota y el expediente de la nota) |

Las fuentes están al final. Marco cuáles leí completas y cuáles solo conozco por resultados de búsqueda.

## 1. Respuestas

### 1.1 Alergias y padecimientos

Se quitan del todo: tablas, menciones y migración. El profesor ya lo había dicho («el expediente no tiene alergias,
hay que quitarlo», min. 53–55). La NOM-004 tampoco las pide como registro aparte: en la historia clínica van dentro de
los antecedentes personales patológicos (6.1.1), que son texto de la nota.

`tipo_sangre` se queda en `derechohabiente`, porque no lo pidieron quitar. Si también queda fuera del alcance, es
una columna que se borra sin tocar nada más.

### 1.2 ¿Por qué una cita podía no tener derechohabiente?

Fue un error mío. Al sacar `identificado` de `derechohabiente`, intenté resolver al paciente desconocido dejando la
cita sin persona y con señas particulares. Pero una atención **siempre es de alguien**:

- sin derechohabiente no se sabe de quién es la nota, ni en qué expediente queda, ni a quién se le receta;
- la NOM-004 (5.9) pide en toda nota el nombre, la edad y el sexo del paciente, o su expediente;
- el propio profesor lo preguntó en la reunión: «si queda como un nulo, entonces ¿de quién es la cita?» (min. 10),
  y lo dejó como «un caso muy particular» (min. 11).

**Cómo queda:**

- `cita.derechohabiente_id` es obligatorio.
- `senas_particulares` se quita.
- El paciente sin identificar queda fuera del alcance.
- La nota queda en el expediente de la persona (`nota_medica.expediente_id`), y es el resultado de su cita
  (`nota_medica.cita_id`). Las dos llaves deben ser del mismo paciente.

En la práctica hospitalaria al desconocido se le abre un registro provisional con un folio, y trabajo social busca
su identidad. No encontré un procedimiento oficial del IMSS para esto; solo procedimientos estatales de trabajo
social en urgencias. Si algún día entra al alcance, sería un registro temporal que después se une al definitivo (decisión 11 de la guía).

### 1.3 Signos vitales cuando hay varios triages

`signos_vitales` **no es un catálogo**. Un catálogo es una lista que casi no cambia, como `especialidad`. Esta es una
tabla de registros: cada fila es **una toma**, con su hora y la cita a la que pertenece. Es como el estándar
internacional HL7 FHIR modela los signos vitales: cada medición es una observación ligada al paciente y a la
atención.

Ejemplo de una urgencia con dos triages:

| Hora | `triage` | `signos_vitales` | `nota_medica` |
|---|---|---|---|
| 10:02 | color amarillo, Glasgow 15 | toma 1: TA 150/95, FC 110, FR 22… | — |
| 10:40 | — | — | `inicial` (médico A) |
| 12:15 | color naranja (empeoró) | toma 2: TA 170/100, FC 125, FR 26… | — |
| 12:30 | — | — | `evolucion` (médico A) |
| 18:00 | — | toma 3 (enfermería) | `egreso` (médico B, cambio de turno) |

Todo cuelga de la misma cita (la urgencia). Cada triage deja su toma, cada revaloración también, y las notas no
repiten los signos. Qué toma corresponde a qué triage se sabe por la hora.

**Por qué no van dentro de la nota ni del triage.** La NOM-004 pide signos vitales en momentos distintos:

- en la historia clínica (6.1.2);
- en la nota inicial de urgencias (7.1.2);
- en la nota de ingreso (8.1.1);
- en la evolución, solo «según se considere necesario» (6.2.2);
- en la hoja de enfermería, como gráfica (9.1.2).

Si fueran columnas de la nota, se perderían las tomas sin nota (las del triage y las de enfermería). Si fueran
columnas del triage, no habría dónde poner las de consulta. Eso es justo lo que pidió el profesor: «ponerlo en un
solo lugar» (min. 54).

**Lo que faltaba:** la frecuencia respiratoria. Es uno de los cuatro signos vitales clásicos y la NOM-004 la pide
(6.1.2: «temperatura, tensión arterial, frecuencia cardiaca y respiratoria, peso y talla»). Ya está en el modelo.

**Lo que no se guarda:** quién tomó los signos o hizo el triage. Agregarlo cerraría otro circuito con `empleado`.
Si el profesor lo pide, se agrega con justificación.

### 1.4 ¿Los tipos de nota se concentran en una sola tabla?

Sí, y así era también en v15: los 16 tipos estaban en `nota_medica` por medio de `tipo_nota`. Lo que se unió en v16
fueron los **subtipos** `nota_consulta` y `nota_urgencia`, que no eran tipos de nota sino el lugar de la atención.
Solo se distinguían por la llave (a `cita` o a `urgencia`) y por los signos de consulta. El profesor lo dijo directo:
«se pegan a la cita y van a tener exactamente lo mismo» (min. 54).

El encabezado de la nota es el que él aprobó: fecha y hora, tipo, quién la elabora, síntomas, diagnóstico,
pronóstico y recomendaciones («está bien», min. 55). Los 16 tipos quedan en 13 en la columna `tipo` (tabla en la
sección 5 de la guía), porque «de urgencias» ya lo dice el área de la cita.

Cada tipo de nota pide en la NOM-004 un contenido distinto. Esto es lo que cubre v16 y lo que no:

| Tipo (NOM-004) | Lo que pide la norma | Dónde queda en v16 | Lo que no tiene columna |
|---|---|---|---|
| Historia clínica (6.1) | Interrogatorio, exploración con signos, diagnósticos, pronóstico, tratamiento | `sintomas`, `signos_vitales`, `diagnostico`, `pronostico`, `recomendaciones` | Exploración física, antecedentes |
| Evolución (6.2) | Evolución, signos si hace falta, resultados, diagnósticos, pronóstico, tratamiento | Igual | — |
| Interconsulta (6.3) | Criterios diagnósticos, plan de estudios, sugerencias; la firma el **médico consultado** | Igual, con su propio `empleado_id` | — |
| Referencia/traslado (6.4) | Establecimiento que envía, **establecimiento receptor**, resumen, motivo de envío | Quien envía sale de la cita | Unidad receptora |
| Inicial de urgencias (7.1) | Fecha y hora, signos, motivo, interrogatorio, **exploración física y estado mental**, diagnósticos, tratamiento | `cita.motivo`, `signos_vitales`, `sintomas`, `diagnostico` | Exploración física |
| Egreso (8.9) | Motivo del egreso, diagnósticos finales, plan, pronóstico, **causas de muerte** | `diagnostico`, `recomendaciones` | Causas de muerte (en hospitalización están en `egreso`) |

Lo que no tiene columna puede ir como texto en `sintomas` o en `diagnostico`, como hoy. Si el profesor pide
cumplir la norma al detalle, lo mínimo sería agregar `exploracion_fisica TEXT` a la nota. La unidad receptora de
una referencia cerraría un circuito con `unidad_medica`.

**«Y el autor»:** la primera versión lo quitaba porque en los datos siempre es el médico de la cita. Fue otro
error. La NOM-004 (5.10) exige en **toda** nota el nombre de quien la elabora. La interconsulta la escribe otro
médico, y en urgencias las notas cambian de médico con el turno. Se restauró `nota_medica.empleado_id`. El
triángulo que forma con la cita está justificado (circuito 4 de la guía).

### 1.5 ¿Por qué quitar `bloque`?

Lo quité porque «solo tenía un nombre» y lo convertí en texto. Fue un mal criterio:

- **Hay nombres que se reutilizan.** 12 de los 34 bloques aparecen en varios estudios. Por ejemplo, «Química
  Sanguínea» se repite en varios perfiles. Como tabla, el nombre se escribe una vez y no aparecen «Quimica
  sanguinea» y «Química Sanguínea» como si fueran distintos.
- **Ordena el informe como lo imprime un laboratorio real.** Por ejemplo, Fórmula Roja, Fórmula Blanca, Serie
  Plaquetaria. La NOM-007 (4.8) pide que el informe muestre los valores de referencia por sexo y edad, y el bloque
  agrupa esos renglones.
- **No cierra ningún circuito** y no repite datos.

Vuelve tal como estaba: `bloque (bloque_id, nombre)` y `detalle_estudio.bloque_id`. La relación «qué parámetros
lleva cada estudio y en qué bloque» es `detalle_estudio` (lo que llaman «detalle bloque»), que nunca se quitó.

Mejora posible: una columna `orden` en `detalle_estudio`, para que el informe salga siempre en el mismo orden y no
dependa del número de llave.

### 1.6 ¿Tiene sentido el diagnóstico presuntivo en la solicitud?

Sí. «Presuntivo» significa justamente que todavía no está confirmado. Es la sospecha que tiene el médico cuando
pide el estudio («sospecho diabetes, pido glucosa y hemoglobina glucosilada»), y por eso va en la orden. El
diagnóstico **confirmado** sale después, cuando el médico ve los resultados y lo escribe en su nota de evolución
(NOM-004, 6.2.3 y 6.2.4).

La NOM-004 (9.2.4) pide que el reporte del estudio diga el «problema clínico en estudio». Ese dato solo puede venir
de la solicitud, así que se queda obligatorio.

### 1.7 Interpretación y archivo del estudio

**Quién interpreta.** La NOM-004 (9.2) dice que el reporte lo elabora «el personal que realizó el estudio» y lo
firma «el personal que informa» (9.2.7 y 9.2.8). La NOM-007 (5.1.8) dice que el responsable sanitario firma o
autoriza a quien firma. En v16, quien informa es `empleado_libera_id`:

- en laboratorio, el químico que valida;
- en gabinete, el médico radiólogo, que escribe la `interpretacion`.

**Error en los datos:** en los 1,248 estudios de gabinete, quien libera es un `tecnico_radiologo`. Un técnico toma
la imagen, pero la interpretación es un acto médico: la debe liberar un médico con especialidad en radiología.
Hay que corregirlo en el generador de datos.

**Qué es `archivo`:** la ruta del archivo del estudio, no el archivo en sí. En los datos hay imágenes DICOM
(`ficticio/gabinete/00000007.dcm`, el formato estándar de imagen médica) e informes PDF. Los de laboratorio no lo
usan: sus valores van en `resultado`.

### 1.8 ¿Los consultorios solo tienen número?

Sí, y para el cuarto en sí basta: su número y su servicio (`area_unidad`), que a su vez dice la unidad y el piso.
Un consultorio no tiene turno: el mismo cuarto atiende en la mañana con un médico y en la tarde con otro. El
turno es de la persona: «UMF 20, consultorio 5, turno matutino» es lo que dice su constancia de vigencia, y eso es
`adscripcion`.

Lo que **falta** es qué médico atiende cada consultorio en cada turno, es decir, «mi médico familiar». La primera
versión lo quitó porque cerraba un triángulo (el área del médico es la de su consultorio, 559 de 559). Para el
negocio es un dato real: la asistente médica agenda la cita con el médico del consultorio y turno del paciente.

Lo dejé como **decisión 1** de la guía:

- **Si se recupera**, vuelven `empleado.consultorio_id` y `empleado.turno`, con `UNIQUE (consultorio_id, turno)`. El
  triángulo hay que justificarlo ante el profesor.
- **Si no**, la consulta «médico familiar» de `sql/32` tiene que cambiar.

Mi recomendación es recuperarlo.

### 1.9 ¿Por qué `modalidad.clave` es única?

Porque la clave **es** la modalidad. El IMSS identifica cada tipo de aseguramiento con un número oficial:
- en el régimen obligatorio, 10 (trabajadores permanentes y eventuales de la ciudad), 13 (del campo), 14 (eventuales
  del campo cañero), 17 (reversión de cuotas) y 30 (productores de caña);
- en el régimen voluntario, 32, 33, 35, 36, 38, 40, 42, 43 y 44.

Dos filas con clave 10 serían la misma modalidad duplicada, con riesgo de que una diga «obligatorio» y la otra
«voluntario». El `UNIQUE` impide eso. Incluso podría ser la llave primaria; se usa `modalidad_id` solo por la
convención de llaves sustitutas.

Al revisarla salieron tres inconsistencias en los datos:

| Clave | Problema |
|---|---|
| `PE` | No es una modalidad oficial: su propia descripción dice «clave interna del proyecto». Las 346 afiliaciones de pensionados tienen como patrón al IMSS y como puesto «Pensionado». Un pensionado no tiene relación laboral; es un parche para que tenga NSS y vigencia |
| `34` | Su descripción dice que desde noviembre de 2022 las personas trabajadoras del hogar pasaron a la modalidad 10, pero hay 54 afiliaciones en la 34 con alta posterior |
| `40` | No da servicio médico (Ley del Seguro Social, art. 218, según la descripción). Hoy no hay afiliaciones en ella, pero la vista de vigencia debe excluirla. Falta un dato en `modalidad` que diga si da servicio médico |

### 1.10 `fecha_defuncion`, ¿por qué no `fecha_baja` o un estatus?

Está detallado en la justificación de atributos. En corto:

- En el IMSS **la baja no es de la persona**:
  - el patrón da de **baja la afiliación** (`afiliacion.fecha_baja`);
  - el titular da de **baja a un beneficiario** (`beneficiario.fecha_baja`).
- La persona sigue existiendo: hoy puede estar sin vigencia y mañana tenerla con un empleo nuevo. Su expediente se
  conserva al menos cinco años después del último acto médico (NOM-004, 5.4).
- `estatus` (vigente, no vigente, baja) mezclaba tres cosas y cambia solo. Al perder el empleo, la persona conserva
  ocho semanas de derechos (Ley del Seguro Social, art. 109). Guardarlo obliga a actualizarlo todos los días; se
  calcula.
- Lo único que termina a la persona es su muerte, y eso es un hecho con fecha: `fecha_defuncion`. Hoy 52 personas
  murieron en urgencias u hospitalización y todas tenían estatus «baja». Las otras 389 con «baja» no tienen causa
  registrada: el estatus guardado no explicaba por qué.

## 2. Cómo lo vive una persona

Recorrido de una persona en el IMSS, con la tabla donde queda cada paso. Sirve para revisar que el modelo cubra lo
que pasa en la unidad.

| # | Qué pasa | Quién lo registra | Tablas |
|---|---|---|---|
| 1 | El patrón la da de alta en el IMSS con su NSS, en una modalidad | Patrón (aviso de alta) | `afiliacion` (`fecha_alta`, `modalidad_id`, `registro_patronal_id`) |
| 2 | Se registra en su Unidad de Medicina Familiar y recibe consultorio y turno | Asistente médica | `derechohabiente`, `adscripcion` |
| 3 | Registra a su esposa e hijos; cada uno recibe su agregado médico con el NSS del titular | Asistente médica (trámite del asegurado) | `derechohabiente`, `beneficiario` |
| 4 | Saca cita con su médico familiar | Asistente médica o en línea | `cita` (`estatus = 'programada'`) |
| 5 | El día de la cita le toman peso, talla y signos vitales | Asistente o enfermería | `signos_vitales` |
| 6 | El médico la atiende y escribe la nota | Médico | `cita` (`'atendida'`), `nota_medica` |
| 7 | Le receta medicamentos y la farmacia de la unidad los surte, a veces en parte | Médico, farmacia | `receta`, `detalle_receta` (`cantidad_surtida`) |
| 8 | Le pide estudios por un diagnóstico presuntivo; el laboratorio los hace, los valida y los entrega | Médico, químico, técnico, radiólogo | `solicitud_estudio`, `detalle_solicitud`, `resultado` |
| 9 | Si trabaja y no puede ir a trabajar, le dan incapacidad | Médico | `incapacidad` (los empleos amparados se calculan) |
| 10 | La envían al especialista del hospital: es otra cita, sin ligarla a la anterior | Médico, asistente | Nota de `referencia_traslado`, otra `cita` |
| 11 | Una noche llega a urgencias: triage, atención, revaloraciones | Enfermería o médico de triage, médicos | `cita`, `urgencia`, `triage`, `signos_vitales`, `nota_medica` |
| 12 | De urgencias pasa a hospitalización: cama, médicos tratantes, egreso | Médicos, admisión | `ingreso`, `asigna`, `cama`, `medico_trata`, `egreso` |
| 13 | Pierde el empleo: conserva ocho semanas de derechos; después, sin vigencia | Patrón (aviso de baja) | `afiliacion.fecha_baja`; la vigencia se calcula |
| 14 | Muere | Médico (egreso o urgencias) | `egreso` o `urgencia` con defunción, `derechohabiente.fecha_defuncion` |

Huecos que deja el recorrido. Ninguno es error del modelo actual, pero conviene decidirlos:

| Paso | Hueco | Propuesta |
|---|---|---|
| 4 | No se sabe quién es «su médico familiar» | Decisión 1 de la guía (médico por consultorio y turno) |
| 5, 11 | No se guarda quién tomó los signos ni quién hizo el triage | Solo si el profesor lo pide: cerraría un circuito |
| 10 | La nota de referencia no dice a qué unidad la envían (NOM-004, 6.4.2) | Columna opcional `unidad_destino_id`, con circuito justificado, o texto en la nota |
| 12 | Las notas diarias del internamiento (NOM-004, 8.3: al menos una al día) colgarían de la cita de urgencias que originó el ingreso | Revisarlo cuando el profesor vea hospitalización |
| 9 | El subsidio de la incapacidad depende del salario base de cotización, que no está en `afiliacion` | Fuera del alcance mientras no se calculen subsidios |

## 3. Lo que simplifiqué, revisado

| Simplificación de la primera versión | Riesgo | Cómo queda |
|---|---|---|
| Cita sin derechohabiente | Atención sin dueño | **Revertida** (1.2) |
| Quitar el autor de la nota | Incumple la NOM-004 | **Revertida** (1.4) |
| Quitar la tabla `expediente` | El profesor la aprobó tal cual | **Revertida**: vuelve con su fecha de apertura |
| `bloque` como texto | Nombres inconsistentes, sin orden | **Revertida** (1.5) |
| Alergias y padecimientos en la persona | Fuera del alcance | **Quitadas** (1.1) |
| Médico del consultorio | Se pierde «mi médico familiar» | **Decisión 1**, con recomendación de recuperarlo |
| Unir `ooad` y `umae` | Que una subdelegación apunte a una UMAE | Se queda: lo cuida la aplicación; alternativa en la decisión 6 |
| Quitar `farmacia` y `almacena` | No se sabe en qué farmacia se surtió | Se queda: 10,264 de 10,264 se surten en la unidad de la cita; sin existencias, `almacena` no era un inventario |
| Quitar `cubre_empleo` | — | Se queda: 1,000 de 1,000 son las afiliaciones vigentes |
| Quitar `cita.tipo` | — | Se queda: cada área tiene un solo tipo de cita |
| Quitar `solicitud_estudio.empleado_captura_id` | No se sabe quién tecleó la orden | Se queda: es administrativo; quien ordena es el médico de la cita |
| Unir `detalle_laboratorio` y `detalle_gabinete` en `detalle_solicitud` | — | Se queda: una no tenía datos y la otra tenía dos columnas opcionales |
| Tipos de nota de 16 a 13 | — | Se queda: los tres que se unen solo cambiaban «de urgencias» |

## 4. Inconsistencias encontradas

### En el modelo

Corregidas en esta revisión, con renombres (sección 4 de la guía):

- «estado» significaba dos cosas: la entidad federativa y la etapa de un registro. Ahora la etapa se llama
  `estatus` en `cita`, `solicitud_estudio`, `cama` y `registro_patronal`.
- `numero` era el número de la calle en `unidad_medica` y `patron`, y `numero_exterior` en `derechohabiente`. Ahora es
  `numero_exterior` en todos.
- «indicaciones» era la preparación del paciente en `estudio` y las órdenes médicas en `egreso`. La de `estudio`
  pasa a `preparacion`.
- `empleado_libera_id` iba con `fecha_hora_validacion`. Ahora es `fecha_hora_liberacion`.
- `folio_solicitud` y `folio`, `egreso.fecha_hora` y `ingreso.fecha_hora_ingreso` quedan con el mismo patrón.

Pendientes. No los cambié porque tocan muchas cosas o necesitan decisión:

| Dónde | Observación |
|---|---|
| `cita` | En urgencias no hay cita programada: es una atención. El nombre confunde, pero cambiarlo toca toda la base y la documentación |
| `ingreso.via_procedencia` | Usa `consulta_externa` y `urgencias` como `area_medica.categoria`, que ahora tiene `medicina_familiar` aparte. En parte se deduce de la cita; `traslado` y `programado` no |
| `derechohabiente.lugar_nacimiento` | La CURP ya trae la entidad de nacimiento (posiciones 12 y 13). Sería más preciso llamarlo `entidad_nacimiento`, o calcularlo de la CURP |
| `derechohabiente.agregado_medico` | Guarda, junto con otras cosas, el sexo y el año de nacimiento. Si se corrige uno, el agregado queda viejo. El profesor lo quiso así; hay que saberlo |
| `medicamento` | Falta la clave del cuadro básico, que es como el IMSS identifica cada medicamento. Hoy la identidad es nombre más presentación |
| `modalidad` | Falta si da servicio médico (modalidad 40) |
| `parentesco` | `HIJO`, `HEST` y `HINC` mezclan el parentesco con la condición del hijo (edad, estudio, incapacidad). Cuando el hijo cumple 16, cambia el valor y se pierde la historia |

### En los datos ficticios

| Hallazgo | Cantidad |
|---|---|
| La CURP no trae entidad de nacimiento (`XX`, que significa nacido en el extranjero), pero `lugar_nacimiento` dice un estado | 5,000 de 5,000 |
| Estudios de gabinete liberados por un técnico, no por un médico | 1,248 de 1,248 |
| Pensionados afiliados con el IMSS como patrón | 346 |
| Afiliaciones en la modalidad 34 después de su migración a la 10 | 54 |
| `afiliacion.fecha_fin_vigencia` siempre igual (2027-07-31) | 152 de 152 |
| Choque de `UNIQUE (nss, agregado_medico)`: dos hijas del mismo titular nacidas en 2016 | 1 |
| Estatus «baja» sin defunción ni otra causa registrada | 389 |
| El médico de una cita de medicina familiar no es el del consultorio y turno del paciente | 10,590 de 17,246 |

Lo que **sí** está bien en los datos:

- La CURP coincide con el sexo y la fecha de nacimiento (5,000 de 5,000).
- No hay citas después de una defunción.
- No hay recetas, notas, estudios, incapacidades ni ingresos en citas canceladas o no atendidas.
- Ninguna nota es anterior a su cita.
- Ningún egreso es anterior a su ingreso.
- Todas las adscripciones son a Medicina Familiar de primer nivel.
- Toda cita de medicina familiar es en la unidad de adscripción.
- Toda urgencia que pasó a hospital tiene su ingreso.
- Las camas de urgencias no son censables, como en las estadísticas oficiales.

## 5. El diagrama

Las líneas se rehicieron para que se lean como relaciones y no como pistas de una placa madre:

- **Cada línea llega a su tabla por un punto propio.** Antes todas entraban al renglón de la llave primaria y se
  juntaban en un solo punto.
- **Cada línea tiene su propio carril** en los huecos entre columnas y en los pasillos entre filas de módulos.
- En un mismo hueco, las líneas se anidan: la de recorrido más corto va más cerca de la tabla. Así no se cruzan
  entre ellas.
- Ninguna pasa por encima de una tabla; si el camino directo choca, rodea por el pasillo.
- Los módulos se reacomodaron para acortar las líneas. **Consulta** está al centro, con Derechohabiencia a la
  izquierda, Personal a la derecha, Organización arriba y, abajo, los módulos que cuelgan de la cita.

El generador lo comprueba solo y hoy reporta «0 tramos sobre tablas, 0 tramos encimados». Quedan líneas largas
porque la relación lo es:
- `adscripcion` → `consultorio`;
- `cama` → `area_unidad`;
- las de laboratorio hacia `cita`.

Si se mueve una tabla a mano en draw.io, sus líneas conservan los puntos y hay que ajustarlas.

## 6. Fuentes

Leídas completas (secciones citadas):

- NOM-004-SSA3-2012, Del expediente clínico. Diario Oficial de la Federación:
  <https://dof.gob.mx/nota_detalle_popup.php?codigo=5272787>. Leí de la sección 0 a la 12; la 13, la 14 y el
  apéndice no.
- NOM-007-SSA3-2011, Organización y funcionamiento de los laboratorios clínicos. Diario Oficial de la Federación:
  <https://dof.gob.mx/nota_detalle.php?codigo=5240925&fecha=27/03/2012>.

Consultadas por resultados de búsqueda (conviene abrirlas antes de citarlas en clase):

- HL7 FHIR, perfil de signos vitales: <https://www.hl7.org/fhir/observation-vitalsigns.html>
- IMSS, escala de triage de cinco colores: <https://www.imss.gob.mx/prensa/archivo/201912/576>,
  <https://www.imss.gob.mx/sites/all/statics/i2f_news/IMSS.%20Boleti%CC%81n.%20055.pdf>
- IMSS, registro en la UMF y cita médica: <https://imss.gob.mx/tramites/registro-umf>,
  <https://imss.gob.mx/cita-medica>, constancia de vigencia: <https://www.imss.gob.mx/tramites/imss02020b>
- IMSS, procedimiento con las modalidades de aseguramiento:
  <https://www.imss.gob.mx/sites/all/statics/pdf/procedimientos/9210-003-209.pdf>
- Ley del Seguro Social, art. 109 (conservación de derechos):
  <https://mexico.justia.com/federales/leyes/ley-del-seguro-social/titulo-segundo/capitulo-iv/seccion-quinta>
- IMSS, Norma de incapacidad temporal para el trabajo (ramo y tipo de certificado):
  <https://www.imss.gob.mx/sites/all/statics/pdf/manualesynormas/3000-B01-001.pdf>
- INEGI, camas censables: <https://inegi.org.mx/contenidos/programas/salud/doc/esep_instructivo_v2021.pdf>
- Trabajo social en urgencias (Jalisco, no IMSS):
  <https://info.jalisco.gob.mx/sites/default/files/leyes/dom-p199-hr3_001_atencion_de_pacientes_urg_y_con_ext.pdf>
- Ejemplo de agregado médico en una constancia (documento personal, **no oficial**):
  <https://es.scribd.com/document/1024221171/IMSS>

No encontré una fuente oficial sobre el formato del agregado médico ni sobre el registro de pacientes
desconocidos.
