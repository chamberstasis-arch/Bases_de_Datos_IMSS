# Nuevos alcances: aleatorización de los datos hasta el límite

Fecha: 10 de diciembre de 2026; revisado completo el 11 de diciembre, y el mismo día con las decisiones G3, D12, D13 y D14. Alcance: **el generador**
(`datos/generar_datos_inventados.py`, `datos/plantilla.py` y `datos/reglas/*.csv`). Los catálogos (`datos/catalogos`)
se conservan, salvo los cambios de M2 (`farmacia`), M5 y M6 (`medicamento`) y D11 (regla de la modalidad 17). Los
cambios de modelo y el orden de trabajo están en [plan_por_etapas.md](plan_por_etapas.md) (§9 y §10); el alcance del
parche, en su §0.

**Prioridad:** que los datos abarquen la gran mayoría de los casos, sobre todo en **derechohabiente** y sus relaciones
directas. Citas (§4.5), triage (§4.6), notas (§4.7), signos (§4.8) y recetas (§4.9) son del foco. Hospital (§4.11),
incapacidad (§4.12) y personal (§4.13) quedan fuera de este parche, y estudios (§4.10) se pospone.
`derechohabiente.tipo_registro` se quita (M4); los casos de «dos registros» (B13, B14) se describen por la persona
(tiene afiliación propia y además es beneficiaria), no por esa columna.

## 1. El problema

La revisión mostró que la base no falla: todos los datos cumplen las reglas. Pero los datos **no se ven naturales**.
Hay dos defectos que van en sentido contrario:

1. **Rangos angostos.** Muchas cosas solo toman unos pocos valores "normales": de 1 a 4 medicamentos por receta, de 1 a
   3 estudios por solicitud, estancias de exactamente 1, 2, 3, 5, 8 o 12 días, cantidad de 1 a 3, ninguna incapacidad
   que empiece en otra fecha que la de expedición, ningún hogar con padre y madre a la vez. Todo cae en el centro y no
   hay orillas.
2. **Repartos parejos donde la realidad tiene cola larga.** 541 diagnósticos con pesos casi iguales (el más común,
   obesidad, apenas 3.6 %), cuando en una UMF unos pocos padecimientos (IRA, hipertensión, diabetes, diarreas,
   lumbalgia, control prenatal y del niño sano) se llevan buena parte de la consulta. Las IRA (J00–J06) solo son el
   4.0 % y aparecen fracturas en el top 10.

Y hay **topes artificiales** que apilan datos en un mismo valor: el 11 % de los derechohabientes con alta en 1980 y el
3.1 % en 1985 (`max(..., date(1980, 1, 1))`); el 10 % vive en la colonia «Centro».

### Línea base (masiva reducida, 22,845 personas)

La línea base completa está en `linea_base_masiva.txt`; se reproduce con `medir_distribucion.py` (ver §6).

| Qué | Hoy | Problema |
|---|---|---|
| Hogares (pareja × hijos 0–10 × padres) | 43 de 176 combinaciones existen | Faltan 133 combinaciones |
| Asegurados sin ningún hijo vigente | 78 % | Nadie tiene más de 4 hijos |
| Padre y madre a la vez | 0 | El generador escoge uno (`R.choice('HM')`) |
| Pareja del mismo sexo | 0 | El generador siempre pone sexo opuesto |
| Modalidad vigente: 10 | 72 % (92 % en el historial) | Cuota fijada: 58.1559 % (§4.3) |
| Modalidad vigente: 32 Seguro Facultativo | 7 % | Cuota fijada: 30 % |
| Modalidad vigente: 33 SSFAM | 3.1 % | Cuota fijada: 0.7938 % |
| Año de alta 1980 / 1985 | 11 % / 3.1 % | Topes |
| Colonia «Centro» | 10 % | Tope de respaldo |
| Estatus de cita `en_atencion` | 0.0 % | Valor del CHECK que no existe |
| Medicamentos por receta | 1 a 4 | Sin polifarmacia |
| Cantidad por renglón | 1 a 3 | No se calcula con dosis y días |
| Duración del tratamiento | 10 valores | Lista fija |
| Estudios por solicitud | 1 a 3 | Sin paquetes |
| Vía de ingreso | 95 % urgencias | Sin programados ni consulta externa |
| Estancia hospitalaria | 6 valores fijos, máximo 12 días | Sin estancias largas |
| Mortalidad hospitalaria | 0.6 % | Muy baja |
| Incapacidad: inicio = expedición | 100 % | Sin retroactivas ni con inicio posterior |
| Incapacidad por maternidad | 3 % | Sin los esquemas de 84 días |
| Empleados: médicos / enfermería | 57 % / 8 % | Invertido: enfermería es el grupo más grande |
| Turno nocturno / contrato `residente` | 0.3 % / 0 % | Casi ausentes |

**Lo que está bien y no se toca:** sexo, pirámide de nombres y apellidos, tipo de sangre (O+ ~59 %), textos de
síntomas (63 mil distintos), signos vitales en su centro, pronósticos, Glasgow 15 como lo más común en triage.

## 2. Principios

1. **Cuota con piso.** Cada caso tiene una cuota (proporción) y un **piso**: un mínimo garantizado de apariciones. El
   piso asegura los casos raros aunque la cuota sea muy pequeña. Los pisos se fijan para el millón y se escalan para la
   masiva reducida (mínimo 1).
2. **Sorteo por baraja, no por moneda.** Para las cuotas se arma una "baraja" con el número exacto de casos de cada tipo
   y se reparte. Así las cifras finales caen en la cuota y no dependen de la suerte; dentro de cada caso los detalles
   sí son aleatorios.
3. **Heterogeneidad por persona.** Cada derechohabiente recibe un perfil oculto (salud, uso de servicios, apego) que
   decide su historia: con eso un 20 % de los pacientes genera la mayoría de las consultas, como en la realidad, y no
   todos tienen "4 citas de lo mismo".
4. **Cola larga.** Cantidades con distribuciones de cola larga (lognormal, binomial negativa, Zipf) en vez de listas
   fijas: casi siempre poco, a veces mucho, rara vez muchísimo.
5. **Exprimir los límites.** Todo valor que admita un CHECK aparece; toda regla tiene casos justo en su frontera (el día
   que cumple 16, Glasgow 3, saturación de 70 %, el último día de la incapacidad).
6. **Las reglas cancelan.** Lo que la base prohíbe no se genera. El plan lista en cada tabla qué combinaciones se
   cancelan y por qué regla, y la validación confirma que ninguna aparece.
7. **Márgenes, no copias.** Las cifras reales (IMSS, ENSANUT, INEGI) se usan como márgenes de orden de magnitud. Los
   datos siguen siendo inventados. Todos los márgenes viven en un solo archivo, `margenes.csv` (en esta carpeta, no en `datos/reglas`, que se vuelve vistas en la base), con su
   fuente; donde no hay fuente dice «criterio» y se puede revisar.
8. **Medir antes y después**, con el mismo script. Sin baterías de pruebas: solo las revisiones de consistencia de
   plan_por_etapas §12.4 y una prueba por regla nueva en `sql/31`. Un núcleo y `nice` siempre.

## 3. Cambios estructurales al generador

Hoy cada tabla sortea sus valores por su lado con probabilidades fijas. Los cambios son de estructura:

| # | Cambio | Qué resuelve |
|---|---|---|
| E1 | **Perfil oculto por persona**: estado de salud (sano, agudo ocasional, crónico, multimórbido, embarazo, frecuentador), uso de servicios, apego al tratamiento, riesgo laboral del puesto | Citas, diagnósticos, recetas, estudios, hospital e incapacidades dejan de ser iguales para todos |
| E2 | **Motor de cuotas con piso** (`baraja(cuotas, pisos, n)`) usado por todas las tablas | Casos raros garantizados; cifras finales en su cuota |
| E3 | **Tabla de márgenes** `margenes.csv` (tabla, variable, valor, cuota, piso, fuente), en esta carpeta | Un solo lugar para calibrar y revisar |
| E4 | **Calendario real**: estacionalidad por padecimiento, días hábiles y festivos, fin de semana solo en urgencias y atención continua, turnos y horarios | Citas y diagnósticos se distribuyen como en el año real |
| E5 | **Distribuciones de cola larga** en lugar de `R.choice` sobre listas fijas | Estancias, días de incapacidad, cantidades, número de citas |
| E6 | **Casos frontera**: un módulo que inyecta, con su piso, los casos en el borde de cada CHECK y regla | Exprimir los límites sin romper reglas |
| E7 | **Sin topes**: fechas de alta, adscripción y beneficiario sorteadas en su rango real (edad, inicio de la vida laboral, nacimiento), sin `max(..., 1980)`; colonias sin respaldo único | Quita los apilamientos |
| E8 | **Opción `--procesos 1`** como valor por omisión para la validación | No calentar la máquina |

## 4. Plan por tabla

Formato de cada tabla: **hoy** (medido), **qué se mete**, **casos raros con piso**, **se cancela por regla**,
**criterio de aceptación** (lo que debe dar el medidor). Las cuotas son para el millón; los pisos también.

### 4.1 beneficiario (con `derechohabiente` del lado del familiar)

**Hoy.** 43 de 176 combinaciones de hogar; 78 % de los asegurados sin hijos vigentes; máximo 4 hijos; nunca padre y
madre; parejas siempre de sexo opuesto; 0.6 por asegurado.

**Matriz de cobertura completa.** Un hogar (lo vigente al corte) se describe con tres dimensiones:

- **Pareja** (4): ninguna, CONY, CONC, UCIV. Cada una con titular hombre o mujer y pareja del sexo opuesto o del mismo
  sexo.
- **Hijos vigentes** (11): de 0 a **10**, y entre ellos cualquier mezcla de HIJO (menor de 16), HEST (16 a 25
  estudiando) y HINC (incapacitado, sin límite de edad).
- **Ascendientes** (4): ninguno, PADR, MADR, ambos.

Son **4 × 11 × 4 = 176 celdas**, y **todas deben existir**: piso de 30 titulares por celda en el millón (≈5,300
titulares) y de 1 en la masiva reducida. Cada celda se reparte entre titular hombre y mujer.

**Cuotas.** Se aplican a los asegurados **que admiten beneficiarios**: todos menos los de las modalidades 32 y 40
(`permite_beneficiarios = false`). Con las cuotas de §4.3 esas dos suman ~31.5 % de los asegurados vigentes, así que
la matriz se aplica al ~68.5 % restante (más los pensionados).

**Los hijos y los ascendientes dependen de la edad del titular (decisión D13, 11 de diciembre).** La tabla siguiente es
la de los titulares **de 25 a 54 años**, que son unos 7 de cada 10. Una sola cuota para todos no cuadraba: los
pensionados son el 18 % de estos hogares y casi nunca tienen hijos menores de 16 o estudiantes, así que casi todo
trabajador de 18 a 64 años habría tenido que tener un hijo vigente, y la población de 0 a 14 años habría quedado entre
25 y 36 % (plan_por_etapas §16, Q3).

| Hijos vigentes (titular de 25 a 54) | Cuota | Piso (millón) |
|---|---|---|
| 0 | ~18 % | — |
| 1 | ~25 % | — |
| 2 | ~27 % | — |
| 3 | ~15 % | — |
| 4 | ~7 % | — |
| 5 | ~4 % | 2,000 |
| 6 | ~2 % | 1,000 |
| 7 | ~1 % | 600 |
| 8 | ~0.5 % | 400 |
| 9 | ~0.3 % | 250 |
| 10 | ~0.2 % | 150 |

Las demás edades (los pisos de 5 o más hijos se cumplen sobre todo entre los de 25 a 54):

| Hijos vigentes | Menor de 25 | 55 a 64 | 65 y más (casi todos pensionados) |
|---|---|---|---|
| 0 | 70 % | 60 % | 92 % |
| 1 | 22 % | 25 % | 7 % (casi siempre un HINC) |
| 2 | 7 % | 10 % | 1 % |
| 3 | 1 % | 3 % | — |
| 4 | — | 1.5 % | — |
| 5 o más | — | 0.5 % | — |

| Ascendientes | Menor de 25 | 25 a 54 | 55 a 64 | 65 y más |
|---|---|---|---|---|
| ninguno | 85 % | 83 % | 90 % | 98 % |
| solo MADR | 6 % | 8 % | 6 % | 1.5 % |
| solo PADR | 3 % | 3.5 % | 2 % | 0.5 % |
| ambos | 6 % | 5.5 % | 2 % | — |

**Lo que da en conjunto** (balance estimado, plan_por_etapas §16): 1.29 hijos vigentes por hogar en promedio; sin
hijos vigentes, 18 % de los titulares de 25 a 54, ~32 % de todos los titulares activos que admiten beneficiarios y
~43 % contando a los pensionados; sin ascendientes, ~87 %; población de 0 a 14 años alrededor de 20 a 25 %, según
cuántos jóvenes de 16 a 25 sigan estudiando. Las cifras exactas las fija el script de balance de C1, con las edades que
genere la población, antes de D3.

| Pareja vigente | Cuota | | Ascendientes (global) | Cuota |
|---|---|---|---|---|
| CONY | ~45 % | | ninguno | ~85 % |
| CONC | ~20 % | | solo MADR | ~7 % |
| UCIV | ~1.5 % | | solo PADR | ~3 % |
| ninguna | ~33.5 % | | ambos | ~5 % |

CONC queda en ~30 % de las parejas, el margen del Censo 2020 (30.5 % de las parejas en unión libre). Parejas del
mismo sexo: ~2 % de las parejas, con piso de 2,000 (CONY, CONC y UCIV, titular hombre y mujer). Titular con hijos y
sin pareja registrada: ~23 %. Incluye a las parejas donde los dos cotizan y no se registran entre sí (B15); los
monoparentales de verdad son ~10 %, con piso para madre y para padre (corregido en plan_por_etapas §14.1, P1).

> **Nota sobre "sin beneficiarios".** Ese ~31.5 % de las modalidades 32 y 40 no es una elección: lo imponen las reglas,
> y es el piso real de asegurados sin beneficiarios. Lo que este plan arregla es el resto: entre quienes **sí** pueden
> tenerlos y tienen de 25 a 54 años, el 82 % tiene al menos un hijo vigente; entre todos los activos que pueden
> tenerlos, ~68 % (hoy, entre todos los asegurados, solo el 22 %).

**Mezcla de tipos de hijo.** En hogares con 3 o más hijos vigentes, la mezcla HIJO/HEST/HINC se sortea por las edades
de los hijos (no por moneda). Pisos: HINC en el 1 % de los hijos de 16 o más (piso 2,000); hogares con HIJO, HEST y
HINC a la vez (piso 300); hogar de 10 hijos con los tres tipos (piso 20).

**Historias (eventos con baja y nueva alta)**, cada una con su piso en el millón:

| # | Caso | Piso |
|---|---|---|
| B1 | Concubinato que se vuelve matrimonio: misma persona, CONC y luego CONY | 3,000 |
| B2 | Divorcio y nueva pareja: CONY con baja, después CONC o CONY con otra persona | 3,000 |
| B3 | Hijos de dos parejas distintas (segundo apellido distinto) | 2,000 |
| B4 | Viudez: la pareja fallece (baja por defunción) y años después otra pareja | 1,000 |
| B5 | Titular fallecido: todos sus beneficiarios con baja en la fecha de defunción | 2,000 |
| B6 | Padre fallece y la madre sigue (y al revés) | 1,000 |
| B7 | HIJO → HEST → baja a los 25 | (es lo común) |
| B8 | HIJO → baja a los 16 (dejó de estudiar) → HEST de nuevo a los 18 (regresó) | 500 |
| B9 | HIJO → HINC a los 16 | 1,000 |
| B10 | HINC de más de 40 años con titulares de más de 65 | 300 |
| B11 | Gemelos (mismo día) | 1,500 |
| B12 | Trillizos | 30 |
| B13 | Tres generaciones: hijo beneficiario que crece, se asegura y registra a su familia; su registro de beneficiario queda con baja | 2,000 |
| B14 | Hijo HEST que a la vez es asegurado por Seguro Facultativo (dos registros a la vez) | 1,000 |
| B15 | Ambos esposos asegurados; los hijos con uno solo de los dos (D1) y, en algunos, cambian de titular con baja y alta el mismo día | 5,000 |
| B16 | Titular que cambia a una modalidad sin beneficiarios (32 o 40): sus beneficiarios con baja ese día | 500 |
| B17 | Titular pensionado (PE) que conserva pareja y padres | 3,000 |
| B18 | Padre de 50 o más al nacer el hijo / madre de 40 o más | 1,000 / 500 |
| B19 | Fronteras de edad: baja de HIJO justo la víspera de los 16; alta de pareja el día que cumple 18; padre exactamente 12 años mayor | 50 cada una |
| B20 | Beneficiario vigente con domicilio propio: cónyuge, hijo de padres separados, estudiante en otra ciudad (cuotas y pisos en plan_por_etapas §12.3) | 6,300 en total |

**Se cancela por regla** (no debe aparecer; la validación cuenta cero):

| Combinación | Regla |
|---|---|
| Dos parejas vigentes a la vez (CONY + CONC, dos CONY, …) | `ex_beneficiario_una_pareja` |
| Dos padres o dos madres a la vez | `ex_beneficiario_un_padre` |
| HIJO con 16 o más; HEST antes de 16 o después de 25 | disparador de edad (`fn_beneficiario_validar`) |
| Padre o madre con menos de 12 años de diferencia o del sexo que no corresponde | ídem |
| Pareja menor de 18 al darse de alta | ídem |
| Beneficiarios vigentes de un titular en modalidad 32 o 40 | `permite_beneficiarios` |
| Beneficiario vigente después de morir el titular o el familiar | disparador de defunción |
| Titular que es un registro de beneficiario | `fn_beneficiario_validar` |
| Familiar que es la misma persona (CURP) que su titular | `ck_beneficiario_distintos`, sql/36 |
| Padre, madre o concubina(rio) vigente en otro domicilio que su titular; beneficiario vigente en otro estado; padre o madre con afiliación propia vigente | D5 (plan_por_etapas §12.3) |
| Titular sin segundo apellido con madre registrada | `sql/36`: la madre lleva como primer apellido el segundo del titular |
| **Familiar con dos titulares a la vez** (hijo registrado por papá y por mamá) | **nueva regla (D1)**: periodos del mismo familiar sin traslape |
| Hermanos, abuelos, nietos, hijastros, suegros | no están en el CHECK (LSS art. 84 no los cubre) |
| Más de 10 hijos | límite de este plan |

**Aceptación:** 176 de 176 celdas; cuotas de hijos ±1 punto en cada grupo de edad del titular; cada historia B1–B20 en o sobre su piso; cero
combinaciones canceladas.

### 4.2 derechohabiente

**Hoy.** 11 % con alta en 1980 y 3.1 % en 1985; 10 % en la colonia «Centro»; niños de 0 a 9 años, 7 %.

**Qué se mete.**
- Fecha de alta sorteada en su rango real: del nacimiento (beneficiario recién nacido) o el inicio de su vida laboral
  (asegurado) a la fecha de corte, sin topes.
- Domicilio dentro de la **zona de su UMF**: la dirección del catálogo cuya UMF más cercana (por código postal, en el
  mismo municipio) es la suya (plan_por_etapas §12, C1), con un piso de 5 direcciones por zona para que ninguna UMF se
  quede sin domicilios. «Centro» solo con su peso real.
- Pirámide de edades con más niños y menos muy mayores: 0–14 años entre 20 y 25 %; 60 y más entre 12 y 18 %; 90 y más,
  0.6 % o menos (plan_por_etapas §14.2, G1).
- Lugar de nacimiento: ~18 % en otro estado, con migración hacia los estados que la reciben (criterio) y piso para
  nacidos en el extranjero si el catálogo los admite.
- Defunciones: tasa por edad, más alta en mayores de 70.

**Casos raros con piso:** persona de 100 años o más (100) y recién nacido de días (500) (D6, §4.15); fallecido con historial clínico
(2,000); fallecido el mismo día de su última cita (100); sin correo ni teléfono (cuota real); con número interior.

**Se cancela por regla:** alta antes de nacer (`ck_derechohabiente_alta`); defunción antes de nacer; más de dos
registros por CURP; datos personales distintos entre los dos registros de una CURP.

**Aceptación:** ningún año de alta con más de 4 %; ninguna colonia con más de 2 %.

### 4.3 afiliacion

**Hoy.** Vigentes: modalidad 10 72 %, PE 13 %, 32 7 %, 38 3.4 %, 33 3.1 %, el resto menos de 0.3 % cada una. En el
historial, la 10 llega a 92 % porque los cambios de empleo siempre quedan en la 10.

**Qué se mete.** La tabla de modalidades que fijó el usuario (afiliados a noviembre de 2026), con la modalidad 10
ordinaria bajada de 68.1559 % a **58.1559 %**. Los 10 puntos que pierde se reparten entre las demás **en proporción a
su tamaño** (todas se multiplican por 1.31403). Repartirlos en partes iguales (0.714 puntos a cada una) haría que las
residuales y cerradas se multiplicaran: la 17 pasaría de 0.0108 % a 0.73 % (67 veces) y la 44, cerrada desde 2023, a
0.75 %.

**Ajuste del 11 de diciembre (D10):** a pedido del usuario, la 32 baja de 33.4795 % a **30 %**, y los 3.4795 puntos se
reparten en proporción entre las demás (salvo la 10 ordinaria, que se queda en 58.1559 %): cada una se multiplica por
1.4160. La columna «Cuota» ya trae el ajuste; «Antes del ajuste» es la de D2.

| Modalidad | Población | Original | Antes del ajuste | **Cuota** | En el catálogo |
|---|---|---|---|---|---|
| 10 ordinaria | Permanentes y eventuales de la ciudad (incluye plataformas digitales) | 68.1559 % | 58.1559 % | **58.1559 %** | 10 |
| 32 | Seguro Facultativo | 25.4784 % | 33.4795 % | **30.0000 %** | 32 |
| 13 | Permanentes y eventuales del campo | 1.7903 % | 2.3525 % | **3.3311 %** | 13 |
| 10 PTI | Personas Trabajadoras Independientes | 1.5118 % | 1.9866 % | **2.8130 %** | 10 |
| 38 | Gobiernos estatales y municipales | 0.8026 % | 1.0546 % | **1.4933 %** | 38 |
| 40 | Continuación Voluntaria | 0.7937 % | 1.0429 % | **1.4767 %** | 40 |
| 36 | Gobiernos estatales y municipales (solo SEM) | 0.4784 % | 0.6286 % | **0.8901 %** | 36 |
| 33 | Seguro de Salud para la Familia | 0.4266 % | 0.5606 % | **0.7938 %** | 33 |
| 34 | Personas Trabajadoras del Hogar | 0.1795 % | 0.2359 % | **0.3340 %** | 10 |
| 14 y 30 | Cañeros eventuales y productores de caña | 0.1389 % | 0.1825 % | **0.2584 %** | 14 (0.1293 %) y 30 (0.1291 %) |
| 42 | Gobiernos con retiro y cesantía | 0.1080 % | 0.1419 % | **0.2009 %** | 42 |
| 43 | Incorporación voluntaria del campo (cerrada a nuevas altas) | 0.0679 % | 0.0892 % | **0.1263 %** | 43 |
| 44 | Independientes, esquema tradicional (cerrada, migrada a 10 PTI) | 0.0370 % | 0.0486 % | **0.0688 %** | 44 |
| 35 | Patrones personas físicas (cerrada a nuevas altas) | 0.0201 % | 0.0264 % | **0.0374 %** | 35 |
| 17 | Reversión de cuotas | 0.0108 % | 0.0142 % | **0.0201 %** | 17 |
| | **Total** | 100 % | 100 % | **100 %** | |

Cómo entra al catálogo, que se conserva (salvo la regla de la 17, D11):
- **PTI y Personas Trabajadoras del Hogar van en la clave 10**: el catálogo ya dice que la 10 las integra, y la 34 no
  existe en él. La clave 10 suma **61.3029 %** (58.1559 + 2.8130 + 0.3340) **y no se distinguen dentro de ella**
  (decisión G3, 11 de diciembre): los catálogos que se conservan no tienen esos puestos ni patrones personas físicas.
  Llevan los puestos que ya tiene el catálogo.
- **Modalidades chicas en pocos estados.** Los registros patronales del catálogo limitan dónde puede haber cada
  modalidad: la 13 (campo) tiene 6 registros vigentes en 6 estados; la 36, 5 en 3; la 14, la 30 y la 42, 4 en 4; la 17,
  5 en 5; la 43 y la 44, 3 en 3; la 35, 4 en 3. La cuota es nacional y se cumple, pero esos asegurados se concentran en
  esos estados (en los 6 de la 13, el campo llega a ~18 % de los asegurados). Se acepta porque los catálogos se
  conservan.
- **14 y 30** vienen juntas en la tabla; se parten a la mitad por falta de dato.
- **Cerradas** (43, 44, 35): solo afiliaciones con alta anterior al cierre, más renovaciones. La 44 con alta antes de
  diciembre de 2023, como dice el catálogo.
- **Pensionados (PE)** no están en la tabla (no son afiliados del padrón de cotizantes): se generan aparte, con su
  margen actual, y no cuentan en estos porcentajes.
- Piso de 30 afiliaciones vigentes por modalidad en el millón, para que la 17 (≈ 0.0201 %) no se quede en cero.
- Estudiantes (D10): ~70 % son hijos de familias de la base (HEST que además tienen Seguro Facultativo, con dos
  registros) y ~30 % titulares sueltos (posgrado, becarios, viven solos).

- Trayectorias laborales variadas: rotación (varios empleos), periodos sin empleo, regreso; paso de la 10 a la 40 al
  quedarse sin trabajo; de estudiante (32) a trabajador (10); de trabajador a pensionado (PE).
- Fechas de alta y baja en días hábiles y fin de quincena, con picos en enero (contrataciones) y diciembre (bajas de
  eventuales).
- `fecha_fin_vigencia` donde la modalidad la tiene (SSFAM anual, facultativo por ciclo escolar).

**Casos raros con piso:** cinco o más empleos en la vida (2,000); empleo de un solo día (300); reingreso con el mismo
patrón (1,000); estudiante que trabaja (1,000); SSFAM renovado varios años (200); pensionado que vuelve a trabajar
(300).

**Se cancela por regla:** baja antes del alta; afiliación de un registro de beneficiario; modalidad con
`permite_beneficiarios = false` con beneficiarios vigentes; traslapes que prohíban las reglas de afiliación.

**Aceptación:** afiliaciones vigentes dentro de ±0.5 puntos de cada cuota en las de más de 1 %, y presentes todas las
modalidades del catálogo con su piso.

### 4.4 adscripcion

**Hoy.** Turno matutino 59.5 %; 76 % sin fecha de fin; fecha de inicio con el tope de 1980.

**Qué se mete.** Cambios de UMF por mudanza (más en adultos jóvenes); cambio de turno; adscripción del recién nacido
el día que se registra; fechas sin topes.

**Casos raros con piso:** tres o más UMF en la vida (1,000); mudanza a otro municipio del mismo estado (2,000). Se
quitaron «cambio de estado» y «UMF lejana»: el primero rompe la regla de atenderse en el estado del domicilio (cada
estado se genera aparte) y el segundo contradice las zonas por UMF (C1).

**Se cancela por regla:** dos adscripciones vigentes a la vez; turno fuera de `matutino`/`vespertino`; beneficiario
vigente que vive con su titular y está adscrito a otra UMF (sql/36, D5.3). El beneficiario con domicilio propio se
adscribe a la UMF de su zona (plan_por_etapas §12.3).

### 4.5 cita

> **En el foco del parche** (plan_por_etapas §0).

**Hoy.** 89.7 % atendidas, 0 % `en_atencion`; número de citas por paciente concentrado entre 2 y 10; 30 % de las
personas sin ninguna cita.

**Qué se mete.**
- Número de citas por persona según su perfil (binomial negativa): sanos 0–2 al año, crónicos 6–12, multimórbidos y
  frecuentadores 20 o más.
- Estacionalidad: IRA en invierno, diarreas en verano, dengue de agosto a octubre, vacunación en campañas.
- Estatus: no asistió ~10–15 %, cancelada ~4–8 %, programada (futuras al corte) ~3–5 %, `en_atencion` las del día de
  corte (piso 200).
- Horario por turno, más carga a primera hora; urgencias las 24 horas, con más carga nocturna en fin de semana.
- Destino de urgencias: alta ~79 %, hospitalización ~12–15 %, traslado ~4 %, alta voluntaria ~2 %, defunción ~0.5–1 %.

**Casos raros con piso:** paciente con 50 o más citas en el periodo (200); tres urgencias en una semana (300); cita a
las 23:59 o a las 00:00 (100); urgencia de más de 24 h en observación (500); defunción en urgencias (piso por estado).

**Se cancela por regla:** egreso de urgencias antes de la cita; destino sin fecha de egreso o al revés; citas
después de la defunción; urgencias con destino fuera del CHECK.

**Aceptación:** todos los estatus y destinos presentes; ningún paciente "promedio" con más del 12 %.

### 4.6 triage

**Hoy.** Colores bien repartidos; Glasgow 15 en ~78 %.

**Qué se mete.** Glasgow ligado al color y al diagnóstico: rojo con Glasgow bajo (3–8) en trauma craneal, EVC,
intoxicación; naranja con 9–13. Duración del triage con cola larga.

**Casos raros con piso:** Glasgow 3 (100); triage sin Glasgow (permitido por `ck_triage_glasgow_completo`, piso 300);
triage sin fecha de fin (en curso al corte).

**Se cancela por regla:** Glasgow incompleto (uno o dos nulos); fin antes del inicio.

### 4.7 nota_medica

**Hoy.** 541 diagnósticos casi parejos; IRA 4 %; fracturas en el top 10; tipos `control_prenatal` 0.2 %,
`salud_trabajo` 0.3 %.

**Qué se mete.**
- Diagnósticos de cola larga por edad, sexo y temporada. Márgenes del IMSS: en medicina familiar las tres primeras
  causas son enfermedades del corazón (sobre todo hipertensión), diabetes e infecciones respiratorias agudas; en
  mayores de 60 años, corazón ~34 % y diabetes ~29 % de las atenciones; solo el 16 % de las consultas de primer nivel
  son de primera vez (el resto, subsecuentes de crónicos). Ninguna columna guarda «primera vez»: el medidor la define
como la primera cita del paciente en el año con ese diagnóstico (tres caracteres de CIE-10). Les siguen diarreas, infección urinaria, lumbalgia, control
  del niño sano, control prenatal y obesidad. Las IRA dominan en niños y en invierno.
- La historia de cada paciente sigue su perfil: el crónico tiene control mensual con el mismo diagnóstico y
  complicaciones con los años; el agudo, un episodio y fin.
- Tipos de nota por lugar: prenatal con su número de consultas por embarazo (margen: 5 o más), niño sano con su
  calendario, salud en el trabajo ligado a riesgos de trabajo.
- Pronóstico ligado a la gravedad.

**Casos raros con piso:** embarazo de alto riesgo (500); embarazo adolescente (500); enfermedad rara (cada diagnóstico
del catálogo al menos una vez); diagnóstico que cambia en la evolución (2,000).

**Se cancela por regla:** diagnósticos excluidos por sexo o edad (`diagnosticos_sexo.csv`, `diagnosticos_edad.csv`,
`excluyentes.csv`); notas después de la defunción.

**Aceptación:** hipertensión, diabetes e IRA como las tres primeras; primera vez ~16 %; los 10 diagnósticos más
comunes suman ≥ 40 %; todos los diagnósticos del catálogo
con al menos una nota.

### 4.8 signos_vitales

**Hoy.** Bien en el centro.

**Qué se mete.** Colas ligadas al diagnóstico: crisis hipertensiva (≥ 180/120), fiebre ≥ 40, hipoglucemia (< 54) e
hiperglucemia (> 400) en diabéticos, desaturación (< 85) en neumonía y EPOC, taquicardia, obesidad mórbida, desnutrición
infantil; correlación de peso y talla con la edad y el sexo.

**Casos raros con piso (en la frontera de las reglas):** peso de 250 a 300 kg (10); talla de 0.30–0.45 m en recién
nacidos (200); saturación de 60–70 (100); temperatura de 32–35 solo en urgencias (hipotermia, 50); glucosa de 600 a 800
(20). Los topes son los de `sql/36` (peso hasta 300, glucosa hasta 800, temperatura de 35 a 41 fuera de urgencias), más
estrictos que los CHECK de `09_expediente`.

**Se cancela por regla:** fuera de los CHECK de `09_expediente.sql`.

### 4.9 receta y detalle_receta

**Hoy.** De 1 a 4 medicamentos por receta (1: 47 %, 2: 35 %, 3: 16 %, 4: 2 %); cantidad de 1 a 3; 10 duraciones fijas;
36 de 187 medicamentos con un solo esquema; «1 tableta» en el 47 %. Cada receta sale solo del diagnóstico de su cita y
se vuelve a sortear en cada visita: el mismo diabético no toma lo mismo dos meses seguidos.

**Lo que hay para armarla** (medido en `datos/reglas`): de las 115 claves CIE con medicamentos, 91 tienen 4 o menos y
solo 11 tienen 6 o más. Un diagnóstico solo casi nunca alcanza para una receta grande y coherente. Las recetas
grandes salen de **juntar los padecimientos del paciente**: en la masiva reducida, unos 2,800 pacientes tienen 2 o más
padecimientos crónicos distintos y unos 980 tienen 3 o más.

**Pirámide de medicamentos por receta** (de 1 a 8; resultado global, medido sobre todas las recetas):

| Medicamentos | Recetas | Piso (millón) |
|---|---|---|
| 1 | 34.5 % | — |
| 2 | 25 % | — |
| 3 | 16 % | — |
| 4 | 10 % | — |
| 5 | 6.5 % | — |
| 6 | 4 % | 3,000 |
| 7 | 2.5 % | 2,000 |
| 8 | 1.5 % | 1,000 |

La pirámide **no se sortea aparte**: sale de la situación de cada cita. Cada situación tiene su rango y su propia
pirámide, y sus pesos se calibran para que el total caiga en la tabla de arriba.

| Situación de la cita | Rango | Lo más común |
|---|---|---|
| Control del niño sano o prenatal | 1–2 | 1 |
| Agudo leve (resfriado, diarrea sin deshidratación) | 1–3 | 1 |
| Agudo moderado (infección con fiebre y dolor, lumbalgia) | 2–4 | 2 |
| Control de un padecimiento crónico | 1–3 | 2 |
| Control con dos padecimientos crónicos | 2–5 | 3 |
| Control con tres o más (multimórbido) | 4–8 | 5–6 |
| Alta de urgencias leve (verde o azul) | 1–3 | 1 |
| Alta de urgencias moderada o grave (amarillo, naranja, rojo) | 2–5 | 3 |
| Alta de urgencias grave en un paciente con crónicos | 3–8 | 4–5 |

**Cómo se arma, por capas** (así los medicamentos tienen sentido juntos):

1. **Núcleo**: lo del diagnóstico de la cita (`medicamentos_diagnostico.csv`), de 1 a 3 según la gravedad (leve, moderada,
   grave; ya está en el contexto de cada cita, con el color del triage).
2. **Tratamiento de base**: en los controles, lo que el paciente ya toma por cada padecimiento crónico activo. Cada
   paciente tiene **su esquema fijo** por padecimiento (de 1 a 3 fármacos) que se repite visita tras visita; a veces se
   intensifica (se agrega uno porque no hay control) o se cambia (otro de la misma familia). Es lo que vuelve
   creíble una receta de 6 a 8 medicamentos y lo que hace que el historial de un paciente se vea continuo.
3. **Coadyuvantes por regla** (0 a 2): gastroprotector junto a un AINE en mayores de 60 o con padecimiento
   gastrointestinal; analgésico o antipirético en una infección con fiebre; ácido fólico y hierro en el embarazo;
   ácido acetilsalicílico en cardiopatía isquémica. La lista vive en un archivo de reglas pequeño
   (`datos/reglas/medicamentos_coadyuvantes.csv`: condición y medicamento).
4. **Tope**: si las capas no juntan los medicamentos que pide su situación, la receta lleva los que haya. **Nunca se
   rellena con un medicamento sin relación** para llegar al número.

Solo llegan a 6, 7 u 8 los pacientes multimórbidos (tres o más crónicos activos) o un alta grave de urgencias en alguien
con crónicos. Un adulto sano con un resfriado nunca recibe 8.

**Catálogo ampliado (M5, plan_por_etapas §10.2).** El catálogo pasa de 187 presentaciones a las 2,334 claves
oficiales (una fila por clave sin envase, unas 1,872), sin columnas nuevas pero con más vías de administración (D14) (y sin dosis máxima, riesgo ni uso, que se quitan con M6). El nivel de atención de cada una va en un archivo de reglas del generador
(`datos/reglas/medicamentos_nivel.csv`), no en la base. La consulta de medicina familiar solo receta las de primer nivel, también en los hospitales con medicina familiar; las demás áreas de un hospital, todas. Hoy el 28 %
de los renglones de receta de primer nivel son de medicamentos de segundo o tercer nivel. Las claves nuevas entran a la
pirámide a medida que tienen sus reglas.

**Medicamentos nuevos.** Se pueden agregar al catálogo sin tocar el generador: cada uno necesita su renglón de
posología (`medicamentos.csv`), su diagnóstico (`medicamentos_diagnostico.csv`) y, si aplica, su familia. Uno sin
diagnóstico **no se receta**. El medidor lista los medicamentos del catálogo que nunca salieron en una receta, para
saber a cuál le falta su regla.

**El resto del renglón:**
- Esquema por medicamento con sus variantes de dosis y frecuencia del CNIS (`medicamentos.csv`), sin rebasar la dosis
  máxima.
- Duración (`duracion_dias`, se queda): aguda 3–14 días; crónica 30 días, o 60 a 90 en pacientes estables con
  controles espaciados. **No hay recetas resurtibles** (D12): el crónico recibe una receta nueva en cada control, con
  su tratamiento de base.
- **Cantidad calculada**: dosis × tomas al día × días ÷ unidades de la presentación, redondeada hacia arriba.
- **Plazo** (`receta.fecha_vencimiento`, M8): lo común, 15 días naturales; en un antibiótico, la duración de su
  tratamiento; nunca más de 30 (plan_por_etapas §10.5).
- **Surtido** (tabla `surtido`, M7): cada entrega es un registro con farmacia, fecha y hora y cantidad. Un renglón puede
  surtirse completo, en partes **dentro del plazo** (desabasto de su unidad en ese periodo, ~5–10 % de los renglones, y
  el complemento cuando vuelve el medicamento) o nunca; si el medicamento no vuelve a tiempo, la receta vence con
  piezas sin surtir. El surtido cae en el horario de la unidad de la farmacia, de minutos a días después de la
  expedición.
- Solo medicamentos del **cuadro básico de la unidad** que surte (plan_por_etapas §12, C4).

**Casos raros con piso:** receta de 8 medicamentos en un paciente con 4 o más crónicos (500); esquema de base que se
intensifica de una visita a otra (2,000); cambio de un fármaco por otro de la misma familia (1,000); cantidad de 10 o
más envases (200); desabasto de un medicamento en una unidad durante semanas (20 unidades); receta surtida el último
día de su plazo (100); receta que vence sin surtirse (piso por estado); renglón surtido en tres partes (X13).

**Se cancela por regla:** más de 8 medicamentos; el mismo principio activo dos veces; **dos de la misma familia**
(dos AINE, dos IECA, un IECA con un ARA II, dos estatinas, dos inhibidores de la bomba de protones, dos
benzodiacepinas, dos sulfonilureas); medicamento contraindicado por diagnóstico, edad o embarazo; medicamentos de uso
en urgencias en una receta ambulatoria; dosis por encima de la máxima (estas tres las cuida el generador con
`datos/reglas/medicamentos.csv`: con M6 ya no están en la base); suma de surtidos mayor que lo recetado,
surtido antes de la expedición, después del vencimiento de la receta o de la defunción, fuera del horario de su
unidad o en una farmacia no permitida (plan_por_etapas §10.4 y §10.5); dos recetas iguales en la misma cita. Para revisar familias hay que llenar la columna `familia` de
`datos/reglas/medicamentos.csv` (hoy solo tiene AINE). Son reglas del generador, no catálogos. Las interacciones entre
fármacos quedan fuera de este alcance.

**Aceptación** (mediana, 20,000):
- Cada número de medicamentos (1 a 8) a ±2 puntos de la pirámide.
- Toda receta de 6 o más es de un paciente con 3 o más crónicos activos o de un alta grave de urgencias de un paciente
  con crónicos.
- Cero duplicados de principio activo o de familia.
- Entre dos controles seguidos del mismo padecimiento, el paciente conserva al menos el 80 % de su tratamiento de base.
- Cantidad con más de 20 valores distintos.

Si la receta cambia de modelo (plan_por_etapas §10), esta lógica no cambia: decide qué medicamentos lleva cada
receta; solo cambia cómo se escribe.

### 4.10 solicitud_estudio, detalle_solicitud y resultado

> **Pospuesto** (10 de diciembre): todo el módulo de estudios se hace al final, cuando se decida M3 (plan_por_etapas §3.1). Esta sección se rehace con el modelo nuevo.

**Hoy.** De 1 a 3 estudios por solicitud; 96 % sin cancelación.

**Qué se mete.**
- Paquetes reales: control del diabético (glucosa, HbA1c, perfil de lípidos, creatinina, EGO), prenatal (BH, grupo y
  Rh, VDRL, VIH, EGO, glucosa), preoperatorio (BH, QS, TP/TTP, grupo), urgencias (BH, QS, electrolitos, gasometría).
  De 1 a 12 estudios.
- Cancelación ~3–6 %; estudios pendientes al corte; tiempos de realización, liberación y entrega con cola larga.
- Resultados ligados al diagnóstico: el diabético descontrolado tiene glucosa y HbA1c fuera de rango; el resto,
  mayoría normal.

**Casos raros con piso:** solicitud de 12 estudios (100); resultado crítico (potasio > 6.5, hemoglobina < 6; 200);
estudio entregado semanas después (300); cancelado el mismo día (200).

**Se cancela por regla:** cancelación antes de la orden; liberación antes de la realización; resultado de un parámetro
que no corresponde al estudio, al sexo o a la edad.

### 4.11 ingreso, asigna, medico_trata y egreso

> **Fuera de este parche** (plan_por_etapas §0): las tablas se regeneran con la lógica de hoy (por arrastre). Esta sección queda para otro parche.

**Hoy.** 95 % por urgencias; estancias de 6 valores fijos (máximo 12 días); mortalidad 0.6 %.

**Qué se mete.**
- Vía de ingreso: urgencias ~50–60 % (la referencia de los indicadores hospitalarios es 50 %), programado ~25–30 %
  (cirugía electiva, obstetricia), consulta externa ~10 %, traslado ~3–5 %.
- Estancia lognormal por diagnóstico, con promedio general de ~4–5 días (IMSS: 4.4): parto 1–2 días, cesárea 2–3, neumonía 5–8, EVC 7–15, sepsis 10–30, con cola
  hasta 90 días o más.
- Cambios de cama proporcionales a la estancia (`asigna`), con sus motivos.
- Médicos: un tratante siempre; residente solo en hospitales escuela; interconsultante según el diagnóstico.
- Egreso: mortalidad ~3–5 % (la referencia de los indicadores es menos de 6 por 100 egresos; más en mayores y en
  sepsis o EVC); traslado, alta voluntaria y fuga en sus márgenes.

**Casos raros con piso:** estancia de 60+ días (100); reingreso en menos de 30 días (1,000); paciente que pasa por tres
o más camas (300); defunción el día del ingreso (100); fuga (piso por estado).

**Se cancela por regla:** egreso antes del ingreso; dos camas a la vez; médico tratante fuera de su turno o
especialidad cuando la regla lo exige; ingreso sin cita de origen.

**Aceptación:** estancias con más de 30 valores distintos; todas las vías y tipos de egreso presentes.

### 4.12 incapacidad

> **Fuera de este parche** (plan_por_etapas §0): las tablas se regeneran con la lógica de hoy (por arrastre). Esta sección queda para otro parche.

**Hoy.** EG 80 %, RT 17 %, MAT 3 %; inicio = expedición en el 100 %.

**Qué se mete.**
- Ramo: EG ~85–90 %, RT ~7–12 %, MAT ~2–5 % (en una unidad del IMSS: 90.6 %, 7.5 % y 1.9 %).
- Ramo por perfil: MAT solo mujeres embarazadas aseguradas, con el esquema de 84 días (42 + 42) y la opción de
  transferir hasta 4 semanas del prenatal al posnatal (LSS art. 101); RT ligada al riesgo del puesto y a lesiones.
- Días con cola larga por diagnóstico (EG: 1–3 días los cuadros agudos; hasta 52 semanas, prorrogables 26, los crónicos con secuelas).
- Secuencias INI → SUB → SUB…; las recaídas (REC) solo en riesgo de trabajo, como las expide el IMSS. La regla de la
  base admite REC en cualquier ramo; el generador se limita a RT y la regla no se toca.
- Inicio: mismo día (mayoría), posterior (programado) o anterior a la expedición (retroactiva). Ninguna regla de la
  base exige que coincidan.

**Casos raros con piso:** serie que ocupa casi toda la ventana clínica, 40 semanas o más (100; las 52 semanas no caben: los datos clínicos van de enero a diciembre de 2026); diez subsecuentes seguidas (100); maternidad con
transferencia de semanas (500); riesgo de trabajo en trayecto (300); recaída meses después (300).

**Se cancela por regla** (`fn_incapacidad_validar`): sin empleo vigente al iniciar (PE, 40, y con D4 también 32 y 33, no reciben); MAT en hombres;
inicio después de la defunción; dos incapacidades de la misma persona (CURP) que se traslapan; SUB que no empieza al
día siguiente de otra de su ramo; REC sin una anterior de su ramo; expedición futura (`ck_incapacidad_expedicion`).
Además, por criterio: MAT sin embarazo en el expediente.

**Decisión D4: el Seguro Facultativo (32) y el SSFAM (33) no reciben incapacidad.** Las dos modalidades solo dan
prestaciones médicas en especie: no pagan subsidio, y una incapacidad es justamente la constancia para cobrarlo. La
regla ya excluye a PE y 40 por la misma razón; con 30 % de facultativos (§4.3), dejar fuera a la 32 abriría la
puerta a muchas incapacidades imposibles. Es el cambio más chico posible: agregar `'32', '33'` a la lista
`NOT IN ('PE', '40')` en `fn_incapacidad_validar` (`sql/11_reglas.sql:959`) y en la vista que repite el criterio
(`sql/12_vistas.sql:124`). Sin columnas nuevas.

### 4.13 empleado y consultorio

> **Fuera de este parche** (plan_por_etapas §0): las tablas se regeneran con la lógica de hoy; el personal se conserva. Esta sección queda para otro parche.

**Hoy.** Médicos 57 %, enfermería 8 %; turno nocturno 0.3 %; contrato `residente` 0 %.

**Qué se mete.** Plantilla por tipo de unidad. Margen IMSS (plazas presupuestarias 2025: 509,703): enfermería
139,106 (~27 %), médicos 92,410 (~18 %), el resto administrativos, técnicos y apoyo. Es decir, ~1.5 enfermeras por
médico; turnos nocturno y jornada acumulada en hospitales; residentes en hospitales escuela; sustitutos y
eventuales en vacaciones.

**Casos raros con piso:** empleado que también es derechohabiente, con la misma CURP y los mismos datos (ninguna regla
lo impide; 2,000).

**Se cancela por regla:** CURP repetida entre empleados (`uq_empleado_curp`) o con dígito verificador inválido; por
criterio, médico sin cédula de especialidad en consulta de especialidad.

### 4.14 cama y expediente

- `cama`: estatus `mantenimiento` y `bloqueada` en su margen; camas no censables (urgencias, recuperación).
- `expediente`: apertura el día de la primera atención; sin cambios de fondo.

### 4.15 Huecos de la segunda búsqueda (medidos)

Medidos en la masiva reducida (22,845 personas) el 10 de diciembre, contra lo que permite la base (CHECK, columnas
opcionales, cardinalidades). Cada uno se cierra con cuota y piso en su tabla y, además, con un caso extremo fijo
(plan_por_etapas §13).

| # | Tabla | Hueco | Qué se agrega | Etapa |
|---|---|---|---|---|
| H1 | derechohabiente | Nadie menor de 1 año ni de 99 o más (edad 1.00–98.78). Lo impone el generador (`NAC_MIN`, `NAC_MAX`, líneas 89–90), **no** una regla de la base; el catálogo de crecimiento ya empieza en 0 años | Recién nacidos (desde días de nacidos) y centenarios (hasta 105). **Decisión D6** | 1 |
| H2 | beneficiario | Nunca padre y madre a la vez; máximo 6 beneficiarios vigentes por titular; un solo hogar con HIJO, HEST y HINC a la vez | Matriz de 176 celdas (§4.1) y los casos extremos X1–X5 | 1 |
| H3 | derechohabiente | Tres columnas opcionales nunca quedan vacías: `segundo_apellido`, `tipo_sangre` y `ciudad` | Personas con un solo apellido (~1 %), sin grupo sanguíneo registrado (~20 %, lo común en el primer nivel) y domicilios rurales sin ciudad donde el catálogo lo permita | 1 |
| H4 | adscripcion | Máximo 2 adscripciones por persona | 3 o más (mudanzas, cambio de turno), con piso | 1 |
| H5 | signos_vitales | Las 9 mediciones siempre completas: glucosa y saturación en todas las consultas. Extremos lejos del límite: peso máx 151 kg (CHECK 400), talla mín 0.52 m, glucosa máx 600 (CHECK 1000), saturación mín 75 | Mediciones según la situación: glucosa capilar solo en diabéticos, urgencias y embarazo; saturación en respiratorios y urgencias. Casos en la frontera (§4.8) | 3 |
| H6 | triage | Siempre con Glasgow y siempre con hora de fin | Triage sin Glasgow (lo permite `ck_triage_glasgow_completo`) y triage en curso al corte | 2 |
| H7 | nota_medica | `pronostico`, `recomendaciones` y `sintomas` siempre llenos; máximo 4 notas por cita | Notas de evolución sin pronóstico y de egreso sin síntomas donde tenga sentido; urgencias largas con 6 o más notas | 3 |
| H8 | solicitud_estudio, detalle_solicitud (**pospuesto**) | Máximo una solicitud por cita; ningún estudio liberado y pendiente de entrega | Dos solicitudes en una cita (laboratorio y gabinete aparte); estudios liberados sin entregar al corte | 6 |
| H9 (fuera de este parche) | asigna, egreso | Máximo 2 camas por ingreso; alta voluntaria siempre «estable»; «grave» solo en traslados | 3 o más camas en estancias largas; alta voluntaria en «delicado» o «grave» (contra indicación médica) | 4 |
| H10 (fuera de este parche) | incapacidad | Maternidad nunca con certificado de enlace (`MAT`, `SUB`); el piso de 52 semanas del §4.12 no cabe en la ventana clínica | Enlace de maternidad cuando el parto se adelanta o se atrasa; piso corregido (§4.12) | 7 |
| H11 (fuera de este parche) | empleado | Turno nocturno solo en médicos y enfermería; contrato `residente` 0 | Laboratorio, rayos X y farmacia de hospital también de noche; residentes en hospitales | 0 |

Lo que se midió y está bien: nacidos el 29 de febrero (15), homónimos reales con distinta CURP (43 nombres, 86 personas; la cifra de 2,870 que estaba aquí contaba los dos registros de una misma persona), personas con dos
registros (2,845), las 6 combinaciones de cama, los 3 roles de médico tratante y las 4 vías de ingreso.

**Decisión D6 (aprobada el 10 de diciembre): edades de 0 a 105.** El generador dice «edad de 1 a 99 años» desde el modelo v15
(`628b887`), pero ninguna regla de la base lo exige. Sin recién nacidos no existe la cadena completa embarazo →
parto → incapacidad por maternidad → bebé registrado como hijo → control del niño sano. Recomendación: quitar los dos
topes.

## 5. Decisiones del usuario (10 de diciembre)

| # | Decisión | Qué se hace |
|---|---|---|
| D1 | Una persona **no** puede ser beneficiaria de dos titulares a la vez | Regla nueva en `beneficiario`: `EXCLUDE USING gist (familiar_id WITH =, daterange(fecha_alta, fecha_baja) WITH &&)`. Con `daterange` la baja de un titular y el alta con otro el mismo día no se traslapan, así que el cambio de titular sigue funcionando. Hoy no hay ningún traslape en la básica ni en la masiva, así que la regla entra sin romper datos. El generador nunca lo produce (B15) |
| D2 | Tabla de modalidades del usuario, con la 10 en 58.1559 % | §4.3; los 10 puntos se reparten en proporción |
| D3 | Sí a márgenes de internet, sin ampliar el alcance | Usados en §4.1, §4.7, §4.11, §4.12 y §4.13; fuentes en §7 |
| D4 | A criterio, explicado | 32 y 33 sin incapacidad (§4.12) |
| D5 | Domicilio por parentesco: padres y concubinos viven con el titular; cónyuge, unión civil e hijos pueden vivir aparte, en el mismo estado | Cuotas, generación y validaciones D5.1–D5.4 en plan_por_etapas §12.3 |
| D6 | Edades de 0 a 105 (aprobada) | Quitar los topes `NAC_MIN` y `NAC_MAX` del generador (§4.15) |
| D7 | Catálogo ampliado de medicamentos: las claves vigentes en el CNIS 2025, sin vacunas (opción A) | Más filas en `medicamento`, sin columnas nuevas; del zip solo los campos necesarios (plan_por_etapas §10.2) |
| D8 | Quitar `dosis_maxima_dia`, `riesgo_embarazo` y `uso` de `medicamento` (decidido) | Siguen en `datos/reglas/medicamentos.csv` para el generador (plan_por_etapas §10.1, M6) |
| D9 | Entidad `farmacia` con nombre, ligada a `area_unidad`, desde `farmacia.csv` (11 de diciembre) | La farmacia que surte va en cada surtido (M7); sin vistas (plan_por_etapas §10.3 y §10.4) |
| D10 | Estudiantes: la 32 baja a 30 % (11 de diciembre) | Tabla de §4.3 ajustada; ~70 % hijos de familias y ~30 % sueltos |
| D11 | Modalidad 17 sin servicio médico del IMSS, como la 40 (opción A, 11 de diciembre) | plan_por_etapas §14.3, paso B3 |
| M7 | Tabla `surtido` (usuario, 11 de diciembre): qué se entregó, cuánto, dónde y cuándo; sin `cantidad_surtida` ni `receta.fecha_surtido` | plan_por_etapas §10.4, paso B6 |
| G3 | No se distinguen trabajadoras del hogar ni independientes dentro de la 10 (11 de diciembre) | La clave 10 lleva 61.3029 % (§4.3) |
| D12 | Sin recetas resurtibles: cada receta tiene un plazo y se surte por partes mientras esté en plazo (11 de diciembre) | `receta.fecha_vencimiento` (M8, plan_por_etapas §10.5, paso B7); `duracion_dias` se queda |
| D13 | Cuota de hijos y de ascendientes según la edad del titular (11 de diciembre) | §4.1; balance en el paso C1 |
| D14 | Vías de administración ampliadas junto con el catálogo de medicamentos (11 de diciembre) | plan_por_etapas §10.2, paso H3 |

Los cambios al modelo (M1, M2, M4, M5, M6, M7, M8, D1, D4, D11 y D14) están en plan_por_etapas §10, cada uno con su paso en la ruta
de §9.

## 6. Orden de trabajo

> **Sustituido por [plan_por_etapas.md](plan_por_etapas.md)** (10 de diciembre): los datos se generan, se cargan y se
> prueban por etapas (población, atención, expediente clínico, hospital, receta, estudios, incapacidad), con 500
> derechohabientes por prueba. Esta tabla queda solo como referencia de qué contenido va en cada tabla.

Un paso a la vez. Cada paso: cambio en el generador → regenerar la masiva reducida con un proceso y `nice` → correr el
medidor y comparar contra `linea_base_masiva.txt` → correr la revisión de reglas (`sql/13`, `sql/35`, `sql/36`) en la
base pequeña. El millón lo corre el usuario al final.

| Paso | Qué | Tablas |
|---|---|---|
| 0 | Medidor (hecho: `medir_distribucion.py` y `linea_base_masiva.txt`) y tabla de márgenes (hecha: `margenes.csv`) | — |
| 0b | Reglas D1 y D4 | beneficiario, incapacidad |
| 1 | Motor de cuotas con piso (E2), sin topes (E7), calendario (E4) | todas |
| 2 | Hogares completos: matriz de 176 celdas, historias B1–B20 | beneficiario, derechohabiente |
| 3 | Modalidades y trayectorias laborales | afiliacion, adscripcion |
| — | **Hasta aquí, lo prioritario (derechohabiente).** Lo que sigue espera la definición de citas, medicamentos y estudios | |
| 4 | Perfil oculto por persona (E1) | cita, nota_medica, triage, signos_vitales |
| 5 | Recetas | receta, detalle_receta |
| 6 | Estudios | solicitud_estudio, detalle_solicitud, resultado |
| 7 | Hospital | ingreso, asigna, medico_trata, egreso, cama |
| 8 | Incapacidades | incapacidad |
| 9 | Personal | empleado, consultorio |
| 10 | Casos frontera (E6) y revisión de pisos | todas |
| 11 | Ajustar pruebas de sql/31, sql/33 y sql/36 que usan cifras de los datos; millón | — |

Riesgo principal: más casos raros y más familiares cambian todas las cifras derivadas (personas por estado, citas por
unidad, cobertura de catálogos en sql/33). Por eso cada paso se mide contra la línea base y el paso 11 revisa las
pruebas con cifras.

## 7. Fuentes de los márgenes

Se usan como orden de magnitud, no como datos. Las que no son nacionales o son antiguas lo dicen.

| Margen | Fuente |
|---|---|
| Modalidades de afiliación (§4.3) | Tabla dada por el usuario (afiliados a noviembre de 2026), con la 10 ajustada a 58.1559 % y la 32 a 30 % (D10) |
| Unión libre: 30.5 % de las parejas (§4.1) | Censo 2020, citado en [Grupo Animal, «Diversidad familiar»](https://grupoanimal.mx/opinion/diversidad-familiar-que-sabemos-de-los-hogares-en-mexico) (no se verificó contra el tabulado del INEGI) |
| Causas de consulta en medicina familiar (§4.7) | [Informe al Ejecutivo 2023-2024, nota de Código F](https://codigof.mx/presenta-el-imss-su-informe-sobre-la-situacion-financiera-y-los-riesgos-2023-2024/); [IMSS, adultos mayores, sep. 2026](http://www.imss.gob.mx/prensa/archivo/202609/491) y [Crónica](https://www.cronica.com.mx/nacional/2026/09/15/imss-enfermedades-del-corazon-y-diabetes-concentran-mas-del-63-de-consultas-en-poblacion-adulta-mayor/); [IMSS, consultas 2024 (16 % primera vez)](https://www.imss.gob.mx/prensa/archivo/202501/032) |
| Estancia promedio IMSS 4.4 días (§4.11) | [Salud Pública de México, egresos 2003](https://www.redalyc.org/pdf/106/10639213.pdf) (antigua) |
| Ingresos por urgencias 50 % y mortalidad < 6 por 100 egresos (§4.11) | [Matriz de indicadores hospitalarios, Salud Edomex 2024](https://salud.edomex.gob.mx/salud/documentos/atencionciudadano/matriz_indicadores/2024/2_HPN_IMIEM.pdf) (referencias estatales, no del IMSS) |
| Ramos de incapacidad 90.6 / 7.5 / 1.9 % (§4.12) | [Estudio de una unidad del IMSS, 2012](https://www.uv.mx/blogs/favem2014/files/2014/06/Rosa.pdf) (una sola unidad) |
| EG hasta 52 semanas + 26; MAT 84 días; recaída solo en RT (§4.12) | [Procedimiento IMSS 9220-003-329](https://reposipot.imss.gob.mx/normatividad/DNMR/Procedimiento/9220-003-329.pdf); [Seguro Social México](https://www.segurosocialmexico.com/incapacidades-imss) (sitio no oficial) |
| Plantilla: enfermería 139,106 y médicos 92,410 plazas (§4.13) | [ConsultorSalud, Informe de Servicios Personales 2025 del IMSS](https://consultorsalud.com.mx/?p=315492) |
