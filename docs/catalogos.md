# Catálogos: fuente única y depuración

Desde el 10 de diciembre de 2026 los catálogos salen de una sola cadena:

```
datos/fuentes/Parte-0.zip, Parte-1.zip, Parte-2.zip   entregas del equipo, tal cual (inventario.csv: archivo, huella, destino)
datos/fuentes/complementos/                           lo que ningún zip trae y se escribe a mano
        │  python3 datos/depurar_catalogos.py          (corrige con reglas con nombre, valida, escribe)
        ▼
datos/catalogos/  +  manifiesto.csv                    catálogos limpios; el manifiesto dice qué hace cada archivo
        ├─ sql/20_carga_catalogos.sql                  (generado del manifiesto) carga 14 tablas
        └─ generador de datos ficticios                lee los mismos CSV (apoyo y reglas)
```

La base se carga de `datos/catalogos/`. Los datos ficticios (derechohabientes, citas…) se generan desde cero sobre ese catálogo.

| Elemento | Qué es | ¿Se edita a mano? |
|---|---|---|
| `datos/fuentes/Parte-N.zip` | entregas del equipo. **Parte-0:** lo del v18 que la Parte-2 no trae (especialidad, parámetro, modalidad, estudio, diagnósticos, síntomas, direcciones, CBM y catálogo de UMF en PDF). **Parte-1:** módulo 1, geografía y áreas. **Parte-2:** el `Catalogo_Final` sin los archivos repetidos de la Parte-1 | no: nunca se modifican |
| `datos/fuentes/inventario.csv` | cada archivo de origen con su huella y a dónde fue | no |
| `datos/fuentes/complementos/` | clave RENAPO, tiempos del triage, parámetros (`umf_con_amc`), medicamentos nuevos, modalidades sin servicio médico (la 17, D11) | sí |
| `datos/depurar_catalogos.py` | identifica cada archivo por su ruta, depura, escribe y valida | sí (es código) |
| `datos/catalogos/` | catálogos limpios + `manifiesto.csv`, `bitacora.csv`, `apartados/`, `observaciones.csv`, `resumen.md` | **no**: se regenera |

Si un mismo archivo lo traen dos partes, gana la de número mayor (queda en la bitácora como `precedencia_parte_mayor`).

## Uso

```
python3 datos/depurar_catalogos.py              # depura, escribe datos/catalogos y sql/20, y valida
python3 datos/depurar_catalogos.py --verificar  # solo valida (construir.py lo hace en cada construcción)
python3 datos/depurar_catalogos.py --probar     # siembra 36 errores en memoria y comprueba que el validador los detecta
```

Solo usa la biblioteca estándar. Termina con error si algo no cumple, si un CSV cambia de columnas, si falta o se
repite un archivo esperado, o si `sql/20` no corresponde al manifiesto. **Para corregir un dato** no se toca
`datos/catalogos/`: si el error es de la fuente, en la próxima entrega; si es una regla de negocio, en
`complementos/`; si es una corrección mecánica, en el script con una regla con nombre. Cada cambio queda en
`bitacora.csv` con el valor anterior, el nuevo y la regla.

## Llaves

Las fuentes identifican la modalidad y el tipo de unidad por una clave (`PE`, `UMF`) y el órgano desconcentrado por
`organo_id`. La base usa en todas las tablas `<tabla>_id` entero, así que `depurar_catalogos.py` trabaja con las claves
y las convierte al escribir (y de regreso al validar):

| Catálogo | Llave |
|---|---|
| `organizacion/tipo_unidad_medica` | `tipo_unidad_medica_id`: la posición de la clave en `TIPOS_UNIDAD` (UMF = 30); un tipo nuevo va al final. El CSV ya no lleva la sigla |
| `afiliacion/modalidad` | `modalidad_id`: el número oficial de la modalidad; pensionados (`PE`) = 45. La misma conversión en `afiliacion`, `puesto` y `reglas/*` |
| `organizacion/organo_desconcentrado` | `organo_desconcentrado_id`, también en `subdelegacion` y `unidad_medica` |

## Qué hace cada archivo (`manifiesto.csv`)

| Uso | Archivos | Para qué |
|---|---|---|
| `carga` (14) | `organizacion/{organo_desconcentrado, tipo_unidad_medica, area_medica, subdelegacion, unidad_medica, area_unidad}`, `afiliacion/{modalidad, patron, registro_patronal}`, `laboratorio/{estudio, parametro, detalle_estudio}`, `clinica/{especialidad, medicamento}` | `sql/20_carga_catalogos.sql`, con las columnas del modelo v20 |
| `apoyo` | `geografia/{estado, municipio, codigo_postal, direccion}`, `afiliacion/{fraccion, ocupacion_sinco}`, `laboratorio/estudio_area`, `clinica/{diagnostico, sintoma}` | solo los lee el generador (la base no tiene tablas de estado, municipio ni diagnóstico) |
| `regla` | `afiliacion/puesto`, `reglas/*`, `clinica/triage_*`, `crecimiento`, `imc_menores`, `obesidad`, `signos_normales_menores` | reglas de los datos ficticios; `datos/reglas.py` pasa a vistas `regla_*` las de afiliación (modalidad, grupos de patrones, puestos), métodos, resultados y calendario |
| `referencia` | `afiliacion/afiliacion` y los CSV que se quedan en su zip | no se cargan: las afiliaciones se generan desde cero |
| `apartado` | `apartados/*` | filas que no se cargan, cada una con su motivo |

Cifras de la última corrida: 35 OOAD y 25 UMAE, 133 subdelegaciones, 33 tipos y 1,476 unidades, 21,883 renglones de
`area_unidad`, 566 patrones, 805 registros patronales, 276 fracciones del RACERF, 187 presentaciones de medicamento
(156 sustancias), 74 estudios con 179 parámetros, 1,004 diagnósticos y 1,000 síntomas. El detalle, en `resumen.md`.

Normas: UTF-8 sin BOM, LF, texto en NFC sin espacios sobrantes; fechas `AAAA-MM-DD`; booleanos `true`/`false`.

## Correcciones (bitácora)

| Regla | Qué corrige | Cambios |
|---|---|---:|
| `municipio_nombre_inegi`, `estado_nombre_inegi` | domicilios con el nombre del municipio o del estado distinto del INEGI («Estado de México» → «México»; también en 29 patrones) | 3,891 + 3,087 |
| `cp_de_otro_municipio`, `cp_inexistente` | código postal de otro municipio o que no existe → el más cercano del municipio | 972 + 219 (domicilios), 9 + 5 (patrones) |
| `rfc_digito_verificador` | último carácter del RFC (módulo 11 del SAT) | 466 |
| `amc_b_con_laboratorio`, `amc_c_mayor_capacidad` | filas nuevas de Atención Médica Continua (decisión 4) | 306 + 49 |
| `estado_solo_del_ooad` | las UMAE no llevan estado (el CHECK solo lo permite en las OOAD) | 25 |
| `modalidad_en_registro_imss` | pensionados y continuación voluntaria en un registro de empresa → registro del IMSS | 24 |
| `subdelegacion_sin_fuente_a_la_del_estado` | registros de la subdelegación 75 (Nayarit) → la única de su estado | 6 |
| `facultativo_exclusivo`, `registro_no_vigente` | facultativo con fin de vigencia; afiliación vigente en un registro dado de baja | 9 + 8 |
| `modalidad_34_sin_confirmar` | se quita la modalidad 34 de reglas, grupos, puestos y catálogo | 12 |
| `posologia_de_la_presentacion`, `tipo_de_la_categoria_del_area` | medicamento con su posología; estudio con el tipo de su área | 187, 74 |

## Decisiones del equipo

1. **Modalidades y grupos de patrones.** IMSS: registros 33 y 40; instituciones educativas: 32 y 17; gobiernos: 36, 38 y
   42; empresas: 10, 13, 14, 17, 30, 35, 43 y 44. La continuación voluntaria (40) va en registros de modalidad 40. Las
   reglas salen de `reglas/modalidad.csv` y `reglas/registro_grupo.csv`, y `sql/11` las lee por las vistas
   `regla_modalidad_registro` y `regla_registros` (`datos/reglas.py`).
2. **Modalidad 34 (personas trabajadoras del hogar): apartada.** La LSS (art. 12 fr. IV y arts. 239-A a 239-C, DOF
   16-11-2022) las incluye en el régimen obligatorio, pero ni la LSS ni el RACERF traen el número «34». Queda como «no
   confirmado»: sus 3 patrones, 3 registros y 4 puestos van a `apartados/`.
3. **Subdelegación 75.** No está entre las 133 del IMSS (Informe de Gestión 2018-2024). Sus 6 registros de Nayarit pasan
   a la única subdelegación de su estado; el de la Ciudad de México se aparta.
4. **Criterio de `area_unidad` (decisión del equipo, sin fuente por unidad).** El laboratorio clínico se queda en las 326
   UMF del catálogo final (Colima no tiene ninguna: sus estudios van a un hospital). La Atención Médica Continua pasa de
   25 a **380 UMF** (parámetro `umf_con_amc`, dentro de 350–400; el boletín IMSS 245/2025 que cita el criterio solo
   justifica el orden de magnitud, ~400 UMF de tiempo completo): (a) las 25 que ya la tenían, (b) las 306 UMF con
   laboratorio que faltaban, (c) las 49 de mayor capacidad (número de áreas; empate → menor `unidad_medica_id`: el corte
   cae entre las 35 UMF de 11 áreas) y (d) toda OOAD con al menos una (no hizo falta ninguna). Las filas nuevas van
   después del id 28877, con el piso «Planta Baja - Atención Continua» y estatus «activa»; cada una está en la bitácora.
5. **Medicamentos.** 187 presentaciones (nombre, presentación y vía; la posología, el uso y el riesgo en el embarazo del CNIS 2025 viven en `datos/reglas/medicamentos.csv`, no en la base, desde M6). Se
   corrigieron 9 riesgos que el PR #2 tomó de otra presentación (diclofenaco, metamizol, ácido acetilsalicílico,
   enoxaparina, hidrocortisona, carbonato de calcio, cloruro de sodio). La indometacina cápsula queda en D (CNIS: B hasta
   la semana 30 y D después, se toma la mayor); el CBM 2019 dice B: observación `riesgo_distinto_cbm`.
6. **Direcciones.** 37,368 domicilios (el v18 traía 37,369; uno se aparta por municipio homónimo sin CP que lo aclare)
   con nombres del INEGI y CP del municipio.
7. **Puestos y RFC.** `Estudiante` y `Pensionado` son puestos propios de su modalidad y no llevan código SINCO. Del
   RFC se recalcula el dígito verificador y la validación lo exige. Todo patrón tiene al menos un registro.
8. **Triage.** `ReglasNegocio/01_triage.csv` no se usa (da el Glasgow a un solo color y contradice a
   `triage_colores.csv`). Los cortes son una «adaptación del equipo a partir de la GPC 2013».

## Apartados (no se cargan)

| Qué | Filas | Por qué |
|---|---:|---|
| Patrones | 3 | modalidad 34 sin confirmar |
| Registros patronales | 4 | 3 de modalidad 34; 1 de la subdelegación 75 en la Ciudad de México |
| Afiliaciones | 31 | 16 pensiones duplicadas; 8 continuaciones voluntarias que se traslapan con un empleo o una pensión; 7 sin 52 semanas en 5 años (LSS art. 218) |
| Domicilios | 1 | municipio homónimo o sin códigos postales, y un CP que no lo aclara |

## Qué valida (`--verificar`)

Llaves únicas y referencias existentes; formatos (RFC con dígito verificador, CP, teléfono, correo, número de registro,
fracción de 3 o 4 dígitos, prima); largos que caben en las columnas; CP del patrón dentro de su municipio y estado; la
clase de riesgo del registro es la de su fracción en el RACERF, su modalidad la admite el grupo del patrón y su
subdelegación existe; afiliaciones coherentes (modalidad del registro, vigencias, facultativo exclusivo, art. 218);
`area_unidad` (AMC fija en 380, laboratorio en 326 UMF, ninguna OOAD sin AMC); estudios (tipo del área, rangos de
referencia sin traslapes); medicamentos (una posología con fuente por presentación); triage sin huecos; y que las
columnas de cada archivo de carga sean las de su tabla en `sql/0*.sql`.

## Contraste con fuentes oficiales (consultadas el 10 de diciembre de 2026)

| Catálogo | Filas | Fuente leída | Conteo oficial | Diferencia | Acción |
|---|---:|---|---|---|---|
| OOAD / UMAE | 35 / 25 | [IMSS, Informe de Gestión Gubernamental 2018-2024](https://imss.gob.mx/sites/all/statics/pdf/transparencia/rendicion/IGG-IMSS-2018-2024.pdf) | 35 / 25 | 0 | — |
| Subdelegaciones | 133 | misma | 133 | 0 | la 75 no existe: se reasigna (decisión 3) |
| Unidades de primer nivel | 1,182 | misma (cobertura del SIMF a mediados de 2024) | 1,262 UMF | −80 | **pendiente**: no se inventan |
| Unidades de segundo nivel | 264 | misma | 282 | −18 | **pendiente** |
| Unidades de tercer nivel | 30 | misma | 33 | −3 | **pendiente** |
| Municipios y alcaldías | 2,478 (32 estados) | [INEGI, CNGMD 2024](https://www.inegi.org.mx/contenidos/saladeprensa/boletines/2026/cngmd/CNGMD_25.pdf) | 2,478 | 0 | — |
| Fracciones y clases de riesgo | 276 | [RACERF, art. 196](https://www.diputados.gob.mx/LeyesBiblio/regley/Reg_LSS_MACERF.pdf) (última reforma DOF 15-07-2005) | 276 | 0 diferencias de clase | `fraccion.csv` es el catálogo completo |
| Modalidades | 15 | [LSS](https://www.diputados.gob.mx/LeyesBiblio/pdf/LSS.pdf) (última reforma DOF 15-01-2026), arts. 12, 13, 218, 219 y 239-A a 239-C | — | el «34» no aparece | decisión 2 |
| Medicamentos | 187 presentaciones, 170 claves | [CNIS 2025](https://dof.gob.mx/2025/SALUD/SALUD_260425.pdf) (DOF 26-04-2025) | 2,636 claves | las 170 claves existen en el CNIS | los niveles A y B quedan pendientes |
| Códigos postales | 31,851 | SEPOMEX: **localizada, no leída** | — | — | pendiente, sin fuente accesible |
| Diagnósticos CIE-10 | 1,004 | datos.gob.mx, catálogo CIE-10: página leída; el archivo, **localizado, no leído** (403) | — | — | pendiente, sin fuente accesible |
| Directorio de unidades y Memoria Estadística del IMSS | — | **localizada, no leída** (la página bloquea a los clientes automáticos) | — | — | pendiente, sin fuente accesible |

## Pendientes sin fuente accesible

- **Unidades frente al Informe de Gestión:** 80 de primer nivel, 18 de segundo y 3 de tercero (101 en total: 1,476
  contra 1,577). No se agregan unidades inventadas; hace falta el directorio oficial de unidades.
- **Medicamentos nivel A** (≈ +40, los que piden los diagnósticos del catálogo, por ejemplo los antifímicos de la
  tuberculosis) **y nivel B** (≈ 690 del CNIS 2025): cada medicamento nuevo necesita su posología con fuente
  (`complementos/medicamentos_nuevos.csv` está listo y vacío).
- **Modalidad 34:** el número no está en la LSS ni en el RACERF.
- **Colonias y CP:** el archivo de SEPOMEX; el CP solo se valida contra el municipio.
- **CIE-10:** el catálogo oficial completo (el del equipo trae 1,004 renglones).
- **Presentaciones sin clave del CNIS:** 17.
- **Áreas médicas sin ninguna unidad:** 61 Medicina Nuclear, 62 Hemodinamia, 63 Afiliación y Vigencia de Derechos y
  64 Enfermería Especialista en Medicina de Familia no tienen ninguna fila en `area_unidad`. Falta asignarlas a sus
  unidades con fuente; mientras tanto `sql/33_cobertura.sql` no las cuenta (como a las modalidades sin registro).
- **`ReglasNegocio/crecimiento.csv` y `obesidad.csv`** (sexo M/F, IMC por edad) difieren de los de la carpeta de reglas
  (H/M): se conservan como referencia y falta decidir cuál usa el generador.

## Para revisar con el equipo (`observaciones.csv`)

- **AMC:** el corte por capacidad se desempata por `unidad_medica_id` entre 35 UMF de 11 áreas.
- **Colima** no tiene UMF con laboratorio: sus estudios van a un hospital de su OOAD.
- **Registro del IMSS sin criterio:** 7 afiliaciones de la subdelegación 75 pasaron al registro 669 sin criterio geográfico.
- **Registros sin afiliaciones:** 81. **Indometacina:** D (CNIS) frente a B (CBM 2019).
- **Modalidades 35 y 44 en personas morales** y **36 en instituciones federales** (UNAM, IPN, UAM): ver la LSS, art. 13.
