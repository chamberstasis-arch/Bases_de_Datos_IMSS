# Arquitectura de la BD — relacional v15

Fuente que manda: `IMSS_relacional_v15.drawio`, páginas «Relacional v15» y «Constraints y checks».
Los catálogos vienen de `Catalogos_BD_IMSS_v15-*.zip`. Lo construido antes (v13 y el zip anterior) está en `Legacy/`.

> **Estado (4 de diciembre de 2026):** los scripts implementan v15, 1:1 con el relacional actualizado (sin las
> tablas de atributos multivaluados de teléfono y contacto; §3.3), y cargan el zip de catálogos v15. La sección 3
> describe el cambio desde v13; la 4, el zip nuevo; la 5 y la 6, cómo quedó. Para ejecutar, ver `EJECUCION.md`.

## 1. Resumen

| | v13 | v15 (primera versión) | **v15 actual** (§3.3) |
|---|---|---|---|
| Tablas | 62 | 60 | **54** |
| Columnas | 322 | 333 | **330** |
| Llaves foráneas | 84 | 81 | **75** |

De v13 a v15 salieron 3 tablas y entró 1; cambiaron 13 nombres y casi todos los módulos cambiaron columnas, tipos
u obligatoriedad, así que `sql/00–12` se reescribió desde v15. La revisión del relacional del 4 de diciembre quitó
6 tablas más (los teléfonos y el contacto pasan a ser columnas) y una llave redundante.

## 2. Arquitectura

### 2.1 Capas

| Capa | Contenido | Archivos |
|---|---|---|
| 1. Estructura | 10 esquemas, 54 tablas, PK, FK, índices en cada FK | `sql/00–10` |
| 2. Reglas | CHECK, UNIQUE, índices parciales, exclusión, disparadores | `sql/11` |
| 3. Derivados | 3 columnas generadas y las 7 vistas de la página 2 | `sql/12` |
| 4. Carga | catálogos del zip y datos ficticios | `sql/20`, `sql/21` |
| 5. Verificación | consistencia de los datos, pruebas de rechazo y consultas de ejemplo | `sql/30`, `sql/31`, `sql/32` |
| 6. Aplicación | interfaz y CRUD, que leen de vistas y escriben en tablas | pendiente |

Un esquema por módulo es una decisión del proyecto que se conserva; el v15 agrupa por módulo pero no
menciona esquemas.

### 2.2 Módulos y tablas

| Esquema | # | Tablas |
|---|---|---|
| `organizacion` | 9 | organo_desconcentrado, umae, ooad, subdelegacion, tipo_unidad_medica, unidad_medica, area_medica, area_unidad, consultorio |
| `personal` | 2 | especialidad, empleado |
| `derechohabiencia` | 6 | derechohabiente, asegurado, beneficiario, parentesco, registro_beneficiario, **adscripcion** |
| `afiliacion` | 4 | patron, registro_patronal, modalidad, afiliacion |
| `consulta` | 3 | cita, urgencia, triage |
| `farmacia` | 5 | farmacia, medicamento, almacena, receta, detalle_receta |
| `laboratorio` | 9 | estudio, parametro, bloque, detalle_estudio, solicitud_estudio, detalle_solicitud, detalle_laboratorio, detalle_gabinete, resultado |
| `hospitalizacion` | 5 | cama, ingreso, egreso, asigna, medico_trata |
| `expediente` | 7 | expediente, alergia_expediente, padecimiento_expediente, tipo_nota, nota_medica, nota_consulta, nota_urgencia |
| `incapacidad` | 4 | ramo_seguro, tipo_incapacidad, incapacidad, cubre_empleo |

### 2.3 Dependencias entre módulos (orden de instalación)

```mermaid
flowchart LR
  ORG[organizacion] --> PER[personal]
  ORG --> DER[derechohabiencia]
  ORG --> AFI[afiliacion]
  DER --> AFI
  ORG --> CON[consulta]
  PER --> CON
  DER --> CON
  CON --> FAR[farmacia]
  ORG --> FAR
  CON --> LAB[laboratorio]
  PER --> LAB
  ORG --> LAB
  CON --> HOS[hospitalizacion]
  PER --> HOS
  ORG --> HOS
  CON --> EXP[expediente]
  PER --> EXP
  DER --> EXP
  CON --> INC[incapacidad]
  PER --> INC
  AFI --> INC
```

No hay ciclos de llaves foráneas entre módulos. El orden de instalación se comprobó contra las 75 llaves del
diagrama y es válido.

### 2.4 Ejes del modelo

- **`cita` es el centro de la operación:** de ella salen urgencia, receta, solicitud de estudio, ingreso,
  incapacidad y nota de consulta.
- **`area_unidad` es el punto de servicio:** citas, camas, consultorios, empleados y estudios apuntan a ella.
- **`derechohabiente` se especializa** en asegurado y beneficiario; `registro_beneficiario` los une.
- **Subtipos (PK = FK):** umae, ooad, asegurado, beneficiario, urgencia, nota_consulta, nota_urgencia,
  detalle_laboratorio, detalle_gabinete.

### 2.5 Convenciones (página 2)

snake_case en singular; llaves `SERIAL` o identidad; nombres `pk_`, `fk_`, `uq_`, `ck_`, `ix_`; índice en
toda FK; `ON DELETE RESTRICT` salvo los dos multivaluados que quedan (`alergia_expediente`,
`padecimiento_expediente`), subtipos, `detalle_receta` y `detalle_estudio`.

## 3. Contraste: qué cambió

### 3.1 Tablas

| Cambio | Detalle |
|---|---|
| Salen | `nota_hospitalizacion`, `estudio_indicacion`, `egreso_indicacion` (las indicaciones pasan a `TEXT`) |
| Entra | `adscripcion` (derechohabiente–consultorio, con turno e historial) |
| Renombres de teléfonos | `ooad_telefono`→`telefono_ooad`; igual en subdelegación, unidad (`telefono_unidad`), derechohabiente y empleado |
| Otros multivaluados | `patron_contacto`→`contacto_patron`, `expediente_alergia`→`alergia_expediente`, `expediente_padecimiento`→`padecimiento_expediente` |
| Relaciones | `farmacia_medicamento`→`almacena`, `incapacidad_afiliacion`→`cubre_empleo`, `asignacion_cama`→`asigna`, `hospitalizacion_empleado`→`medico_trata` |
| Entidad | `hospitalizacion`→`ingreso` (`hospitalizacion_id`→`ingreso_id`) |

### 3.2 Columnas

| Tabla | v15 |
|---|---|
| umae, ooad | PK = `organo_id`; desaparecen `umae_id` y `ooad_id`; ganan `nombre` |
| area_medica | + `categoria` |
| derechohabiente | − `consultorio_id`, `turno` (van a `adscripcion`) |
| patron | + `telefono` |
| solicitud_estudio | − `folio_cita`, `fecha_hora_cita`; `fecha_orden` pasa a `DATE` |
| estudio | + `indicaciones`; `area_medica_id` obligatorio |
| parametro | − `seccion` |
| resultado | `valor` → `valor_numerico` y `valor_texto` |
| nota_medica / nota_consulta | los signos vitales e `imc` bajan a `nota_consulta` |
| triage | `triage_id` es PK propia; `talla` pasa a metros `NUMERIC(3,2)` |
| ingreso | + `via_procedencia`, `diagnostico_ingreso` |
| egreso | + `diagnostico_egreso`, `condicion_clinica`, `indicaciones`; `ingreso_id` único |
| asigna | PK propia `asigna_id`; + `motivo_cambio` |
| medico_trata | PK propia; + `rol`, `fecha_hora_inicio`, `fecha_hora_fin` |
| cama | + `censable` |
| modalidad | `clave` pasa de número a texto |

Además se acortan muchos `VARCHAR`, y los domicilios, `numero_unidad`, `empleado.curp` y `tipo_contrato`
pasan a obligatorios.

### 3.3 Revisión del relacional (4 de diciembre de 2026)

El relacional actualizado (el `IMSS_relacional_v15.drawio` de la raíz) quita los atributos multivaluados de
teléfono y contacto, y la base quedó igual a él: `datos/verificar_modelo.py` no encuentra ninguna diferencia
fuera de las dos desviaciones de §5.1.

| Cambio | Antes | Ahora |
|---|---|---|
| Teléfonos | tablas `telefono_ooad`, `telefono_subdelegacion`, `telefono_unidad`, `telefono_derechohabiente`, `telefono_empleado` | columna `telefono VARCHAR(15)` en `ooad`, `subdelegacion`, `unidad_medica`, `derechohabiente` y `empleado` (10 dígitos, `CHECK`) |
| Contacto del patrón | tabla `contacto_patron` | columna `patron.correo_electronico`; `patron.telefono` pasa de `VARCHAR(100)` a `VARCHAR(15)` |
| Correo | no existía | `correo_electronico VARCHAR(100)` en `derechohabiente`, `empleado` y `patron` (`CHECK` de formato) |
| Consultorio | `unidad_medica_id` además de `area_unidad_id` (relaciones Dispone y Ubica: el dato se repetía) | solo `area_unidad_id`; la unidad es la de su área. El número no se repite en el área (`UNIQUE`) ni en la unidad (revisión en bloque) |
| Estudios | `solicitud_estudio.fecha_hora_entrega` y `detalle_solicitud.fecha_hora_resultado` | cada estudio (`detalle_solicitud`) tiene `empleado_realiza_id` (relación Realiza), `fecha_hora_realizacion`, `fecha_hora_validacion` (la de quien libera) y `fecha_hora_entrega` |
| Obligatorios | — | `unidad_medica.tipo_unidad_medica_id` y `organo_id`, `registro_patronal.patron_id`, `incapacidad.empleado_autoriza_id` |
| Vista `v_unidad_medica` | existía | se quitó: no está entre las 7 vistas de la página 2 |

Tres correcciones al dibujo, para que la comparación sea exacta (el original sigue en manos del equipo):
`estudio.area_medica_id` aparecía dos veces; la flecha de `detalle_solicitud.empleado_realiza_id` a `empleado`
estaba dibujada pero sin pegar; la leyenda decía «60 tablas · 332 columnas · 81 llaves foráneas». El verificador
ahora detecta columnas repetidas y flechas sueltas.

Quedan desactualizadas, para que el equipo decida: la página 2 («Constraints y checks») todavía nombra
`telefono_*`, `contacto_patron`, `consultorio.unidad_medica_id` y `solicitud_estudio.fecha_hora_entrega`, y el
E-R (página 3) conserva `fecha_hora_entrega` en `Solicitud_estudio` además de en `Detalle_solicitud`.

## 4. El zip de catálogos v15 (4 de diciembre de 2026)

Sustituye al zip anterior, que ahora está en `Legacy/zip_anterior/`. Ya viene armado para v15:

- `01_carga_directa_postgresql`: una hoja por tabla (21), con las columnas del diagrama, en orden de llaves foráneas;
- `02_unidades_por_nivel_opcional`: las mismas 1,487 unidades repartidas por nivel (no se usa);
- `03_catalogos_apoyo_poblado`: direcciones, diagnósticos, síntomas, niveles de triage, escala de Glasgow y
  plantillas de gabinete, para generar datos.

El perfil completo de cada columna está en [`ANALISIS_CATALOGOS_v15.md`](ANALISIS_CATALOGOS_v15.md), que
`construir.py` regenera.

### 4.1 Qué cambió respecto al zip anterior

| Tabla | Antes → ahora | Cambio |
|---|---|---|
| `area_medica` | 50 → 58 | entran Microbiología, tres gabinetes (cardiología, neumología, neurofisiología), Farmacia y tres administrativas; la `categoria` ya es oficial y difiere de la nuestra en 5 áreas |
| `area_unidad` | 19,308 → 27,496 | el reparto de áreas por unidad se rehízo; trae `piso_ala` (p. ej. «Planta Baja - Urgencias») y `estatus` (todas activas) |
| `unidad_medica` | 1,487 = | `numero_unidad` ahora es único (p. ej. `AS-000033`); trae su teléfono |
| `estudio` | 55 → 74 | cada estudio trae su área: electrocardiograma y espirometría ya están en sus gabinetes |
| `parametro`, `bloque`, `detalle_estudio` | 146 → 134, 44 → 34, 194 → 166 | catálogo de laboratorio depurado |
| `modalidad` | 12 → 15 | claves y descripciones según la Ley del Seguro Social; dos cambian de régimen |
| `medicamento` | 185 → 187 | 11 vías corregidas; ya no hay vía «vaginal» |
| `tipo_nota` | 6 inventados → 16 oficiales | p. ej. Historia clínica, Nota de primera vez, Nota de choque y reanimación |
| `tipo_incapacidad` | inventado → oficial | la recaída se define para **riesgos de trabajo** |
| `registro_patronal` | 703 = | clase, fracción, prima y estado ya vienen (antes eran ficticios): 640 vigentes, 39 suspendidos, 24 de baja |
| `patron` | 500 = | + `correo_electronico` |
| `ooad`, `subdelegacion` | = | + `telefono` |
| `parentesco`, `ramo_seguro` | = | dos nombres más cortos; `ramo_seguro` trae descripción |

Ya no vienen: CLUES, establecimientos de salud, matriz de servicios por tipo de unidad, procedimientos
quirúrgicos y los documentos PDF y DOCX del zip anterior.

### 4.2 Análisis de campo

| Revisión | Resultado |
|---|---|
| Tablas que cargan completas en v15 (con todas sus reglas) | 21 de 21; 31,254 filas, más el IMSS como patrón (§5.2) |
| Formatos alterados por Excel | el README dice CSV, pero son `.xlsx`: 134 códigos postales sin el cero inicial (más 1,888 en direcciones) y 2,040 teléfonos en notación científica |
| Columnas que v15 modela aparte | ninguna desde la revisión del relacional (antes: teléfonos y correo del patrón) |
| Columnas de v15 que el zip no trae | ninguna |
| Coherencia | 3 unidades y 7 patrones en un estado distinto al de su OOAD; las 4 UMF de rehabilitación no tienen Medicina Familiar; ninguna es un error |
| Privacidad | el registro patronal 1 vuelve a traer el número reservado: se sigue sustituyendo |

## 5. Cómo se resolvió

### 5.1 Desviaciones del diagrama (las únicas)

| # | Desviación | Motivo |
|---|---|---|
| 1 | `cita.tipo` es `VARCHAR(20)`, no 15 | el valor `medicina_familiar` de la propia regla mide 17 |
| 2 | `medico_trata.rol` es `VARCHAR(20)`, no 15 | el valor `interconsultante` mide 16 |

`datos/verificar_modelo.py` compara la base con el diagrama y solo tolera estas dos. Conviene corregirlas en el
`.drawio`. La de `numero_unidad` desapareció: el zip nuevo trae números únicos y se restauró el `UNIQUE`.

### 5.2 Adaptaciones de datos

Los catálogos se cargan tal como vienen. `datos/preparar_datos_zip.py` solo:

- restaura los formatos que alteró Excel (no cuentan como cambio de dato);
- toma un teléfono y un correo por fila (el zip trae uno en cada OOAD, subdelegación, unidad y patrón: no se
  pierde ninguno);
- sustituye el número del registro patronal 1, sin guardar el valor original;
- da patrón a los 35 registros patronales que el zip deja sin él (pensiones e incorporación voluntaria): el
  relacional exige `patron_id`, y esos registros los administra el propio IMSS, que se agrega como patrón 501
  con sus datos públicos (RFC y domicilio de la oficina central; sin teléfono ni correo).

Esos 37 cambios quedan en `datos/ajustes_zip.csv`.

### 5.3 Decisiones donde el diagrama no alcanza

| Tema | Qué se hizo | Pendiente de confirmar |
|---|---|---|
| Quién libera estudios | como dice la regla: laboratorista, técnico radiólogo o químico | si un médico radiólogo o patólogo debe poder |
| Notas de hospitalización | no existen en v15 | confirmar que salieron del alcance |
| Prioridad ordinaria/urgente | desapareció: `tipo_solicitud` es laboratorio/gabinete | si se necesita |
| Días acumulados | se suman por derechohabiente y ramo dentro de la serie: cada incapacidad inicial abre una serie; subsecuentes y recaídas se suman a la abierta | si la recaída debe abrir serie propia |
| `expediente` | `UNIQUE` por derechohabiente (recomendado en la página 2) | |
| `con_derecho_servicio_medico` | además de la regla, es falso si el estatus es `baja` | |
| Agregado médico | sexo + año + régimen + parentesco | **formato supuesto** |
| `ingreso.cita_id` | sin `UNIQUE`, como el diagrama | si una cita puede originar varios ingresos |
| `umae.nombre`, `ooad.nombre`, `asegurado.parentesco_id` | se conservan | si son redundantes |
| Subdelegación–unidad médica | no existe en v15 | si es intencional |
| Pensionados e incorporación voluntaria | modalidad 10 (pensionados) o la voluntaria, en un registro patronal a nombre del IMSS | si debe haber modalidad propia, o si el IMSS debe ser el patrón |
| Quién realiza estudios | igual que quien libera: laboratorista, técnico radiólogo o químico de la misma unidad | si enfermería toma muestras |
| Varios teléfonos | se guarda uno; en los datos ficticios, el primero que tenía cada derechohabiente | |
| Modalidades 17 y 40 | no se usan en los datos ficticios: la 17 es subrogación de servicios médicos y la 40 no da servicio médico | |


### 5.4 Reglas con que se generan los datos ficticios

Los datos van del **1 de enero de 2000 a la fecha de corte (2 de diciembre de 2026)**, más citas programadas
hasta mayo de 2027. Así se puede consultar cualquier año, por ejemplo 2007. El objetivo es que toda consulta que
cruce módulos dé resultados coherentes. `datos/generar_datos_inventados.py` cumple esto:

- **Volumen:** dos cargas con las mismas reglas (§5.5): la básica, de 5,000 derechohabientes (294,568 filas,
  versionada en git), y la masiva, de 1,000,000 (se cambia con `--derechohabientes`), con unas 5 citas por persona
  en promedio: 5.3 millones de citas y 45.5 millones de filas ficticias. La población de cada estado es proporcional a
  sus UMF en el catálogo (Veracruz, Jalisco y Estado de México son los más grandes), con una UMF por cada
  6,000 personas, un consultorio de medicina familiar por cada 1,500 y un hospital por cada 14,000.
- **Edad de 1 a 99 años:** todos nacieron entre el 1 de enero de 1928 y el 2 de diciembre de 2025. Nadie tiene
  menos de 1 año al corte ni llega a 100 durante 2027; las defunciones ocurren después del primer año de vida.
- **Plantilla:** los valores salen de `datos/plantilla.py` y de los catálogos de apoyo del zip. Hay nombres
  tradicionales y actuales según el año de nacimiento, nombres compuestos, 435 apellidos con frecuencias tipo
  Zipf, 120 puestos de trabajo, 35 alergias, 24 padecimientos crónicos y frases clínicas. Los hijos llevan el
  primer apellido del padre y el primero de la madre. La CURP sigue las reglas de RENAPO (segundo nombre si el
  primero es María o José, partículas, palabras altisonantes, homoclave y dígito verificador). El NSS tiene año
  de alta, año de nacimiento y dígito verificador.
- **Coherencia clínica:**
  - el diagnóstico de cada cita es acorde a sexo y edad: embarazo solo en mujeres de 15 a 45, próstata solo en
    hombres, demencia senil desde los 60, control del niño sano antes de los 10, perinatales en el primer año;
  - el motivo y los síntomas son del mismo sistema que el diagnóstico;
  - la especialidad (cardiología, ginecología, traumatología…) y el área de hospitalización siguen al diagnóstico;
  - la receta y los estudios corresponden a la clave CIE-10 (metformina y HbA1c para diabetes, losartán y ECG para
    hipertensión…), con presentaciones pediátricas para niños y sin soluciones intravenosas en las recetas;
  - los padecimientos crónicos del expediente tienen fecha de inicio y generan consultas de control
    (DiabetIMSS para diabetes e hipertensión), y quien los tiene consulta más.
- **Personal por plazas:** cada consultorio, laboratorio o puesto tiene una sucesión de titulares a lo largo de
  los años. Mientras la ocupan tienen entre 27 y 65 años, según su CURP, y cada consulta, estudio o nota lo firma
  quien ocupaba la plaza ese día.
- **Trayectorias:**
  - empleos con cambios y periodos sin trabajo, desde los 17–25 años;
  - jubilación y pensión entre los 60 y 65;
  - hijos que nacen y quedan registrados como HIJO hasta la víspera de los 16; muchos siguen como estudiantes
    (HEST) desde ese día hasta los 25, sin dos registros vigentes a la vez, y la mitad de los adultos se vuelven
    asegurados;
  - parejas que se registran y a veces se separan;
  - padres registrados como beneficiarios.
- **Contacto:** 70 % de los derechohabientes y 60 % de los empleados tienen teléfono (inicia con `000`, no existe);
  todos los empleados y 65 % de los adultos (35 % de los de 12 a 17) tienen correo, siempre en los dominios
  reservados para ejemplos (`example.com`, `.net`, `.org`), así que no puede ser la dirección de nadie.
- **Estudios:** cada uno se realiza poco después de que se admite la solicitud (de 5 a 30 minutos en laboratorio y
  de 10 a 90 en gabinete), lo valida (libera) otra persona del área antes de entregarse, y se entrega cuando la
  solicitud se completa. Una solicitud en proceso ya tiene sus estudios realizados, pero no validados.
- **Geografía:** cada paciente vive en el estado de su UMF y se atiende en unidades de ese estado. Algunas familias
  cambian de UMF dentro del estado. Su empleo está en un registro patronal del mismo estado.
- **Derecho a servicio:**
  - solo hay citas en fechas con afiliación vigente, propia o como beneficiario de un asegurado vigente;
  - un empleo vigente nunca está en un registro patronal suspendido o de baja;
  - la clave 34 (trabajadoras del hogar) pasa a la 10 en noviembre de 2022, como dice su descripción.
- **Estatus:** se calcula con la misma regla de `v_derechohabiente`. `baja` = falleció, o perdió el derecho hace
  más de un año; en ambos casos se cierran su adscripción y sus registros de beneficiario, como beneficiario y
  como titular.
- **Defunciones:**
  - se planean por edad y nunca afectan a un titular con beneficiarios a su cargo;
  - cierran la afiliación, el registro y la adscripción;
  - algunas quedan registradas en urgencias o en el hospital; ninguna tiene citas posteriores.
- **Agenda:** ni el médico ni el paciente tienen dos citas a la misma hora, y nadie tiene citas mientras está
  hospitalizado.
- **Lo que cuelga de una cita:** nota, receta, estudio, ingreso o incapacidad son de una cita atendida y
  posteriores a ella.
- **Catálogos del zip:**
  - los 16 tipos de nota oficiales, según la situación (historia clínica, niño sano, DiabetIMSS, choque…);
  - los signos vitales del triage caen en el rango de su color (`triage_niveles`);
  - los estudios de gabinete usan su plantilla (método e interpretación);
  - los diagnósticos son acordes a sexo y edad.
- **Incapacidades:** forman series: inicial, subsecuentes (con cita de seguimiento al día siguiente del fin) y
  recaída solo de riesgo de trabajo. No se traslapan, las autoriza el médico de la cita, y el riesgo de trabajo
  solo aplica al régimen obligatorio.
- **Fecha de corte:** ninguna vigencia vence entre el corte y el 31 de julio de 2027, así que hasta entonces el
  estatus guardado coincide con el que calculan las vistas.

Las cargas no confirman datos que fallen alguna de estas reglas (§5.5), y `sql/30_verificacion.sql` las vuelve a
comprobar después.

### 5.5 Las dos cargas: llaves, cardinalidad y reglas

| | Básica (`sql/21_carga_basica.sql`) | Masiva (`sql/22_carga_masiva.sql`) |
|---|---|---|
| Volumen | 5,000 derechohabientes, 294,568 filas, CSV en git | 1,000,000, 45,492,633 filas, CSV generados (4 GB) y comparados con su huella |
| Inserción | `\copy` con todo activo: cada fila pasa por llaves primarias, `UNIQUE`, `CHECK`, llaves foráneas y disparadores | como `pg_restore` (`sql/14_carga_masiva.sql`): sin llaves foráneas, índices secundarios ni disparadores mientras copia; llaves primarias, `UNIQUE` y `CHECK` siguen activos |
| Al terminar de copiar | ajusta secuencias, `ANALYZE`, `fn_exigir_reglas()` | repone índices (los únicos parciales revisan todas las filas), `ANALYZE`, repone llaves foráneas (PostgreSQL revisa cada una contra todas las filas), comprueba que se repuso exactamente lo que se quitó, enciende disparadores, `fn_exigir_reglas()` |
| Si algo falla | no se guarda nada | no se guarda nada |

Revisar fila por fila con disparadores 45 millones de filas tomaría horas; por eso la masiva revisa en bloque.
Lo que se revisa es lo mismo: `fn_exigir_reglas()` (`sql/13_revision.sql`) lanza un error si cualquiera de estas
funciones encuentra algo:

- `fn_revisar_reglas()`: las 26 reglas de los disparadores de `sql/11`, sobre todas las filas.
- `fn_revisar_cardinalidad()`: 23 reglas de llaves y de las cardinalidades del E-R que una llave foránea o un
  `UNIQUE` no alcanzan a exigir (los mínimos, sobre todo).
- `fn_revisar_coherencia()`: 32 reglas de negocio entre módulos.

Ninguna depende de la fecha actual: la de corte se toma de los datos (la última cita ya ocurrida).

**Cardinalidades del E-R y cómo se garantizan.**

| Relación | Cardinalidad | Garantía |
|---|---|---|
| Abre: derechohabiente – expediente | 1 : 1, uno y solo uno | `UNIQUE (derechohabiente_id)` activo también en la masiva; revisión: nadie sin expediente |
| ES: derechohabiente – asegurado / beneficiario | total, con traslape | disparador diferido; revisión en bloque |
| Cotiza: asegurado – afiliación | 1 : 1..N | llave foránea; revisión: ningún asegurado sin afiliación |
| Registra / Es inscrito: asegurado – beneficiario | N : M; cada beneficiario con al menos un registro | llave foránea; índice único parcial (un registro vigente por pareja); revisión: ninguno sin registro, sin dos registros traslapados de la misma pareja |
| Tipifica / Califica: parentesco | 1 : N | llave foránea; revisión: clave de asegurado (OR, ES, PE, FA, VO) solo en asegurados y de beneficiario solo en registros; HIJO menor de 16, HEST de 16 a 25, hijos al menos 12 años menores, padres al menos 12 mayores y del sexo de su clave, cónyuge desde los 18 |
| Se adscribe: derechohabiente – adscripción | 1 : 1..N, una vigente | llave foránea; índice único parcial; revisión: nadie sin adscripción ni con dos en el mismo periodo |
| Cita ES urgencia | 1 : 0..1, según `tipo` | PK = FK; disparador; revisión: toda cita de urgencia tiene su registro |
| Clasificada: urgencia – triage | 1 : 1..N | llave foránea; revisión: ninguna urgencia sin triage |
| Genera / Describe: cita – nota | 1 : 1..N si está atendida | llave foránea; revisión: ninguna cita atendida (o en atención) sin nota |
| ES: nota médica – de consulta / de urgencias | total y disjunta | disparadores; revisión en bloque |
| Detalla: receta – medicamento | 1 : 1..N | llave foránea; `UNIQUE (receta_id, medicamento_id)`; revisión: ninguna receta sin medicamentos |
| Desglosa: solicitud – estudio | 1 : 1..N | llave foránea; revisión: ninguna solicitud sin estudios |
| ES: detalle – de laboratorio / de gabinete | total y disjunta | disparadores; revisión en bloque |
| Realiza: empleado – estudio | 0..1 : N | llave foránea; `CHECK`: quien realiza y la fecha van juntos; disparador y revisión: laboratorista, técnico radiólogo o químico de la misma unidad |
| Libera: empleado – estudio | 0..1 : N | llave foránea; `CHECK`: quien libera y la fecha de validación van juntos, y solo después de realizarse |
| Arroja / Evalúa: estudio – resultado | un resultado por parámetro, solo si está validado | `UNIQUE (detalle, parámetro)`; revisión: validado con todos sus parámetros, sin resultados antes de validar |
| Concluye en: ingreso – egreso | 1 : 0..1 | `UNIQUE (ingreso_id)` |
| Asigna: ingreso – cama | 1 : 1..N | disparador diferido; `EXCLUDE` (una cama, un paciente a la vez); índices únicos parciales; revisión: las camas cubren la estancia del ingreso al egreso sin huecos ni traslapes |
| Es atendido por: ingreso – médico | 1 : 1..N | llave foránea; revisión: todo ingreso con médico tratante |
| Deriva: cita – ingreso | urgencia con destino hospitalización ⇔ ingreso por urgencias | revisión |
| Cubre empleo: incapacidad – afiliación | 1 : 1..N | disparador diferido; revisión en bloque |
| Cuenta: farmacia – unidad | 0..1 : 0..1 | `UNIQUE (unidad_medica_id)` |
| Defunción (urgencias u hospital) | a lo más una por persona | revisión |

**Llaves.** Las llaves primarias y los `UNIQUE` están activos durante las dos cargas. En los datos ficticios, los
IDs de cada tabla van de 1 al total, sin huecos, y las secuencias quedan en el último ID. Dos reglas lo vigilan:
ninguna llave foránea, `UNIQUE` o `CHECK` sin validar ni índice inválido, y ninguna secuencia por debajo del mayor
ID de su tabla. Una tercera, que el número de consultorio no se repita en la unidad (el `UNIQUE` lo exige en el
área, porque el consultorio ya no repite la unidad). `sql/30` muestra, tabla por tabla, filas, primer y último ID, huecos y siguiente valor.

**Coherencia entre módulos** (`fn_revisar_coherencia`), en grupos:

- **Bajas y defunciones:**
  - quien está dado de baja no tiene afiliación, registro ni adscripción abiertos;
  - quien no está dado de baja tiene una adscripción vigente;
  - una defunción implica la baja, y nada sigue abierto ni empieza después de ella, cita incluida.
- **Derecho a servicio:**
  - cada cita cae en una fecha con derecho;
  - cada cita es en el estado del domicilio del paciente;
  - ninguna afiliación vigente está en un registro patronal no vigente, ni empieza antes de los 15 años.
- **Misma unidad:**
  - el médico de la cita, el médico tratante, la cama, la farmacia que surte y el personal que captura, realiza
    o libera estudios son de la unidad donde ocurre la atención;
  - la nota de consulta y la incapacidad las firma el médico que atendió.
- **Orden de las fechas:**
  - nada antes del nacimiento ni antes de su cita;
  - el expediente se abre antes de su primera nota;
  - triage y notas de urgencias caen dentro de la urgencia;
  - las citas programadas están después del corte;
  - el médico tratante está dentro de la estancia;
  - cada estudio se realiza después de admitida su solicitud, y se valida y entrega en ese orden (`CHECK`).
- **Estados:**
  - urgencia con egreso y destino, salvo si sigue en atención;
  - solicitud sin admitir si está solicitada o cancelada (y entonces nada realizado); recibida, sin nada
    realizado; en proceso, con algo realizado y no todo entregado; completada, con todo entregado;
  - estudio de gabinete con interpretación si y solo si está validado;
  - receta surtida si y solo si se entregaron piezas;
  - cama ocupada si y solo si tiene paciente.
- **Agenda e incapacidades:**
  - nadie tiene dos citas a la vez ni citas mientras está internado;
  - las incapacidades no se traslapan;
  - las subsecuentes tienen una inicial previa.

`sql/31_pruebas_reglas.sql` comprueba que todo esto funciona:

- 33 datos inválidos que la base rechaza, entre ellos un teléfono de 3 dígitos, un correo sin arroba, un registro
  patronal sin patrón, un estudio validado sin haberse realizado o entregado antes de validarse, y uno realizado
  por un médico;
- 9 huecos que la revisión detecta, por ejemplo un derechohabiente sin expediente, una receta sin medicamentos,
  una estancia con un minuto sin cama, un número de consultorio repetido en la unidad o una solicitud cuyo estado
  no corresponde al avance de sus estudios;
- 4 datos inválidos metidos durante una carga masiva, ya sin llaves foráneas: un segundo expediente para el mismo
  derechohabiente, el detalle de una receta inexistente, una segunda adscripción vigente y una receta sin
  medicamentos.

Los 4 se rechazan, cada uno por su motivo: al copiar, al reponer índices y llaves, o al exigir las reglas.

## 6. Verificación realizada

`python3 construir.py --temporal`, desde el zip hasta el final, con cada carga:

| | Básica | Masiva |
|---|---|---|
| Estructura contra el diagrama | 54 tablas, 330 columnas, 75 llaves foráneas: coincide | igual |
| Filas cargadas | 31,255 del zip + 294,568 ficticias | 31,255 + 45,492,633 |
| Carga, con las 81 reglas exigidas antes del COMMIT | 5 s | 4 min |
| `sql/30`: 84 comprobaciones | todas en 0 | todas en 0 |
| IDs de las tablas con secuencia | de 1 al total, sin huecos; secuencia en el último + 1 | igual |
| `sql/31`: datos inválidos rechazados o detectados | 46 de 46 | 46 de 46 |
| `sql/32`: 22 consultas | todas devuelven filas, salvo «hospitalizados ahora» (nadie internado al corte entre 5,000) | todas devuelven filas |
| Total | 15 s | 9 min |

Además:

- los scripts de SQL puro de `sql/sql_puro/` (carga básica con `INSERT`, para el editor de cualquier cliente),
  ejecutados con `psql` en una base vacía, cargan las mismas filas y pasan las mismas reglas;
- `sql/instalar_todo.sql` funciona solo con `psql`;
- dos generaciones de la masiva producen CSV idénticos byte por byte (`datos/csv_masiva.sha256`, en la rama
  `proyecto-completo`, guarda la huella del millón de referencia);
- fuera de lo que cambió el relacional, los datos son los mismos que antes de la revisión (`REPORTE_RELACIONAL_v15.md` §3).

El detalle de las pruebas y la auditoría está en `REPORTE_CARGAS_v15.md`.
