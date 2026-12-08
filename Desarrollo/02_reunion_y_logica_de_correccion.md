# Reunión con el profesor (7 de diciembre de 2026) y lógica de corrección

Fuente: transcripción `Reunión con Mag (07_dic_2026).srt`. Es automática y tiene mucho ruido: cada punto lleva el
minuto para comprobarlo en el audio. ✅ se entiende claro · ❓ ambiguo o sin cerrar.

**Nada se ha cambiado en el SQL ni en los datos.** Donde este documento contradice al `01_…`, vale este.

## 1. Puntos importantes

| Min. | Tema | Lo que dijo | |
|---|---|---|---|
| 03–11 | `identificado` | No va en `derechohabiente`: registrar a alguien no tiene que ver con el hospital. Si acaso, es de la cita | ✅ |
| 09–11 | Paciente desconocido | Caso muy particular. Quedó sin resolver cómo ligar la cita | ❓ |
| 13, 21 | Triángulos y cuadrados | Un triángulo habla de mal diseño; la vuelta de cuatro tablas hay que simplificarla a dos | ✅ |
| 31–33 | Derechohabiencia | Todos en `derechohabiente`; una tabla intermedia dice quién es de quién, con parentesco | ✅ |
| 31–32 | NSS y agregado | Los dos en `derechohabiente`. El NSS se **repite** en la familia y cambia el agregado | ❓ |
| 32 | Misma persona dos veces | Si además la registra su cónyuge, tiene otro NSS; «no importa que sea la misma persona» | ❓ |
| 29–31 | Agregado | Puede calcularse, pero hoy no hay de dónde sacar los datos | ✅ |
| 33 | Parentesco | Sin catálogo: `CHECK` o enumeración | ✅ |
| 33–39 | Vigencia | No es del registro de beneficiario: depende de que se paguen las cuotas (afiliación). La fecha de alta es del derechohabiente | ✅ la idea, ❓ dónde queda el fin |
| 41 | Regla general | Relaciones **binarias** y líneas que no se crucen. A veces no se puede evitar, y entonces hay que **justificarlo** | ✅ |
| 42–47 | Cita consigo misma | Las citas son independientes. Pasar antes por el médico familiar es política, no base de datos | ✅ |
| 47–49 | Incapacidad consigo misma | Aunque sea por lo mismo, la nueva no necesita ligarse a la anterior | ✅ |
| 49 | Fechas de incapacidad | Guardar dos y calcular la tercera (ya es así) | ✅ |
| 52–53 | Expediente | No tiene tipo de sangre ni alergias: son de la persona | ✅ |
| 53–55 | Notas y signos vitales | Las notas de consulta y urgencias se pegan a la cita y llevan lo mismo. Los signos van en un solo lugar | ✅ homologar, ❓ en cuál |
| 02, 53 | Trabajo en equipo | Repartir quién actualiza cada diagrama y cuestionar lo que hacen los demás | ✅ |
| 55–56 | Pendiente | Falta revisar hospitalización y lo que sigue; la revisión continúa | ✅ |

**Corrección sobre «unarias»:** en la reunión pidió relaciones **binarias** sin circuitos. Las dos unarias que
había (`cita` e `incapacidad`) pidió quitarlas.

## 2. Lógica de corrección

Para cada tabla, columna o llave, en este orden:

1. **¿El atributo es de esta cosa?** Si no, se mueve. (Sangre es de la persona, no del expediente.)
2. **¿Se pide o se sabe en ese momento?** Si no, no va ahí. (`identificado`, fin de vigencia al registrar.)
3. **¿Es un dato o una política?** Si es política, no genera llaves ni columnas. (Cita de origen, serie de
   incapacidad.)
4. **¿La llave cierra un circuito?** Si por otro camino se llega a lo mismo, se quita.
5. **Si cierra un circuito pero dice algo distinto**, se puede dejar con una justificación escrita.
6. **¿Hace falta una tabla nueva?** Si es una lista fija, una columna con `CHECK`.

## 3. Qué reglas nos corresponden

**Prueba:** si el IMSS cambia mañana esa política, ¿lo ya guardado sigue siendo verdadero y válido? Si la respuesta
es sí, la regla es del negocio y la cuida la aplicación.

### 3.1 Sí nos corresponden

| Tipo | Cómo se cumple | Ejemplos |
|---|---|---|
| Identidad | `PRIMARY KEY`, `UNIQUE` | CURP del empleado, folios, matrícula |
| Referencias | llave foránea | la receta es de una cita |
| Obligatorios | `NOT NULL` | diagnóstico de la nota |
| Dominios y formatos | `CHECK` | NSS de 11 dígitos, lista de parentescos |
| Coherencia en la misma fila | `CHECK` | fecha fin ≥ fecha inicio |
| Imposibles físicos | índice único parcial, `EXCLUDE` | una cama no tiene dos pacientes a la vez |

### 3.2 Del negocio (disparadores de `sql/11` que sobrarían en el diseño)

| Regla actual | Por qué es del negocio |
|---|---|
| Solo un médico atiende citas, trata ingresos, redacta notas y autoriza incapacidades | permisos por puesto |
| Quién realiza y libera estudios | permisos por puesto |
| La farmacia solo surte lo que almacena | operación de farmacia |
| La modalidad debe admitir beneficiarios | política de afiliación |
| Solo un asegurado recibe incapacidad, con empleo vigente | política de prestaciones |
| El área que recibe y procesa estudios es de cierta categoría y unidad | organización interna |
| Camas solo en áreas que las admiten; solo se asignan camas censables | operación del hospital |
| Todo ingreso con cama y toda incapacidad con empleo | flujo de captura |

### 3.3 Dudosas: preguntar

| Regla | A favor de la base | En contra |
|---|---|---|
| Todo detalle de estudio y toda nota tienen su subtipo | es parte del modelo | desaparece si se unen los subtipos |
| `urgencia` solo para citas de tipo urgencia | igual | |
| El parámetro del resultado es del estudio pedido | integridad entre tablas | requiere disparador |
| El egreso no es anterior al ingreso | es un imposible | cruza dos tablas |
| Un paciente no tiene dos ingresos abiertos | es un imposible | cruza dos tablas |

### 3.4 Revisiones de `sql/13`

- `fn_revisar_coherencia` y `fn_revisar_clinica` comprueban que los **datos ficticios** sean creíbles. No son parte
  del diseño y no hay que presentarlas como reglas de la base.
- `fn_revisar_reglas` y `fn_revisar_cardinalidad` repiten disparadores y cardinalidades; se ajustan según 3.1–3.3.

No propongo borrar nada todavía: primero que el profesor confirme este criterio, y revisar si la materia exige la
página «Constraints y checks».

## 4. Cambios y circuitos

Un circuito se cuenta como vuelta independiente dentro del conjunto de llaves.

| Etapa | Tablas | Llaves | Circuitos |
|---|---|---|---|
| Hoy | 53 | 76 | 22 |
| A. Lo que pidió el profesor | 49 | 68 | 20 |
| B. Más los cortes sin pérdida | 49 | 65 | 17 |
| C. Más los cortes con pérdida | 48 | 59 | 12 |

### A. Lo que pidió

| Cambio | Detalle |
|---|---|
| Unir derechohabiencia | quitar `asegurado` y `beneficiario`; `registro_beneficiario` pasa a `beneficiario`; `nss` y `agregado_medico` en `derechohabiente`; `afiliacion` apunta a `derechohabiente` |
| Fechas del beneficiario | `fecha_alta` pasa a `derechohabiente`; se quita `fecha_fin_vigencia` (❓) |
| Mover `identificado` | a `cita`; `cita.derechohabiente_id` admite nulo solo si no se identificó, y ahí van las señas (propuesta mía para cerrar el punto) |
| Quitar `cita.cita_origen_id` | |
| Quitar `incapacidad.incapacidad_inicial_id` | se van con ella los días acumulados por serie |
| Mover sangre, alergias y padecimientos | de `expediente` a `derechohabiente` (padecimientos por analogía) |
| Unir las notas | `nota_consulta` y `nota_urgencia` en `nota_medica`, con `cita_id` |
| Quitar `nota_medica.expediente_id` | propuesta mía: con `cita_id` cerraba un triángulo |
| Signos vitales en un lugar | en `nota_medica`; `triage` deja color y Glasgow (❓) |

Tras esto `expediente` queda solo con su fecha de apertura. Preguntar si se conserva.

### B. Cortes sin pérdida (con la condición indicada)

| Quitar | Condición |
|---|---|
| `detalle_solicitud.area_unidad_id` | no importa el piso del área que procesa |
| `receta.farmacia_id` | siempre se surte en la unidad de la cita |
| `incapacidad.empleado_autoriza_id` | autoriza quien atendió |

### C. Cortes con pérdida: decidir uno por uno

| Quitar | Qué se pierde |
|---|---|
| `empleado.consultorio_id` y `turno` | quién es el médico familiar de cada consultorio |
| `cita.consultorio_id` | en qué consultorio fue la cita |
| `solicitud_estudio.empleado_captura_id` | quién capturó la solicitud |
| `solicitud_estudio.area_unidad_id` | nada en los datos actuales (4,067 de 4,067 son de la unidad de la cita) |
| tabla `cubre_empleo` | qué empleos ampara; se deduciría de las afiliaciones vigentes |

### Circuitos que quedan y su justificación

| Circuito | Justificación |
|---|---|
| Titular y beneficiario (dos líneas) | dos papeles; es la solución del profesor |
| Realiza y libera (dos líneas) | dos papeles |
| `cita` → área y → empleado → área | dónde fue contra dónde trabaja hoy |
| `nota_medica` → empleado y → cita → empleado | en urgencias puede escribir otro médico |
| Quien realiza estudios → empleado → área | quién contra dónde |
| `adscripcion` → consultorio contra la cita | consultorio asignado contra dónde se atendió |
| `afiliacion` → patrón → subdelegación contra la unidad médica | trámite contra atención |
| `resultado` → parámetro del estudio y → estudio pedido | se necesita saber qué parámetro se midió |
| `estudio` → área médica contra área de la unidad | catálogo contra lugar |
| `medico_trata` → empleado | varios médicos por ingreso (sin revisar aún) |
| `asigna` → cama → área | traslados de cama (sin revisar aún) |
| `almacena` y `detalle_receta` → medicamento | existencia contra receta |

Llegar a cero circuitos obligaría a perder estos datos. El profesor aceptó excepciones justificadas.

## 5. Preguntas para la siguiente revisión

1. **NSS:** ¿se guarda repetido en cada familiar, o solo en el titular y se consulta por la relación? Repetido es
   redundante y obliga a `UNIQUE (nss, agregado_medico)`.
2. ¿Una persona registrada dos veces son dos filas? Entonces la CURP deja de ser única y hay dos expedientes.
3. Si se quita el fin de vigencia del beneficiario, ¿cómo se registra un divorcio o un hijo que cumple 16?
4. ¿Paciente desconocido: cita sin derechohabiente o registro provisional?
5. ¿Signos vitales en la nota o en el triage? En el triage se toman varias veces.
6. ¿Las reglas de negocio se quitan de la base o se dejan documentadas aparte?
