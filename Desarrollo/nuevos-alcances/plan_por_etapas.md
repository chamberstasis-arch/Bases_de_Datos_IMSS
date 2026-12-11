# Plan por etapas: generar y cargar los datos parte por parte

Fecha: 10 de diciembre de 2026; revisado completo el 11 de diciembre (§15) y otra vez el mismo día, con las decisiones
G3, D12, D13 y D14 (§16). Complementa a [plan_aleatorizacion.md](plan_aleatorizacion.md): aquel dice **qué**
datos se meten en cada tabla; este dice **en qué orden se construyen, se cargan y se prueban**, y sustituye su §6
(orden de trabajo).

## 0. Alcance del parche de datos (10 de diciembre)

No se genera todo desde cero. El eje es **derechohabiente y sus relaciones directas**. Cada tabla de la base cae en
una de cuatro clases:

| Clase | Tablas | Qué pasa |
|---|---|---|
| **Se conserva** | Organización y catálogos, salvo los cambios de catálogo de M2 (`farmacia`), M5 y M6 (`medicamento`) y D11 (regla de la modalidad 17): (`organo_desconcentrado`, `subdelegacion`, `tipo_unidad_medica`, `unidad_medica`, `area_medica`, `area_unidad`, `especialidad`, `patron`, `registro_patronal`, `modalidad`, `diagnostico`, `estudio`, `parametro`, `detalle_estudio` y los demás catálogos depurados), `consultorio` y `empleado` | Igual que hoy. `consultorio` y `empleado` salen de la misma lógica de siempre (etapa 0); sus cantidades dependen del tamaño de la carga, como hoy |
| **Foco: contenido nuevo** | `derechohabiente`, `beneficiario`, `afiliacion`, `adscripcion`, `expediente`, `cita`, `triage`, `nota_medica`, `signos_vitales`, `receta` (con su plazo, M8), `detalle_receta`, `surtido` (M7), el catálogo `farmacia` (M2) y el catálogo `medicamento` (M5, M6 y las vías de D14) | Lo que dicen el plan de aleatorización y §12–§14 de este documento. `afiliacion` entra aunque no se nombró: es relación directa de derechohabiente y lleva las modalidades (D2) |
| **Por arrastre** | `cama`, `ingreso`, `asigna`, `medico_trata`, `egreso`, `incapacidad` | Se **regeneran con la lógica de hoy**, sin contenido nuevo. No se pueden conservar: cuelgan de `cita`, y al cambiar las citas sus filas quedarían huérfanas o incoherentes (fechas, paciente, derecho). Solo reciben lo que exigen las reglas: D4 en incapacidad |
| **Pospuesto** | `solicitud_estudio`, `detalle_solicitud`, `resultado` | Vacías hasta la fase K (§3.1) |

Lo que sale del alcance de este parche, aunque estaba en el plan de aleatorización: el contenido nuevo de hospital
(§4.11), incapacidades (§4.12) y personal (§4.13); los huecos H9, H10 y H11; y los casos extremos X12, X15, X18 y X20.
También sale el «cambio de estado» del §4.4: cada estado se genera aparte (§12.3) y las citas viejas en el estado
anterior romperían la regla de atenderse en el estado del domicilio.
Quedan anotados para otro parche. X16 (urgencia extrema) se queda: su urgencia, triage y notas son del foco, y la
hospitalización con defunción ya la hace la lógica de hoy.

## 1. Respuesta corta

Sí se puede: primero los derechohabientes, luego las citas, luego las notas, y así hasta las incapacidades. Cada parte
se genera, se carga sobre lo que ya está en la base y se prueba una vez con pocos registros; si pasa, sigue la
siguiente. El millón queda fuera de este plan.

Hoy **no** se puede tal cual, porque el generador hace toda la historia de un estado de un jalón y varias partes
regresan a modificar lo que ya se había hecho (§2). Lo primero es quitar esas vueltas atrás.

## 2. Cómo está hoy

**Generación.** `generar_estado()` (`datos/generar_datos_inventados.py:960`) hace, en una sola función de unas 1,500
líneas y con un solo generador aleatorio por estado, todo: hogares, afiliaciones, defunciones, padecimientos,
citas, urgencias, hospital, recetas, estudios, notas, incapacidades y, al final, los derechohabientes. Como el
generador aleatorio es uno solo, cambiar cuántas recetas se sortean mueve todo lo que se sortea después.

**Seis vueltas atrás** (una parte posterior modifica a una anterior). Son las que impiden cargar por partes:

| # | Dónde | Qué modifica |
|---|---|---|
| V1 | `incapacitar()`, líneas 1581–1640 | Cambia el diagnóstico de la cita (accidente de trabajo → lesión; maternidad → embarazo) y **crea citas** de seguimiento para las subsecuentes |
| V2 | Hospitalización, línea 1910 | Si no se pudo internar, cambia el destino de la urgencia a `alta_domicilio` |
| V3 | Estudios, línea 2131 | **Crea citas** (las de realización del estudio) |
| V4 | Cierre de adscripciones, línea 2328 | Cierra adscripciones y registros de beneficiario después de generar las citas |
| V5 | Dos registros por persona, líneas 2344–2403 | Pasa citas y notas al otro registro de la persona y recalcula la apertura de los expedientes |
| V6 | Derechohabientes, línea 2445 | La tabla de personas se escribe al final, después de todo lo clínico |

**Carga.** `sql/21` (básica) y `sql/22` + `sql/14` (masiva) cargan las 22 tablas en una sola transacción y al final
exigen todas las reglas (`fn_exigir_reglas`). Lo que ayuda: en modo carga (`imss.carga = 'on'`) las validaciones
fila por fila siguen activas, pero la revisión diferida de la cita (`fn_cita_cierre`: «cita atendida sin nota») se
apaga (`sql/11_reglas.sql:13-15`). Así que **la base ya admite** cargar citas en una transacción y sus notas en otra.

## 3. Las etapas

| Etapa | Nombre | Tablas que llena | Lee de | Puede cambiar de modelo |
|---|---|---|---|---|
| 0 | Base | estructura, catálogos, `consultorio`, `empleado` | — | no |
| 1 | Población | `derechohabiente`, `beneficiario`, `afiliacion`, `adscripcion` | 0 | Ya sin `tipo_registro` (M4, fase B); D1 en el paso D2 |
| 2 | Atención | `cita` (consultas, urgencias, programadas, seguimientos de incapacidad), `triage`, `expediente` | 0, 1 | no |
| 3 | Expediente clínico | `nota_medica`, `signos_vitales` | 0–2 | no |
| 4 | Hospitalización | `cama`, `ingreso`, `asigna`, `medico_trata`, `egreso` | 0–3 | no |
| 5 | Receta | `receta`, `detalle_receta`, `surtido` | 0–4 | **sí** (M1, M2, M7 y M8 en la fase B; M5 en H3) |
| 6 | Estudios (**pospuesta**, §3.1) | `solicitud_estudio`, `detalle_solicitud`, `resultado` y las citas de realización | 0–4 | **sí** |
| 7 | Incapacidad | `incapacidad` | 0–4 | **sí** |

```
0 Base ─► 1 Población ─► 2 Atención ─► 3 Expediente clínico ─► 4 Hospitalización ─┬─► 5 Receta
                                                                                  ├─► 6 Estudios
                                                                                  └─► 7 Incapacidad
```

De la 0 a la 4 el orden es una sola fila: aunque el hospital no use las notas, así no hay que pensar qué depende de
qué al rehacer.

Las etapas 5, 6 y 7 van al final y **no dependen entre sí**: cualquiera se puede rehacer sola sin tocar las demás.
Los cambios de modelo que tocan otras etapas (M1, M2, M4, M6, M7, M8 y D11) se hacen antes de partir el generador (fase B), y D1
tiene su propio paso (D2).

### 3.1 El módulo de estudios se pospone (decisión del 10 de diciembre)

El análisis de estudios (M3) va para largo, así que **la base se genera completa menos ese módulo**: las etapas 0 a 5 y
la 7. La etapa 6 se hace al final (fase K), cuando M3 esté decidido. El diseño por etapas lo permite sin rehacer nada, porque
ninguna etapa lee de la 6 (§3): al volver, se genera sobre lo ya cargado y su semilla propia (R3) no mueve ni un dato
del resto.

**Lo que se queda sin cambio:** la estructura de las tablas de estudios (vacías) y sus catálogos actuales (`estudio`,
`parametro`, `detalle_estudio`), que se cargan como hoy en la etapa 0. El personal de laboratorio e imagenología sigue
en `empleado`, aunque todavía no realice estudios.

**Lo que no afecta:** citas, notas, hospital, recetas e incapacidades no dependen de los estudios. Las revisiones de
`sql/13` sobre estudios dan 0 con las tablas vacías.

**Lo que sí hay que manejar** (todo son revisiones que esperan encontrar estudios):

| Dónde | Qué pasa con las tablas vacías | Qué se hace |
|---|---|---|
| `sql/30` | La verificación marca «Tabla vacía» | Las tres tablas de estudios se marcan como pendientes |
| `sql/31` | 23 de sus 191 pruebas actúan sobre una solicitud, un estudio o un resultado; sin filas no hay qué romper y la prueba falla | Se marcan como pendientes del módulo de estudios |
| `sql/33` | La cobertura exige que todo estudio se pida y todo parámetro tenga algún resultado | Esa parte se marca como pendiente |
| `sql/35` | Hay casos que deben dar más de 0 (estudios hechos en la UMF o en otra unidad) | Se marcan como pendientes |
| `medir_distribucion.py` | Leía los CSV de estudios | Ya se los salta si no existen |

Se resuelve con la misma lista de pendientes de §6 (`datos/etapas_pendientes.csv`): esas revisiones quedan como
«pendiente: etapa 6» y no como falla. Cuando vuelva el módulo, salen de la lista.

**Lo que se pospone con el módulo:** la llave sustituta de `solicitud_estudio` (sale de M1 y se hace con M3, para no
tocar el módulo dos veces), el contenido de §4.10 del plan de aleatorización, el hueco H8 y el caso extremo X14.

## 4. Reglas que hacen el plan estable

| # | Regla | Para qué |
|---|---|---|
| R1 | **Cada tabla la llena una sola etapa.** Única excepción: `cita`, que llenan la 2 y la 6 (citas de realización), cada una en su propio rango de ID | Saber qué borrar y qué recargar |
| R2 | **Una etapa solo agrega filas; nunca modifica las de otra.** Las vueltas atrás V1–V6 se eliminan (§5) | Que lo ya cargado no cambie |
| R3 | **Semilla propia por estado y etapa**: `random.Random(f'{SEMILLA}:{estado}:{etapa}')` | Rehacer la etapa 5 no mueve un solo dato de las etapas 1–4 |
| R4 | **Contexto oculto entre etapas.** Lo que una etapa decide y otra necesita, pero que no está en la base, se guarda junto a sus CSV en `.etapas/<etapa>/` (formato interno, no se versiona): perfil de la persona, padecimientos crónicos, defunción planeada, grupo sanguíneo; categoría, plan y gravedad de cada cita, color de triage, **si la cita lleva receta**, episodio de incapacidad, estancia planeada | Que las etapas siguientes no tengan que adivinar ni volver a sortear, y que no se contradigan (una nota que indica medicamentos en una cita sin receta) |
| R5 | **IDs definitivos desde que se publica la etapa.** Un manifiesto (`.etapas/manifiesto.json`) guarda los conteos por estado y la huella (SHA-256) de **cada tabla** publicada, y cada etapa declara **qué tablas lee**. Si cambió una tabla que una etapa lee, esa etapa y las que dependen de ella se niegan a correr hasta regenerarse. Si cambió una tabla que no lee, no: las filas nuevas de `medicamento` (H3) solo obligan a rehacer la etapa 5, y el catálogo de estudios (K1), la 6 | No mezclar datos viejos con nuevos, sin regenerar de más |
| R6 | **Rehacer la etapa k vuelve a crear la base de pruebas**: estructura y etapa 0, más los CSV ya publicados de las etapas que no dependen de k; los archivos de k y de las que dependen de ella se borran y se generan de nuevo (rehacer la 2 regenera de la 2 a la 7; rehacer la 6, solo la 6). **No se borra fila por fila**: la base nunca deja borrar un expediente ni una nota médica (NOM-004, `sql/11_reglas.sql:607` y `:623`), tampoco en modo carga. Con 500 personas, recrear la base toma segundos | Nunca quedan filas huérfanas, y no se le abren excepciones a las reglas de la NOM-004 |
| R7 | **Lo que crea citas vive en la etapa 2**: accidente de trabajo, embarazo, seguimiento de incapacidad, estancia hospitalaria planeada, episodio final antes de la defunción. Las etapas 5, 6 y 7 solo producen su documento | Que un cambio en receta, estudios o incapacidad no obligue a regenerar citas |

## 5. Cómo se quitan las vueltas atrás

| # | Solución | Queda en la etapa |
|---|---|---|
| V1 | El episodio (accidente de trabajo o embarazo, con su diagnóstico y sus citas de seguimiento) se decide al generar las citas y se anota en el contexto. La etapa 7 solo convierte cada episodio en sus certificados (inicial, subsecuentes, recaída) | 2 decide, 7 escribe |
| V2 | La estancia (ingreso, egreso y área) se planea al generar las citas: se reserva en la agenda del paciente y se descarta ahí mismo si no cabe (defunción a la mitad, otra cita en medio, sin área). La urgencia nace con su destino definitivo. La etapa 4 solo materializa camas, médicos y egreso | 2 decide, 4 escribe |
| V3 | Las citas de realización las crea la etapa 6, con IDs después de todas las de la etapa 2 (R1), y revisando la agenda del paciente y sus estancias | 6 |
| V4 | El cierre de adscripciones y registros depende solo de la cobertura, no de las citas: pasa a la población | 1 |
| V5 | La etapa 1 crea los dos registros de cada persona. La etapa 2 asigna cada cita directamente al registro que daba el derecho ese día y abre cada expediente con fecha no posterior a su primera cita, como hoy | 1 y 2 |
| V6 | `derechohabiente` se escribe con la población | 1 |

## 6. Contrato de cada etapa

En «Pendiente» van las revisiones (de `sql/13`, `sql/30`, `sql/35` y `sql/36`) que **se esperan** distintas de 0 hasta que llegue la etapa que las
completa. El resto de las revisiones debe dar 0 en todas las etapas. La lista vive en un archivo
(`datos/etapas_pendientes.csv`: regla, etapa que la completa); una regla con violaciones que no esté ahí es un error.

| Etapa | Entra | Sale (CSV) | Contexto que deja | Pendiente después de cargarla |
|---|---|---|---|---|
| 0 | catálogos depurados (con `farmacia`) | `consultorio`, `empleado` | unidades, plazas y quién ocupó cada plaza cada día | — |
| 1 | 0 | `derechohabiente`, `beneficiario`, `afiliacion`, `adscripcion` | por persona: perfil, crónicos, defunción, cobertura (días con derecho), registros, hogar, sangre | «derechohabiente sin expediente» (etapa 2) |
| 2 | 0, 1 | `cita`, `triage`, `expediente` | por cita: diagnóstico, categoría, plan, gravedad, color, síntomas; episodios de incapacidad; estancias planeadas; agenda ocupada | «cita atendida sin nota» (3); «urgencia con destino hospitalización sin ingreso» (4) |
| 3 | 0–2 | `nota_medica`, `signos_vitales` | — | la de la etapa 4 |
| 4 | 0–3 | `cama`, `ingreso`, `asigna`, `medico_trata`, `egreso` | estancias reales (para no agendar estudios en ellas) | — |
| 5 | 0–4 | `receta`, `detalle_receta`, `surtido` | — | — |
| 6 | 0–4 | `solicitud_estudio`, `detalle_solicitud`, `resultado`, citas de realización | — | — |
| 7 | 0–4 | `incapacidad` | — | — |

Al cargar la última etapa se corre `fn_exigir_reglas` completo, igual que hoy. Las revisiones de estudios siguen como pendientes hasta la fase K.

## 7. Cómo se corre

Un solo programa nuevo en la raíz, `etapas.py`, que usa el generador y `psql`. Trabaja en una base aparte
(`imss_etapas`) y en una carpeta aparte (`datos/csv_etapas`), así que **nunca toca** `datos/csv_basica` (versionada)
ni `datos/csv_masiva`.

```
nice python3 etapas.py base                  # crea imss_etapas: estructura, catálogos y personal (etapa 0)
nice python3 etapas.py 1                     # genera la etapa 1, la carga y la revisa
nice python3 etapas.py 2                     # igual con la 2 (exige que la 1 esté cargada y al día)
...
nice python3 etapas.py 5 --rehacer           # borra la 5 (archivos y base) y la vuelve a hacer
nice python3 etapas.py medir 1 --derechohabientes 20000   # distribución de las tablas de la etapa 1
```

Por omisión usa **500 derechohabientes y un proceso**. Cada corrida hace tres cosas y se detiene en la primera que
falle:

1. **Genera** la etapa y revisa en Python las reglas de esa etapa (la parte de `validar_estado()` que le toca).
2. **Carga** sus CSV en una transacción con las validaciones activas (`imss.carga = 'on'`). Si la etapa ya estaba
   cargada, antes vuelve a crear la base y recarga las etapas que no dependen de ella (R6): no se borran filas.
3. **Revisa** con `fn_revisar_reglas`, `fn_revisar_cardinalidad`, `fn_revisar_coherencia` y `fn_revisar_clinica`
   (`sql/13`), y con las violaciones de `sql/35` y `sql/36`: todo en 0 salvo lo pendiente de §6. Las pruebas de
   `sql/31` y la comparación con el diagrama se corren en los pasos de cambio de modelo y en la fase J.

Imprime filas por tabla, reglas que pasaron, pendientes esperados y casos extremos presentes. Nada más.

Antes de que exista `etapas.py` (fase C), los pasos de la fase B usan el arnés mínimo del paso A3, que hace lo mismo con el generador de hoy.

## 8. Tamaños de prueba

| Tamaño | Cuándo | Qué prueba |
|---|---|---|
| **Chica**: 500 derechohabientes | Cada cambio | Que las reglas se cumplen: generar, cargar, revisar. Segundos |
| **Mediana**: 20,000 | Una vez al cerrar cada etapa | Distribución: el medidor (`medir_distribucion.py`) contra `margenes.csv` (en esta carpeta) y los pisos escalados. Se genera siempre; se carga en D3 y E2, porque C1 y C2 se revisan en `sql/36` |
| Millón | Solo en la fase J | Lo corres tú (§9, paso J3) |

Con 500 personas no caben las 176 celdas de hogar ni los pisos: la chica prueba reglas, la mediana prueba
distribución.

## 9. Ruta completa, de principio a fin

Una sola secuencia, en fases de la A a la K. Cada paso termina cuando su prueba pasa **una vez**; si falla, se corrige
y se repite solo ese paso.

- **Chica**: 500 derechohabientes, un proceso, `nice`. Genera, carga en `imss_etapas` y revisa (§7).
- **Mediana**: 20,000. Solo distribución, con el medidor contra `margenes.csv`, una vez al cerrar las fases D, E, F y H.
- **Millón**: solo en la fase J, y lo corres tú.

**Casos extremos:** cada caso fijo (§13) entra en el **paso de contenido** que lo hace posible (D3, E2, F2 o H2), no
en las extracciones, que reproducen la lógica de hoy.

**Cambios de modelo:** cada uno va en su propio paso y nunca junto con una extracción. Todos se hacen con
`cambiar-modelo`, que recorre la estructura, las reglas y vistas que ya existen, las cargas y las pruebas de `sql/31`
(una prueba por regla nueva). También recorre los conteos de `revisar.py`, los tres diagramas (`modelo/`, que
`construir.py` compara con la base, `Desarrollo/diagrama/` y `docs/diagramas/`, más `MODULOS` de
`modelo/generar_diagrama.py`), `sql/sql_puro` regenerado y la documentación. La carga básica (5,000, versionada) se
regenera en el mismo paso, con un proceso, para que sus CSV sigan al modelo. Las búsquedas con `git grep` excluyen los
documentos históricos de `Desarrollo/` y la bitácora de catálogos.

### Fase A. Preparación (no cambia el modelo ni los datos)

| Paso | Qué se hace | Termina cuando |
|---|---|---|
| A1 | Un PostgreSQL para la base de pruebas `imss_etapas` (**se pregunta antes de levantar Docker o un servidor**) | Hay conexión |
| A2 | Fuentes nuevas a `datos/fuentes`, con su huella en `inventario.csv`: `Desarrollo/Estudios.zip` (medicamentos) y `farmacia.csv` (se copia de Descargas) | Las huellas coinciden con las del plan (`farmacia.csv`: `9854bc23…58ebf7`; `Estudios.zip`: `88feac92…0849f0`, que el plan no daba). Hecho el 11 de diciembre (`d331857`); `Estudios.zip` entra a git con una excepción en `.gitignore` (trae catálogos, no datos personales) |
| A3 | **Arnés mínimo**: opción `--salida` del generador (para no tocar `datos/csv_basica`), un proceso por omisión en las pruebas, y un script que genera con el generador **de hoy** en `datos/csv_etapas`, carga en `imss_etapas` y revisa. Así los pasos de la fase B se prueban con 500 personas sin tocar los datos versionados. El script fuerza además unos **casos mínimos** que con 500 personas pueden no salir, para que las pruebas de la fase B no pasen en vacío: un titular de la modalidad 17 con un beneficiario (B3) y un hijo que cambia de titular el mismo día (D2). `.etapas/` y `datos/csv_etapas` van a `.gitignore` | Genera, carga y revisa la chica con el generador de hoy, y da lo mismo que hoy. Hecho el 11 de diciembre (`b476ed0`): `probar_chica.py` en la raíz (`--completo` suma `sql/31` y `sql/32`); el generador acepta `--salida` (con 5,000 reproduce `datos/csv_basica` byte por byte) y `--casos-minimos`. Con 500 personas, `sql/31` da 3 pruebas «SIN CASO» por falta de filas (con la básica no); el arnés solo admite esas y falla con cualquier otra |

### Fase B. Cambios de modelo sobre el generador de hoy

Van antes de partir el generador en etapas. Así cada cambio se prueba con código que ya funciona, y las etapas nacen con
el modelo nuevo.

| Paso | Qué se hace | Termina cuando |
|---|---|---|
| B1 | **M1**: `receta_id` e `incapacidad_id`; los folios pasan a UNIQUE (§10.1) | Chica en 0; `revisar.py` con 2 columnas más; sin `receta_folio` en `git grep` |
| B2 | **M6**: `medicamento` sin dosis máxima, riesgo ni uso (§10.1) | Chica en 0; 3 columnas menos |
| B3 | **D11**: modalidad 17 sin servicio médico (§14.3) | Chica en 0; ninguna cita de la 17 ni de sus beneficiarios, **y** la chica tiene al menos un titular de la 17 con un beneficiario (caso mínimo de A3) |
| B4 | **M4**: sin `tipo_registro` (§10.1) | Chica en 0; 1 columna menos; sin `tipo_registro` en `git grep` |
| B5 | **M2**: catálogo `farmacia` desde `farmacia.csv` (§10.3) | Chica en 0; 1 tabla, 3 columnas y 1 llave más |
| B6 | **M7**: tabla `surtido`; sin `cantidad_surtida` ni `receta.fecha_surtido` (§10.4). El generador de hoy escribe un surtido por renglón entregado, en la farmacia de la unidad de la cita y a la hora en que hoy surte | Chica en 0; `revisar.py`: 38 tablas, 270 columnas, 50 llaves, 13 circuitos; responde la consulta «qué farmacia ha surtido más» (§14.4) |
| B7 | **M8**: `receta.fecha_vencimiento` y la regla del plazo (§10.5). El generador de hoy pone a cada receta su plazo y **deja de hacer recetas resurtibles** (D12): hoy son tres recetas de la misma cita surtidas a 30 y 60 días, que no caben en un plazo | Chica en 0; `revisar.py`: 38 tablas, 271 columnas, 50 llaves, 13 circuitos; ningún surtido después del vencimiento; ninguna cita con dos recetas iguales |

### Fase C. Andamiaje de etapas

| Paso | Qué se hace | Termina cuando |
|---|---|---|
| C1 | `etapas.py` con semilla por etapa (R3), manifiesto con huella por tabla y las tablas que lee cada etapa (R5), rehacer recreando la base (R6), contexto (R4), un script de carga por etapa, `datos/etapas_pendientes.csv` (con las revisiones de estudios como pendientes, §3.1), `datos/escenarios.py` y el motor de cuotas con piso (E2 del plan de aleatorización). El medidor se completa: lee `margenes.csv`, cuenta vigentes al corte sin pensionados, y mide grupos de edad 0–14 y 60+, pareja, hijos y ascendientes por edad del titular (D13), D5, C1, C2 y el reparto 70/30. Un **script de balance de población** cuadra, antes de D3, la cuota de hijos por edad con la pirámide (G1) y con los estudiantes que salen de las familias (D10), y fija las cuotas finales en `margenes.csv`. Etapa 0: estructura, catálogos (con `farmacia`), consultorios y personal | `etapas.py base` crea la base y carga la etapa 0 sin errores |

### Fase D. Población (etapa 1): el eje del parche

| Paso | Qué se hace | Termina cuando |
|---|---|---|
| D1 | **Extracción**: hogares, afiliaciones, defunciones planeadas, crónicos, cobertura, adscripción con su cierre (V4), dos registros (V5) y `derechohabiente` (V6), con las mismas reglas que hoy | Chica: todo en 0 salvo «sin expediente» |
| D2 | **D1**: un familiar, un titular a la vez | Chica en 0, con el cambio de titular del mismo día presente (caso mínimo de A3) |
| D3 | **Contenido**: D6 (edades de 0 a 105; ninguna afiliación antes de 1943, G5); hogares de 176 celdas, con hijos y ascendientes según la edad del titular (D13), e historias B1–B20; D5 (domicilio por parentesco y sus revisiones en `sql/36`); modalidades de §4.3 con D10 (la 10 sin distinguir independientes ni trabajadoras del hogar, G3); zonas por UMF con piso de direcciones (C1); sin topes de fechas ni colonias; H1–H4; casos X1–X10 (de X6, la familia: la madre y el bebé registrado) | Chica en 0 con esos casos; **mediana**: hogares 176/176, sin hijos ~18 % entre titulares de 25 a 54 (D13), modalidades, grupos de edad (G1), fechas y zonas |

### Fase E. Atención (etapa 2)

| Paso | Qué se hace | Termina cuando |
|---|---|---|
| E1 | **Extracción**: citas, urgencias, triage, expediente; episodios de incapacidad (V1), estancias planeadas (V2), episodios finales; cada cita a su registro (V5); la decisión de si la cita lleva receta, que hoy se sortea al hacer las recetas, pasa al contexto de la cita (R4) | Chica: todo en 0 salvo «sin nota» y «sin ingreso» |
| E2 | **Contenido**: perfil oculto por persona y calendario (E1 y E4 del plan de aleatorización); citas (§4.5), con el estatus `en_atencion`; triage (§4.6, H6); hospital de zona por UMF (C2); casos X6 (la parte de citas), X11, X16 y X17 | Chica igual que E1, con los casos; **mediana**: citas por paciente, estatus, destinos, Glasgow, hospital de zona |

### Fase F. Expediente clínico (etapa 3)

| Paso | Qué se hace | Termina cuando |
|---|---|---|
| F1 | **Extracción**: notas y signos vitales | Chica: solo queda «sin ingreso» |
| F2 | **Contenido**: diagnósticos de cola larga y primera vez (§4.7), signos según la situación (§4.8, H5), notas (H7), con indicaciones que coinciden con si la cita lleva receta (R4); caso X19 | Chica igual; **mediana**: primeras causas, primera vez, signos |

### Fase G. Hospitalización (etapa 4, por arrastre)

| Paso | Qué se hace | Termina cuando |
|---|---|---|
| G1 | **Extracción** a partir de las estancias planeadas en E1, sin contenido nuevo. Materializa las estancias de los casos X6 (parto) y X16 (defunción en el hospital), ya planeadas en E2 | Chica: nada pendiente; X6 y X16 con su estancia |

### Fase H. Recetas (etapa 5)

| Paso | Qué se hace | Termina cuando |
|---|---|---|
| H1 | **Extracción**: receta con su plazo, renglones y surtidos (B6 y B7), tal como están hoy; una receta por cita que la lleva (R4) | Chica en 0; rehacer solo la 5 no cambia la huella de 1–4 |
| H2 | **Contenido, con los 187 medicamentos de hoy**: pirámide de 1 a 8 por capas (§4.9), familias terapéuticas, edad mínima en meses (G6, con `fn_revisar_clinica` en meses), duraciones nuevas en `medicamentos.csv`, **sin relleno** (C5), cuadro básico por nivel según el área de la cita (C4, C8, con `medicamentos_nivel.csv` de los 187), desabasto por unidad (C6) con surtidos parciales y complementarios **dentro del plazo** de la receta (M8) y recetas que vencen con piezas sin surtir, regla de nivel de la farmacia que surte (§10.4); sin recetas resurtibles (D12); caso X13 | Chica en 0; C4 y C8 en `fn_revisar_clinica`; C5 en Python; **mediana**: pirámide a ±2 puntos, recetas de 6 a 8 solo donde §4.9 lo permite |
| H3 | **M5**: catálogo ampliado (§10.2), con las **vías de administración nuevas** que pide (D14: cambia la CHECK de la vía, con `cambiar-modelo`). Solo **agrega filas** a `medicamento` (los IDs de los 187 no cambian), así que se cargan sobre la base existente sin tocar las etapas 1–4 (ninguna lee `medicamento`, R5); se completa `medicamentos_nivel.csv`; `sql/33` cubre solo los medicamentos con regla y se revisan los casos de antifímicos de `sql/35`; se rehace la etapa 5 | Chica en 0; las claves sin regla no salen en ninguna receta |

### Fase I. Incapacidad (etapa 7, por arrastre)

| Paso | Qué se hace | Termina cuando |
|---|---|---|
| I1 | **Extracción**: incapacidades a partir de los episodios de E1, entre ellas la de maternidad del caso X6 | Chica en 0; X6 con su incapacidad |
| I2 | **D4**: 32 y 33 sin incapacidad; G7 si da tiempo | Chica en 0 y `fn_exigir_reglas` completo, con los pendientes de estudios |

### Fase J. Cierre sin estudios

| Paso | Qué se hace | Termina cuando |
|---|---|---|
| J1 | `construir.py` y la carga masiva (`sql/14`) por etapas, con la lista de pendientes de estudios (`sql/30` «tabla vacía», `sql/31`, `sql/33`, `sql/35`) | La básica pasa en `construir.py --temporal` (se pregunta antes de levantar el servidor) |
| J2 | Regenerar la básica con el flujo nuevo y ajustar las cifras de `sql/31`, `sql/33` y `sql/36` | Todo en 0 salvo los pendientes de estudios |
| J3 | **Tú** corres el millón; se actualiza su huella (`datos/csv_masiva.sha256`) | Lo confirmas tú |
| J4 | Documentación y diagramas finales; commit cuando lo pidas, sin línea de coautor | — |

### Fase K. Módulo de estudios (pospuesto, §3.1)

| Paso | Qué se hace | Termina cuando |
|---|---|---|
| K1 | Cuando se elija A, B o C: **M3** con `cambiar-modelo`, con la llave sustituta de `solicitud_estudio` | Chica en 0 |
| K2 | Etapa 6 sobre lo ya cargado: citas de realización (V3), contenido de §4.10, H8, X14; las revisiones de estudios salen de los pendientes | Chica en 0; huellas de las demás etapas sin cambio |
| K3 | Básica y millón otra vez | Lo confirmas tú |

Un aviso: al cambiar la semilla por etapa (R3), los CSV ya no serán idénticos a los de hoy, aunque cumplan las mismas
reglas. Por eso la huella del millón se actualiza hasta la fase J.

### Decisiones que faltan

| # | Qué | Cuándo hace falta |
|---|---|---|
| M3 | **Decidido el 11 de diciembre (§18)** | Fase K |

G3, D12, D13 y D14 se decidieron el 11 de diciembre (§16).

## 10. Cambios de modelo

### 10.1 Decididos o en camino

| # | Cambio | Estado | Paso | Etapas que toca |
|---|---|---|---|---|
| M1 | **Llaves sustitutas**: `receta_id` e `incapacidad_id` (SERIAL, PK); `folio` y `serie_folio` pasan a UNIQUE NOT NULL; `detalle_receta` referencia el ID. `empleado.matricula` y las claves de catálogo no cambian. **`solicitud_estudio_id` se pospone con el módulo de estudios** (§3.1): se hace con M3, junto con el cambio de `detalle_solicitud` y su UNIQUE | **Decidido** (reporte del 10 de diciembre); la parte de estudios, pospuesta | B1 (K1 para estudios) | 5 y 7 (6 al final) |
| M2 | **Catálogo `farmacia`** (nombre, ligado a `area_unidad`). Detalle en §10.3. La farmacia que surte ya no va en `receta`: va en cada surtido (M7) | **Decidido** (D9, 11 de diciembre) | B5 | 0 (catálogo) |
| M7 | **Tabla `surtido`** entre `detalle_receta` y `farmacia`: qué se entregó, cuánto, dónde y cuándo. Quita `detalle_receta.cantidad_surtida` y `receta.fecha_surtido`. Detalle en §10.4 | **Decidido** (usuario, 11 de diciembre) | B6 | 5 |
| M8 | **`receta.fecha_vencimiento`**: el plazo para surtir la receta, por partes si hace falta. Sin recetas resurtibles (D12). Detalle en §10.5 | **Decidido** (usuario, 11 de diciembre) | B7 | 5 |
| M3 | **Estudios en laboratorio y gabinete**: `estudio` como supertipo con dos subtipos (`estudio_laboratorio`, `estudio_gabinete`) y clave oficial. Falta elegir qué estudios entran al catálogo: **A** los 631 oficiales (recomendada en `Desarrollo/14_separar_estudios_laboratorio_gabinete.md` §3), **B** solo los 74 del proyecto, **C** los 631 más una tabla de perfiles. La cita de realización ya está en el modelo (`detalle_solicitud.cita_id`, reunión del 8 de diciembre §2.2) | **Pospuesto** con todo el módulo (§3.1); falta elegir A, B o C | K1 | 0 (catálogo de estudios) y 6 |
| M4 | **Quitar `derechohabiente.tipo_registro`**: es redundante, porque el final del agregado médico ya dice si el registro es de asegurado (OR, ES, PE, FA, VO) o de beneficiario (el parentesco) | **Decidido** (10 de diciembre) | B4 | 1 |
| M5 | **Catálogo de medicamentos ampliado** con el de `Desarrollo/Estudios.zip`: más filas, mismas columnas y más vías de administración en su CHECK (§10.2) | **Decidido**: opción A sin vacunas (D7); las vías, con el catálogo (D14) | H3 | 0 (catálogo) y 5 |
| M6 | **Quitar `dosis_maxima_dia`, `riesgo_embarazo` y `uso` de `medicamento`** (§10.1). `medicamento` queda con `medicamento_id`, `nombre`, `presentacion` y `via_administracion` | **Decidido** (D8, 10 de diciembre) | B2 | 0 y 5 |
| D1 | Un familiar, un titular a la vez | Decidida | D2 | 1 |
| D6 | Edades de 0 a 105 | Decidida | D3 | 1 |
| D11 | Modalidad 17 sin servicio médico del IMSS | Decidida | B3 | 0 (regla de modalidad), 1 y 2 |
| D4 | 32 y 33 sin incapacidad | Decidida | I2 | 2 y 7 |

**Lo que se verificó del reporte de M1:**
- **Nadie referencia a `incapacidad`** (ninguna llave foránea; `docs/arquitectura.md` dice lo mismo). Pero `serie_folio`
  sí se usa como si fuera la llave, y debe pasar a `incapacidad_id`: en `fn_incapacidad_validar`, para no compararse
  consigo misma al actualizar (`sql/11_reglas.sql:955-986`); en la vista `v_incapacidad_empleo` (`sql/12_vistas.sql:119`);
  en dos revisiones de `sql/13` (líneas 560 y 586, que ordenan pares por folio); y en las pruebas de `sql/31`.
- **El generador ya asigna los IDs antes de escribir los detalles.** Trabaja por dentro con `receta_id`,
  `solicitud_estudio_id` e `incapacidad_id`, y al publicar los cambia por el folio (`SIN_ID` y `CODIGOS`,
  `datos/generar_datos_inventados.py:192-205`). El cambio en el generador es dejar de quitarlos: sacar `receta` e
  `incapacidad` de `SIN_ID` y `receta_id` de `CODIGOS`; `solicitud_estudio` se queda como está hasta M3. Así se cierra
  el riesgo del orden de generación del reporte.
- **Dónde más aparecen los folios** (además de lo que dice el reporte): `receta_folio` en `sql/11` (1), `sql/13` (5),
  `sql/32` (líneas 70 y 125), `sql/35` (4) y `sql/36` (línea 105); `serie_folio` en `sql/32` (líneas 171–173 y 341).
- **Es la vuelta de una decisión del v18**: la guía v20 dice de `serie_folio` «sustituye a incapacidad_id»
  (`Desarrollo/12_guia_relacional_v20.md:754`). La guía debe explicar por qué se regresa al ID: el folio identifica al
  documento y es lo que se muestra; el ID es la llave para ligar tablas.
- El medidor de este plan ya lee el ID o el folio, el que exista (§14.1, P3).

**Lo que toca M4** (conteo de `git grep`): la columna, su CHECK y la UNIQUE (`curp`, `tipo_registro`) de
`sql/03`; 4 disparadores de `sql/11` (agregado médico, el tipo no cambia, el titular es asegurado, la afiliación es de
un asegurado); 4 revisiones de `sql/13`; 3 de `sql/36`; 16 líneas en unas 10 pruebas de `sql/31`; las cargas `sql/21` y `sql/22`; el
generador; diagramas y documentación. La UNIQUE se sustituye por un índice único sobre la CURP y la clase del agregado
médico (asegurado o beneficiario), así que sigue habiendo a lo más dos registros por persona, uno de cada clase.

**M6: por qué se quitan y qué toca.** Las tres columnas entraron el 10 de diciembre (commit `9d31cb8`, punto 4 de
la revisión clínica) y en la base no sirven para nada: ninguna regla, disparador ni revisión las usa (solo tienen su
CHECK y tres pruebas en `sql/31` que prueban ese CHECK). El generador no las lee de la base: toma la dosis, el riesgo y
el uso de `datos/reglas/medicamentos.csv`, y la depuración solo las copiaba al catálogo. La NOM-004 pide en la
indicación de un medicamento la dosis, la vía y la periodicidad: la vía se queda (`via_administracion`); la dosis y la
periodicidad ya están en `detalle_receta`.

Lo que se conserva fuera del modelo: `datos/reglas/medicamentos.csv` sigue con dosis máxima, riesgo en el embarazo y
uso, para que el generador no rebase dosis, no recete algo contraindicado en el embarazo y no mande a casa un
medicamento de urgencias. La vista `regla_medicamentos` de `sql/12_reglas_datos.sql` solo sirve a las pruebas.

Lo que toca: `sql/06` (las tres columnas, dos CHECK y sus comentarios), `sql/20` (la carga del catálogo), tres pruebas
de `sql/31` (se quitan), `datos/depurar_catalogos.py` (encabezado del catálogo, la función que copiaba las tres columnas,
la revisión de requeridos y sus propias pruebas), `datos/catalogos/clinica/medicamento.csv` (se regenera),
`sql/sql_puro` (se regenera), el diagrama y `modelo_v20.py`, la guía v20, `docs/catalogos.md`, `docs/disparadores.md`,
`docs/esquema-relacional.md`, el README de `datos/reglas` (hoy dice que dosis, uso y riesgo «también se guardan en la
tabla medicamento») y `Desarrollo/13_verificacion_clinica.sql` (pasa a leer `regla_medicamentos`). Son 3 columnas y 2
CHECK menos; las tablas y las llaves no cambian.

**Cómo encaja M2 con la consistencia (§12):** con la farmacia guardada en cada surtido (M7), la farmacia que surte se
puede revisar en la base. El nivel de cada medicamento no entra al modelo, pero `datos/reglas.py` convierte todo archivo de
`datos/reglas` en una vista de apoyo para las pruebas (`regla_*`, como ya hace con las demás reglas clínicas). Con
`regla_medicamentos_nivel`, el cuadro básico por nivel (C4 y C8) se revisa en `fn_revisar_clinica` (`sql/13`), sin
tabla nueva. Por eso `margenes.csv` vive en esta carpeta y no en `datos/reglas`: no es una regla del generador.

**Cómo encaja M3:** ninguna de las opciones A, B o C quita la cita de realización, así que la etapa 6 seguirá
agregando citas (la excepción de R1, §4).

### 10.2 M5: catálogo de medicamentos ampliado

**La fuente** (`Desarrollo/Estudios.zip`, revisado el 10 de diciembre):

| Archivo | Qué trae |
|---|---|
| `medicamento_catalogo_completo.csv` | 2,577 claves oficiales (1,161 sustancias) con grupo terapéutico, descripción, envase, riesgo en el embarazo, nivel de atención (CByC 2011) y si siguen en el CNIS 2025 y en el Cuadro Básico del IMSS 2019. Cada clave dice a qué medicamento del proyecto equivale: cubren 170 de los 187 (una clave apunta a dos, `115;117`) |
| `medicamento_primer_nivel.csv` | Las 456 claves de primer nivel (243 sustancias); es un subconjunto del completo |
| `grupo_terapeutico.csv` | 23 grupos más Nutriología |
| `nivel_atencion.csv` | Qué lista usa cada nivel: el primero, solo el Cuadro Básico; segundo y tercero, Cuadro Básico y Catálogo |

**Lo que se encontró:**
- **28 % de los renglones de receta en unidades de primer nivel son medicamentos que oficialmente son de segundo o
  tercer nivel** (otro 5 % no tiene nivel y 14 % no tiene clave). Medido en la masiva reducida. Hoy el cuadro básico de
  cada unidad se sortea (todo menos intravenosos y un 8 % al azar); con el catálogo oficial sería por nivel. Es el hueco
  C8 de §12.
- 17 de los 187 medicamentos actuales no traen clave en el zip, entre ellos omeprazol 20 mg, naproxeno 500 mg y ácido
  fólico. Hay que buscarles su clave por sustancia y presentación.
- **Una clave por envase.** Las 2,334 claves vigentes sin vacunas son solo 1,872 medicamentos si se quita el envase
  (`clave_sin_envase`), y 1,903 pares distintos de sustancia y descripción. Si cada clave fuera una fila, unas 460
  chocarían con la UNIQUE (`nombre`, `presentacion`) de `medicamento`.
- Los niveles vienen del CByC 2011: el CNIS 2025 ya no separa niveles y 831 claves entraron después («sin nivel»).
- La descripción mide hasta 1,625 caracteres (la presentación admite 80) y la vía de administración no viene. De la
  forma farmacéutica se deduce en tabletas, cápsulas, cremas, gotas oftálmicas y supositorios, pero **no en los
  inyectables**: 850 de las 856 claves inyectables no dicen si son intravenosas, intramusculares o subcutáneas
  (429 sustancias, 48 claves ya del proyecto). Y unas 71 claves tienen vías que la CHECK de hoy no admite: 22 parches
  (transdérmica), 23 soluciones de diálisis o irrigación, 10 implantes (subdérmica), 7 vaginales, 6 nasales, 2
  intratecales y 1 dispositivo intrauterino. Dosis máxima, riesgo y uso ya no hacen falta en la base (M6).
- 131 claves son vacunas, toxoides e inmunoglobulinas. Se aplican; nadie las receta, y el modelo no tiene aplicación de
  vacunas.

**Decisión D7 (tomada el 10 de diciembre): opción A.** Entran las claves vigentes en el CNIS 2025, **sin vacunas**,
más los 187 medicamentos actuales: 2,334 claves (1,051 sustancias). Quedan fuera las 131 vacunas y las 113 claves que ya
no están en el CNIS.

**Una fila por medicamento, no por envase.** La receta indica un medicamento, no un envase. Así que entra **una fila por
`clave_sin_envase`** (unas 1,872), con una presentación corta sin el envase. Si dos claves sin envase aún coinciden en
nombre y presentación, la presentación lleva el detalle que las distingue (concentración o forma).

**Solo los campos que hacen falta.** `medicamento` **no gana columnas ni tablas**: después de M6 tiene cuatro. Del zip
se toma únicamente lo necesario para llenarlas, filtrar y que el generador sea coherente:

| Campo del zip | Para qué | ¿Entra a la base? |
|---|---|---|
| `sustancia` | `nombre` | Sí, en la columna que ya existe |
| `descripcion` y `envase` | `presentacion` corta (forma y concentración, hasta 80 caracteres) | Sí, en la columna que ya existe |
| forma farmacéutica (inicio de `descripcion`) | `via_administracion`; en los inyectables, la vía principal de la sustancia (abajo) | Sí, en la columna que ya existe |
| `riesgo_embarazo` | Escribir la regla de posología de la clave cuando se vuelva recetable («B/D» se toma como D, la peor) | No: va a `datos/reglas/medicamentos.csv` con el resto de su regla |
| `medicamento_id_proyecto` | Conservar los IDs de los 187 actuales | No: solo para la depuración |
| `clave` | Emparejar y evitar repetidos | No: solo para la depuración |
| `en_cnis_2025` y `grupo` | Filtro de D7: vigentes y sin vacunas | No: solo para la depuración |
| `nivel_atencion` | Cuadro básico por nivel (C8) | No: va a un archivo de reglas del generador, `datos/reglas/medicamentos_nivel.csv` |

No se usan: `aware_oms`, `seccion_cbyc_2011`, `nivel_origen`, `en_cbyc_2011`, `en_cbm_imss_2019`, el nombre del grupo y
el texto completo de la descripción.

**Un solo ajuste al modelo (D14, decidido el 11 de diciembre): más vías de administración.** La CHECK
`ck_medicamento_via` (`sql/06_farmacia.sql:7`) se amplía con las vías que traiga el catálogo, en el mismo paso H3 y con
`cambiar-modelo` (cambia una CHECK: tablas, columnas y llaves no cambian). Las que ya se ven: `transdermica`,
`vaginal`, `nasal`, `subdermica`, `intraperitoneal`, `intratecal` e `intrauterina`; la lista final sale de la
depuración, que falla si una forma farmacéutica no tiene vía. Con M6, `medicamento` ya no exige dosis máxima ni riesgo,
así que ninguna clave nueva se queda fuera por falta de esos datos.

**La vía de los inyectables** sale de una tabla nueva de fuente, `datos/fuentes/medicamento_via.csv` (sustancia y vía
principal según su ficha del CNIS), escrita a mano para las ~429 sustancias inyectables y registrada en
`inventario.csv`. Cuando la ficha admite dos vías («intramuscular o intravenosa»), se guarda la primera. La depuración
falla si un inyectable no tiene vía en esa tabla. Es el trabajo más largo de H3.

**Cómo entra** (siguiendo la regla de los catálogos: `datos/fuentes` → `datos/depurar_catalogos.py` →
`datos/catalogos`):
1. El zip se registra en `datos/fuentes/inventario.csv` con su huella.
2. La depuración aplica el filtro de D7, conserva los IDs y los textos de los 187 actuales (las reglas y las recetas
   los usan), agrupa por clave sin envase, numera las nuevas después y llena las cuatro columnas según la tabla de
   arriba, con la vía de los inyectables de `medicamento_via.csv`. Revisa además que ninguna fila nueva repita sustancia,
   concentración y forma de una de las 187 con otro texto (sería el mismo medicamento dos veces). A los 17 actuales sin clave en el zip
   se les busca por sustancia y presentación; si no aparecen, se quedan como están.
3. Escribe también `datos/reglas/medicamentos_nivel.csv` (medicamento y nivel: 1, o 2 para segundo y tercer nivel y
   para las claves «sin nivel»).

**Cómo lo usa el generador:**
- **Cuadro básico por nivel**, no al azar, leído de `datos/reglas/medicamentos_nivel.csv`, y según el **área de la cita**,
  no solo la unidad: la consulta de medicina familiar receta solo nivel 1, aunque sea en un hospital con medicina
  familiar (HGZMF, HGSMF y los demás «con Medicina Familiar», que son de nivel 2 en `tipo_unidad_medica`); las demás
  áreas de un hospital, todo. El desabasto sigue siendo por unidad y periodo (C6). El nivel no entra al modelo, pero llega a la
  base como vista de apoyo para las pruebas (`regla_medicamentos_nivel`), así que la revisión va en `fn_revisar_clinica`.
- **Cobertura:** `sql/33` exige hoy que todo medicamento salga en alguna receta. Con unas 1,700 claves sin regla, debe
  cubrir solo los medicamentos recetables (los que tienen regla). Y `sql/35` (líneas 113 y 195) da por hecho que los
  antifímicos no están en el catálogo: con M5 sí estarán, y esos casos se revisan.
- **Solo se receta lo que tiene reglas**: posología (`medicamentos.csv`) y diagnóstico (`medicamentos_diagnostico.csv`).
  Las claves sin reglas quedan en el catálogo y no se recetan (§4.9 del plan de aleatorización). Las reglas de las
  claves nuevas se escriben por partes, empezando por las 133 sustancias de primer nivel que el proyecto no tiene y,
  entre ellas, las que usan los 25 padecimientos crónicos y los diagnósticos más comunes. Cada parte es un paso con su
  prueba chica.
- La familia terapéutica para no duplicar (dos estatinas, dos IECA) sigue en `medicamentos.csv`: el grupo del catálogo
  es demasiado amplio («Cardiología»).

### 10.3 M2: la entidad `farmacia`

Decidida el 11 de diciembre (D9). Hoy el módulo de farmacia (`medicamento`, `receta`, `detalle_receta`) no se liga
con ningún área: una receta no dice dónde se surtió. La entidad `farmacia` une los cabos.

**Fuente:** `/home/anthe/Descargas/farmacia.csv` (1,472 filas; SHA-256 `9854bc23…58ebf7`). Al ejecutar se copia a
`datos/fuentes`, se registra en `inventario.csv` y entra por `datos/depurar_catalogos.py`, como todo catálogo. El
archivo trae el número de área fijo; la depuración no confía en él: empareja cada farmacia con el área de categoría
«farmacia» de su unidad y falla si no coinciden, por si algún día se renumera `area_unidad`.

**Lo que se revisó del archivo:**
- Una farmacia por unidad y por área: las 1,472 apuntan a un `area_unidad` que existe, es de categoría «farmacia» y
  es de la misma unidad que dice la fila. Las 1,472 áreas de farmacia del catálogo tienen la suya.
- 4 unidades no tienen farmacia: los bancos de sangre de La Raza, Occidente y Siglo XXI, y el laboratorio de citología.
  Ninguna expide recetas.
- Un nombre se repite: «Farmacia UMF 3 La Joya», porque hay dos UMF con ese nombre (Champotón, Campeche, y Gustavo
  A. Madero, CDMX). Por eso `nombre` no lleva UNIQUE, igual que `unidad_medica.nombre`.

**Columnas: solo las necesarias.**

| Columna del archivo | ¿Entra? | Por qué |
|---|---|---|
| `farmacia_id` | **Sí** (PK) | — |
| `area_unidad_id` | **Sí** (FK, UNIQUE) | Liga la farmacia con su área y, por ella, con su unidad |
| `nombre` | **Sí** (NOT NULL) | El nombre con que se identifica la farmacia. Hoy es siempre «Farmacia» más el nombre de la unidad; se guarda porque es el nombre propio de la farmacia y puede no coincidir con el de la unidad |
| `tipo_farmacia_id` | No | Indicación del usuario |
| `unidad_medica_id` | No | Sale de `area_unidad`; guardarlo haría un triángulo |
| `municipio`, `estado`, `organo_id` | No | Salen de la unidad (iguales en las 1,472 filas) |
| `hora_apertura`, `hora_cierre`, `dias` | No | Iguales al horario de la unidad en las 1,472 filas |
| `ubicacion` | No | Es la misma en todas («Planta Baja - Farmacia») |
| `nivel_medicamentos` | No | Sale del tipo de unidad; el generador lo toma de `medicamentos_nivel.csv`, que se crea en la fase H |
| `surte_receta_resurtible` | No | Ya no hay recetas resurtibles (D12) |
| `estatus` | No | Todas «activa»; el estatus ya está en `area_unidad` |

**Modelo** (con `cambiar-modelo`):
- Tabla `farmacia` (`farmacia_id` SERIAL PK, `area_unidad_id` NOT NULL UNIQUE con FK a `area_unidad`, `nombre`
  VARCHAR(80) NOT NULL), en el módulo de farmacia (`sql/06`). Un disparador exige que el área sea de categoría
  «farmacia».
- La farmacia que surte va en cada surtido (M7, §10.4), no en `receta`, junto con su regla de nivel.
- Conteos de M2: una tabla, 3 columnas y 1 llave foránea más.

### 10.4 M7: la tabla `surtido`

Pedida por el usuario el 11 de diciembre: hoy `detalle_receta.cantidad_surtida` dice cuánto se entregó, pero no cuándo
ni dónde, y `receta.fecha_surtido` guarda una sola fecha para toda la receta (la pone el disparador
`fn_detalle_receta_automatico` al entregar la primera pieza). Con la tabla `surtido` queda **registro y constancia de
qué se entregó, cuánto, en qué farmacia y en qué momento**, y un renglón puede surtirse en varias partes.

**Tabla** (con `cambiar-modelo`, en `sql/06`, `[ASOCIATIVA] {farmacia}`):

| Columna | Tipo | Regla |
|---|---|---|
| `surtido_id` | SERIAL | PK |
| `detalle_receta_id` | INTEGER NOT NULL | FK a `detalle_receta`, sin borrado en cascada: un surtido es una constancia |
| `farmacia_id` | INTEGER NOT NULL | FK a `farmacia` |
| `fecha_hora` | TIMESTAMP NOT NULL | CHECK: no en el futuro, como los demás documentos |
| `cantidad` | SMALLINT NOT NULL | CHECK (`cantidad > 0`) |

**Lo que se quita** (es dato derivado del surtido):
- `detalle_receta.cantidad_surtida` y su CHECK `ck_detalle_receta_surtida`: lo entregado es la suma de sus surtidos.
- `receta.fecha_surtido` y su CHECK `ck_receta_surtido`: la receta se surtió cuando se hizo su primer surtido.
- El disparador `fn_detalle_receta_automatico` (`sql/11_reglas.sql:722-734`), que solo llenaba `fecha_surtido`.
- El comentario de `detalle_receta` («y cuánto se surtió») cambia a «un medicamento recetado».

**Reglas** (disparador de validación y revisión en bloque en `sql/13`):
- La suma de los surtidos de un renglón no rebasa la cantidad recetada. Sustituye a la CHECK que se quita y a la
  revisión «receta surtida sin piezas o no surtida con piezas» (`sql/13:429`).
- El surtido no es anterior a la expedición de su receta, ni posterior a su vencimiento (M8, §10.5) ni a la defunción
  del paciente, y su cita está atendida.
- **Farmacia permitida**: la de la unidad de la cita o la de la UMF de adscripción vigente del paciente el día del
  surtido.
- **Nivel** (va en `fn_revisar_clinica`, porque el nivel solo está en la vista de apoyo de las reglas): un medicamento
  de segundo o tercer nivel solo se surte en la farmacia de la unidad que lo recetó. Ahora la regla va **por
  medicamento**, no por receta: en una receta del hospital, el medicamento de primer nivel puede surtirse en la UMF del
  paciente y el de segundo nivel, en el hospital.
- Revisión: el surtido cae en el horario de la unidad de su farmacia (`unidad_medica.hora_apertura` y `hora_cierre`).

**Circuito:** `surtido → farmacia → area_unidad` y `surtido → detalle_receta → receta → cita → area_unidad`. Se
justifica igual que la cita que pide y la que realiza un estudio: son dos datos distintos, dónde se expidió y dónde se
surtió, que pueden ser unidades diferentes. Por eso la farmacia no se deduce de la cita.

**Conteos** con M7 (paso B6): 38 tablas (36 + `farmacia` + `surtido`); 270 columnas (266 + 2 de M1 − 3 de M6 − 1 de
M4 + 3 de M2 + 5 de `surtido` − `cantidad_surtida` − `fecha_surtido`); 50 llaves (47 + 1 de M2 + 2 de M7); 13 circuitos. M8 suma una columna (§10.5).

**Lo que toca:** `sql/06`, `sql/11` (el disparador que se quita y el de validación nuevo), `sql/13`, las cargas
`sql/21` y `sql/22` (una tabla más), `sql/31` (11 líneas con `cantidad_surtida` o `fecha_surtido`, más una prueba por
regla nueva), `sql/32`, `sql/35` y `sql/36` (los que usan esas columnas), el generador, el medidor, los tres diagramas y
la documentación (`disparadores.md`, `esquema-relacional.md`, `insertar-datos.md`).

**Cómo lo genera el generador:**
- En la fase B (generador de hoy): un surtido por cada renglón que hoy se entrega, en la farmacia de la unidad de la
  cita y a la hora de surtido de hoy. Las recetas resurtibles se quitan en el paso siguiente (B7, M8).
- En H2 (contenido): surtidos parciales por desabasto (C6) y su complemento días después, cuando vuelve el medicamento;
  surtido en la UMF del paciente cuando la regla de nivel lo permite; todo dentro del plazo de la receta (M8).

### 10.5 M8: el plazo de la receta (`fecha_vencimiento`)

Decidido por el usuario el 11 de diciembre (D12): **no hay recetas resurtibles**. Cada receta tiene un plazo para
surtirse y, mientras está en plazo, se puede surtir por partes (un renglón en varios surtidos, M7). Al vencer, lo que no
se surtió ya no se entrega. `detalle_receta.duracion_dias` se queda como está: dice cuántos días dura el tratamiento,
no el plazo para surtirlo.

| Columna | Tipo | Regla |
|---|---|---|
| `receta.fecha_vencimiento` | DATE NOT NULL | CHECK (`fecha_vencimiento >= fecha_expedicion::date`) |

**Por qué se guarda y no se calcula:** el plazo no sale de la fecha de expedición; lo fija quien expide y cambia de una
receta a otra. Para generarlo se usa un criterio con margen (en `margenes.csv`): lo común, 15 días naturales, el plazo
de la receta-vale del IMSS cuando falta un medicamento ([imss.gob.mx/vales](https://www.imss.gob.mx/vales)); en un
antibiótico, la duración de su tratamiento, como hacen las farmacias con esas recetas (fuente comercial, sin
confirmar en el IMSS); nunca más de 30 días.

**Reglas** (en el disparador de validación de `surtido` y en la revisión en bloque de `sql/13`):
- Ningún surtido después del vencimiento de su receta (`fecha_hora::date <= fecha_vencimiento`).
- Cambiar el vencimiento de una receta no puede dejar fuera del plazo un surtido ya hecho.
- Una prueba en `sql/31` por cada una, más la de la CHECK.

**Conteos** con la fase B completa: 38 tablas, **271 columnas** (las 270 de M7 más `fecha_vencimiento`), 50 llaves,
13 circuitos.

**Lo que toca:** `sql/06` (columna, CHECK y comentario), `sql/11` (el disparador de `surtido` y el de `receta`),
`sql/13`, las cargas `sql/21` y `sql/22`, `sql/31`, `sql/32`, el generador, el medidor, los tres diagramas y la
documentación.

**Cómo lo genera el generador:**
- En la fase B (B7, generador de hoy): pone el plazo a cada receta con el criterio de arriba (sus surtidos de hoy, de
  minutos a dos días después de la expedición, caben) y quita la receta resurtible (`P_RESURTIBLE`,
  `datos/generar_datos_inventados.py:2080-2092`): hoy son tres recetas de la misma cita, surtidas a 30 y 60 días, que
  no cabrían en el plazo. La básica se regenera en el mismo paso.
- En H2 (contenido): el crónico recibe una receta nueva en cada control, con su tratamiento de base (plan de
  aleatorización §4.9); el desabasto (C6) deja renglones surtidos en partes dentro del plazo y, si el medicamento no
  vuelve a tiempo, la receta vence con piezas sin surtir.
- Casos raros con piso: surtido el último día del plazo (100); receta que vence sin surtirse (piso por estado); un
  renglón surtido en tres partes (X13).

### 10.6 Posibles

En todos los casos de la tabla, las etapas 1 a 4 **no se regeneran ni se recargan**: se cambia el modelo, se rehace
la etapa afectada y se prueba con la chica.

| Tabla | Cambio posible | Qué se toca |
|---|---|---|
| `receta`, `detalle_receta` | Que la receta cuelgue de la nota médica y no de la cita | Solo la etapa 5 (la nota ya existe desde la 3) |
| | Columnas nuevas o distintas (dosis estructurada, vía, cantidad calculada) | Solo la etapa 5 |
| `incapacidad` | Guardar fecha de fin, ligarla a la nota, otro formato de folio, días por catálogo | Solo la etapa 7 |
| | Que la subsecuente ya no necesite una cita nueva | Etapa 2 (deja de crear citas de seguimiento) y etapa 7. **Es el único cambio que toca la etapa 2** |
| `solicitud_estudio`, `detalle_solicitud` | Otras fechas o estatus, cancelación distinta, paquetes de estudios | Solo la etapa 6 |
| | Quitar, mover o cambiar la cita de realización | Solo la etapa 6: es la única que crea esas citas |
| | Renombrar `detalle_solicitud` (por ejemplo, a «detalle de estudio») | Solo la etapa 6 y su script de carga |
| `detalle_estudio` (catálogo estudio–parámetro) | Cambios en qué parámetros lleva cada estudio | Etapa 0 (lectura del catálogo) y etapa 6 (resultados) |

## 11. Riesgos

| Riesgo | Cómo se controla |
|---|---|
| Mezclar cambios de modelo (M1, M2, M4, M5, M6, M7, M8, D1, D4, D11, D14) con la extracción por etapas | Cada cambio en su propio paso (§9); los que tocan varias etapas, en la fase B, sobre el generador de hoy |
| La extracción es grande: unas 1,500 líneas de funciones anidadas que comparten estado | Se hace etapa por etapa (fases D a I y, al final, K), nunca de golpe; tras cada una, la chica debe dar 0 |
| El contexto en disco queda desfasado de lo cargado en la base | Manifiesto con huellas (R5): una etapa no corre sobre otra que cambió |
| Citas de dos etapas en la misma tabla | Rangos de ID separados (R1) y `setval` de la secuencia al cargar cada etapa |
| La carga masiva exige todas las reglas al final de cada carga (`fn_carga_masiva_fin`) | En la fase J se le da la lista de pendientes; no se prueba con el millón antes |
| Un cambio de modelo en receta, estudios o incapacidad que sí afecte a las citas | Solo el caso marcado en §10.6; se rehace desde la etapa 2 (segundos con la chica) |

## 12. Consistencia de los datos

### 12.1 Lo que ya se garantiza y no se afloja

El plan no quita ni relaja ninguna regla. La base valida al capturar (103 rechazos en los disparadores de
`sql/11_reglas.sql`, más llaves, UNIQUE, CHECK y EXCLUDE) y revisa en bloque (127 revisiones en `sql/13`, unas 45 en
`sql/35` y, en `sql/36`, 15 violaciones y 8 casos). Con las etapas, **cada carga pasa por las validaciones al capturar y por la revisión en
bloque** (§7), y la última corre `fn_exigir_reglas` completo. Lo que ya se cumple hoy y se mantiene:

- Domicilio con código postal de su estado; cada persona se atiende solo en unidades de su estado.
- Beneficiario con el mismo domicilio y, mientras está vigente, la misma UMF que su titular, con las excepciones por
  parentesco de D5 (§12.3).
- Adscripción vigente en una UMF **del mismo municipio** que el domicilio (medido: 19,043 de 19,043).
- Laboratorio, imagenología y Atención Médica Continua en la unidad de referencia más cercana (mismo municipio y
  mismo órgano desconcentrado primero).
- Empleo solo en registros patronales del estado del trabajador y de la modalidad que corresponde.
- Receta solo con medicamentos que la farmacia de la unidad de la cita tiene en su cuadro básico.
- Los dos registros de una persona con los mismos datos personales y el mismo domicilio.

### 12.2 Huecos encontrados y cómo se cierran

Medidos en la masiva reducida (22,845 personas) o leídos en el generador.

| # | Hueco | Medición | Corrección | Etapa | Cómo se revisa |
|---|---|---|---|---|---|
| C1 | **UMF sin lógica dentro del municipio.** En los 163 municipios con varias UMF (547 unidades), la UMF y el domicilio se sortean por separado | Solo el 33 % está adscrito a la UMF más cercana a su domicilio: lo mismo que al azar | **Zonas por UMF**: cada dirección del catálogo pertenece a la UMF de su municipio con el código postal más cercano (aproximación de cercanía, porque el catálogo no tiene coordenadas). Se elige la UMF por su capacidad, como hoy, y el domicilio dentro de su zona. **Piso de direcciones por zona**: con la cercanía sola, de 620 UMF en municipios con varias, 35 se quedan sin ninguna dirección y 80 con 1 a 4 (simulado el 11 de diciembre); a esas se les pasan las direcciones más cercanas de las zonas vecinas del mismo municipio hasta un mínimo de 5. Basta con pocas: el número exterior se sortea por hogar | 1 | Ninguna UMF sin domicilios en su zona; ≥ 95 % de los adscritos vigentes en la UMF de su zona; el resto, cambios de UMF a petición |
| C2 | **Hospital al azar.** El 15 % de las urgencias va a cualquier hospital del estado; la consulta de especialidad, a cualquier hospital del estado | 26.5 % de las citas en un hospital de otro municipio que el domicilio (en parte es normal: muchos municipios no tienen hospital) | **Hospital de zona fijo por UMF** (el más cercano, como ya se hace con laboratorio y urgencias). El desvío va al siguiente más cercano, no a cualquiera. Alta especialidad (UMAE) solo para los diagnósticos que la requieren | 2 | ≥ 85 % de urgencias y especialidad en el hospital de zona de su UMF |
| C3 | ~~Empleo lejos de casa~~ **Quitado** (11 de diciembre) | El municipio de un registro patronal es el de la subdelegación del IMSS que lo lleva, no el del centro de trabajo; y solo hay registros vigentes de la 10 en 119 municipios (35 % de las UMF están en uno de ellos) | No se puede medir ni cumplir con los catálogos que se conservan. Se mantiene lo de hoy: registro patronal del estado del trabajador | — | — |
| C4 | **El cuadro básico de cada unidad solo existe en memoria** (`datos/generar_datos_inventados.py:750`): se sortea y la base no puede comprobarlo | — | Se resuelve con C8: el cuadro de cada farmacia es la lista de su nivel, que llega a la base como vista de apoyo (`regla_medicamentos_nivel`) | 0 y 5 | En `fn_revisar_clinica`: ningún renglón surtido con un medicamento fuera del nivel de la farmacia |
| C5 | **Relleno incoherente en recetas.** Si un diagnóstico no tiene medicamentos, se receta cualquier medicamento oral de la farmacia (línea 1982) | — | Se quita: sin medicamentos para su diagnóstico, la cita no lleva receta (plan_aleatorizacion §4.9) | 5 | Todo medicamento recetado tiene regla para el diagnóstico de su cita o es tratamiento de base o coadyuvante |
| C6 | **Desabasto al azar.** El surtido parcial se sortea renglón por renglón (10 %) | — | **Desabasto por unidad, medicamento y periodo**: si a una UMF le falta metformina en marzo, todas sus recetas de metformina de marzo salen sin surtir o incompletas | 5 | El medidor agrupa los renglones sin surtir por unidad, medicamento y semanas |
| C7 | **Domicilio igual para todos los beneficiarios.** `sql/36` exige el domicilio del titular a todo registro de beneficiario, de cualquier parentesco y aun con baja. Con divorcios (B2) y tres generaciones (B13), el exesposo o el hijo que formó su familia tendrían que seguir viviendo con el titular, y ningún hijo podría vivir fuera por estudiar | — | **Domicilio por parentesco** (D5, §12.3) | 1 | Cuatro revisiones de `sql/36` (§12.3) |
| C8 | **Medicamentos fuera de su nivel.** El cuadro básico de cada unidad se sortea, no sale del nivel de atención | 28 % de los renglones de receta en primer nivel son de medicamentos oficialmente de segundo o tercer nivel | Cuadro básico por nivel (`medicamentos_nivel.csv`, primero de los 187 de hoy y luego del catálogo ampliado) y la regla de nivel de la farmacia que surte (§10.4) | 5 | En `fn_revisar_clinica`, con la vista de apoyo de las reglas |

### 12.3 Decisión D5: domicilio por parentesco

Decidida por el usuario el 10 de diciembre. `derechohabiente` guarda **un solo domicilio, el actual**, así que las
reglas se aplican a los beneficiarios **vigentes**. Quien ya se dio de baja puede vivir donde sea dentro de su estado.

| Parentesco | ¿Puede vivir en otro domicilio que el titular? | Por qué | Cuota con domicilio propio | Piso (millón) |
|---|---|---|---|---|
| PADR, MADR | **No** | Deben vivir en el hogar del asegurado y depender económicamente de él (LSS art. 84) | 0 % | — |
| CONC | **No** | En el alta por concubinato no aplica un domicilio distinto al del asegurado o pensionado | 0 % | — |
| CONY | Sí | En el registro de esposa(o) se pide comprobante si el domicilio es distinto | ~5 % | 2,000 |
| UCIV | Sí, como CONY | Es una unión registrada con documento, como el matrimonio. Lo decidí por analogía; se cambia si se prefiere tratarla como concubinato | ~5 % | 200 |
| HIJO | Sí | Hijos de padres separados que viven con el otro padre | ~5 % | 1,000 |
| HEST | Sí | Estudian en otra ciudad | ~15 % | 3,000 |
| HINC | Sí, poco | Viven con quien los cuida | ~3 % | 100 |

**Cómo lo genera la etapa 1:**
- Por omisión, todo el hogar comparte domicilio, UMF, consultorio y turno, y se muda junto.
- Quien tiene domicilio propio vive en **su mismo estado**: el 60 % en el mismo municipio y el 40 % en otro. Se adscribe
  a la UMF de la zona de **su** domicilio (C1) y no se muda cuando se muda el hogar.
- El estudiante con domicilio propio que además tiene Seguro Facultativo (B14) vive en el municipio de su escuela.
- Al darse de baja como beneficiario, la persona conserva el domicilio que tenga: el exesposo de un divorcio (B2) se va
  a otro domicilio; el hijo que formó su familia (B13) vive con ella.
- Los dos registros de una persona llevan el mismo domicilio, como ya exige la base.
- Un padre o una madre beneficiario no tiene afiliación propia vigente: si tiene empleo o pensión, se da de baja como
  beneficiario.

**Fuera de alcance: domicilio en otro estado.** Cada estado se genera en un proceso aparte, con la agenda de sus
médicos. Un beneficiario en otro estado se atendería en unidades que agenda otro proceso, y podría chocar con citas a la
misma hora. Además, la base ya rechaza una cita en una unidad de otro estado que el domicilio.

**Validaciones** (`sql/36`; reemplazan a las dos que hoy revisan domicilio y UMF de los beneficiarios):

| # | Debe dar 0 |
|---|---|
| D5.1 | Padre, madre o concubina(rio) vigente con otro domicilio que su titular (calle, número exterior e interior, colonia, código postal, municipio y estado) |
| D5.2 | Beneficiario vigente con domicilio en otro estado que su titular |
| D5.3 | Beneficiario vigente que vive con su titular y está adscrito a otra UMF |
| D5.4 | Padre o madre beneficiario vigente con afiliación propia vigente (no depende económicamente del asegurado) |

Y un conteo de casos (debe dar más de 0): beneficiarios vigentes con domicilio propio, por parentesco.

### 12.4 Dónde quedan las revisiones nuevas

Son unas diez revisiones de consistencia, no una batería de pruebas:
- **`sql/36`**: C1 y C2; D5.1 a D5.4, que sustituyen a las dos revisiones de domicilio y UMF de los beneficiarios
  que ya están ahí.
- **`sql/13`**: el cuadro básico por nivel (C4 y C8), en `fn_revisar_clinica`, y las reglas del surtido (M7 y M8): farmacia permitida, suma no mayor que lo recetado, horario y plazo.
- **`etapas.py`, en Python**: C5, porque necesita el tratamiento de base de cada paciente, que solo vive en el contexto
  del generador.
- **El medidor**: C6 (desabasto agrupado), que es un reparto y no una violación.

Cada regla nueva de la base (D1, M2, M7, M8, D11, D4) lleva además una prueba en `sql/31`, como las demás reglas del proyecto.

## 13. Casos extremos fijos

Las cuotas y los pisos hacen que los casos raros aparezcan **en proporción** (§4 del plan de aleatorización). Con 500
derechohabientes, la prueba chica, casi ningún caso raro alcanza a salir. Por eso, además, hay **casos extremos fijos**:
personas e historias escritas de antemano que **siempre** se generan, en todas las cargas (chica, mediana, básica y
millón), con los mismos datos.

**Cómo funcionan:**
- Viven en un solo archivo, `datos/escenarios.py`: cada caso dice qué se fuerza (parentescos, edades, modalidades,
  citas, colores de triage, estudios…). Lo demás (nombres, domicilio dentro de su zona, horarios) lo sortea el
  generador con sus reglas de siempre.
- Se generan en el estado con más población, antes que la población al azar, con su propia semilla. Así no mueven ni un
  dato del resto.
- Cada etapa genera **su parte** de cada caso: la 1, la familia; la 2, sus citas; la 5, sus recetas…
- **Pasan por todas las reglas**, como cualquier otro dato. Si la base rechaza un caso extremo, el caso está mal
  escrito o la regla está mal. Encontrar eso es justamente su propósito.
- Cada caso entra en el **paso de contenido** que lo hace posible (§9), no en las extracciones, que reproducen la
  lógica de hoy. Desde ese paso, la revisión de la etapa (§7) confirma que están todos: «casos extremos: 6 de 6».

### 13.1 Familia (etapa 1)

| # | Caso | Qué lo hace extremo |
|---|---|---|
| X1 | **Lo tiene todo, titular hombre.** Asegurado de 52 años (modalidad 10) con esposa (CONY), **10 hijos vigentes** (4 HIJO, entre ellos gemelos; 4 HEST, uno estudiando en otra ciudad del estado; 1 HINC de 28 años; 1 de una unión anterior, con otro segundo apellido), **padre y madre** viviendo con él y sin afiliación propia. Antes tuvo una concubina, dada de baja | Celda máxima de la matriz (CONY × 10 × ambos); las cuatro clases de parentesco a la vez; dos parejas en su historia |
| X2 | **Lo tiene todo, titular mujer.** Asegurada con esposo (CONY), 10 hijos (HIJO, HEST, HINC), padre y madre. El esposo también es asegurado y los hijos están solo con ella (D1) | Lo mismo desde el otro sexo; ambos esposos asegurados |
| X3 | **Pensionado con todo lo que cabe a su edad.** Pensionado (PE) de 68 años con concubina, hijo HINC de 42 años y madre de 92; su padre falleció (baja por defunción) | Extremos de edad en el mismo hogar; padre fallecido y madre vigente |
| X4 | **Unión civil del mismo sexo con familia.** Titular mujer, pareja mujer (UCIV), un HIJO, un HEST, padre y madre | Pareja del mismo sexo con la familia completa |
| X5 | **Tres generaciones.** Abuela asegurada con sus padres (bisabuelos de más de 85) como beneficiarios; su hijo fue HEST, se dio de baja a los 25, ahora es asegurado y tiene esposa y 3 hijos | Una persona con dos registros; cuatro generaciones en la base |
| X6 | **Recién nacido** (D6). Madre asegurada: control prenatal (5 o más consultas), parto en el hospital (planeado en E2, materializado en G1), incapacidad por maternidad (la de hoy, de 84 días: el enlace es H10, fuera del parche), bebé registrado como HIJO a los pocos días, control del niño sano | La cadena completa del embarazo; la edad mínima |
| X7 | **Titular que fallece con familia completa.** Todos sus beneficiarios con baja el día de la defunción; la viuda se pensiona (PE) y vuelve a registrar a los hijos menores al día siguiente | Cambio de titular sin traslape (D1) |

### 13.2 Afiliación y adscripción (etapa 1)

| # | Caso | Qué lo hace extremo |
|---|---|---|
| X8 | **Trayectoria máxima**: estudiante (32), empleos con rotación (10), campo (13), independiente (10), continuación voluntaria (40), regreso a un empleo y pensión (PE). 15 o más afiliaciones | Todas las transiciones de modalidad que permiten las reglas |
| X9 | **Cuatro UMF en su vida**: tres mudanzas, una a otro municipio, y un cambio de turno | Máximo de adscripciones |
| X10 | **Datos personales en el límite**: un solo apellido, nombre compuesto con Ñ y diéresis, nacido el 29 de febrero, sin grupo sanguíneo, sin teléfono ni correo, y un homónimo exacto con otra CURP | Columnas opcionales vacías y casos difíciles de CURP |

### 13.3 Atención, hospital, receta, estudios e incapacidad (etapas 2 a 7)

| # | Caso | Etapa | Qué lo hace extremo |
|---|---|---|---|
| X11 | **El paciente que lo tiene todo.** Asegurado de 58 años con 5 crónicos (diabetes, hipertensión, dislipidemia, enfermedad renal y cardiopatía isquémica). En el año: controles mensuales, interconsulta de especialidad, una urgencia de **cada color**, Atención Médica Continua en fin de semana, una cancelada, un no asistió, una programada a futuro y una en atención al corte | 2 | Todos los estatus y tipos de cita en una persona |
| X12 | (**Fuera de este parche**, §0.) Del mismo paciente: hospitalización larga con **3 o más camas** y los **3 roles de médico**, y reingreso antes de 30 días | 4 | Máximo de camas y médicos |
| X13 | Del mismo paciente: receta de **8 medicamentos** con un renglón surtido en tres partes por desabasto, dentro del plazo, y otra receta que **vence con piezas sin surtir** | 5 | Tope de la pirámide (§4.9) y bordes del plazo (M8) |
| X14 | (**Pospuesto** con el módulo de estudios, §3.1.) Del mismo paciente: **dos solicitudes en una cita**, una de 12 estudios con todos los estados (pendiente, realizado sin liberar, liberado sin entregar, entregado) y otra cancelada | 6 | Máximo de estudios y todos sus estados |
| X15 | (**Fuera de este parche**, §0.) Del mismo paciente: incapacidad por enfermedad general con subsecuentes | 7 | Incapacidad junto a todo lo anterior |
| X16 | **Urgencia extrema**: rojo, Glasgow 3, choque y reanimación, observación de más de 24 horas, hospitalización y defunción en el hospital | 2–4 | Gravedad máxima hasta el final |
| X17 | **Defunción en urgencias**; aparte, una urgencia azul con triage sin Glasgow y otra con el triage en curso al corte | 2–3 | Destino `defuncion`; triage incompleto |
| X18 | (**Fuera de este parche**, §0.) **Serie de incapacidad máxima**: accidente de trabajo, inicial, 10 subsecuentes seguidas, alta y recaída meses después | 2 y 7 | La serie más larga que cabe en la ventana clínica |
| X19 | **Signos vitales en la frontera**: obesidad mórbida (más de 250 kg, hasta el tope de 300 de `sql/36`), cetoacidosis (glucosa cerca del tope de 800 de `sql/36`), desaturación (menos de 70) e hipotermia (menos de 35, **solo en urgencias**: fuera de urgencias `sql/36` exige de 35 a 41) | 3 | Bordes de las reglas |
| X20 | (**Fuera de este parche**, §0.) **Personal en el límite**: médico residente en turno nocturno, laboratorista nocturno y un empleado que también es derechohabiente | 0 | Combinaciones de puesto, contrato y turno que hoy no existen |

**Aceptación:** en la prueba chica de cada etapa están **todos** sus casos extremos, cargados y sin violaciones.

Son unas 70 personas fijas que se **suman** a los derechohabientes pedidos. En la chica (500) pesan mucho, pero la
chica solo prueba reglas; en la mediana (20,000) son el 0.35 % y no mueven la distribución. El estudio de 12
estudios (X14) y la serie de incapacidad (X18) se reescriben si cambia el modelo de estudios o de incapacidad (§10).

## 14. Segunda revisión del plan: errores y huecos (10 de diciembre)

Revisión del plan contra los datos de la masiva reducida (22,845 registros, 20,000 personas), el generador y los
catálogos, con el foco del §0. Dos de los hallazgos son errores de este mismo plan.

### 14.1 Errores del plan, corregidos

| # | Error | Corrección |
|---|---|---|
| P1 | **Las cuotas de hogar se contradecían.** El 33.5 % sin pareja y el 18 % sin hijos obligan a que al menos el 15.5 % sean titulares sin pareja **con** hijos, pero el plan decía «monoparental ~10 %» | Se distingue: «titular con hijos y sin pareja registrada» ~23 %, que incluye a las parejas donde los dos cotizan y no se registran entre sí (B15); de ellos, monoparentales de verdad ~10 % (plan de aleatorización §4.1) |
| P2 | **Medición equivocada de homónimos.** El §4.15 decía «2,870 homónimos con distinta CURP»: eran casi todos la misma persona con sus dos registros | Homónimos reales: 43 nombres completos que comparten 86 personas (0.4 %). Corregido |
| P3 | **El medidor usa otra fecha de corte.** `medir_distribucion.py` cuenta vigentes al 10 de diciembre; los datos se cortan el 2 de diciembre (`HOY`) | Corregido en el medidor, que además se salta los CSV de estudios (pospuestos) y ya no depende de `tipo_registro` (M4) ni de `receta_folio` (M1) |

### 14.2 Huecos nuevos en el foco

| # | Hueco | Medición | Qué se hace | Etapa |
|---|---|---|---|---|
| G1 | **Pirámide de edades sin criterio de aceptación.** Las cuotas de hogar, de modalidades y D6 la mueven, y nada la revisa | Hoy: 0–19 años, 19 % de las personas (Censo 2020: 0–14 años, 25 %); 60 y más, 20 % (Censo: 12 %); 90 y más, 2 % (≈ 5 veces lo nacional). Hay pocos niños y demasiados muy mayores | Criterio contra el Censo 2020, ajustado a derechohabientes (que tienen más adultos mayores por los pensionados): 0–14 años entre 20 y 25 %; 60 y más entre 12 y 18 %; 90 y más, 0.6 % o menos. Va a `margenes.csv` y al medidor | 1 |
| G2 | **¿De dónde salen los estudiantes?** La 32 sube de 7 % a 30 % de los asegurados (D2, ajustada por D10) | Hoy hay 741 estudiantes vigentes y **ninguno** es beneficiario: son titulares sueltos de 16 a 25 años, sin familia en la base | **Decisión D10** (§14.3). Si salen de las familias (HEST con Seguro Facultativo), las personas con dos registros, y con dos expedientes, pasan de 2,845 a unas 4,800 de 20,000 |
| G3 | **Trabajadoras del hogar y personas independientes dentro de la 10.** D2 las cuenta aparte (0.24 % y 1.99 %) | Los catálogos que se conservan no tienen esos puestos (solo «Trabajador independiente», que es de la 44) ni registros patronales de personas físicas que las emplean | **Decidido el 11 de diciembre: no se distinguen.** La clave 10 lleva 61.3029 % completo, con los puestos que ya tiene el catálogo | 1 |
| G4 | **Modalidad 17 con consulta del IMSS.** Es reversión de cuotas porque el patrón da el servicio médico con sus propios medios; hoy sus trabajadores tienen citas en las UMF como cualquiera (`servicio_medico = true`) | 0.17 % de las afiliaciones vigentes | **Decisión D11** (§14.3) |
| G5 | **Piso real de fechas al quitar topes.** Con D6 hay personas nacidas desde 1921, y sin el tope de 1980 sus afiliaciones podrían caer antes de que existiera el IMSS | — | Ninguna afiliación antes del 19 de enero de 1943. Es un límite real, no un tope artificial: se sortea desde ahí, sin apilar | 1 |
| G6 | **Medicamentos para menores de 1 año.** La edad mínima de cada medicamento está en años; 147 de 191 reglas la tienen en 0 o vacía, así que un recién nacido (D6) podría recibir cualquiera | — | Edad mínima en meses para lo pediátrico en `datos/reglas/medicamentos.csv`; los recién nacidos solo reciben lo que la tenga | 5 |
| G7 | **Elegibilidad de incapacidad por modalidad** (por arrastre, prioridad baja). El generador da riesgo de trabajo solo al régimen obligatorio, pero la 36 y la 42 sí cubren riesgos de trabajo; y da incapacidad por enfermedad a la 36, que solo tiene servicio médico en especie | — | Tabla explícita de qué cubre cada modalidad en las reglas del generador, junto con D4 | 7 |

Medido y **sin problema**: domicilios (solo 2 de 8,060 los comparten familias sin vínculo, ambos «S/N»); teléfonos y
correos compartidos (11 y 2, entre familiares); 1,472 de las 1,476 unidades tienen una farmacia en `area_unidad` (las 4
sin farmacia no expiden recetas);
los signos vitales y 14 diagnósticos perinatales ya cubren la edad 0 (D6).

### 14.3 Decisiones nuevas

| # | Decisión | Opciones | Recomendación |
|---|---|---|---|
| D9 | **Catálogo de farmacias** | — | **Decidida el 11 de diciembre: entidad `farmacia`** con nombre y ligada a `area_unidad`, desde `farmacia.csv` (§10.3). La farmacia que surte va en `surtido` (M7). Sin vistas |
| D10 | **Cuántos estudiantes y de dónde salen** | — | **Decidida el 11 de diciembre:** la 32 baja de 33.4795 % a **30 %** de los asegurados (los 3.4795 puntos se reparten en proporción entre las demás, salvo la 10 ordinaria; plan de aleatorización §4.3). De ellos, ~70 % hijos de familias (dos registros y dos expedientes) y ~30 % sueltos |
| D11 | **Modalidad 17** (reversión de cuotas) | — | **Decidida el 11 de diciembre: opción A.** Sin servicio médico del IMSS, como la 40; sus beneficiarios tampoco tienen citas. La condición «distinto de 40» está escrita a mano en varios lugares, y todos pasan a «ni 40 ni 17»: la función de derecho a servicio (`sql/11_reglas.sql`, líneas 38 y 43, y su comentario en 33–35); la vista que ya existe en `sql/12_vistas.sql:37` (y su comentario en 29–31); tres revisiones de `sql/13` (líneas 227, 334 y 341; la 272 es la del facultativo exclusivo y **no** cambia: error del plan, corregido el 11 de diciembre); `sql/36:162`; y la consulta de ejemplo `sql/32:268`. La regla del Seguro Facultativo exclusivo (`sql/11_reglas.sql:430-433`, que solo admite la 32 junto con la 40) no cambia. En los catálogos, `servicio_medico` de la 17 se cambia con una regla con nombre del depurador (`modalidad_sin_servicio`, que lee `datos/fuentes/complementos/modalidad_sin_servicio.csv` y deja su renglón en la bitácora), no a mano en `datos/catalogos/reglas/modalidad.csv` ni en la fuente: `modulo_1/complementos/modalidad.csv` está dentro de `Parte-2.zip`, que no se edita. En `datos/depurar_catalogos.py`, la exclusión del facultativo (líneas 876 y 1507) deja de depender de `servicio_medico`: usa «toda modalidad menos la 40», que es lo que dice la regla de `sql/11`. También cambia la comprobación del generador que hoy exige que solo la 40 no tenga servicio (`datos/generar_datos_inventados.py:496`). Paso B3 |
| D12 | **Receta resurtible** | Una receta con varios surtidos, o tres recetas iguales (como hoy) | **Decidida el 11 de diciembre: ni una ni otra.** No hay recetas resurtibles: cada receta tiene un plazo (`fecha_vencimiento`, M8) y se puede surtir por partes mientras esté en plazo. Se quitan las tres recetas iguales de hoy |
| D13 | **Cuota de hijos según la edad del titular** | Una cuota para todos, o por edad | **Decidida el 11 de diciembre: por edad** (plan de aleatorización §4.1). El 18 % sin hijos es de los titulares de 25 a 54 años; los pensionados y los más jóvenes casi no tienen hijos vigentes. Con una sola cuota, los pensionados (18 % de esos hogares) obligaban a que casi todo trabajador de 18 a 64 años tuviera un hijo vigente, y la población de 0 a 14 años quedaba entre 25 y 36 %. Los ascendientes también van por edad, para que los pensionados con padres no rebasen el límite de 90 y más |
| D14 | **Vías de administración que la base no admite** | Ampliar la CHECK o dejar fuera esas claves | **Decidida el 11 de diciembre: se amplía junto con el catálogo de medicamentos** (paso H3, §10.2) |

### 14.4 Dos aclaraciones

**¿Las entidades `farmacia` y `surtido` responden «qué farmacia ha surtido más medicamentos»?** Sí, y más simple:
basta `surtido` con `farmacia` y `detalle_receta`. M6 no la afecta. Se agrupa por `farmacia_id` y no por nombre,
porque hay un nombre repetido. «Más medicamentos» puede leerse de varias maneras, y la consulta las da todas:

```sql
SELECT f.farmacia_id, f.nombre,
       sum(s.cantidad)                     AS piezas_surtidas,
       count(*)                            AS surtidos,
       count(DISTINCT s.detalle_receta_id) AS renglones_surtidos,
       count(DISTINCT d.medicamento_id)    AS medicamentos_distintos
  FROM surtido s
  JOIN farmacia f       ON f.farmacia_id = s.farmacia_id
  JOIN detalle_receta d ON d.detalle_receta_id = s.detalle_receta_id
 GROUP BY f.farmacia_id, f.nombre
 ORDER BY piezas_surtidas DESC
 LIMIT 1;
```

Con `surtido` también se responde «qué se entregó, cuándo y dónde» de cualquier receta, que antes no se podía. Esta
consulta entra en `sql/32` (consultas de ejemplo) y es parte de la prueba del paso B6.

**¿Qué significa «sin consulta» en la modalidad 17?** La 17 es la reversión de cuotas: un patrón que tiene sus propios
servicios médicos atiende a sus trabajadores, y el IMSS le devuelve una parte de las cuotas en proporción a los servicios
que da (LSS art. 89; conviene confirmar la fracción en el texto vigente del IMSS). Por eso esos trabajadores no deberían
tener, en la base, las consultas que da su empresa. Había dos maneras de modelarlo:
- **A**: la 17 sin servicio médico, como la 40. Hay que cambiar la condición escrita a mano en los lugares que lista
  D11 (§14.3); sus beneficiarios tampoco tienen citas, porque su derecho sale del titular.
- **B**: sin consulta de medicina familiar, pero con urgencias, especialidad y hospital en el IMSS. Es más fiel a un
  convenio típico, pero obliga a separar esos casos en el generador y en la regla, para unas 200 personas en el millón.

Decidida: **A** (11 de diciembre).

## 15. Revisión completa del 11 de diciembre

Se revisaron los dos planes de punta a punta contra las decisiones finales y contra el repositorio; la revisión la hizo
una lectura independiente y se comprobaron los puntos graves antes de corregir. Lo que cambió:

| Tema | Qué estaba mal | Cómo quedó |
|---|---|---|
| **Orden** | Los cambios de modelo estaban repartidos (pasos 0, 0b, 0c, 1a, 7a, 7a2…), no había paso 8 y los pasos de la fase B no tenían con qué probarse | Ruta única en fases A–K (§9). Arnés mínimo (A3) antes de los cambios de modelo, que van todos juntos en la fase B |
| **Contenido del foco sin paso** | Citas, triage, notas y signos solo se extraían | Pasos de contenido E2 y F2 |
| **Casos extremos** | Se exigían en las extracciones, que no pueden producirlos | Cada caso entra en su paso de contenido |
| **Recetas** | El catálogo ampliado (M5) entraba antes de quitar el relleno «cualquier oral de la farmacia», que habría recetado claves sin reglas | H2 (contenido y sin relleno, con los 187 de hoy) antes que H3 (M5) |
| **M5 y la UNIQUE** | Una fila por clave chocaba con la UNIQUE (nombre, presentación) en unas 460 claves | Una fila por clave sin envase (unas 1,872); `sql/33` cubre solo los medicamentos con regla |
| **Farmacia** | No se decía en qué farmacia se surte una receta con medicamentos de segundo nivel | Regla por nivel: con nivel 2, solo en la unidad que lo recetó. Después, el mismo día, el usuario pidió la tabla `surtido` (M7, §10.4): la farmacia y la regla pasan a cada surtido |
| **Reglas como vistas** | El plan decía que el nivel «no entra a la base», pero `datos/reglas.py` convierte todo `datos/reglas/*.csv` en vistas de apoyo | El nivel se revisa en `fn_revisar_clinica` con su vista de apoyo; `margenes.csv` sale de `datos/reglas` a esta carpeta |
| **Revisiones** | La revisión de cada etapa omitía `fn_revisar_clinica`, `sql/35` y `sql/36`; `sql/30` falla con tablas vacías | §7 y §3.1 corregidos |
| **D11** | Faltaban varios lugares con «distinto de 40» escrito a mano, y se afirmaba que la regla «la cumple sola» | Lista completa en §14.3 |
| **Signos vitales** | Los casos frontera pedían valores que `sql/36` rechaza | Topes de `sql/36`: peso hasta 300, glucosa hasta 800, hipotermia solo en urgencias |
| **Imposibles** | «Cambio de estado» y «UMF lejana» como casos raros | Quitados |
| **Pirámide de recetas** | Dos definiciones distintas de quién llega a 6 o más medicamentos | Una sola: multimórbido (3 o más crónicos) o alta grave de urgencias con crónicos |
| **Cifras y referencias** | SSFAM 0.56 %, 17 al 0.0142 %, 186 pruebas, 19 sin clave, B1–B19, secciones y pasos que ya no existían | Corregidas: 0.7938 %, 0.0201 %, 191, 17, B1–B20 |
| **Códigos repetidos** | E1–E7 significaban una cosa aquí y otra en el plan de aleatorización | Las reglas de estabilidad de este documento ahora son R1–R7 |
| **Lo olvidado en los cambios de modelo** | Diagramas (tres lugares, y `construir.py` compara uno con la base), pruebas de `sql/31`, `revisar.py`, la básica versionada, `.gitignore` | En la regla de cambios de modelo de §9 |

## 16. Tercera revisión y decisiones del 11 de diciembre

Se buscaron huecos en el plan ya corregido, comprobando cada uno contra el código, los catálogos o con un cálculo.

### 16.1 Huecos encontrados y cómo se cerraron

| # | Hueco | Cómo se comprobó | Cómo quedó |
|---|---|---|---|
| Q1 | **Rehacer una etapa no podía borrar filas**: la base nunca deja borrar un expediente ni una nota médica (NOM-004), tampoco en modo carga | `sql/11_reglas.sql:607` y `:623` | R6: rehacer recrea la base de pruebas y recarga las etapas que no dependen de la rehecha (§4, §7) |
| Q2 | **R5 contradecía a H3 y K1**: los catálogos son de la etapa 0, así que ampliarlos obligaba a regenerar todo | Lectura del plan | R5 por tabla: cada etapa declara qué tablas lee (§4) |
| Q3 | **La cuota de hijos no dependía de la edad del titular**: con los pensionados dentro, casi todo trabajador de 18 a 64 años debía tener un hijo vigente, y la población de 0 a 14 años quedaba entre 25 y 36 % | Balance de población con las cuotas del plan | **D13**: hijos y ascendientes por edad del titular; script de balance en C1 (plan de aleatorización §4.1) |
| Q4 | **Zonas por UMF vacías**: 35 de 620 UMF sin ninguna dirección y 80 con 1 a 4 | Simulación con el catálogo de direcciones | Piso de 5 direcciones por zona (C1, §12.2) |
| Q5 | **La vía de administración no se deduce en los inyectables** (850 de 856) y unas 71 claves tienen vías que la base no admite | Conteo sobre el zip | **D14**: se amplía la CHECK en H3, con una tabla de vía por sustancia (§10.2) |
| Q6 | **C3 (empleo cerca de casa) no se podía medir**: el municipio del registro es el de la subdelegación, y solo 119 municipios tienen registros vigentes de la 10 | Conteo sobre los catálogos | Quitado (§12.2) |
| Q7 | **Notas y recetas podían contradecirse**: las notas indican medicamentos y se hacen antes que las recetas | `datos/plantilla.py:158`, `:173` y `:190` | Si la cita lleva receta se decide en la etapa 2 (R4, E1, F2, H1) |
| Q8 | **El surtido no tenía plazo**, aunque el plan pedía «surtido el último día posible» | Lectura del plan | **M8** (`fecha_vencimiento`, §10.5), a raíz de D12 |
| Q9 | **Pruebas que podían pasar en vacío**: con 500 personas casi nunca sale un titular de la 17 ni un cambio de titular el mismo día | Cuotas de hoy | Casos mínimos forzados en A3; B3 y D2 exigen que estén |
| Q10 | **Modalidades chicas en pocos estados**: la 13 (campo, 3.3311 %) tiene 6 registros vigentes en 6 estados; la 36, 5 en 3; la 14, 30 y 42, 4 en 4; la 17, 5 en 5; la 43 y la 44, 3 en 3; la 35, 4 en 3 | Conteo sobre `registro_patronal.csv` | Se acepta, porque los catálogos se conservan; anotado en el plan de aleatorización §4.3 |
| Q11 | Detalles: destinos de urgencias que sumaban 97.75 %; faltaban en `margenes.csv` el margen de pensionados y los de hogar sin pareja; el número de área fijo en `farmacia.csv`; «UMF de adscripción» sin fecha; nivel de la consulta de medicina familiar en hospitales; pasos de X6 y X16 en hospital e incapacidad; la mediana sin cargar para revisar C1 y C2 | Lectura del plan y de `margenes.csv` | Corregidos en `margenes.csv`, §8, §9 (G1, I1), §10.2, §10.3 y §10.4 |

### 16.2 Decisiones del usuario

| # | Decisión |
|---|---|
| G3 | No se distinguen trabajadoras del hogar ni independientes dentro de la 10, que lleva 61.3029 % |
| D12 | No hay recetas resurtibles. Cada receta tiene un plazo para surtirse y se surte por partes mientras esté en plazo; se agrega `receta.fecha_vencimiento` (M8, paso B7). `detalle_receta.duracion_dias` se queda |
| D13 | Cuota de hijos según la edad del titular |
| D14 | Las vías de administración se amplían junto con el catálogo de medicamentos (paso H3) |

Solo queda pendiente M3 (fase K). Con la fase B completa, el modelo queda en 38 tablas, 271 columnas, 50 llaves y 13
circuitos.

## 17. Ruta corta (11 de diciembre, 02:00): unas 3 horas, resultados antes que pruebas

El usuario tiene unas 3 horas y pidió resultados, no pruebas. Mientras dure esta ruta, **manda sobre §9**:

- **Fase B:** se termina B1 (`receta_id`) y se detiene. B2–B7 (M6, D11, M4, M2, M7, M8) quedan para después.
- **Generador:** no se parte en etapas. El contenido del plan de aleatorización entra directo en `datos/generar_datos_inventados.py`, en este orden:
  1. hogares: §4.1, con D13 y los ajustes del balance (9 y 10 hijos al 0.4 %, 3 hijos al 14.7 %), D1 y los casos X1 y X2;
  2. afiliación: §4.3, con D10 y G3;
  3. derechohabiente: §4.2, H1 y H3, sin topes;
  4. recetas: §4.9, sin resurtibles y sin relleno;
  5. citas: §4.5.
- **Fuera de esta ruta:** D5, zonas por UMF, cambios de modelo, pruebas nuevas en `sql/31`, diagramas y documentación.
- **Comprobación:** solo cargar la chica (500), alrededor de un minuto, antes de cada commit. Al final, la mediana (20,000) se carga una vez y se mide contra `margenes.csv` en `resultados.md`.
- **Cifras pendientes:** los números fijos de `sql/31`, `sql/33` y `sql/36` que dependen de los datos.

## 18. Módulo de estudios: M3 decidido (11 de diciembre)

**Esta sección manda sobre la fase K y sobre §3.1.** El usuario decidió el diseño, y los datos salen de `Desarrollo/Estudios.zip`.

### 18.1 Modelo

Fuente: diagrama del usuario «Laboratorio y gabinete (propuesta)». `cie9mc` aparece en el diagrama, pero el usuario lo excluyó. `preparacion` es de `estudio`, por decisión del usuario. En gabinete sale del zip; en laboratorio se inventa coherente (ayuno, primera orina de la mañana, sin preparación especial…).


| Tabla | Columnas | Cambio |
|---|---|---|
| `estudio` (supertipo) | `estudio_id` PK, `clave` VARCHAR(12) NN UQ, `nombre` VARCHAR(160) NN UQ, `nivel_atencion_minimo` SMALLINT NN CHECK 1–3, `preparacion` TEXT NN | Se agregan `clave` y `nivel_atencion_minimo`; **sale `tipo`**; `preparacion` se queda aquí porque aplica a los dos tipos |
| `estudio_laboratorio` | `estudio_id` PK y FK a `estudio`, `grupo` VARCHAR(60) NN, `muestra` VARCHAR(40) NN | Tabla nueva |
| `estudio_gabinete` | `estudio_id` PK y FK a `estudio`, `modalidad` VARCHAR(40) NN, `medio_contraste` BOOLEAN NN | Tabla nueva |
| `detalle_estudio` | Igual, pero su FK apunta a `estudio_laboratorio` | Solo el laboratorio lleva parámetros |
| `solicitud_estudio` | `solicitud_estudio_id` SERIAL PK; `folio` pasa a NN UQ | Llave sustituta (el resto de M1) |
| `detalle_solicitud` | `solicitud_estudio_id` FK en lugar de `solicitud_estudio_folio`; UQ (`solicitud_estudio_id`, `estudio_id`) | Sigue apuntando a `estudio`, porque una orden mezcla los dos tipos |

**Columnas del zip que no entran:**

- `cie9mc` y su descripción (decisión del usuario);
- `region` y `area`, porque el área sale de la cita;
- `procesamiento`, porque depende de la unidad;
- `grupo` en número, porque sale de la clave;
- contratos y `fuente`, que son política o metadato.

**Conteo esperado:** 40 tablas, 279 columnas, 52 llaves y 13 circuitos (2 tablas y 2 aristas nuevas). Hay que comprobarlo con `revisar.py`.

### 18.2 Reglas que pasan a disparadores, porque sale el discriminador

Sin `tipo`, la estructura ya no garantiza la exclusividad.

- **Exclusividad:** un estudio no puede estar en los dos subtipos. Lo cuida un disparador en cada subtipo.
- **Totalidad:** todo estudio está en uno de los dos subtipos. Lo cuida un `CONSTRAINT TRIGGER ... DEFERRABLE INITIALLY DEFERRED` sobre los tres. En carga masiva la revisión va en bloque, con `fn_exigir_reglas`.
- **Lo que hoy lee `estudio.tipo`** se cambia por `EXISTS` sobre el subtipo:
  - `fn_detalle_solicitud_validar`, que permite `interpretacion` y `archivo` solo en gabinete;
  - `fn_resultado_validar`;
  - `sql/12_vistas.sql` y `sql/13_revision.sql`;
  - `sql/31` (la prueba de la línea ~884 se rehace sobre los subtipos);
  - el generador.
- **Nivel de atención (H10):** al realizarse, la unidad del área de la cita de realización debe tener `tipo_unidad_medica.nivel_atencion >= estudio.nivel_atencion_minimo`. Va en `fn_detalle_solicitud_validar`. Fundamento: el primer nivel no hace tomografía ni resonancia (CBYC por nivel, `nivel_atencion.csv`).

### 18.3 Catálogo (opción A: los 631 oficiales)

- **Identificadores fijos, para que los agentes trabajen en paralelo:**
  - 469 de laboratorio, ordenados por clave: `estudio_id` del 1 al 469;
  - 162 de gabinete, ordenados por clave: del 470 al 631.
- **Fuente:** los tres CSV del zip van a `datos/fuentes/estudios/`. `depurar_catalogos.py` escribe en `datos/catalogos/laboratorio/`:
  - `estudio.csv`, `estudio_laboratorio.csv` y `estudio_gabinete.csv`;
  - `equivalencia_estudio.csv`: estudio viejo del proyecto (1–74) → lista de `estudio_id` nuevos.
- **Perfiles (H2 y H3):** los 21 perfiles se reparten en sus claves. Pedir «QS de 6» son 6 renglones de `detalle_solicitud`. Sus parámetros (`detalle_estudio`) y métodos pasan a la clave oficial que corresponde a cada parámetro. Una clave compartida no repite parámetros.
- **Estudios que el generador usa:** solo los 98 que tienen parámetros o plantilla. Los otros 533 quedan para pedirse. La revisión «laboratorio sin método» de `sql/13` se limita a los estudios con parámetros.
- **Limpieza (H8 y H9):**
  - Se corrigen los casos evidentes de `muestra` = «suero o plasma» (identificación bacteriana, cultivos, orina, heces).
  - Los nombres caben en 160 caracteres.

### 18.4 Pasos y dueños

| Paso | Quién | Qué | Termina cuando |
|---|---|---|---|
| K1 | Agente 1 | Modelo de §18.1 y §18.2 con `cambiar-modelo`: `sql/07`, `11`, `12_vistas`, `13`, `14`, `20`, `revisar.py`, `exportar_sql_puro.py` | El esquema instala y `revisar.py` da el conteo de §18.1 |
| K2 | Agente 2 | Catálogo de §18.3 en `depurar_catalogos.py` | Los CSV cumplen los identificadores fijos y las llaves |
| K3 | Agente 3 | Generador: pide por clave, reparte los perfiles, usa `solicitud_estudio_id`, manda la realización a una unidad del nivel suficiente y ajusta las plantillas de gabinete por clave | La chica carga en 0 (después de fusionar K1 y K2) |
| K4 | Agente 1 | Fusión, básica y 200k por el camino masivo | Sin rechazos |
| J2 | Agentes 2 y 3 | Cifras fijas de `sql/31`, `sql/33` y `sql/36` | Todo en 0 |
| J3 | **Usuario** | El millón | Lo confirma el usuario |

J2 va después de K porque estudios cambia esas cifras. Así se ajustan una sola vez.

## 19. Plan de cierre (11 de diciembre, 06:00): completitud, distribución y final

**Esta sección manda sobre todo lo anterior.**
- Se itera por rondas cortas.
- **Pruebas por tamaño:**
  - cada cambio se prueba con la chica de 2,000 (generar y cargar);
  - cada ronda cierra con una prueba de 200,000 por el camino masivo;
  - la mediana de 20,000 solo sirve para medir la distribución;
  - el millón lo corre el usuario al final.
- Los diagramas y la documentación van al final.

### 19.1 Dónde estamos

| Tema | Estado |
|---|---|
| Población, afiliación, recetas, farmacia, surtido, plazo, incapacidad | En main; 200k masiva sin rechazos (5eb24ce) |
| Estudios (M3, §18) | En `k1-modelo-estudios` y `k2c-parametros-a`. La chica pasa y la básica carga sin rechazos. Falta la 200k y el fast-forward a main |
| Medicamentos (M5) | El catálogo tiene 1,864 presentaciones, pero **solo 255 se recetan** (las que tienen regla en `datos/reglas/medicamentos*.csv`) |
| Estudios pedibles | 631 en el catálogo, pero el generador **solo pide unos 98** (los de la equivalencia con los 74 viejos) |
| Casos extremos (§13) | En el generador: X1–X13 y X15–X19. **Faltan X14** (estudios, que ya se puede) **y X20** (personal). **X12** no sale con reingreso |
| Distribución (`resultados.md`) | 17 metas fuera; ver §19.4 |

### 19.2 Qué son `sql/31`, `sql/33` y `sql/36`

| Archivo | Qué hace | Por qué se rompe con los cambios |
|---|---|---|
| `sql/31_pruebas_reglas.sql` | **Pruebas de reglas** (208 casos): cada uno intenta violar una regla y debe ser rechazado o detectado (`debe_fallar`, `debe_detectar`, `carga_debe_fallar`…). No deja cambios | Muchos casos toman un dato concreto de la carga (un id, un estudio por nombre, un folio). Si cambia la carga, el caso puede quedarse sin dato («sin caso») o apuntar a otro |
| `sql/33_cobertura.sql` | **Cobertura del catálogo en la masiva:** todo dato de catálogo se usa al menos una vez (unidad, servicio, especialidad, modalidad, **todo estudio pedido una vez**, todo parámetro con resultado, todo medicamento con regla recetado) | Con 631 estudios y solo ~98 pedibles, **la cobertura falla en el millón**. Lo mismo pasará con los medicamentos en cuanto tengan regla |
| `sql/36_trazabilidad.sql` | **Consistencia y trazabilidad** del derechohabiente: violaciones que deben dar 0 (cadena beneficiario → titular → afiliación → patrón → subdelegación; adscripción → UMF; edades, domicilio, signos vitales, una consulta al día), que salga cada parentesco y una persona de cada tipo con su cadena completa | Usa topes y cifras esperadas que dependen de los datos generados |

Por eso J2 va al final: se ajusta una sola vez, sobre los datos ya completos.

### 19.3 Rondas

| Ronda | Quién | Qué | Termina cuando |
|---|---|---|---|
| **R4 · Estudios a main** | Agente 1 | Termina la 200k con estudios, hace el fast-forward de main, funde `k2c-parametros-a`, regenera la básica y `sql/22`, y hace commit | main con 40/279/52 y la básica sin rechazos |
| **R5 · Medicamentos** (prioridad) | Agentes 2 y 3, repartidos por grupo terapéutico | **Toda presentación del catálogo recetable con regla real:** nivel de atención (del zip, CByC), diagnósticos CIE-10 que la justifican, dosis, frecuencia, días, edad mínima y riesgo en el embarazo. Primer nivel en la UMF; segundo y tercero en consulta de especialidad, urgencias y alta hospitalaria, según el nivel de la unidad. Lo que no se receta en consulta externa (anestésicos generales, medios de contraste, soluciones de uso solo intrahospitalario) va a una **lista de exención** con su motivo, y `sql/33` la respeta | En la chica pasa la carga. En la 200k, **al menos 85 % de las presentaciones recetables** salen al menos una vez. En el millón, `sql/33` da 0 |
| **R6 · Estudios pedibles** | Agente 3 | Los 631 se pueden pedir: diagnóstico que justifica cada estudio (`estudios_diagnostico.csv` por clave), su nivel y su área. Gabinete con plantilla de interpretación por modalidad y región. **X14** (dos solicitudes, 12 estudios, todos los estados y una cancelada) | Mismo criterio que R5 |
| **R7 · Personal y casos** | Agente 1 | **Plantilla:** enfermería por cama y turno, y auxiliar de enfermería por consultorio, para que médicos y enfermería queden cerca de 18 % y 27 %. **X20:** residente nocturno, laboratorista nocturno y un empleado que también es derechohabiente. **X12** con reingreso antes de 30 días | Chica pasa; mediana con médicos y enfermería en margen |
| **R8 · Distribución** | Agente 3 (después de R6) | Ver §19.4 | Medición de la mediana: de 17 metas fuera a 5 o menos |
| **R12 · Agregado médico estático** | Agente 2 (después de R5) | §19.5 | Chica y básica sin rechazos; ningún disparador escribe `agregado_medico` |
| **R13 · Vistas solo para validar** | Agente 2 | §19.6 | La base final queda sin vistas, sus disparadores funcionan y `sql/32` corre sin vistas |
| **R9 · J2** | Agente 1 | Cifras fijas de `sql/31`, `sql/33` y `sql/36` sobre la carga final; los «sin caso» se resuelven con datos fijos (§13) | `construir.py` en 0 en básica y 200k |
| **R10 · Millón** | **Usuario** | Generar y cargar por el camino masivo (estimado 13 + 25 min, más R5 y R6). Si algo falla, se corrige y se repite | Lo confirma el usuario |
| **R11 · Final** | Agentes 2 y 3 | Diagrama `.drawio`, conteos y documentación; commit de `Desarrollo/nuevos-alcances/` | — |

R5 y R6 cambian el generador en zonas distintas: R5 en recetas y R6 en solicitudes. Se pueden hacer en paralelo con R4 y R7. Se funden en el orden R4 → R7 → R5 → R6, y cada fusión pasa por la chica.

### 19.3 bis Estado final de las rondas (12 de diciembre)

| Ronda | Hecho | Commit | Quedó fuera |
|---|---|---|---|
| R4 · Estudios a main | Módulo de estudios en main (40 tablas, 279 columnas, 52 llaves, 13 circuitos); catálogo de 631 estudios con parámetros reales; básica regenerada | `b10837e` (modelo), `b1380dc` (básica), `668503c` (parámetros) | Medicina Nuclear y Hemodinamia no estaban en ninguna unidad: se agregaron en R6 |
| R5 · Medicamentos | Toda presentación con regla (1,541) o en la lista de exención (323); piso de cobertura por estado; 1,553 recetables | `a3d1138` (grupos del agente 3), `cdaad3b`, `baf3569` | La posología y los CIE-10 están escritos de memoria, sin revisión clínica |
| R6 · Estudios pedibles | Los 631 se piden (200k: 631 de 631 y 0 parámetros sin resultado); diagnósticos por clave, plantillas de gabinete, X14, Medicina Nuclear (61) y Hemodinamia (62) en tercer nivel | `33b02ca`, `344e389`, `b107ca4`, `fec6ad2` | Intendencia y camilleros no son puestos del modelo |
| R7 · Personal y casos | Plantilla (médicos 18.3 %, enfermería 27.4 %), X20, X12 con reingreso | `90957ba`, `48101cd` | El personal no clínico solo usa administrativo, asistente médica y trabajo social (este último queda en ~9 %) |
| R8 · Distribución | De 17 metas fuera a 9 (20k), 176/176 celdas, RT 8.2 %, campo (13) 3.3 %, urgencias→hospitalización 13.7 % | `c8a3e4b`, `8e07058`, `405fcb5`, `d5079fe`, `d540b28` | 60+ (16.5 contra 12) aceptado: la meta contradice la de PE; ruido de muestra (<50 casos) en cuatro grupos |
| R9 · J2 | Sin cierre registrado en este commit | — | Cifras fijas de `sql/31`, `sql/33` y `sql/36` dependen de la carga final |
| R10 · Millón | Se monta en Docker; `validar_millon.sh` lo revisa al terminar | `e89db09` | Lo confirma el usuario |
| R11 · Final | Diagrama v21 (estudio sin tipo, subtipos, `solicitud_estudio_id`), conteos 40/279/52/13, fichas de la guía y `docs/disparadores.md` | `4f362c6`, `c2101a5`, `647daaa` | Las fichas de las demás tablas siguen siendo las del v20 |
| R12 · Agregado estático | El agregado médico y el NSS del beneficiario se capturan; la base solo los valida | `e661e6e` | — |
| R13 · Vistas solo para validar | Disparadores sin vistas (`fn_regla_*`), `sql/32` sobre tablas, `sql/39` quita las vistas | `6e073b8` | — |
| R14 · Excluye global | El excluye de antibióticos y AINE (dengue, exantemáticas, tuberculosis) aplica a toda presentación | `846cbdb`, `91b72e3`, `77f22ca` | — |

### 19.4 Distribución (R8)

| Meta fuera | Hoy | Meta | Palanca |
|---|---|---|---|
| 0–14 años | 28 % | 25 | Menos HIJO menores de 15 en hogares grandes; más HEST de 16–25 |
| 60+ | 15 % | 12 | Bajar PE (15.7 % frente a 13.1) y ascendientes (PADR y MADR) |
| PE entre vigentes | 15.7 % | 13.1 | Igual que la fila anterior |
| Modalidad 13 (campo) | 0.87 % | 3.33 | Más patrones del campo en estados agrícolas |
| Ramo RT | 11 % | 9 | Bajar el peso de RT en incapacidad |
| Domicilio propio UCIV | 7.8 % | 5 | Aplicar D5 a UCIV |
| Médicos y enfermería | 54 / 9 % | 18 / 27 | R7 |
| Grupos chicos (solo MADR, hijos de titulares menores de 25 o de 55–64) | ±2 puntos | — | Ruido de muestra: se aceptan si en 200k quedan dentro |

### 19.5 R12: agregado médico como campo normal (decisión del usuario, 11 de diciembre)

**Hoy:** la base lo calcula. Al registrar o cambiar un beneficiario (titular, parentesco, fecha de alta), un disparador recalcula el NSS y el agregado del registro del familiar (`docs/disparadores.md:219`).

**Cambio:** `agregado_medico` queda como columna normal (VARCHAR(10) NN), capturada.
- **Generador:** lo arma en **una sola pasada al final**, cuando ya está toda la población, con los datos del registro:
  - número dentro del NSS (1 el asegurado, de 2 a 9 los beneficiarios, sin repetir en el NSS);
  - sexo M o F;
  - año de nacimiento;
  - tipo de asegurado (OR, ES, PE, FA, VO, según la modalidad) o parentesco (CONY, CONC, UCIV, HIJO, HEST, HINC, PADR, MADR).

  No afecta nada más, así que puede ir al último.
- **Base:** sale el recálculo automático del agregado. Se queda la **validación**: formato, sexo y año en `fn_derechohabiente_validar`, y en `sql/13` el parentesco que coincide con el vínculo y el asegurado que no cambia de clase. Se quedan también `fn_es_asegurado` y el índice de CURP por clase, porque solo leen la columna.
- **Si el NSS del beneficiario sigue recalculándose:** el mismo disparador hoy también copia el NSS del titular. Por consistencia, el NSS del beneficiario también lo pone el generador y la base solo lo valida (`sql/13:224`). Si el usuario prefiere mantener esa copia automática, se deja.
- **Se actualiza:** `cambiar-modelo` (sql/11, `docs/disparadores.md`, `docs/insertar-datos.md`, la guía relacional y `sql/31`, porque las pruebas de recálculo pasan a validación).

### 19.6 R13: vistas solo para validar (decisión del usuario, 11 de diciembre)

Las vistas (`v_*`, 13 en `sql/12_vistas.sql`; `regla_*`, 33 en `sql/12_reglas_datos.sql`) solo sirven para validar. **No se quedan en la base final.**

**Lo que lo complica:** hoy dependen de las vistas:
- los disparadores (`sql/11`: 5 referencias a `v_*` y 14 a `regla_*`);
- `sql/13` (35 y 32);
- `sql/30`, `31`, `32`, `33`, `35` y `36`.

Si solo se borran, los disparadores de la base final fallarían en la siguiente captura.

| Paso | Qué |
|---|---|
| 1 | Los disparadores de `sql/11` dejan de usar vistas. La lógica de `v_*` se escribe directo sobre las tablas. Las reglas clínicas que leen `regla_*` (son de plausibilidad de los datos, no de integridad) pasan a la revisión en bloque (`fn_revisar_clinica`, `sql/13` y `sql/35`), que corre durante la construcción. **Ninguna regla se pierde**: solo cambia de cuándo a dónde se revisa |
| 2 | `sql/32_consultas.sql` (26 usos) se reescribe sobre las tablas. Es la parte que ve el profesor |
| 3 | `construir.py` corre las validaciones (`sql/13`, `30`–`36`) con las vistas puestas y al final ejecuta `sql/39_quitar_vistas.sql`. Ese archivo borra las `v_*`, las `regla_*` y las funciones de revisión que solo las leen |
| 4 | Para revisar otra vez una base ya construida, se vuelven a crear con `sql/12_*` y después se quitan |

Fuente: memoria del proyecto, «sin vistas con fines de modelo».
