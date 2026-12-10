# Reunión con el profesor (8 de diciembre de 2026, 8 pm)

Fuente: `Reunión con Magdiel (08 dic 2026 - 8 pm).pdf` (TurboScribe). **Solo se transcribieron los primeros 30
minutos**: lo que siga no aparece. La transcripción es automática y tiene mucho ruido («Derecho 20» = derechohabiente,
«área de edad» = área de unidad). Cada punto lleva el minuto. ✅ se entiende claro · ❓ ambiguo · ⚠️ choca con lo que
hay hoy.

**Nada se ha cambiado en el SQL ni en los datos.**

> Los archivos de versiones anteriores que se citan aquí (guías v18 y v19, `modelo_v18.py`, la propuesta de la cita
> de estudios y `temp.pdf`) quedaron en el historial de git, hasta el commit 6f46c72.

## 1. Puntos de la reunión

| Min. | Tema | Lo que se dijo | Hoy en el modelo | |
|---|---|---|---|---|
| 1:45–2:43 | Derechohabiente y beneficiario | Se quitaron las tablas inútiles; NSS y agregado en `derechohabiente`. «Sí se soluciona». Sugirió acomodar el diagrama para que no se crucen líneas | Ya está así (v18) | ✅ |
| 2:45 | Parentesco | Le llamó la atención que el parentesco tenga llave | `CHECK` en `beneficiario.parentesco` | ❓ revisar el diagrama |
| 2:56 | Colores del diagrama | El verde es para el equipo; no estorba | — | ✅ |
| 3:16–3:34 | Urgencias en la cita | Urgencia como una cita más, ligada a un área; fecha y destino de urgencias en la cita | Así está (v17) | ✅ |
| 3:36–5:20 | Cita de estudios | Se llega al laboratorio con una solicitud de estudio que da una cita previa; con la solicitud se genera la cita para los estudios. «Parecería que están ligadas» | `solicitud_estudio.cita_id` = cita donde se pidió. La cita en que se hacen los estudios no apunta a la solicitud | ❓ |
| 12:13–12:21 | ¿A dónde apunta la cita? | «Con la solicitud de estudio… es mejor aquí» | Igual que arriba | ❓ ver § 2.2 |
| 12:38–13:29 | Cita por área de unidad | La cita se liga a `area_unidad` (medicina familiar, urgencias, laboratorio, fisioterapia…); se acepta tener nulos (sin consultorio) en vez de más tablas | Así está | ✅ |
| 6:27–7:02 | Volumen y escenarios | Un millón de derechohabientes. **Todos los escenarios de familia**: solo, con cónyuge, con 1, 2 o 3 hijos, con padres, con cónyuge, padres e hijos. «No me vayan a poner que todos tienen un hijo» | Carga masiva = 1,000,000 | ✅ volumen, ❓ hay que comprobar la variedad |
| 7:13–9:10 | Signos vitales | Preguntó por qué están en el expediente si no se pegan a él; deben ir con la consulta. Se le explicó que en una cita se toman varias veces (cardiólogo acostado/parado, curva de glucosa) y lo aceptó | `signos_vitales.cita_id`, varias tomas por cita, pero el archivo es `09_expediente.sql` y en el diagrama está en el módulo expediente | ✅ la llave, ⚠️ moverla de módulo |
| 11:20–11:43 | Gabinete y laboratorio | Se quitó la generalización de detalle de estudio; el tipo sale del área | `estudio.area_medica_id` | ⚠️ ver abajo |
| 13:30–14:04 | Bloques | Se eliminaron: son formato del reporte, no datos | Eliminado (commit `5e74ee9`) | ✅ |
| 17:07–18:47 | `estudio.area_medica_id` | **«Este no va aquí»**: un examen general de orina lo puede pedir urología, ginecología, etc. Quién lo pide va en la solicitud, no en el catálogo de estudios | `estudio.area_medica_id NOT NULL` | ⚠️ ver § 2.1 |
| 18:49 | Preparación del estudio | «Eso está muy bien» | `estudio.preparacion` | ✅ |
| 19:21–25:50 | Parámetros y rangos | Un renglón por parámetro y rango (sexo H/M/A, edad); `detalle_estudio` es la muchos a muchos. Lo aceptó | Así está | ✅ |
| 23:52–24:13 | Nombres de estudios | «Les falta ser más específicos» (biometría hemática aparece muchas veces) | Se repite por los rangos de los parámetros | ❓ |
| 26:12–26:24 | Número de tablas | 36 tablas, mucha simplificación | — | ✅ |
| 26:31–27:24 | Receta y surtido | Receta viene de la cita; detalle con cantidad y cantidad surtida; fecha de expedición y de surtido. «Tienes 72 horas» para surtir | Todo existe; **no hay regla de 72 horas** | ✅, ❓ la regla |
| 27:25–28:03 | Folio y nombres | El folio como código; los nombres de tabla en singular | Así está | ✅ |
| 28:06–28:45 | **Rango de fechas** | **Solo 2026**: de enero de 2026 a febrero de 2027, con citas futuras hasta febrero | Generador: `INICIO = 2000-01-01`, corte `2026-12-02`, `HORIZONTE = 180` días (hasta junio de 2027) | ⚠️ ver § 2.3 |
| 28:48–29:30 | Responsable de delegación | En algunas delegaciones el responsable fue suspendido y no hay otro: poner **el más reciente** | Revisar dónde se guarda | ❓ |
| 29:24–29:39 | Congruencia | «Todo tiene que estar congruente»: cita, receta, medicamentos | Lo cuidan los disparadores y `30_verificacion.sql` | ✅ |
| 29:39–29:58 | Medicamentos | Catálogo finito, unos 1,600 | — | ✅ |

## 2. Pendientes

Orden acordado con el equipo (9 de diciembre): primero los pendientes de datos y nombres; **estudios y solicitudes
quedan al final**, porque esa parte no se ha revisado por completo.

| # | Pendiente | Hoy | Qué hay que hacer |
|---|---|---|---|
| 1 | Rango de fechas | Generador: `INICIO = 2000-01-01`, corte `2026-12-02`, `HORIZONTE = 180` días (hasta junio de 2027) | Datos clínicos de enero de 2026 a febrero de 2027, con citas programadas hasta el 28 de febrero de 2027; regenerar las cargas básica y masiva |
| 2 | Escenarios de beneficiarios | Sin comprobar | Que haya titulares solos, con cónyuge, con 1, 2 y 3 hijos, con padres y combinaciones; una consulta en `33_cobertura.sql` que cuente titulares por composición |
| 3 | Regla de 72 horas | `receta.fecha_surtido >= fecha_expedicion`, sin límite | Decidir si es restricción (`fecha_surtido <= fecha_expedicion + 72 h`) o política de la aplicación (prueba de la § 3 del `02_…`) |
| 4 | Responsable de la delegación | `organo_desconcentrado.nombre_director` | Donde el responsable fue suspendido y no hay otro, poner **el más reciente** |
| 5 | Nombres de los estudios | «Biometría hemática» y otros se ven repetidos | Nombres más específicos en el catálogo |
| 6 | Sustancias de los medicamentos | `medicamento` solo tiene `nombre`, `presentacion` y `via_administracion`; el generador saca los principios activos partiendo el nombre por « / » | Revisar los nombres de las sustancias activas (y decidir si van en su propia columna) |
| 7 | Signos vitales | Llave a la cita correcta, pero la tabla está en `09_expediente.sql` y en el módulo expediente del diagrama | Moverla al módulo de consulta |
| 8 | **Estudio y área** (al final) | `estudio.area_medica_id NOT NULL`: cada estudio es de una sola área | Ver § 2.1 |
| 9 | **Solicitud y cita** | ✅ **Implementado** el 9 de diciembre en la rama `propuesta-cita-estudios` (falta confirmarlo con el profesor) | Ver § 2.2 y § 2.3 |

### 2.1 Estudio y área (resuelto en el modelo v20, § 2.4)

Lo que se ve en la reunión: hoy un estudio es de **una sola área**, pero en la realidad varias áreas hacen estudios
iguales (y cualquier área puede **pedirlos**). El profesor dijo de `estudio.area_medica_id`: «este no va aquí».

Hay que separar dos preguntas:

- **¿Quién lo pide?** Ya se sabe: `solicitud_estudio → cita → area_unidad`. No necesita columna en `estudio`.
- **¿Quién lo hace?** Si varias áreas pueden hacer el mismo estudio, es muchos a muchos. Si se adopta la cita de
  realización (§ 2.2), el área que lo hizo sale de esa cita y tampoco hace falta columna en `estudio`.

Lo que sí usa hoy el modelo de esa columna es saber si el estudio es de **laboratorio o de gabinete**
(`interpretacion` y `archivo`, quién libera). Eso puede quedar en `estudio.tipo CHECK (tipo IN ('laboratorio',
'gabinete'))`.

### 2.2 Solicitud y cita (pendiente)

Lo que dijo el profesor: en una cita (médico familiar, especialista) te hacen una **solicitud de estudio**, y con esa
solicitud te dan una **cita para hacerte los estudios**, a veces antes de tu cita con el especialista.

Lectura del equipo: el que genera la cita es el **detalle de la solicitud** (cada estudio pedido), no la solicitud
entera. Cómo quedaría:

```
cita (donde se pide) ──< solicitud_estudio ──< detalle_solicitud >── estudio
                                                      │
                                                      └──> cita (donde se realiza)
```

- Columna nueva `detalle_solicitud.cita_id` (nula mientras no se agenda). La llave va **en el detalle hacia la
  cita** y no al revés, porque en una sola cita se pueden hacer varios estudios de la misma solicitud (una toma de
  sangre sirve para la química y la biometría).
- El área que hace el estudio sale de esa cita (`cita.area_unidad_id`): resuelve también la § 2.1.
- Forma un circuito `detalle_solicitud → cita` y `detalle_solicitud → solicitud → cita`, pero son **dos citas
  distintas** (la que pide y la que realiza): se puede dejar con justificación escrita (regla 5 del `02_…`).
- Reglas: la cita de realización es de la misma persona que la solicitud y no es anterior a `fecha_orden`.
- Las fechas de `detalle_solicitud` (realización, liberación, entrega) se quedan: una cita no dice cuándo se liberó
  el resultado.

- **Médico:** la columna `cita.empleado_matricula` admite nulos, pero un disparador exige médico (y nota médica)
  cuando la cita se atiende: ver problemas 1 y 2 abajo. Quién hizo y quién liberó el estudio ya está en
  `detalle_solicitud`.

**¿Es un triángulo de los que corrige el profesor?** No en el sentido que importa. El triángulo malo es el que da el
mismo dato por dos caminos (redundancia: uno se puede borrar sin perder nada). Aquí los dos caminos llegan a la
tabla `cita` pero a **filas distintas con significado distinto**:

| Camino | Responde |
|---|---|
| `detalle_solicitud → solicitud_estudio → cita` | ¿En qué consulta y quién **pidió** el estudio? |
| `detalle_solicitud → cita` | ¿Cuándo y en qué área se **hizo** el estudio? |

Ninguno se deduce del otro. Es el mismo caso que `empleado_realiza_matricula` y `empleado_libera_matricula`, que
apuntan los dos a `empleado` con papeles distintos. Se deja con justificación escrita (regla 5 del `02_…`) y en el
diagrama conviene nombrar las dos líneas («pide» y «realiza»).

Alternativas descartadas:

- `cita.detalle_solicitud_id`: una cita solo podría llevar un estudio.
- Fecha y área en `detalle_solicitud` sin cita: repite lo que ya es una cita y también forma circuito con
  `area_unidad`.

Diagrama de la propuesta: `diagrama/propuesta_cita_estudios.drawio` (se genera con
`diagrama/propuesta_cita_estudios.py`). Se quedan las dos fechas: `cita.fecha_hora` es la hora agendada y
`detalle_solicitud.fecha_hora_realizacion` la hora real, que puede ser horas después.

#### Problemas que trae la propuesta

| # | Problema | Dónde | Salida posible |
|---|---|---|---|
| 1 | **Una cita atendida exige médico** | `11_reglas.sql:318` rechaza `en_atencion`/`atendida` sin `empleado_matricula` | Excepción para áreas de laboratorio y gabinete, o poner como `empleado_matricula` al laboratorista o técnico que atiende |
| 2 | **Una cita atendida exige nota médica** | `11_reglas.sql:396` | En laboratorio no se escribe nota: excepción por categoría del área |
| 3 | Admisión por solicitud | `solicitud_estudio.fecha_hora_admision` y `11_reglas.sql:556` | Si los estudios de una solicitud se hacen en citas de días distintos, una sola admisión ya no alcanza; la llegada es de la cita (`estatus = 'en_atencion'`). Quitar la columna o dejarla como «primera admisión» |
| 4 | Estatus calculado | `v_solicitud_estudio` (`12_vistas.sql:67`) | Agregar el paso «agendada» (todos sus detalles con cita) |
| 5 | Coherencia entre las dos citas | nuevo disparador | Misma persona; cita de realización no antes de `fecha_orden`; área de categoría laboratorio o gabinete; `fecha_hora_realizacion` no antes de `cita.fecha_hora`; realizado ⇒ cita `atendida` |
| 6 | Qué área puede hacer qué estudio | depende de § 2.1 | Sin `estudio.area_medica_id` no hay cómo impedir agendar una Rx en el laboratorio; si importa, hace falta una muchos a muchos área–estudio |
| 7 | Reprogramar | `detalle_solicitud.cita_id` se sobrescribe | Si el paciente falta, la cita queda `no_asistio` y el detalle apunta a la nueva: la vieja se queda sin estudios (se pierde el rastro de que era para eso). Aceptarlo o guardar historial |
| 8 | Cita de laboratorio vacía | no se puede con FK | Una cita en área de laboratorio sin ningún detalle; se revisa en `30_verificacion.sql`, no se impide |
| 9 | Estudios en urgencias u hospitalización | — | Se hacen sin cita aparte: se permite que la cita que pide sea la misma que realiza, y en hospitalización la cita del ingreso |
| 10 | Estudio en varias sesiones | un detalle, una cita | Orina de 24 h o estudios de dos días: solo se guarda una cita. Caso raro: aceptarlo |
| 11 | Volumen y generador | `generar_datos_inventados.py` | Cada solicitud agrega una o dos citas; hay que generarlas, recontar la carga masiva y justificar un circuito más en la página 2 del v18 |

Falta confirmar con el profesor que esto es lo que quiso decir.

La transcripción se corta a los 30 minutos: lo que se dijo después no está.

### 2.3 Lo implementado (rama `propuesta-cita-estudios`)

Probado con `python3 construir.py --temporal` (carga básica): la base coincide con el diagrama (entonces v18; hoy v20), la carga entra
fila por fila con los disparadores activos, la verificación da 0 y pasan **152 de 152** pruebas (140 de `main` y 12
nuevas).

| Dónde | Cambio |
|---|---|
| `sql/07_laboratorio.sql` | `detalle_solicitud.cita_id` (FK a `cita`, nula mientras no se agenda), índice y `CHECK`: un estudio realizado tiene cita |
| `sql/11_reglas.sql` | Cita de laboratorio o gabinete: sin médico (se rechaza si lo lleva), sin nota automática ni exigida, sin receta, solicitud, ingreso ni incapacidad, y no admite notas. `detalle_solicitud`: la cita de realización es del mismo paciente, del tipo del estudio (o la misma que lo pidió, en urgencias), no anterior a la orden; para realizarlo, la cita está en atención o atendida, no antes de su hora y con personal de su unidad |
| `sql/12_vistas.sql` | `v_cita.tipo` = `estudio` en laboratorio y gabinete; `v_solicitud_estudio` agrega el estatus `agendada` |
| `sql/13_revision.sql` | Las mismas reglas en bloque (7 nuevas: 113 en total), para la carga masiva |
| `sql/31_pruebas_reglas.sql` | 12 pruebas nuevas (1 aceptar, 8 fallar, 2 detectar, 1 flujo) |
| `datos/generar_datos_inventados.py` | Una cita de estudios por área de la solicitud, en la hora que ya calculaba; en urgencias, la misma urgencia. Se cancela la solicitud si ese día no hay derecho o el paciente está hospitalizado |
| `modelo/` y `Desarrollo/diagrama/modelo_v18.py` | Columna nueva y circuito justificado: 263 columnas, 48 llaves, 13 circuitos |
| Documentación | `docs/disparadores.md`, `docs/insertar-datos.md`, conteos del README y de la guía avanzada |

Datos de la carga básica: 2,922 citas de laboratorio y gabinete (926 con dos estudios y 304 con tres); 1,791
estudios de urgencias se realizan en la misma urgencia. Como el generador comparte su secuencia aleatoria, cambian
también otros valores ficticios (correos, fechas), todos dentro de las reglas.

Base del millón (9 de diciembre): regenerada y probada en un servidor desechable. 40,200,297 filas; carga masiva en
10 minutos; las 112 verificaciones en 0; 157 de 157 pruebas; cobertura completa (ningún dato de catálogo sin usar).
`sql/22_carga_masiva.sql` ya trae `cita_id` y `datos/csv_masiva.sha256` tiene la huella nueva.

### 2.4 El estudio guarda su tipo, no un área (rama `propuesta-cita-estudios`, sin commit)

Respuesta a «este no va aquí» (§ 2.1). La conexión `estudio → area_medica` solo servía para saber si el estudio es de
laboratorio o de gabinete; daba a entender que el estudio pertenece a un área, y no es así.

| Dónde | Cambio |
|---|---|
| `sql/07_laboratorio.sql` | Se quita `estudio.area_medica_id` (y su índice); vuelve `estudio.tipo` con `CHECK (tipo IN ('laboratorio', 'gabinete'))` |
| `sql/11_reglas.sql` | Se quita el disparador de `estudio` (lo cubre el `CHECK`); `detalle_solicitud` toma el tipo de la columna |
| `sql/12_vistas.sql` | `v_estudio` ya no une con el área (se conserva para las consultas) |
| `sql/13_revision.sql` | Se quita la regla «Estudio de un área que no es de laboratorio ni de gabinete»: 112 en total |
| `datos/preparar_datos_zip.py` | El zip trae el área del estudio; al pasarlo a `datos/csv_zip/estudio.csv` se guarda la categoría de esa área como tipo |
| `sql/31_pruebas_reglas.sql` | 4 pruebas: tipo inválido; el mismo estudio en otra área de laboratorio (Microbiología); gabinete en una cita de laboratorio; la revisión detecta un estudio agendado en una cita de otro tipo |
| Diagrama | Sin la llave `estudio → area_medica` ni su circuito: 263 columnas, 47 llaves, 12 circuitos |

El área que **pide** el estudio sale de la cita de la solicitud, y la que lo **realiza**, de su cita de realización.
El generador sigue leyendo el área habitual de cada estudio del zip para agendar la cita, así que los datos ficticios
no cambian. Construido en un servidor desechable con la base pequeña: coincide con el diagrama, la verificación da 0
y pasan **156 de 156** pruebas. La base del millón no se toca: este cambio no altera sus datos (el catálogo se carga
con `sql/20_carga_datos_zip.sql`, igual en las dos).

### 2.5 Modalidad 34 (pendiente 6 de la reunión)

La modalidad 34 (personas trabajadoras del hogar) ya no existe: desde noviembre de 2022 se afilian en la modalidad 10,
como dice su propia descripción en el zip. `datos/preparar_datos_zip.py` no la carga y se quita de
`datos/reglas/modalidad_registro.csv`. Ningún registro patronal ni afiliación la usaba. Prueba: una afiliación con la
modalidad 34 se rechaza (llave foránea).

### 2.6 Sustancias de los medicamentos contra el Cuadro Básico (CBM.pdf, IMSS 2019)

Revisión del catálogo (187 presentaciones, 156 nombres) contra el `CBM.pdf` que trae el zip. No se cambió nada: el
catálogo es del zip; queda para corregirlo ahí si el equipo lo decide.

| Resultado | Medicamentos |
|---|---|
| Con el mismo nombre en el CBM | 142 de 156 nombres |
| Con otro nombre en el CBM | Sales de rehidratación oral → **Electrolitos orales**; Heparina sódica → **Heparina**; Ketorolaco trometamina → **Ketorolaco**; Insulina humana acción rápida (regular) → **Insulina humana**; Bencilpenicilina benzatínica → **Benzatina bencilpenicilina** |
| La sustancia no está en esta edición (2019) | Cefalexina, Glimepirida, Ivermectina, Dapagliflozina, Empagliflozina, Linagliptina, Sitagliptina, Eritropoyetina humana recombinante (el CBM trae darbepoetina alfa), Complejo B con tiamina y cianocobalamina (el CBM trae hidroxocobalamina). Algunas pueden haberse agregado en ediciones posteriores |
| La presentación no está en el CBM | Ibuprofeno tableta 400 mg (el CBM solo trae suspensión oral 2 g/100 mL e inyectable); Metronidazol gel 0.75 %; Budesonida suspensión para nebulizar 0.5 mg/2 mL; Sales de rehidratación 20.5 g (el CBM: 27.9 g) |
| Presentaciones revisadas y correctas | Bencilpenicilina 1 200 000 UI, Nistatina 100 000 UI, Hidróxido de aluminio 3.7 g, Lactulosa 66.7 g/100 mL, Cloruro de sodio 0.9 % 1 000 mL, entre otras |


### 2.7 Revisión del 9 de diciembre: contraste con el reporte, modelo v19 y modelo v20

Se contrastó el reporte de la propuesta (`temp.pdf`) con los datos y se probó directo en PostgreSQL, sin cargar el millón:
las cifras del reporte coinciden (2,922 citas de laboratorio y gabinete, 926 con dos estudios y 304 con tres, 1,791 estudios
hechos en la misma urgencia). Lo que se encontró con consultas, y qué se hizo:

| Hallazgo | Qué se hizo |
|---|---|
| Reprogramar (problema 7 de § 2.2): al faltar el paciente, la verificación marcaba como error la cita que se queda sin estudios | La regla «cita de laboratorio o gabinete sin estudios agendados» solo se exige a las citas vigentes; prueba nueva |
| 180 triages «naranja» con Glasgow 13, que el catálogo del zip asigna a «amarillo» (9–12 y 13–15) | `datos/reglas/triage.csv` como fuente única del generador y de una regla nueva de revisión; datos de la carga básica regenerados |
| Las reglas de `datos/reglas` se unen a los catálogos por nombre: un nombre cambiado las deja sin aplicarse y sin aviso | Cinco reglas de revisión (áreas, estudios, parámetros, medicamentos y modalidades) y sus pruebas |
| `sql/22_carga_masiva.sql` no traía `cita_id` | Corregido |
| La fila «v17» de la tabla de tamaño de la guía v18 mostraba las llaves y circuitos de v18 | La guía v19 trae v17, v18 y v19 |

**Modelos.** El **v19** es el v18 más `detalle_solicitud.cita_id` (263 columnas, 48 llaves, 13 circuitos; guía
`10_guia_relacional_v19.md`). Mientras tanto `main` recibió la respuesta a «este no va aquí» (§ 2.4): el estudio guarda su
tipo y no un área. El **v20** es el v19 con ese cambio: 263 columnas, **47 llaves, 12 circuitos** (guía
`12_guia_relacional_v20.md`). En `main` el compañero editó el v18 en sitio con las dos cosas; por eso el v18 de `main` equivale
en estructura al v20, sin el dibujo nuevo.

**Dibujo del v20.** Líneas pegadas a la fila de la llave foránea y a la de la llave primaria (se mueven con las tablas),
ortogonales, sin saltos en arco, con la cardinalidad escrita sobre cada una y color por módulo. Los módulos y las tablas
están en el **mismo lugar que en el v19** (el primer dibujo del v20 los reordenaba para acortar las líneas, y se
descartó: costaba reaprender el dibujo). Con ese acomodo 10 de las 47 líneas atravesarían una tabla, así que solo esas
llevan puntos fijos (el v19 tenía 110); las otras 37 no. Medido con el motor de draw.io: 47 de 47 líneas sin atravesar
una tabla.

**Validaciones nuevas** (no extensivas): seis reglas de revisión (Glasgow por color de triage y cinco de reglas huérfanas) y siete
pruebas; `sql/34_pendientes.sql` lista lo que falta por investigar, y `11_pendientes_y_entrada_de_datos.md` explica cómo
entran los datos y dónde.

**Probado:** base pequeña con todos los disparadores sobre la combinación con `main`: la base coincide con el diagrama v20,
118 verificaciones en 0 y 164 de 164 pruebas (después, con las revisiones de turno y de día hábil, 120 y 166). La carga masiva con 20,000 derechohabientes se probó con el v19 (antes de unir
`main`) y no se repitió después.

**No probado:** el millón y su cobertura con el generador nuevo. `datos/csv_masiva.sha256` es el del millón de `main`, generado
antes de `datos/reglas/triage.csv`: ese archivo cambia los datos generados, así que la huella no coincidirá hasta que se
corra el millón con `python3 construir.py --temporal --carga masiva --actualizar-huella` (`montar_completa.py` solo avisa).
