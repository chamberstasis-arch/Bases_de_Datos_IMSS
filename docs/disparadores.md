# Disparadores

Código: [`sql/11_reglas.sql`](../sql/11_reglas.sql). Pruebas: [`sql/31_pruebas_reglas.sql`](../sql/31_pruebas_reglas.sql).

La base mantiene los datos consistentes con el modelo y con el negocio del IMSS, también al capturar a mano. Para
eso, los disparadores hacen dos cosas:

- **Validan.** Rechazan la fila que rompe una regla, con un mensaje que dice cuál (`ERROR: La cita 12 está
  cancelada: no puede emitir receta`). Son 26 disparadores `tg_validar` y `tg_documento`, que corren antes de
  escribir.
- **Completan.** Hacen por el usuario lo que el negocio exige siempre: abrir el expediente, crear la nota médica,
  dar por atendida la urgencia al registrar su egreso, liberar la cama, admitir la solicitud de estudios… Son 8
  disparadores `tg_automatico` y `tg_egreso_urgencias`.

Lo que cabe en una sola fila no necesita disparador: lo exigen los `CHECK` de la tabla. Por ejemplo, el egreso y el
destino de urgencias van juntos, y una solicitud admitida no se cancela. Lo mismo vale para la vía de administración del medicamento, que debe ser una de las diez que admite el `CHECK`. También son `CHECK`: los dígitos verificadores
del NSS (Luhn) y de la CURP; la CURP con la fecha de nacimiento, el siglo (la posición 17 es un dígito antes del 2000 y una
letra desde el 2000) y el sexo de la persona; que nombres, domicilio, diagnósticos, dosis y frecuencia no vayan en blanco;
la escala de Glasgow completa o ausente; la presión sistólica con su diastólica y una toma de signos con al menos una
medida; un parámetro con algún valor de referencia; y que la maternidad no tenga recaída.

Lo que se traslapa en el tiempo lo exigen las exclusiones, como las camas de `asigna`: un solo médico tratante a la vez en
cada ingreso (`ex_medico_trata_un_tratante`) y, por titular, una sola pareja, un solo padre y una sola madre a la vez,
incluso en el historial (`ex_beneficiario_una_pareja`, `ex_beneficiario_un_padre`). El índice único
`uq_beneficiario_vigente` impide el mismo vínculo dos veces sin baja.

Además, `tg_cierre` revisa cada cita al terminar la transacción (`COMMIT`), y `tg_unico_abierto` revisa los
ingresos. Así, dentro de una transacción los pasos pueden ir en cualquier orden.

Cada validación es la versión fila por fila de una regla de [`sql/13_revision.sql`](../sql/13_revision.sql). Esa
revisión en bloque es la que exige la carga masiva, que apaga los disparadores para copiar rápido. Por eso las dos
cargas cumplen exactamente las mismas reglas.

## 1. Cómo se captura a mano

Resumen por flujo. La guía completa, con cada `INSERT` y cómo encontrar los IDs, está en
[guía de inserción con SQL](insertar-datos.md). Los ejemplos usan IDs ilustrativos. Cada `INSERT` o `UPDATE` suelto es su propia transacción.

### Alta de una persona

```sql
INSERT INTO derechohabiente (nss, agregado_medico, tipo_registro, curp, nombres, primer_apellido, sexo, fecha_nacimiento,
                             fecha_alta, calle, numero_exterior, colonia, codigo_postal, municipio, estado)
VALUES ('12345678903', '1M1990OR', 'asegurado', 'PELJ900101HDFRPN07', 'Juan', 'Pérez', 'H', '1990-01-01', CURRENT_DATE,
        'Reforma', '10', 'Centro', '06000', 'Cuauhtémoc', 'Ciudad de México');
-- automático: se abre su expediente, con fecha de apertura igual a la de alta
INSERT INTO afiliacion (derechohabiente_id, registro_patronal_id, modalidad_clave, puesto_trabajo, fecha_alta) VALUES (…);
INSERT INTO adscripcion (derechohabiente_id, consultorio_id, turno, fecha_inicio) VALUES (…, CURRENT_DATE);
```

Lo que se valida:

- El agregado médico debe corresponder al sexo y al año de nacimiento.
- El código postal es del estado del domicilio.
- La afiliación empieza a los 15 años o después, en un registro patronal vigente.
- La afiliación lleva la modalidad de su registro patronal y un puesto que corresponde a ella o al giro del patrón
  (ver «Afiliación y registro patronal»).
- Una persona no tiene dos adscripciones al mismo tiempo.

El orden importa: primero la afiliación del titular y después sus beneficiarios, porque se revisa que su modalidad
los admita.

### Afiliación y registro patronal

El número de registro patronal tiene 11 posiciones: una letra y dos dígitos del municipio, cinco del consecutivo de
la subdelegación, dos de la **modalidad** (posiciones 9 y 10) y el dígito verificador. De ahí salen las reglas:

| Regla | Qué exige | Fuente de la regla |
|---|---|---|
| Modalidad de la afiliación | la que admite el registro: `10`, `13`, `14`, `30`, `35`, `43` y `44` en el registro de su número; `32` en uno de `32`, `36` en uno de `36`, `38` en uno de `38`, `42` en uno de `42`, `17` en uno de `17`. Los registros del IMSS (`33`) admiten `33` (Seguro de Salud para la Familia) y `PE` (pensionados), que administra el propio Instituto; los de `40`, la continuación voluntaria | `datos/catalogos/reglas/modalidad.csv` (vista `regla_modalidad_registro`) |
| Patrón del registro | la razón social o el RFC del patrón corresponden al grupo que admite la modalidad del registro: el IMSS (RFC `IMS421231I45`) tiene registros `33` y `40`; las universidades, tecnológicos, el IPN y colegios de bachilleres, `32` y `17`; las secretarías, gobiernos y poderes judiciales, `36`, `38` y `42`; las empresas, `10`, `13`, `14`, `17`, `30`, `35`, `43` y `44` | `datos/catalogos/reglas/registro_grupo.csv` (vista `regla_registros`) |
| Puesto de trabajo | el propio de la modalidad (`Estudiante` en el 32, `Pensionado` en PE, ninguno en 33 y 40) o, en un empleo, uno general (auxiliar administrativo, contador…) o uno de la actividad del patrón: la regla da el inicio de la fracción (división, grupo o fracción del Catálogo de Actividades, RACERF art. 196). Un docente en una constructora se rechaza | `datos/reglas/puestos.csv` |
| Seguro facultativo (32) | lleva fecha de fin de vigencia (ciclo escolar) y no se traslapa con otra afiliación propia de la persona, salvo la continuación voluntaria: es para estudiantes sin otra seguridad social | `fn_afiliacion_validar` |
| Continuación voluntaria (40) | después de una baja del régimen obligatorio con al menos 52 semanas cotizadas en los cinco años previos (LSS art. 218), sin traslaparse con un empleo ni con una pensión. Los días con dos empleos cuentan una vez | `fn_continuacion_permitida`; umbrales en `datos/reglas/parametros.csv` |
| Registro patronal | número con el formato del IMSS y una modalidad del catálogo en las posiciones 9 y 10; fracción de tres dígitos; la misma fracción siempre con la misma clase de riesgo; un prefijo de municipio pertenece a una sola subdelegación | `fn_registro_patronal_validar` |
| Domicilios | el código postal de un derechohabiente, un patrón o una unidad médica es de su estado (primeros dos dígitos, SEPOMEX) | `datos/reglas/cp_estados.csv` |

La razón social y el puesto son texto libre: la base no tiene una tabla de giros ni de puestos. Por eso las reglas
los agrupan con expresiones regulares y listas que se editan en `datos/reglas/`, sin tocar el SQL. Para capturar un
patrón de un grupo nuevo (por ejemplo, otra universidad), su razón social debe empezar como las del grupo; si no, se
trata como empresa y solo puede tener registros de las modalidades de empresa.

Las modalidades 13, 14, 17, 30, 35, 36, 42, 43 y 44 siguen en el catálogo, pero ningún registro patronal del zip
v18 es de ellas: no se pueden usar hasta que se capture un registro de esa modalidad.

### Consulta

```sql
INSERT INTO cita (derechohabiente_id, area_unidad_id, empleado_matricula, fecha_hora, motivo, estatus)
VALUES (…, …, …, '2026-12-10 09:00', 'Tos y fiebre', 'programada');
UPDATE cita SET estatus = 'en_atencion' WHERE cita_id = 900;
-- automático: nota médica en el expediente del paciente, del médico de la cita, con los síntomas del motivo
--             y diagnóstico «Pendiente de diagnóstico»
UPDATE nota_medica SET diagnostico = 'J00 Rinofaringitis aguda', recomendaciones = '…' WHERE cita_id = 900;
UPDATE cita SET estatus = 'atendida' WHERE cita_id = 900;
INSERT INTO receta (cita_id, folio, fecha_expedicion) VALUES (900, 'R-000123', LOCALTIMESTAMP);
INSERT INTO detalle_receta (…) VALUES (…);
```

El expediente guarda las notas médicas de la persona: cada nota lleva `expediente_id` y la `cita_id` de la que
resulta, y las dos deben ser del mismo paciente. Al capturar una nota a mano basta con dar la cita: si falta
`expediente_id`, se toma el expediente de su paciente. Si el expediente aún no tenía notas, la primera es
`historia_clinica`; si ya tenía, es `evolucion`. Una cita no queda
atendida mientras su nota diga «Pendiente de diagnóstico». También puede registrarse de una vez, dentro de una
transacción:

```sql
BEGIN;
INSERT INTO cita (…, estatus) VALUES (…, 'atendida');          -- crea la nota pendiente
UPDATE nota_medica SET diagnostico = '…' WHERE cita_id = currval('cita_cita_id_seq');
COMMIT;                                                         -- aquí se revisa la cita
```

### Urgencias

```sql
INSERT INTO cita (…, area_unidad_id, …, estatus) VALUES (…, <área de urgencias>, …, 'en_atencion');
-- automático: su nota médica de tipo «inicial»
INSERT INTO triage (cita_id, fecha_hora_inicio, color, …) VALUES (901, …);
INSERT INTO signos_vitales (cita_id, fecha_hora, …) VALUES (…);
UPDATE nota_medica SET diagnostico = '…' WHERE cita_id = 901;
UPDATE cita SET fecha_hora_egreso_urgencias = LOCALTIMESTAMP, destino_urgencias = 'alta_domicilio' WHERE cita_id = 901;
-- automático: la cita queda atendida
```

La urgencia es la misma cita: su egreso y su destino son columnas de `cita`, que solo llevan las citas de áreas de
urgencias. Una urgencia no se programa: mientras no tiene egreso, la cita está en atención, y al tenerlo queda
atendida. El triage (cero o más por cita) solo se registra en citas de urgencias.

### Hospitalización

```sql
INSERT INTO ingreso (cita_id, fecha_hora_ingreso, via_procedencia, diagnostico_ingreso) VALUES (901, …, 'urgencias', '…');
-- automático: si la urgencia seguía abierta, se cierra con destino hospitalización a la hora del ingreso
INSERT INTO asigna (ingreso_id, cama_id, fecha_hora_inicio) VALUES (…);
INSERT INTO medico_trata (ingreso_id, empleado_matricula, rol, fecha_hora_inicio) VALUES (…, 'tratante', …);
INSERT INTO asigna (ingreso_id, cama_id, fecha_hora_inicio, motivo_cambio) VALUES (…, 'Cambio de cama');
-- automático: la cama anterior se libera a la hora del cambio
INSERT INTO egreso (ingreso_id, fecha_hora_egreso, tipo_egreso, diagnostico_egreso, condicion_clinica) VALUES (…);
-- automático: se liberan la cama y los médicos a la hora del egreso
```

### Laboratorio y gabinete

```sql
INSERT INTO solicitud_estudio (cita_id, folio, fecha_orden, diagnostico_presuntivo) VALUES (…);   -- solicitud_estudio_id es SERIAL
INSERT INTO detalle_solicitud (solicitud_estudio_id, estudio_id) VALUES (…);   -- un perfil son varias claves, una por renglón
-- se agenda: una cita en el área de laboratorio o gabinete, sin médico; en ella pueden ir varios estudios
INSERT INTO cita (derechohabiente_id, area_unidad_id, fecha_hora, motivo, estatus) VALUES (…, 'programada');
UPDATE detalle_solicitud SET cita_id = … WHERE …;
-- el día de la cita: se atiende (sin médico ni nota médica) y se realiza cada estudio en ella
UPDATE cita SET estatus = 'atendida' WHERE cita_id = …;
UPDATE detalle_solicitud SET empleado_realiza_matricula = …, fecha_hora_realizacion = … WHERE …;
-- automático: si la solicitud no estaba admitida, se admite a esa hora
```

Cada estudio guarda dos citas con papeles distintos: la que lo **pide** (`solicitud_estudio.cita_id`) y la que lo
**realiza** (`detalle_solicitud.cita_id`). La de realización es del mismo paciente, no anterior a la orden y del área
del tipo del estudio (laboratorio o gabinete, según el subtipo en que esté) y de una unidad cuyo nivel de atención no es menor que el `nivel_atencion_minimo` del estudio; en urgencias puede ser la misma urgencia que lo pidió. `cita.fecha_hora`
es la hora agendada; `fecha_hora_realizacion`, la real (no antes de la cita). Un estudio realizado tiene cita
(`CHECK`). Una cita de laboratorio o gabinete no lleva médico, nota médica, receta, solicitud, ingreso ni incapacidad.

**Reprogramar.** Si el paciente falta, la cita queda `no_asistio` (o se cancela) y el estudio se mueve a la cita nueva
(`UPDATE detalle_solicitud SET cita_id = …`): la anterior se queda sin estudios y la revisión «cita de laboratorio o
gabinete sin estudios agendados» no la señala, porque solo se la exige a las citas vigentes.

El estatus de la solicitud no se guarda: lo calcula `v_solicitud_estudio` (mientras la base tiene las vistas; ver la sección 6).

| Estatus | Cuándo |
|---|---|
| `cancelada` | tiene `fecha_hora_cancelacion` |
| `solicitada` | no se ha admitido y algún estudio no tiene cita |
| `agendada` | no se ha admitido y todos sus estudios tienen cita |
| `recibida` | se admitió y no hay estudios realizados |
| `en_proceso` | hay estudios realizados, pero no todos se han entregado |
| `completada` | todos sus estudios se entregaron |

Para cancelarla se escribe `fecha_hora_cancelacion`. Un `CHECK` impide cancelar una solicitud ya admitida (o con una
fecha anterior a la orden), y un estudio no se realiza en una solicitud cancelada.

### Farmacia

Al poner `cantidad_surtida` mayor que cero en un renglón de la receta, la receta queda surtida en ese momento.

### Cambio de consultorio

Insertar la adscripción nueva basta: la vigente se cierra el día anterior.

### Defunción

Se registra de tres maneras:

- un egreso hospitalario con `tipo_egreso = 'defuncion'`;
- una cita de urgencias con `destino_urgencias = 'defuncion'`;
- directamente en `derechohabiente.fecha_defuncion`.

En los dos primeros casos se anota la fecha en la persona. En cualquiera de los tres:

- se borran sus citas programadas posteriores;
- se dan de baja sus afiliaciones y sus relaciones de beneficiario, como titular o como familiar;
- se cierra su adscripción.

Se rechaza si ya tenía atenciones o incapacidades posteriores a esa fecha.

## 2. Por tabla

**V** valida · **A** automático · **D** diferido. «Bloque» es la regla de `sql/13_revision.sql` que revisa lo mismo
sobre todas las filas. La carga masiva la usa porque copia sin disparadores.

| Tabla | | Responsabilidad | Bloque |
|---|---|---|---|
| `subdelegacion` | V | depende de un órgano de tipo OOAD | Subdelegación que depende de un órgano que no es OOAD |
| `unidad_medica` | V | código postal de su estado | Código postal que no corresponde al estado del domicilio… |
| `patron` | V | código postal de su estado; un cambio de razón social o RFC no deja registros de una modalidad que el patrón ya no puede tener | Código postal que no corresponde…; Registro patronal de una modalidad que no corresponde a su patrón… |
| `cama` | V | solo en áreas que admiten camas | Cama en un área que no admite camas |
| `derechohabiente` | V | código postal de su estado; agregado médico acorde al sexo, al año de nacimiento y al tipo de registro (tipo de asegurado o parentesco); el tipo de registro no cambia; la defunción no es anterior a atenciones ya registradas; el segundo registro de una persona (misma CURP) trae sus mismos datos personales (a lo más dos registros, uno de cada tipo: lo exige `uq_derechohabiente_curp_tipo_registro`) | Agregado médico…; Persona fallecida con… posteriores; Registros de la misma persona (CURP) con datos personales o defunción distintos |
| | A | al darse de alta, abre su expediente (uno por registro); al registrarse su defunción, cierra lo que seguía abierto (ver §1); un cambio de nombre, sexo, nacimiento, tipo de sangre o defunción se copia al otro registro de la persona | Abre (1:1); Persona fallecida…; Registros de la misma persona… |
| `beneficiario` | V | parentesco acorde a edad y sexo (la pareja, mayor de edad a su fecha de alta); la modalidad del titular admite beneficiarios; no sigue después de una defunción; el titular es un registro de asegurado ; el NSS del registro del familiar es el del titular y su agregado médico termina en el parentesco del registro más reciente: los captura quien carga y la base ya no los recalcula (R12) | Registro de beneficiario sin el NSS del titular o el parentesco de su registro más reciente; Califica; Beneficiario sin baja de un titular cuya modalidad no admite…; Titular que no es un registro de asegurado |
| `adscripcion` | V | sin dos adscripciones en el mismo periodo; no sigue después de la defunción | Se adscribe: dos adscripciones… |
| | A | la nueva cierra la vigente el día anterior | — |
| `registro_patronal` | V | número con el formato del IMSS y modalidad del catálogo en las posiciones 9 y 10; fracción de tres dígitos con la misma clase que sus demás registros; prefijo de municipio de una sola subdelegación; modalidad que corresponde al patrón; no se suspende ni se da de baja con afiliaciones vigentes; un cambio de número o fracción no deja afiliaciones de otra modalidad o con puestos de otra actividad | Registro patronal con un número que no es del formato…; Fracción con registros patronales de distinta clase…; Prefijo de registro patronal…; Registro patronal de una modalidad que no corresponde a su patrón…; Afiliación vigente en un registro patronal no vigente |
| `afiliacion` | V | solo en un registro de asegurado; desde los 15 años; vigente solo en un registro vigente; no sigue después de la defunción; modalidad del registro patronal (los del IMSS admiten 33, 40 y PE); puesto de la modalidad o de la actividad del patrón; facultativo con fin de vigencia y sin otra afiliación a la vez; continuación voluntaria tras 52 semanas en cinco años y sin empleo ni pensión a la vez | Afiliación de un registro de beneficiario; Afiliación antes de los 15 años…; Afiliación vigente en un registro…; Afiliación con una modalidad que no corresponde…; Puesto de trabajo que no corresponde… (clínica); Seguro facultativo sin fin de vigencia…; Continuación voluntaria (40) sin 52 semanas… |
| `cita` | V | estatus solo hacia adelante (programada → en atención → atendida; programada → cancelada o no asistió); en atención o atendida con médico, salvo las de laboratorio o gabinete, que no llevan médico; nada futuro en atención, atendido ni con inasistencia; la atiende un médico de la misma unidad (la de su consultorio); entre el nacimiento y la defunción; con derecho a servicio ese día; sin otra cita del paciente ni del médico a la misma hora; con notas ya registradas no cambia de paciente. Egreso y destino de urgencias solo en citas de urgencias, no antes de sus triages ni de sus notas; una defunción coincide con la fecha registrada (que vayan juntos, no antes de la cita y solo en una atendida lo exigen los `CHECK`) | Cita en atención o atendida sin médico; Cita atendida por alguien que no es médico; …de otra unidad; Cita en una fecha sin derecho…; Médico o paciente con dos citas…; Egreso o destino de urgencias en una cita que no es de urgencias; Triage o nota de urgencias fuera del periodo… |
| | A (`tg_egreso_urgencias`, antes de escribir) | al registrar el egreso de urgencias, la cita en atención queda atendida | Cita de urgencias: sin egreso solo mientras sigue en atención |
| | A | al pasar a en atención o atendida, crea la nota médica pendiente (no en las de laboratorio o gabinete); con destino de urgencias defunción, la registra en la persona | Genera / Describe; Defunción en urgencias o en el egreso distinta… |
| | D | al COMMIT: si está en atención o atendida, tiene nota (salvo las de laboratorio o gabinete); si está atendida, la nota tiene diagnóstico; en urgencias, sin egreso mientras está en atención y con egreso cuando está atendida | Genera / Describe; Cita atendida con una nota médica sin diagnóstico; Cita de urgencias: sin egreso solo mientras sigue en atención |
| `triage` | V | solo en citas de urgencias; dentro del periodo de la urgencia | Triage en una cita que no es de urgencias; Triage o nota de urgencias fuera del periodo… |
| `expediente` | V | no se borra (NOM-004); no cambia de derechohabiente; no se abre antes del nacimiento | Abre (1:1); Cita, o apertura del expediente, anterior al nacimiento |
| `nota_medica` | V | no se borra; sin `expediente_id`, toma el del paciente de su cita; su expediente es el del paciente de su cita; la firma un médico; su cita está en atención o atendida y no es de laboratorio o gabinete; no es anterior a la cita. En consulta: el mismo día, la firma el médico de la cita y el tipo no es de urgencias. En urgencias: médico de la misma unidad, tipo de urgencias y no después del egreso. La de una cita atendida no vuelve a quedar pendiente | Nota médica en el expediente de otra persona que la de su cita; Nota médica redactada por alguien que no es médico; Nota de consulta…; Tipo de nota que no corresponde… |
| | A | si es anterior a la apertura del expediente, el expediente se abrió ese día | Expediente abierto después de su primera nota |
| `signos_vitales` | V | no anteriores a su cita | Nota, signos… anterior a su cita |
| `receta`, `solicitud_estudio`, `ingreso`, `incapacidad` | V (`tg_documento`) | se emiten en una cita en atención o atendida, que no es de laboratorio o gabinete, y no antes de ella | Nota, receta… de una cita que no está en atención ni atendida; …anterior a su cita |
| `detalle_receta` | A | al surtir piezas, la receta queda surtida | Receta surtida sin piezas… |
| `detalle_solicitud` | V | lo realizan y liberan laboratoristas, técnicos radiólogos o químicos de la misma unidad (la de su consultorio); no antes de la admisión ni en una solicitud cancelada; gabinete liberado con interpretación, laboratorio sin ella. Su cita de realización: del mismo paciente (misma CURP), de laboratorio o gabinete según el estudio (o la misma que lo pidió), no anterior a la orden; para realizarlo, la cita está en atención o atendida, no se realiza antes de su hora y lo realiza personal de la unidad de la cita | Estudio realizado o liberado por quien no puede; …de distintas unidades; …antes de que se admitiera; Estudio realizado en una solicitud cancelada; Estudio de gabinete liberado sin interpretación…; Estudio agendado en una cita de otro paciente…; …que no es de su tipo…; …en otra cita anterior a su orden; Estudio realizado antes de su cita…; …por personal de otra unidad que la de su cita; Realiza (1:N) |
| | A | realizar un estudio admite la solicitud | Estudio realizado antes de que se admitiera su solicitud |
| `resultado` | V | el parámetro es del estudio pedido y su rango corresponde al sexo y a la edad del paciente | Resultado de un parámetro que no es del estudio; Resultado con un parámetro que no corresponde al sexo o a la edad… |
| `ingreso` | V | por urgencias solo si viene de una cita de urgencias con destino hospitalización | Deriva |
| | A | si la urgencia seguía abierta, se cierra con destino hospitalización a la hora del ingreso (y la cita queda atendida) | Deriva |
| | D | al COMMIT: nadie tiene dos ingresos sin egreso (por persona: cualquiera de sus registros) | Paciente con más de un ingreso sin egreso |
| `asigna` | V | cama censable, disponible si se ocupa, de la unidad del ingreso; dentro de la estancia | Asignación de una cama no censable; Cama en mantenimiento o bloqueada ocupada; Cama o médico tratante de otra unidad…; Asigna: estancia con huecos… |
| | A | una asignación nueva cierra la anterior a la misma hora | Asigna: estancia con huecos o traslapes de cama |
| `medico_trata` | V | es médico, de la unidad del ingreso, dentro de la estancia | Médico tratante que no es médico; …fuera del periodo… |
| `egreso` | V | no anterior al ingreso; una defunción coincide con la fecha registrada | Egreso anterior al ingreso; Defunción… distinta de la fecha de defunción |
| | A | libera la cama y los médicos; con defunción, se registra en la persona | Asigna; Médico tratante fuera del periodo… |
| `incapacidad` | V | solo para quien tiene empleo vigente al iniciar; la de maternidad, solo para una mujer; no después de la defunción; sin traslapes (por persona: cualquiera de sus registros); la subsecuente empieza al día siguiente de otra de su ramo y la recaída tiene una anterior; una por cita, salvo en hospitalización | Incapacidad sin un empleo vigente al iniciar; Incapacidad por maternidad de quien no es mujer; Incapacidades traslapadas…; Subsecuente…; Recaída…; Cita sin ingreso hospitalario con más de una incapacidad |

## 3. Modo carga

Los CSV de los datos ficticios ya traen lo que los automáticos crearían: expedientes, notas, citas de urgencias
atendidas con su egreso, fechas de surtido… Si los automáticos corrieran al cargar, esas filas se duplicarían. Por eso, `sql/21` y los scripts
de SQL puro abren su transacción con esta línea:

```sql
SET LOCAL imss.carga = 'on';
```

| En modo carga | Corre |
|---|---|
| Validaciones (`tg_validar`, `tg_documento`) | sí: cada fila se revisa |
| Automáticos (`tg_automatico`, `tg_egreso_urgencias`) | no |
| Revisión de la cita al COMMIT (`tg_cierre`) | no: la carga se parte en varias transacciones y las notas entran después de las citas. Lo revisa `fn_exigir_reglas()` al final |
| `tg_unico_abierto` | sí |

`SET LOCAL` dura hasta el fin de la transacción. Al capturar a mano no se usa.

La carga masiva (`sql/22`) apaga todos los disparadores mientras copia (`fn_carga_masiva_inicio`). Al terminar,
`fn_carga_masiva_fin` exige las mismas reglas en bloque.

## 4. Lo que el disparador no ve

- **Cambios en la fila referida.** Se valida al escribir en la tabla que dispara. Si después cambia el puesto de un
  empleado, el estatus de una cama o la modalidad de una afiliación, las filas que ya los usan no se revalidan.
  Excepciones: el patrón y el registro patronal sí revisan sus registros y afiliaciones al cambiar razón social,
  RFC, número o fracción.
- **Reglas que dependen del conjunto.** Por ejemplo, que la estancia esté cubierta por camas sin huecos, que todo
  ingreso tenga médico tratante o que una receta tenga medicamentos.
- **Coherencia clínica.** Edades por diagnóstico, dosis, signos esperados… Entre ellas, tres que cuida la revisión y no un
  disparador: un medicamento recetado con un diagnóstico que lo contraindica (`excluye_dx` de `medicamentos.csv`), una dosis o una
  duración fuera de la posología de su presentación, y un diagnóstico de un solo sexo en una persona del otro
  (`diagnosticos_sexo.csv`). Son criterios de los datos ficticios, en
  [`datos/reglas/`](../datos/reglas/README.md). Esas reglas se unen a los catálogos por nombre o clave; si un catálogo
  cambia (otro nombre de área o de estudio, otra clave de modalidad), la regla dejaría de aplicarse sin avisar, y por
  eso la revisión también comprueba que cada una apunte a algo que existe.

En los tres casos, la revisión en bloque los encuentra:

```sql
SELECT * FROM fn_revisar_reglas()      WHERE violaciones > 0;
SELECT * FROM fn_revisar_cardinalidad() WHERE violaciones > 0;
SELECT * FROM fn_revisar_coherencia()  WHERE violaciones > 0;
SELECT * FROM fn_revisar_clinica()     WHERE violaciones > 0;
```

«Nada futuro en atención o atendido» depende de la fecha actual. Por eso no tiene revisión en bloque, que no debe
cambiar con el paso del tiempo.

## 5. Pruebas

`sql/31_pruebas_reglas.sql` prueba cada disparador en cada construcción, sin dejar cambios:

| Tipo | Casos | Qué comprueba |
|---|---|---|
| `debe_fallar` | 129 | la base rechaza el dato inválido, con el mensaje del disparador o de la restricción; con una lista de tablas, sin los disparadores de ellas, para probar una restricción que un disparador taparía |
| `debe_aceptar` | 4 | un caso válido entra (continuación voluntaria tras una baja con 52 semanas; un puesto general en una empresa; una cita de laboratorio o gabinete atendida sin médico ni nota; un estudio de laboratorio hecho en Microbiología Clínica) |
| `debe_cumplir` | 12 | un flujo completo de §1 entra y los automáticos dejan lo que se espera (alta, consulta, nota a mano, urgencia con triage, hospitalización con cambio de cama y defunción, cambio de consultorio, cancelación de una solicitud y su estatus calculado, reprogramación de un estudio, surtido) |
| `debe_detectar` | 13 | lo que el disparador no ve lo encuentra la revisión en bloque |
| `debe_detectar_clinica` | 28 | las reglas clínicas de `datos/reglas`, el Glasgow de cada color de triage y que cada regla apunte a algo del catálogo (un área, estudio, parámetro, medicamento o modalidad que cambia de nombre o de clave deja a la regla sin aplicarse: la revisión lo señala; con los métodos de laboratorio, también al revés: un estudio sin método) |
| `no_debe_detectar_clinica` | 1 | un caso válido que la revisión clínica no debe señalar: una Beta-hCG alta con el diagnóstico de un tumor de testículo (C62), que es marcador y no embarazo |
| `revision_detecta` | 13 | con los disparadores apagados, como en la carga masiva, la revisión en bloque encuentra lo mismo que el disparador (registro patronal, modalidad, puesto, facultativo, continuación voluntaria, código postal, maternidad) y la regla clínica de sexo y edad de cada estudio |
| `carga_debe_fallar` | 4 | la carga masiva tampoco deja pasar un dato inválido |

## 6. Cambios finales: estudios, agregado médico y base sin vistas

**Estudios sin `tipo`.** El estudio ya no guarda su tipo: es de laboratorio si está en `estudio_laboratorio` y de gabinete si
está en `estudio_gabinete`. Como la estructura no impide que esté en los dos o en ninguno, lo cuidan los disparadores:
exclusividad (un disparador en cada subtipo) y totalidad (un `CONSTRAINT TRIGGER … DEFERRABLE INITIALLY DEFERRED` que se
revisa al COMMIT; en la carga masiva, en bloque con `fn_exigir_reglas`). Lo que antes leía `estudio.tipo` (que
`interpretacion` y `archivo` sean solo de gabinete, los resultados solo de laboratorio) ahora pregunta por el subtipo con
`EXISTS`. Al realizarse, la unidad del área de la cita de realización debe tener `nivel_atencion` mayor o igual que el
`nivel_atencion_minimo` del estudio.

**Sin recálculo del agregado médico.** El agregado médico y el NSS del beneficiario son campos que captura quien carga: la
base ya no los recalcula (se quitó el recálculo de `sql/11`), solo valida que correspondan al sexo, al año de nacimiento y al
parentesco del registro más reciente.

**Reglas como funciones y base final sin vistas.** Los disparadores ya no leen vistas: las reglas de datos son funciones
`fn_regla_*` y `v_cita` va en línea. Las vistas `v_*` y `regla_*` (y las funciones de revisión que solo las leen) sirven
únicamente para validar: `sql/39_quitar_vistas.sql` las quita al terminar las validaciones, y la base final queda con tablas,
disparadores y las funciones `fn_regla_*`. `sql/32` (consultas de ejemplo) se escribe sobre las tablas y se corre también sin
las vistas.
