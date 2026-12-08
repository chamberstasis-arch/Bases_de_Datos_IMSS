# Análisis de relaciones y redundancia — BD IMSS

7 de diciembre de 2026. **Es una propuesta: no se cambió el SQL, los datos ni el diagrama original.**

Base del análisis: `sql/00–13`, `modelo/IMSS_relacional_v15.drawio` y los CSV de la carga básica
(53 tablas, 335 columnas, 76 llaves foráneas). No se levantó la base.

## 1. Resumen

| Prioridad | Hallazgo | Propuesta |
|---|---|---|
| 1 | Circuito `derechohabiente` – `asegurado` – `beneficiario` – `registro_beneficiario` | La del profesor: una relación unaria sobre `derechohabiente` (§4) |
| 2 | `identificado` y `senas_particulares` no son datos del registro en el IMSS | Pasarlos al lado de urgencias (§5) |
| 3 | `nota_medica.expediente_id` se deduce de la cita | Subir `cita_id` a `nota_medica` y quitar `expediente_id` (§6) |
| 4 | `incapacidad.empleado_autoriza_id` siempre es el médico de la cita | Quitarlo, si no existe un segundo autorizador (§6) |
| 5 | `umae.nombre` y `ooad.nombre` repiten `organo_desconcentrado.nombre` | Quitarlos (§7) |
| 6 | `consultorio` + `area_unidad` repetidos en `cita` y `empleado` | Llave foránea compuesta (§6) |

## 2. Relaciones unarias y no unarias

- **Unaria** (reflexiva o recursiva): una entidad relacionada consigo misma.
- **Binaria:** relaciona dos entidades distintas.

De las 76 llaves foráneas, **2 son unarias y 74 son binarias**. No hay llaves que formen por sí solas una
relación ternaria o mayor. El listado completo está en el anexo.

| Relación unaria hoy | Columna | Cardinalidad | Significado |
|---|---|---|---|
| Origina | `cita.cita_origen_id → cita` | 1 : N, opcional | una cita de la que salen referencias o seguimientos |
| Continúa | `incapacidad.incapacidad_inicial_id → incapacidad` | 1 : N, opcional | la inicial de una serie y sus subsecuentes |

Las dos están bien: no repiten ningún dato.

**Casi unaria:** la relación titular–beneficiario es, en la realidad, una relación de *persona con persona*. Hoy
se dibuja como binaria (`asegurado` – `beneficiario`) porque se crearon dos subtipos. Con la propuesta del §4 pasa
a ser una **unaria N:M** sobre `derechohabiente`.

## 3. Cómo se juzgaron los circuitos

Un circuito (triángulo, cuadrado) **no es redundante por sí mismo**. Lo es cuando un camino ya determina lo que
guarda el otro, es decir, cuando el mismo hecho queda escrito dos veces y puede contradecirse.

- 🔴 **Redundante:** el mismo hecho, dos veces.
- 🟡 **Parcial:** se deduce en algunos casos, o los dos caminos deben coincidir por una regla.
- 🟢 **Legítimo:** los caminos dicen cosas distintas (otro papel u otro momento).

Se revisaron los circuitos sin atajos de 3, 4 y 5 tablas (11, 5 y 8). Los de 6 o más no se revisaron.

## 4. Derechohabiente, asegurado y beneficiario 🔴

### 4.1 Hoy

```mermaid
erDiagram
    derechohabiente ||--o| asegurado : "es"
    derechohabiente ||--o| beneficiario : "es"
    asegurado ||--o{ registro_beneficiario : "registra"
    beneficiario ||--o{ registro_beneficiario : "es inscrito"
```

Visualmente parece un triángulo; en tablas es un circuito de cuatro. El problema:

- `beneficiario` solo tiene su llave: no aporta ningún dato.
- Ser beneficiario se escribe dos veces: la fila en `beneficiario` y la fila en `registro_beneficiario`.
- Hacen falta reglas aparte para que no se contradigan (todo identificado tiene subtipo; ningún beneficiario sin
  registro).

### 4.2 Propuesta (observación del profesor)

```mermaid
erDiagram
    derechohabiente ||--o{ beneficiario : "como titular"
    derechohabiente ||--o{ beneficiario : "como beneficiario"
    derechohabiente {
        int derechohabiente_id PK
        char nss UK "nulo si no tiene NSS propio"
        string curp UK
        string agregado_medico "ver 4.4"
    }
    beneficiario {
        int beneficiario_id PK
        int titular_id FK
        int derechohabiente_id FK
        string parentesco
        date fecha_alta
        date fecha_fin_vigencia
    }
```

- Desaparecen `asegurado` y la `beneficiario` actual.
- `registro_beneficiario` pasa a llamarse `beneficiario` y conserva sus atributos.
- Se mantienen `CHECK (titular_id <> derechohabiente_id)` y un solo registro vigente por pareja.
- Quedan dos líneas entre las mismas dos tablas. **No es redundancia:** son dos papeles distintos (quién es el
  titular y quién el beneficiario).
- De 53 tablas se pasa a 51.

### 4.3 El NSS «cambiante» del beneficiario

Idea a desarrollar: que el beneficiario quede ligado al NSS y que este cambie con su situación.

**Recomendación:** guardar en `derechohabiente.nss` solo el NSS **propio**. El NSS con el que se atiende un
beneficiario no se guarda: se consulta a través de su titular vigente. Así cambia solo cuando cambia el registro.

| Situación | `derechohabiente.nss` | NSS con el que se atiende |
|---|---|---|
| Hijo sin empleo | nulo | el del titular |
| El hijo empieza a trabajar | el suyo | el suyo |
| Cónyuge que también trabaja | el suyo | el suyo (puede seguir registrado como beneficiario) |

Copiar el NSS del titular en la fila del beneficiario volvería a crear redundancia y rompería el `UNIQUE`.

**Por qué importa:** en la carga básica, de 5,000 personas, **727 son asegurado y beneficiario** (en algún momento)
y **192 tienen hoy un registro vigente como beneficiario y además NSS propio**. El diseño tiene que permitir ambas
cosas a la vez; la propuesta lo permite.

### 4.4 El agregado médico (punto a confirmar con el profesor)

Hoy no se guarda: lo calculan las vistas `v_asegurado` y `v_registro_beneficiario` con sexo, año de nacimiento,
régimen y tipo de asegurado o parentesco. Los dos últimos dependen de la **afiliación o del registro**, no de la
persona. Quien es asegurado y beneficiario tendría dos agregados posibles.

| Opción | Ventaja | Costo |
|---|---|---|
| A. Columna en `derechohabiente` | es lo que se indicó; igual que lo ve la persona | hay que actualizarla cuando cambia el régimen o el parentesco |
| **B. Calculado en `v_derechohabiente`** (recomendada) | aparece «en derechohabiente» sin poder desactualizarse | en el diagrama se marca como derivado |

El formato actual del agregado es un **supuesto del proyecto**, pendiente de confirmar.

### 4.5 Qué habría que cambiar si se aprueba

- `afiliacion.asegurado_id` apunta a `derechohabiente`; una regla exige que tenga NSS.
- «Solo un asegurado recibe incapacidad» pasa a ser «solo quien tiene NSS y afiliación».
- «Todo derechohabiente es asegurado o beneficiario» pasa a ser «tiene NSS o tiene un registro de beneficiario».
- Vistas, reglas (`sql/11`, `sql/13`), pruebas, consultas, generador de datos, CSV, diagrama y documentación.

## 5. `identificado` no pertenece a `derechohabiente`

En el registro del IMSS no se pregunta si la persona es «identificable». La columna existe para un solo caso: quien
llega a urgencias sin poder identificarse. Por ese caso, CURP, nombre, nacimiento y domicilio quedaron opcionales
para **todos**, con un `CHECK` largo para compensar.

**Propuesta:**

- Nueva tabla `consulta.paciente_no_identificado` (`cita_id` PK y FK a `urgencia`, sexo aparente, edad aparente,
  `senas_particulares`).
- `cita.derechohabiente_id` admite nulo **solo** si la cita es de urgencia.
- Al identificarlo, se llena `cita.derechohabiente_id`.
- `derechohabiente` pierde `identificado` y `senas_particulares`, y sus datos vuelven a ser obligatorios.

Depende del cambio de notas del §6: hoy una nota exige expediente, y un desconocido no debería necesitar uno.
En los CSV básicos no hay ningún paciente sin identificar.

## 6. Los demás circuitos

### Triángulos (3 tablas)

| # | Circuito | Juicio | Motivo y solución |
|---|---|---|---|
| T1 | `cita`, `consultorio`, `area_unidad` | 🔴 | El consultorio ya dice el área. No se puede quitar `cita.area_unidad_id`: hay 628 urgencias sin consultorio. Usar llave compuesta |
| T2 | `empleado`, `consultorio`, `area_unidad` | 🔴 | Lo mismo para el médico. Llave compuesta |
| T3 | `cita`, `empleado`, `area_unidad` | 🟢 | Área actual del médico contra dónde ocurrió la cita |
| T4 | `cita`, `solicitud_estudio`, `area_unidad` | 🟢 | Área que pide contra área que recibe |
| T5 | `detalle_solicitud`, `solicitud_estudio`, `area_unidad` | 🟡 | El área que procesa es de la misma unidad que recibe y de la categoría del estudio. Solo aporta algo si una unidad tiene dos áreas iguales en pisos distintos |
| T6 | `detalle_solicitud`, `empleado`, `area_unidad` | 🟢 | Quién procesa contra dónde |
| T7 | `solicitud_estudio`, `empleado`, `area_unidad` | 🟢 | Quién captura contra qué área recibe |
| T8 | `cita`, `empleado`, `consultorio` | 🟢 | Consultorio actual del médico contra el de la cita (historia) |
| T9 | `incapacidad`, `cita`, `empleado` | 🔴 | Una regla obliga a que quien autoriza sea quien atendió (1,000 de 1,000). Quitar `empleado_autoriza_id`, salvo que en la realidad autorice otra persona |
| T10 | `solicitud_estudio`, `cita`, `empleado` | 🟢 | Quien captura no es quien atendió |
| T11 | `detalle_solicitud`, `solicitud_estudio`, `empleado` | 🟢 | Capturar, realizar y liberar son papeles distintos |

**Llave compuesta (T1 y T2):** `UNIQUE (consultorio_id, area_unidad_id)` en `consultorio`, y la llave foránea de
`cita` y `empleado` sobre las dos columnas. El dibujo sigue mostrando el circuito, pero ya es imposible que se
contradiga, y sin disparadores.

### Cuadrados (4 tablas)

| # | Circuito | Juicio | Motivo y solución |
|---|---|---|---|
| C1 | derechohabiencia | 🔴 | §4 |
| C2 | `detalle_solicitud`, `area_unidad`, `area_medica`, `estudio` | 🟡 | El área médica sale por dos caminos. Mismo caso que T5 |
| C3 | `nota_consulta`, `nota_medica`, `empleado`, `cita` | 🟡 | En consulta firma quien atendió. Se conserva: en urgencias el modelo permite otro médico |
| C4 | `adscripcion`, `consultorio`, `cita`, `derechohabiente` | 🟢 | Consultorio asignado contra consultorio donde se atendió |
| C5 | `medico_trata`, `ingreso`, `cita`, `empleado` | 🟢 | Médicos de la hospitalización contra médico de la cita de origen |

### De 5 tablas

| Circuito | Juicio | Motivo y solución |
|---|---|---|
| `nota_medica` → `expediente` → `derechohabiente` ← `cita` (por `nota_consulta` o por `empleado`) | 🔴 | Cada persona tiene un solo expediente: se deduce de la cita. Mover `cita_id` a `nota_medica` y quitar `expediente_id`. El expediente se consulta con una vista |
| `nota_consulta` y `nota_urgencia` hacia `cita` | 🟡 | Se simplifica con el mismo cambio |
| `nota_urgencia`, `urgencia`, `cita`, `empleado` | 🟢 | El médico de la nota puede ser otro |
| `receta`, `farmacia`, `unidad_medica`, `area_unidad`, `cita` | 🟡 | Hoy surte la farmacia de la misma unidad. Conservar por si se permite surtir en otra |
| `resultado`, `detalle_estudio`, `estudio`, `detalle_solicitud` | 🟡 | El estudio debe coincidir por los dos lados; hoy lo cuida un disparador |
| `almacena`, `receta`, `detalle_receta` | 🟢 | Lo que hay en farmacia contra lo recetado |
| `cama`, `asigna`, `ingreso`, `cita`, `area_unidad` | 🟢 | Área de la cama contra área de la cita |

**Doble línea:** `detalle_solicitud` → `empleado` (realiza y libera) es 🟢.

## 7. Redundancia en atributos (sin circuito visible)

| Tabla | Problema | Solución | ¿Cambiar? |
|---|---|---|---|
| `umae`, `ooad` | `nombre` es igual al del órgano en 25 de 25 y 35 de 35 | quitarlo | Sí |
| `parametro` | se repiten nombre y unidad por cada rango (150 filas, 134 nombres) | separar `parametro` y `rango_referencia` | Recomendable |
| `derechohabiente.estatus` | se deduce de afiliaciones y registros; no se pide al registrarse | calcularlo en la vista; guardar solo la baja y su fecha | Recomendable |
| `cama.estado_operativo` | «ocupada» se deduce de `asigna` | dejar solo disponible, mantenimiento, bloqueada | Recomendable |
| `estudio.tipo` | igual a la categoría de su área médica | quitarlo | Opcional |
| Domicilios (`derechohabiente`, `patron`, `umae`, `unidad_medica`) | el código postal determina municipio y estado (no cumple 3FN) | catálogo de códigos postales | Opcional: preguntar al profesor |
| `derechohabiente.sexo`, `fecha_nacimiento` | van dentro de la CURP | dejarlos: se piden y se consultan | No |

## 8. Preguntas para el equipo y el profesor

1. ¿El agregado médico se guarda o se calcula? (§4.4)
2. ¿El NSS del beneficiario se consulta por su titular, como se propone? (§4.3)
3. ¿Quien no tiene titular ni NSS (por ejemplo, un desconocido) cuenta como derechohabiente? (§5)
4. ¿La incapacidad puede autorizarla alguien distinto del médico que atendió? (T9)
5. ¿Se espera quitar el circuito del dibujo, o basta con que no pueda contradecirse? (T1, T2)

## 9. Pendiente

- Aspectos futuros que se van a adjuntar: revisar contra ellos las propuestas 1 a 6.
- El E-R (página 3 del `.drawio`) no se revisó contra el relacional. Se sabe que `Solicitud_estudio` conserva
  `fecha_hora_entrega`, que ya está en `Detalle_solicitud`.

## Anexo: las 76 llaves foráneas

| # | Módulo | Tabla.columna | Referencia | Grado | Cardinalidad | Obligatoria |
|---|---|---|---|---|---|---|
| 1 | organizacion | `umae.organo_id` | `organo_desconcentrado` | Binaria | 1 : 1 | Sí |
| 2 | organizacion | `ooad.organo_id` | `organo_desconcentrado` | Binaria | 1 : 1 | Sí |
| 3 | organizacion | `subdelegacion.ooad_id` | `ooad` | Binaria | N : 1 | Sí |
| 4 | organizacion | `unidad_medica.tipo_unidad_medica_id` | `tipo_unidad_medica` | Binaria | N : 1 | Sí |
| 5 | organizacion | `unidad_medica.organo_id` | `organo_desconcentrado` | Binaria | N : 1 | Sí |
| 6 | organizacion | `area_unidad.unidad_medica_id` | `unidad_medica` | Binaria | N : 1 | Sí |
| 7 | organizacion | `area_unidad.area_medica_id` | `area_medica` | Binaria | N : 1 | Sí |
| 8 | organizacion | `consultorio.area_unidad_id` | `area_unidad` | Binaria | N : 1 | Sí |
| 9 | personal | `empleado.area_unidad_id` | `area_unidad` | Binaria | N : 1 | No |
| 10 | personal | `empleado.especialidad_id` | `especialidad` | Binaria | N : 1 | No |
| 11 | personal | `empleado.consultorio_id` | `consultorio` | Binaria | N : 1 | No |
| 12 | derechohabiencia | `asegurado.derechohabiente_id` | `derechohabiente` | Binaria | 1 : 1 | Sí |
| 13 | derechohabiencia | `beneficiario.derechohabiente_id` | `derechohabiente` | Binaria | 1 : 1 | Sí |
| 14 | derechohabiencia | `registro_beneficiario.asegurado_id` | `asegurado` | Binaria | N : 1 | Sí |
| 15 | derechohabiencia | `registro_beneficiario.beneficiario_id` | `beneficiario` | Binaria | N : 1 | Sí |
| 16 | derechohabiencia | `adscripcion.derechohabiente_id` | `derechohabiente` | Binaria | N : 1 | Sí |
| 17 | derechohabiencia | `adscripcion.consultorio_id` | `consultorio` | Binaria | N : 1 | Sí |
| 18 | afiliacion | `registro_patronal.patron_id` | `patron` | Binaria | N : 1 | Sí |
| 19 | afiliacion | `registro_patronal.subdelegacion_id` | `subdelegacion` | Binaria | N : 1 | Sí |
| 20 | afiliacion | `afiliacion.asegurado_id` | `asegurado` | Binaria | N : 1 | Sí |
| 21 | afiliacion | `afiliacion.registro_patronal_id` | `registro_patronal` | Binaria | N : 1 | Sí |
| 22 | afiliacion | `afiliacion.modalidad_id` | `modalidad` | Binaria | N : 1 | Sí |
| 23 | consulta | `cita.derechohabiente_id` | `derechohabiente` | Binaria | N : 1 | Sí |
| 24 | consulta | `cita.area_unidad_id` | `area_unidad` | Binaria | N : 1 | Sí |
| 25 | consulta | `cita.consultorio_id` | `consultorio` | Binaria | N : 1 | No |
| 26 | consulta | `cita.empleado_id` | `empleado` | Binaria | N : 1 | No |
| 27 | consulta | `cita.cita_origen_id` | `cita` | **Unaria** | N : 1 | No |
| 28 | consulta | `urgencia.cita_id` | `cita` | Binaria | 1 : 1 | Sí |
| 29 | consulta | `triage.cita_id` | `urgencia` | Binaria | N : 1 | Sí |
| 30 | farmacia | `farmacia.unidad_medica_id` | `unidad_medica` | Binaria | 1 : 1 | No |
| 31 | farmacia | `almacena.farmacia_id` | `farmacia` | Binaria | N : 1 | Sí |
| 32 | farmacia | `almacena.medicamento_id` | `medicamento` | Binaria | N : 1 | Sí |
| 33 | farmacia | `receta.cita_id` | `cita` | Binaria | N : 1 | Sí |
| 34 | farmacia | `receta.farmacia_id` | `farmacia` | Binaria | N : 1 | No |
| 35 | farmacia | `detalle_receta.receta_id` | `receta` | Binaria | N : 1 | Sí |
| 36 | farmacia | `detalle_receta.medicamento_id` | `medicamento` | Binaria | N : 1 | Sí |
| 37 | laboratorio | `estudio.area_medica_id` | `area_medica` | Binaria | N : 1 | Sí |
| 38 | laboratorio | `detalle_estudio.estudio_id` | `estudio` | Binaria | N : 1 | Sí |
| 39 | laboratorio | `detalle_estudio.parametro_id` | `parametro` | Binaria | N : 1 | Sí |
| 40 | laboratorio | `detalle_estudio.bloque_id` | `bloque` | Binaria | N : 1 | No |
| 41 | laboratorio | `solicitud_estudio.cita_id` | `cita` | Binaria | N : 1 | Sí |
| 42 | laboratorio | `solicitud_estudio.area_unidad_id` | `area_unidad` | Binaria | N : 1 | Sí |
| 43 | laboratorio | `solicitud_estudio.empleado_captura_id` | `empleado` | Binaria | N : 1 | No |
| 44 | laboratorio | `detalle_solicitud.solicitud_estudio_id` | `solicitud_estudio` | Binaria | N : 1 | Sí |
| 45 | laboratorio | `detalle_solicitud.estudio_id` | `estudio` | Binaria | N : 1 | Sí |
| 46 | laboratorio | `detalle_solicitud.area_unidad_id` | `area_unidad` | Binaria | N : 1 | Sí |
| 47 | laboratorio | `detalle_solicitud.empleado_libera_id` | `empleado` | Binaria | N : 1 | No |
| 48 | laboratorio | `detalle_solicitud.empleado_realiza_id` | `empleado` | Binaria | N : 1 | No |
| 49 | laboratorio | `detalle_laboratorio.detalle_solicitud_id` | `detalle_solicitud` | Binaria | 1 : 1 | Sí |
| 50 | laboratorio | `detalle_gabinete.detalle_solicitud_id` | `detalle_solicitud` | Binaria | 1 : 1 | Sí |
| 51 | laboratorio | `resultado.detalle_solicitud_id` | `detalle_laboratorio` | Binaria | N : 1 | Sí |
| 52 | laboratorio | `resultado.detalle_estudio_id` | `detalle_estudio` | Binaria | N : 1 | Sí |
| 53 | hospitalizacion | `ingreso.cita_id` | `cita` | Binaria | N : 1 | Sí |
| 54 | hospitalizacion | `egreso.ingreso_id` | `ingreso` | Binaria | 1 : 1 | Sí |
| 55 | hospitalizacion | `cama.area_unidad_id` | `area_unidad` | Binaria | N : 1 | Sí |
| 56 | hospitalizacion | `asigna.ingreso_id` | `ingreso` | Binaria | N : 1 | Sí |
| 57 | hospitalizacion | `asigna.cama_id` | `cama` | Binaria | N : 1 | Sí |
| 58 | hospitalizacion | `medico_trata.ingreso_id` | `ingreso` | Binaria | N : 1 | Sí |
| 59 | hospitalizacion | `medico_trata.empleado_id` | `empleado` | Binaria | N : 1 | Sí |
| 60 | expediente | `expediente.derechohabiente_id` | `derechohabiente` | Binaria | 1 : 1 | Sí |
| 61 | expediente | `alergia_expediente.expediente_id` | `expediente` | Binaria | N : 1 | Sí |
| 62 | expediente | `padecimiento_expediente.expediente_id` | `expediente` | Binaria | N : 1 | Sí |
| 63 | expediente | `nota_medica.expediente_id` | `expediente` | Binaria | N : 1 | Sí |
| 64 | expediente | `nota_medica.tipo_nota_id` | `tipo_nota` | Binaria | N : 1 | Sí |
| 65 | expediente | `nota_medica.empleado_id` | `empleado` | Binaria | N : 1 | Sí |
| 66 | expediente | `nota_consulta.nota_medica_id` | `nota_medica` | Binaria | 1 : 1 | Sí |
| 67 | expediente | `nota_consulta.cita_id` | `cita` | Binaria | N : 1 | Sí |
| 68 | expediente | `nota_urgencia.nota_medica_id` | `nota_medica` | Binaria | 1 : 1 | Sí |
| 69 | expediente | `nota_urgencia.cita_id` | `urgencia` | Binaria | N : 1 | Sí |
| 70 | incapacidad | `incapacidad.cita_id` | `cita` | Binaria | N : 1 | Sí |
| 71 | incapacidad | `incapacidad.empleado_autoriza_id` | `empleado` | Binaria | N : 1 | Sí |
| 72 | incapacidad | `incapacidad.ramo_seguro_id` | `ramo_seguro` | Binaria | N : 1 | Sí |
| 73 | incapacidad | `incapacidad.tipo_incapacidad_id` | `tipo_incapacidad` | Binaria | N : 1 | Sí |
| 74 | incapacidad | `incapacidad.incapacidad_inicial_id` | `incapacidad` | **Unaria** | N : 1 | No |
| 75 | incapacidad | `cubre_empleo.incapacidad_id` | `incapacidad` | Binaria | N : 1 | Sí |
| 76 | incapacidad | `cubre_empleo.afiliacion_id` | `afiliacion` | Binaria | N : 1 | Sí |
