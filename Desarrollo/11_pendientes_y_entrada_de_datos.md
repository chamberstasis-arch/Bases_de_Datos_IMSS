# Pendientes de datos y cómo entran

Lo que la base todavía no tiene resuelto con una fuente real, repartido en secciones para que el equipo lo tome. Para
cada punto: qué falta, la evidencia, **dónde entra el dato** y **qué lo valida**. Los números salen de
`sql/34_pendientes.sql` (con la carga básica; los de catálogos del zip no dependen del volumen).

Sirve de mapa: el modelo (v20) **no necesita cambios** para recibir estos datos. Los pendientes que sí tocarían el
modelo (signos vitales de módulo, regla de las 72 horas, sustancias del medicamento) esperan al profesor y están en
[`12_guia_relacional_v20.md`](12_guia_relacional_v20.md).

## Cómo entra un dato nuevo

| Qué | Dónde se edita | Cómo se aplica | Qué lo valida |
|---|---|---|---|
| Un catálogo oficial (unidades, patrones, registros, estudios, medicamentos…) | el zip `Catalogos_BD_IMSS_v18-*.zip` de la raíz (se toma el más reciente) | `python3 construir.py --temporal` | `preparar_datos_zip.py` exige las columnas del modelo; los CHECK, FK y disparadores al cargar; las 119 verificaciones |
| Una regla de los datos (puestos, registros, edades, medicamentos…) | `datos/reglas/*.csv` (con **nombres y claves**, nunca IDs) | `python3 datos/reglas.py` (`construir.py` ya lo hace) | la revisión comprueba que cada regla apunte a algo del catálogo: si un nombre no coincide, **da error** en vez de dejar de aplicarse |
| Plantillas de gabinete | `datos/plantillas_gabinete.csv` | `construir.py` | `datos/analizar_catalogos.py` (cobertura de los 30 estudios) |
| Texto libre y listas del generador | `datos/plantilla.py` | `construir.py` regenera la carga básica | las verificaciones clínicas (`fn_revisar_clinica`) |
| Fechas, volumen y probabilidades | constantes de `datos/generar_datos_inventados.py` (`INICIO`, `AHORA`, `HORIZONTE`, `PERSONAS_POR_UMF`…) | `construir.py` | todas las verificaciones; `sql/34_pendientes.sql` para la ventana de fechas |

Para ver el estado en cualquier momento, sobre la base ya cargada:

```
psql -d imss -f sql/34_pendientes.sql      # lo que falta, por sección (pendiente / ok)
psql -d imss -f sql/30_verificacion.sql    # lo que debe dar 0
```

Cada renglón de `34_pendientes.sql` pasa de `pendiente` a `ok` cuando entra el dato; la lista se acorta sola.

## 1. Afiliación y patrones

| Qué falta | Evidencia | Dónde entra | Fuente sugerida |
|---|---|---|---|
| Registros patronales de las modalidades 13, 14, 17, 30, 35, 36, 42, 43 y 44 | 9 de las 15 modalidades no se pueden usar: ningún registro las admite | `registro_patronal` del zip y `datos/reglas/modalidad_registro.csv` | LSS (régimen obligatorio, arts. 13 y 218) |
| Cómo se registran de verdad la continuación voluntaria (40) y los pensionados (PE) | hoy se aceptan en los registros del IMSS (33) por decisión del equipo, no por fuente | `modalidad_registro.csv` | LSS art. 218 y trámites del IMSS |
| Registros de gobierno (38) | 4 registros, todos de Veracruz: 31 estados sin ninguno | `registro_patronal` y `patron` del zip | convenios de incorporación voluntaria |
| Instituciones con seguro facultativo (32) | se reconocen por cómo empieza la razón social (regla nuestra) | `datos/reglas/registros.csv` | lista oficial de instituciones públicas |
| Nombre y clase de las 29 fracciones | cada una trae una sola clase (bien); no se verificó el nombre, en especial la 990 (los 35 registros del IMSS) y la 921 | `registro_patronal` del zip | Catálogo de Actividades del RACERF, art. 196 |
| Puestos por actividad | 146 filas armadas por inicio de fracción; la 990 no tiene puestos propios | `datos/reglas/puestos.csv` | SINCO del INEGI |
| 7 patrones que viven en otro estado que la delegación de su registro | pueden ser reales (oficinas centrales) | `patron` y `registro_patronal` del zip | confirmar los 7 |
| Prima por clase (prioridad baja) | los rangos del zip rodean la media de cada clase; no se exigen | `registro_patronal.prima` | LSS art. 73 |

## 2. Unidades médicas

| Qué falta | Evidencia | Dónde entra |
|---|---|---|
| Tipos CAPRE y UM_COVID | no tienen ninguna unidad: quitarlos o dar unidades | `tipo_unidad_medica`, `unidad_medica` del zip |
| Teléfonos | 68 unidades sin teléfono | `unidad_medica` del zip |
| Responsable de cada delegación | las 35 OOAD tienen uno; donde fue suspendido y no hay otro, va **el más reciente** (verificar cada uno) | `organo_desconcentrado.nombre_director` del zip |
| Casos raros por confirmar | 17 unidades de primer nivel sin Medicina Familiar (UDDX, UMFR, CCSM, LRCE, UCMA); 14 de segundo o tercer nivel sin urgencias (UMAA, BS, CEXT); 102 de primer nivel con camas (UMFH, entre otras) | `area_unidad` del zip |
| Servicios reales de cada unidad | `area_unidad` es una plantilla: los mismos pisos y áreas en todas, todos «activa» | `area_unidad` del zip |
| Horarios | solo hay dos: 08:00–20:00 y 24 horas | `unidad_medica` del zip |

## 3. Laboratorio y gabinete

| Qué falta | Evidencia | Dónde entra |
|---|---|---|
| Perfil Prenatal con los rangos de hombres y de niños | 7 renglones (hemoglobina, hematocrito, leucocitos) que nunca se usan; la cobertura los exime | `detalle_estudio` del zip (quitarlos) |
| Plantillas de gabinete oficiales (método, interpretación normal y con hallazgo, tipo de archivo) | el v18 ya no las trae: se conservan las del v15 (30 estudios) | `datos/plantillas_gabinete.csv` |
| Sexo y edad de cada estudio | 15 reglas armadas a mano (mastografía, antígeno prostático…) | `datos/reglas/estudios.csv` |
| Beta-hCG en hombres | se dejó como marcador de tumor de testículo; que lo confirme alguien de laboratorio | `datos/reglas/estudios.csv` |
| Nombres de estudio más específicos | la reunión lo pidió; hoy no hay nombres repetidos | `estudio` del zip |
| Quién libera y métodos de laboratorio | listas escritas a mano (`LIBERA`, `METODOS_LABORATORIO`) | `datos/generar_datos_inventados.py`, `datos/plantilla.py` |

## 4. Clínica

Los ID de estas listas siguen apuntando al nombre correcto, pero **ningún clínico las ha validado**. Dependen del ID
del medicamento o del estudio (hoy, hasta 187 y 74): si el zip renumera, se descuadran.

| Qué falta | Evidencia | Dónde entra |
|---|---|---|
| Medicamento por diagnóstico y por categoría | listas a mano en `plantilla.py` (`MEDICAMENTOS_POR_CLAVE`, `MEDICAMENTOS_POR_CATEGORIA`) | `datos/plantilla.py`; fuente: Guías de Práctica Clínica |
| Estudios por diagnóstico | `ESTUDIOS_POR_CLAVE`, `ESTUDIOS_POR_CATEGORIA` | `datos/plantilla.py` |
| Medicamentos y estudios de urgencias | `URGENCIAS_MEDICAMENTOS`, `URGENCIAS_INYECTABLES` | `datos/plantilla.py` |
| Edad, frecuencia y diagnóstico de cada medicamento | 73 de 187 medicamentos no tienen regla | `datos/reglas/medicamentos.csv`; fuente: Cuadro Básico |
| Sustancias activas | 9 medicamentos con varias en el nombre (« / »); decidir si van en su propia columna | decisión del profesor |
| Edad de los diagnósticos | solo 74 de 1,004 tienen regla | `datos/reglas/diagnosticos_edad.csv` |
| Frecuencia de los padecimientos crónicos por edad | sin fuente | `datos/reglas/padecimientos.csv`; fuente sugerida: ENSANUT |
| Especialidad que atiende cada categoría | `AREA_ESPECIALIDAD`, `AREA_HOSPITAL` | `datos/plantilla.py` |
| Triage: color según la gravedad | `COLOR_POR_GRAVEDAD` sin fuente | `datos/generar_datos_inventados.py` |
| Niños y obesidad | presión y frecuencia por edad, talla por edad, grados de IMC | `datos/reglas/signos_vitales.csv`, `crecimiento.csv`, `obesidad.csv`; fuente: OMS |
| Horas de cada turno y días de consulta | **Respaldado** (trámite IMSS-03-011 y Catálogo de servicios de UMF): consulta de medicina familiar de lunes a viernes en días hábiles, turno matutino 8:00 a 14:00 y vespertino 14:00 a 20:00; afiliación hasta las 19:30; «algunas UMF» atienden sábados y domingos (desde 2025, unas 400 «unidades de tiempo completo», de 7:00 a 23:00 según la unidad); Atención Médica Continua y urgencias, 24 horas todos los días. Ley Federal del Trabajo, arts. 60 y 61: jornada diurna de 6 a 20 h (máximo 8 h), nocturna de 20 a 6 h (7 h), mixta 7.5 h. **Sin fuente:** las horas de los turnos de un hospital (hoy matutino 7 a 14, vespertino 14 a 21, nocturno 21 a 7 en `turnos.csv`, que es inventado: lo respaldado es 8 a 14 y 14 a 20, y el nocturno de 10 h pasa las 7 h de la ley), las del laboratorio y las de gabinete (las citas de laboratorio caen de 7 a 10 h y 22 % de ellas antes de que abra su unidad), los días festivos (hoy se consulta también en los de descanso obligatorio, art. 74 de la ley) y el fin de semana de las unidades de tiempo completo | `datos/reglas/turnos.csv`, `parametros.csv` |
| Referencia a especialidad | el generador manda a especialidad al 18 % de las consultas sin exigir una consulta previa de medicina familiar: en la básica, 36 de 145 pacientes con especialidad no la tienen antes | `consulta()` en `datos/generar_datos_inventados.py`; no es una regla de la revisión |
| Unidad de `detalle_receta.cantidad` | el modelo no dice si son envases o piezas; el generador pone 1 a 3 y no se puede comparar con la frecuencia y los días | decisión del profesor |

## 5. Pendientes de la reunión del 8 de diciembre

| Tema | Estado | Qué falta |
|---|---|---|
| Rango de fechas | **pendiente**: 28,241 de 29,819 citas quedan fuera de enero de 2026 – febrero de 2027 (los datos van de 2000 a mayo de 2027) | cambiar `INICIO`, `AHORA` y `HORIZONTE` en el generador y regenerar las cargas |
| Regla de las 72 horas | 0 recetas pasan de 72 h hoy (la mayor demora es de 46 h) | decidir si es restricción (`fecha_surtido <= fecha_expedicion + 72 h`) o política de la aplicación |
| Escenarios de familia | cubiertos en la básica (solos, con pareja, con 1, 2 o 3 hijos, con padres, y combinaciones) | comprobar las combinaciones raras con el millón |
| Responsable de la delegación | las 35 OOAD tienen responsable | ver sección 2 |
| Nombres de estudios | sin repetidos | ver sección 3 |
| Sustancias de los medicamentos | ver sección 4 | decisión del profesor |
| Estudio y área | **resuelto en el v20**: el estudio guarda su `tipo`, no un área; el área sale de las citas (los 1,791 estudios hechos en la misma urgencia no son error) | confirmarlo con el profesor: [`09`](09_reunion_08_dic.md) § 2.4 |

## 6. Texto libre de las notas

Lo que se pidió validar y agrupar. No lo ve la base (son listas del generador): hay que revisarlo a mano contra la
NOM-004 y agruparlo por especialidad. Todo en `datos/plantilla.py`: `SINTOMAS_FRASES`, `CONTROL_FRASES`,
`PRONOSTICOS`, `RECOMENDACIONES`, `INDICACIONES_EGRESO` y `MOTIVOS_CAMBIO_CAMA`. Además, los 1,004 diagnósticos y los
1,000 síntomas del catálogo de apoyo del zip: validarlos y agruparlos por aparato o especialidad.

## 7. Personas, folios y volumen

| Qué falta | Hoy | Dónde |
|---|---|---|
| Formatos reales de folio | inventados: matrícula `F0000001`, receta `FIC-R…`, solicitud `FIC-S…`, incapacidad `FIC-I…` (el `FIC` evita confundirlos con reales) | `datos/generar_datos_inventados.py` |
| Nombres, apellidos y tipos de sangre | listas sin fuente (reparto de tipos: O+ 59 %, A+ 24 %…) | `datos/plantilla.py`; fuente: INEGI, RENAPO |
| Volumen | 6,000 derechohabientes por UMF, 1,500 por consultorio, 8 % de citas con incapacidad | constantes del generador; fuente: Memoria Estadística del IMSS |
| Direcciones | 37,543 en el catálogo de apoyo; 174 se descartan (código postal de otro estado o demasiado largas) | zip (catálogo de apoyo) |

## Lo que ya está verificado

Directores y teléfonos de las OOAD, códigos postales por estado, la estructura del registro patronal y la clave de
modalidad (dígitos 9 y 10), y las cinco unidades cuya delegación queda en otro estado (Isla de Cedros, Luis B. Sánchez y
San Luis Río Colorado: casos reales).
