# Catálogos: fuente y depuración

`datos/fuentes/` es la **única fuente de catálogos** desde el 10 de diciembre de 2026, y `datos/catalogos/` es su
versión depurada. Los datos ficticios (derechohabientes, citas…) se generarán desde cero sobre `datos/catalogos/`.

**En transición:** la base todavía se construye con el zip v18 de la raíz (`datos/csv_zip`, `sql/20`), porque la
Parte 1 no trae unidades médicas, medicamentos ni estudios. El zip v18 sale cuando el paso de arquitectura cargue
`datos/catalogos/` y lleguen esos catálogos.

| Elemento | Qué es | ¿Se edita a mano? |
|---|---|---|
| `datos/fuentes/Parte-1.zip` (y las partes que lleguen: `Parte-2.zip`…) | catálogos tal como los entrega el equipo | no: nunca se modifican |
| `datos/fuentes/complementos/` | lo que los zip no traen y se escribe a mano: reglas de afiliación, clave RENAPO, tiempos del triage | sí |
| `datos/depurar_catalogos.py` | lee los zip y los complementos, corrige con reglas con nombre, escribe `datos/catalogos/` y lo valida | sí (es código) |
| `datos/catalogos/` | catálogos limpios, listos para cargar, más la bitácora, lo apartado y las observaciones | **no**: se regenera |

## Uso

```
python3 datos/depurar_catalogos.py              # depura, escribe y valida
python3 datos/depurar_catalogos.py --verificar  # solo valida datos/catalogos/
```

Solo usa la biblioteca estándar de Python. Termina con error si algo no cumple, si un CSV de los zip cambia de
columnas o si un archivo esperado falta o se repite. Dos corridas con la misma fuente dan archivos idénticos. Cuando
llegue la Parte 2, el script avisa qué CSV de los zip todavía no procesa.

**Para corregir un dato** no se toca `datos/catalogos/`. Hay tres caminos:

- si el error está en la fuente, se corrige en la próxima entrega del zip;
- si es una regla de negocio, se edita en `datos/fuentes/complementos/`;
- si es una corrección mecánica, se agrega a `datos/depurar_catalogos.py` con su regla.

Cada cambio queda en `datos/catalogos/bitacora.csv` con el valor anterior, el nuevo y la regla.

Una entrega nueva se copia a `datos/fuentes/` con el nombre `Parte-N.zip` y se vuelve a correr el script. El
`.gitignore` versiona los `Parte-*.zip` de esa carpeta, para que cualquiera pueda regenerar los catálogos.

## Lo que hay en `datos/catalogos/`

En «Sale de», los nombres son los de los CSV de los zip, y `complementos/` es `datos/fuentes/complementos/`.

| Archivo | Filas | Llave | Referencias | Sale de |
|---|---:|---|---|---|
| `geografia/estado.csv` | 32 | `clave` (INEGI, 2 dígitos) | — | `municipios.csv` + `complementos/estado_renapo.csv` |
| `geografia/municipio.csv` | 2,478 | `clave` (INEGI, 5 dígitos) | `estado_clave` → estado | `municipios.csv` |
| `geografia/codigo_postal.csv` | 31,851 | `codigo_postal` | `municipio_clave` → municipio | `codigos_postales.csv` |
| `organizacion/area_medica.csv` | 64 | `area_medica_id` | — | `03_area_medica.csv` |
| `afiliacion/patron.csv` | 501 | `patron_id` (`rfc` único) | `codigo_postal` → codigo_postal | `patron_2026_2.csv` |
| `afiliacion/registro_patronal.csv` | 748 | `registro_patronal_id` (`numero_registro` único) | `patron_id`, `fraccion`; `subdelegacion_id` **sin catálogo todavía** | `registro_patronal_2026_12.csv` |
| `afiliacion/fraccion.csv` | 29 | `fraccion` | — | clase de riesgo de cada fracción, tomada de los registros |
| `afiliacion/afiliacion.csv` | 9,976 | `afiliacion_id` | `registro_patronal_id`, `modalidad_clave`; `derechohabiente_id` → personas por generar | `afiliacion_2026_12_2.csv` |
| `afiliacion/ocupacion_sinco.csv` | 67 | `codigo` (SINCO 2019, 4 dígitos) | — | códigos de `puestos.csv` |
| `afiliacion/puesto.csv` | 177 | `puesto` + `modalidad` + `actividad` | `modalidad`, `codigo_sinco` | `puestos.csv` + puestos restituidos |
| `clinica/triage_color.csv` | 5 | `color` | — | `complementos/triage_color.csv` |
| `clinica/triage_signo.csv` | 41 | — | `color` | `triage_colores.csv` |
| `clinica/triage_gravedad.csv` | 15 | `gravedad` + `color` | `color` | `triage_gravedad.csv` |
| `clinica/signos_normales_menores.csv` | 6 | `edad_min` | — | `signos_vitales.csv` |
| `clinica/crecimiento.csv` | 16 | `sexo` + `edad` | — | `crecimiento.csv` |
| `clinica/imc_menores.csv` | 30 | `sexo` + `edad` | — | `imc_menores.csv` |
| `clinica/obesidad.csv` | 4 | `grado` | — | `obesidad.csv` |
| `reglas/modalidad.csv`, `registro_grupo.csv`, `parametros.csv` | | | | copia validada de `complementos/` |

También se generan `bitacora.csv`, `apartados/*.csv` (cada fila con su `motivo`), `observaciones.csv` y `resumen.md`,
con los conteos de la última corrida.

Normas de todos los archivos: UTF-8 sin BOM, fin de línea LF, texto en NFC y sin espacios sobrantes; fechas
`AAAA-MM-DD`; booleanos `true`/`false`; claves en minúsculas.

### Qué cambió de forma respecto a la Parte 1

- **Geografía normalizada.** El código postal solo guarda su municipio, y el municipio su estado: los nombres se
  obtienen por las llaves, y `municipios_del_cp` (1 en todas las filas) sobra. `clave_estado` y `clave_municipio` ya
  vienen dentro de la clave INEGI. San Juan Mixtepec y San Pedro Mixtepec (Oaxaca) son dos municipios cada uno, con
  claves distintas: hay que buscarlos por clave, no por nombre.
- **Estado con su clave RENAPO** (`AS`, `BC`… `ZS`), la de las posiciones 12 y 13 de la CURP. Es un **agregado**: no
  viene en la Parte 1. Sirve para validar la CURP contra el lugar de nacimiento.
- **Puestos en dos archivos.** `ocupacion_sinco.csv` guarda cada código SINCO una sola vez. `puesto.csv` dice qué
  puesto admite cada modalidad o actividad, con su código. División, grupo y subgrupo se quitaron: son los primeros 1,
  2 y 3 dígitos del código.
- **Triage.** El signo se llama como su columna en `signos_vitales` (`saturacion` → `saturacion_oxigeno`); el
  Glasgow es el total que calcula `v_triage`. La gravedad va en
  formato largo (gravedad, color, porcentaje). En `obesidad.csv`, la columna `peso` se llama ahora `porcentaje` (es el
  porcentaje con que el generador elige cada grado, no un peso corporal), y el renglón sin grado se llama `sin_grado`.
- **`ReglasNegocio/01_triage.csv` no se usa.** Da el Glasgow 13 solo a amarillo, el 14 a verde y el 15 a azul, y eso
  contradice a `triage_colores.csv`, la fuente documentada en el LEEME de urgencias. El Glasgow no decide el color
  por sí solo: un paciente amarillo suele tener Glasgow 15.

## Correcciones

| Regla | Qué corrige | Cambios |
|---|---|---:|
| `rfc_digito_verificador` | último carácter del RFC con el algoritmo del SAT (módulo 11). Los RFC reales del archivo (UNAM, IPN, IMSS, UV, BUAP…) ya lo cumplían; solo cambian los ficticios | 459 |
| `estado_nombre_inegi` | «Estado de México» → «México», el nombre del INEGI | 23 |
| `cp_inexistente` | CP que no existe en el catálogo → el CP más cercano del mismo municipio | 5 |
| `cp_de_otro_municipio` | CP de otro municipio → el más cercano del municipio del patrón. Se confía en el municipio porque la ciudad del domicilio es de ese municipio en los 14 casos | 9 |
| `fraccion_tres_digitos` | fracción que perdió el cero inicial (`11` → `011`) | 38 |
| `modalidad_en_registro_imss` | pensionados (PE) y continuación voluntaria (40) que estaban en un registro de empresa o de universidad → un registro del IMSS: el que la persona ya usa o, si no tiene, el de la misma subdelegación | 32 |
| `registro_no_vigente` | afiliación vigente en un registro suspendido o dado de baja → baja en el último movimiento del registro | 8 |
| `facultativo_exclusivo` | el seguro facultativo termina el día que empieza otra afiliación con servicio médico | 9 |
| `puesto_restituido` | puesto que se usa en afiliaciones y no estaba en `puestos.csv` (ver decisiones) | 59 |
| `triage_sin_huecos` | la temperatura de 35.5 a 35.9 °C no tenía color: queda en amarillo, el siguiente al naranja, su vecino más grave (la GPC de 2013 pone en la categoría II toda temperatura menor a 36.5) | 1 |
| otras de forma | nombres de columna y claves (ver arriba) | 6 |

## Apartados (no se cargan)

| Qué | Filas | Por qué |
|---|---:|---|
| Patrones 502–524 | 23 | no tienen ningún registro patronal. Seis son planteles del IPN y de la UAM con la raíz del RFC de su institución: en el IMSS un plantel es un registro de su institución, no otro patrón |
| Registros de modalidad 40 de universidades | 4 | la continuación voluntaria va en registros del IMSS |
| Continuación voluntaria (40) | 15 | 7 no tienen una baja previa del régimen obligatorio con 52 semanas en los 5 años anteriores (LSS, art. 218). Las otras 8 se traslapan con un empleo o una pensión |
| Pensiones duplicadas (PE) | 15 | la persona ya tenía una pensión vigente en ese registro del IMSS |

Las 30 afiliaciones apartadas vienen del bloque que se agregó al final del archivo (ids 9,972 a 10,005).

## Decisiones del equipo (10 de diciembre de 2026)

1. **Modalidades de las instituciones educativas.** Pueden tener registros de 32, 17, 36, 38 y 42; antes solo de 32.
   La 40 y PE siguen yendo en registros del IMSS. Está en `datos/fuentes/complementos/registro_grupo.csv`.
2. **Puestos que faltaban.** Se restituyen sin código SINCO y con `origen = afiliacion`; las afiliaciones no cambian.
   - En una modalidad distinta de la 10, todos los puestos con que se usa pasan a ser propios de ella.
   - En los empleos (10), el puesto es general si aparece en al menos 8 de las 10 divisiones del RACERF. Si no, es de
     la actividad: el inicio común de sus fracciones.
   - Las divisiones coinciden con las del archivo viejo `datos/reglas/puestos.csv`, aunque se dedujeron solo de la
     afiliación; en algunos cambia el detalle (Operador de grúa queda en la fracción 110 y no en toda la división 1;
     Agente de call center, en 84 y no en 841 y 842).
3. **Patrones sin registro:** se apartan hasta que tengan uno.
4. **RFC:** se recalcula el dígito verificador y la validación lo exige.

`datos/fuentes/complementos/modalidad.csv` es **provisional**. El régimen y el servicio médico de cada modalidad se copiaron del v18,
porque la Parte 1 no trae el catálogo de modalidades.

## Qué valida (`--verificar`)

- **Llaves y formatos.** Llaves únicas y referencias que existen. Formatos de RFC (fecha y dígito verificador), CP,
  teléfono, correo, número de registro patronal, fracción y prima. Largos que caben en las columnas de la base.
- **Geografía.** El CP del patrón es de su municipio y de su estado.
- **Registro patronal.** La clase de riesgo es la de su fracción. La modalidad del número (posiciones 9 y 10) es una
  que admite el grupo del patrón.
- **Afiliación.** La modalidad es la de su registro. Ninguna afiliación vigente está en un registro que no está
  vigente. El facultativo tiene fin de vigencia y no convive con otra afiliación con servicio médico. La continuación
  voluntaria cumple el art. 218 y no convive con el régimen obligatorio ni con una pensión. Una persona no está dos
  veces a la vez en el mismo registro. El puesto es el de su modalidad o el de la actividad del patrón.
- **Clínica.** Rangos de triage sin huecos (Glasgow de 3 a 15). Porcentajes que suman 100. Edades seguidas, talla
  creciente e IMC con sus desviaciones en orden.

Son las reglas de los disparadores de `sql/11_reglas.sql`, con las decisiones de arriba. La base actual todavía lee
las reglas viejas de `datos/reglas/` (por ejemplo, universidades solo con registros 32) y no tiene tablas de estado,
municipio ni código postal; cargar `datos/catalogos/` en ella es parte del paso de arquitectura. Para probar el validador
se sembraron 23 errores distintos, uno por uno, y los detectó todos.

## Para revisar con el equipo (`datos/catalogos/observaciones.csv`)

- **Modalidades 35 y 44 en personas morales.** Son de personas físicas (LSS, art. 13), pero sus 9 registros son de
  sociedades anónimas.
- **Modalidad 36 en instituciones federales.** UNAM, IPN y UAM tienen registros de la 36, que es de gobiernos
  estatales y municipales, y sus trabajadores cotizan al ISSSTE (3 registros).
- **TecNM.** Los campus Coatzacoalcos, Minatitlán y Veracruz son tres patrones con la misma raíz de RFC. Deberían ser
  registros de un solo patrón.
- **Registro del IMSS sin criterio.** La PE #9999 pasó a un registro del IMSS elegido sin criterio geográfico; se
  revisa con el catálogo de subdelegaciones.
- **Puestos sin SINCO.** 59 puestos no tienen código. 13 ya venían así en `puestos.csv`, con sus alternativas; los
  demás son los restituidos.
- **Registros sin uso.** 28 registros no tienen ninguna afiliación.

## Lo que falta para la Parte 2

Catálogos que el modelo necesita y que la Parte 1 no trae:

| Catálogo | Qué lo espera |
|---|---|
| Subdelegación (y su delegación u OOAD) | `registro_patronal.subdelegacion_id`: hoy apunta a 134 ids sin catálogo. Con él se podrá validar que el registro esté en el estado del patrón y elegir mejor el registro del IMSS |
| Modalidad completa (descripción, régimen, si admite beneficiarios) | sustituye a `datos/fuentes/complementos/modalidad.csv` |
| Órgano desconcentrado, tipo de unidad, unidad médica, área por unidad | organización: dónde se atiende |
| Especialidad | personal |
| Medicamento (Cuadro Básico) | farmacia |
| Estudio, parámetro y estudio–parámetro | laboratorio y gabinete |
| Diagnósticos CIE-10 y síntomas | notas médicas y reglas clínicas |
| Asentamientos de SEPOMEX (colonia y CP) | validar la colonia del domicilio; hoy solo se valida el CP |
| Nombre de cada fracción del RACERF (art. 196) | `fraccion.csv` solo trae la clase |
| Código SINCO de los 59 puestos sin código | `puesto.csv` |

**Personas de la afiliación.** `afiliacion.csv` se refiere a 2,769 personas con ids entre 1 y 5,000. Como los datos
de las personas se generan desde cero, el generador debe crear esos ids. También debe darles fechas de nacimiento
compatibles con sus afiliaciones: al menos 15 años en su primer empleo, edad de estudiante en el facultativo y edad de
retiro o causa de pensión en la PE.
