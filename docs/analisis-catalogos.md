# Análisis de campo de los catálogos

> Archivo generado por `datos/analizar_catalogos.py` a partir de `Catalogos_BD_IMSS_v18-20261209T165114Z-1-001.zip` y de la base cargada. No editar a mano.

Cada tabla de `01_carga_directa_postgresql` se cargó en la base, con todas sus restricciones y
disparadores (incluidas las reglas de registro patronal, patrón y código postal), después de restaurar los
formatos de la sección 1.

## 0. Resumen

| Medida | Resultado |
|---|---|
| Tablas del zip cargadas completas | 11 de 14 |
| Filas del zip cargadas | 31,114 de 31,124 |
| Archivos CSV con BOM (UTF-8) | 14 de 14 |
| Columnas con ceros iniciales perdidos | 1 (en 1 tablas) |
| Columnas del zip que no se cargan en su tabla | 1 |
| Columnas del modelo que el CSV no trae | 4: medicamento.dosis_maxima_dia, medicamento.uso, medicamento.riesgo_embarazo, estudio.tipo |

## 1. Formatos que se restauran

Los CSV vienen en UTF-8 con BOM, separados por comas y con vacío = NULL. `preparar_datos_zip.py` los copia
sin BOM y solo completa los ceros iniciales que se perdieron (no cuentan como cambio de dato).

| Tabla | Columna | Celdas | De | Qué pasó |
|---|---|---|---|---|
| registro_patronal | fraccion | 20 | 703 | perdió el cero inicial (menos de 3 dígitos); se completa |

## 2. Columnas del zip que no se cargan en su tabla

| Tabla | Columna del zip |
|---|---|
| estudio | area_medica_id |

## 3. Perfil por columna (lo cargado)

«Largo» es el máximo encontrado contra el límite del modelo. Todas las filas cumplen los `CHECK`, `UNIQUE`,
llaves foráneas y disparadores.

| Tabla | Columna | Tipo | Obligatoria | Nulos | Distintos | Largo |
|---|---|---|---|---|---|---|
| organo_desconcentrado | organo_id | integer | sí | 0 | 60 | 2 |
| organo_desconcentrado | tipo | varchar(4) | sí | 0 | 2 | 4 / 4 |
| organo_desconcentrado | nombre | varchar(120) | sí | 0 | 60 | 104 / 120 |
| organo_desconcentrado | nombre_director | varchar(120) |  | 0 | 60 | 39 / 120 |
| organo_desconcentrado | telefono | varchar(15) |  | 0 | 48 | 10 / 15 |
| organo_desconcentrado | estado | varchar(40) |  | 25 | 32 | 31 / 40 |
| organo_desconcentrado | especialidad_principal | varchar(80) |  | 35 | 9 | 49 / 80 |
| tipo_unidad_medica | clave | varchar(10) | sí | 0 | 34 | 8 / 10 |
| tipo_unidad_medica | nombre | varchar(80) | sí | 0 | 34 | 69 / 80 |
| tipo_unidad_medica | nivel_atencion | smallint | sí | 0 | 3 | 1 |
| area_medica | area_medica_id | integer | sí | 0 | 59 | 2 |
| area_medica | nombre | varchar(80) | sí | 0 | 59 | 47 / 80 |
| area_medica | descripcion | text |  | 0 | 59 | 123 |
| area_medica | categoria | varchar(20) | sí | 0 | 8 | 17 / 20 |
| area_medica | admite_camas | boolean | sí | 0 | 2 | 5 |
| parametro | parametro_id | integer | sí | 0 | 179 | 3 |
| parametro | nombre | varchar(80) | sí | 0 | 134 | 53 / 80 |
| parametro | unidad_medida | varchar(20) |  | 27 | 35 | 13 / 20 |
| parametro | sexo | character(1) | sí | 0 | 3 | 1 / 1 |
| parametro | edad_min | smallint | sí | 0 | 12 | 2 |
| parametro | edad_max | smallint |  | 150 | 11 | 2 |
| parametro | valor_ref_min | numeric(10,3) |  | 37 | 68 | 7 |
| parametro | valor_ref_max | numeric(10,3) |  | 37 | 92 | 8 |
| parametro | valor_ref_texto | varchar(80) |  | 0 | 162 | 75 / 80 |
| patron | patron_id | integer | sí | 0 | 501 | 3 |
| patron | rfc | varchar(13) | sí | 0 | 501 | 12 / 13 |
| patron | razon_social | varchar(150) | sí | 0 | 501 | 63 / 150 |
| patron | calle | varchar(120) | sí | 0 | 468 | 52 / 120 |
| patron | numero_exterior | varchar(10) | sí | 0 | 346 | 10 / 10 |
| patron | colonia | varchar(80) | sí | 0 | 430 | 50 / 80 |
| patron | codigo_postal | character(5) | sí | 0 | 478 | 5 / 5 |
| patron | ciudad | varchar(80) |  | 0 | 181 | 52 / 80 |
| patron | municipio | varchar(80) | sí | 0 | 116 | 26 / 80 |
| patron | estado | varchar(40) | sí | 0 | 32 | 31 / 40 |
| patron | telefono | varchar(15) |  | 0 | 501 | 10 / 15 |
| patron | correo_electronico | varchar(100) |  | 0 | 501 | 45 / 100 |
| modalidad | clave | varchar(5) | sí | 0 | 15 | 2 / 5 |
| modalidad | regimen | varchar(20) | sí | 0 | 2 | 11 / 20 |
| modalidad | descripcion | text |  | 0 | 15 | 213 |
| modalidad | permite_beneficiarios | boolean | sí | 0 | 2 | 5 |
| medicamento | medicamento_id | integer | sí | 0 | 187 | 3 |
| medicamento | nombre | varchar(120) | sí | 0 | 156 | 51 / 120 |
| medicamento | presentacion | varchar(80) | sí | 0 | 123 | 44 / 80 |
| medicamento | via_administracion | varchar(20) | sí | 0 | 10 | 13 / 20 |
| medicamento | dosis_maxima_dia | varchar(60) | sí | 0 | 113 | 45 / 60 |
| medicamento | uso | varchar(12) | sí | 0 | 2 | 11 / 12 |
| medicamento | riesgo_embarazo | character(1) | sí | 0 | 5 | 1 / 1 |
| especialidad | especialidad_id | integer | sí | 0 | 75 | 2 |
| especialidad | nombre | varchar(80) | sí | 0 | 75 | 49 / 80 |
| unidad_medica | unidad_medica_id | integer | sí | 0 | 1476 | 4 |
| unidad_medica | tipo_unidad_medica_clave | varchar(10) | sí | 0 | 34 | 8 / 10 |
| unidad_medica | organo_id | integer | sí | 0 | 60 | 2 |
| unidad_medica | numero_unidad | varchar(10) | sí | 0 | 1476 | 9 / 10 |
| unidad_medica | nombre | varchar(120) | sí | 0 | 1475 | 67 / 120 |
| unidad_medica | hora_apertura | time |  | 0 | 2 | 8 |
| unidad_medica | hora_cierre | time |  | 0 | 2 | 8 |
| unidad_medica | calle | varchar(120) | sí | 0 | 1110 | 102 / 120 |
| unidad_medica | numero_exterior | varchar(10) | sí | 0 | 423 | 10 / 10 |
| unidad_medica | colonia | varchar(80) | sí | 0 | 1166 | 47 / 80 |
| unidad_medica | codigo_postal | character(5) | sí | 0 | 1322 | 5 / 5 |
| unidad_medica | ciudad | varchar(80) |  | 0 | 927 | 53 / 80 |
| unidad_medica | municipio | varchar(80) | sí | 0 | 735 | 49 / 80 |
| unidad_medica | estado | varchar(40) | sí | 0 | 32 | 31 / 40 |
| unidad_medica | telefono | varchar(15) |  | 68 | 1337 | 10 / 15 |
| estudio | estudio_id | integer | sí | 0 | 74 | 2 |
| estudio | tipo | varchar(12) | sí | 0 | 2 | 11 / 12 |
| estudio | nombre | varchar(120) | sí | 0 | 74 | 62 / 120 |
| estudio | preparacion | text |  | 0 | 74 | 211 |
| subdelegacion | subdelegacion_id | integer | sí | 0 | 134 | 3 |
| subdelegacion | ooad_id | integer | sí | 0 | 35 | 2 |
| subdelegacion | nombre | varchar(120) | sí | 0 | 134 | 40 / 120 |
| subdelegacion | municipio | varchar(80) | sí | 0 | 117 | 26 / 80 |
| subdelegacion | telefono | varchar(15) |  | 1 | 133 | 10 / 15 |
| area_unidad | area_unidad_id | integer | sí | 0 | 27388 | 5 |
| area_unidad | unidad_medica_id | integer | sí | 0 | 1476 | 4 |
| area_unidad | area_medica_id | integer | sí | 0 | 59 | 2 |
| area_unidad | piso_ala | varchar(40) |  | 0 | 46 | 32 / 40 |
| area_unidad | estatus | varchar(15) | sí | 0 | 1 | 6 / 15 |
| detalle_estudio | detalle_estudio_id | integer | sí | 0 | 229 | 3 |
| detalle_estudio | estudio_id | integer | sí | 0 | 44 | 2 |
| detalle_estudio | parametro_id | integer | sí | 0 | 179 | 3 |
| registro_patronal | registro_patronal_id | integer | sí | 0 | 703 | 3 |
| registro_patronal | patron_id | integer | sí | 0 | 501 | 3 |
| registro_patronal | subdelegacion_id | integer | sí | 0 | 134 | 3 |
| registro_patronal | numero_registro | character(11) | sí | 0 | 703 | 11 / 11 |
| registro_patronal | clase | smallint | sí | 0 | 5 | 1 |
| registro_patronal | fraccion | varchar(5) | sí | 0 | 29 | 3 / 5 |
| registro_patronal | prima | numeric(7,5) | sí | 0 | 472 | 7 |
| registro_patronal | estatus | varchar(12) | sí | 0 | 3 | 10 / 12 |

## 4. Coherencia entre catálogos

| Revisión | Resultado |
|---|---|
| Patrones en un estado distinto al de la OOAD de su registro patronal | 7 |
| Unidades de una OOAD de otro estado (casos reales: Isla de Cedros, San Luis Río Colorado) | UMF 12 Isla de Cedros (Baja California, OOAD Baja California Sur); HGSMF 13 Isla de Cedros (Baja California, OOAD Baja California Sur); UMFH 9 Luis B. Sánchez (Sonora, OOAD Baja California); UMF 38 S. Luis Río Colorado (Sonora, OOAD Baja California); HGS 12 S. Luis Río Colorado (Sonora, OOAD Baja California) |
| Registros patronales del IMSS (pensionados, Seguro de Salud para la Familia, continuación voluntaria) | 35 |
| Registros patronales por modalidad (posiciones 9 y 10 del número) | 10: 555, 32: 109, 33: 35, 38: 4 |
| Patrones por grupo (regla_registros: razón social o RFC) | 32: 39, 33: 1, 38: 1, empresa: 460 |
| Registros patronales de una modalidad que no corresponde a su patrón | 0 |
| Modalidades sin ningún registro patronal que las admita (no se pueden usar) | 13, 14, 17, 30, 35, 36, 42, 43, 44 |
| Fracciones con más de una clase de riesgo | 0 |
| Prefijos de registro (municipio) en más de una subdelegación | 0 |
| Códigos postales de otro estado (patrón y unidad médica) | 0 |
| `numero_unidad` repetidos | 0 |
| Unidades sin ninguna área | 0 |
| Unidades de primer nivel sin Medicina Familiar | UDDX: 10, UMFR: 4, CCSM: 1, LRCE: 1, UCMA: 1 |
| Unidades de primer nivel con áreas que admiten camas | UMFH: 80, UMF/UMAA: 16, UMFR: 4, CCSM: 1, UCMA: 1 |
| Unidades de segundo o tercer nivel sin urgencias | UMAA: 9, BS: 3, CEXT: 2 |
| Estatus de las áreas por unidad | activa: 27388 |
| Estudios de laboratorio sin parámetros | 0 |
| Estudios de gabinete con parámetros | 0 |
| Parámetros que ningún estudio usa | 0 |
| Registros patronales por situación | vigente: 640, suspendido: 39, baja: 24 |
| Prima por clase de riesgo (mín–máx) | clase 1: 0.00500–0.00625, clase 2: 0.01018–0.01300, clase 3: 0.02340–0.02988, clase 4: 0.04200–0.05348, clase 5: 0.06982–0.08707 |
| Modalidades que no permiten beneficiarios | 32, 40 |
| Medicamentos por vía de administración | oral: 119, intravenosa: 29, intramuscular: 12, inhalada: 7, subcutanea: 7, topica: 6, oftalmica: 3, otica: 2, rectal: 1, sublingual: 1 |

## 5. Catálogos de apoyo (`02_catalogos_apoyo_poblado`)

No se cargan como tablas; el generador de datos ficticios los usa.

| Catálogo | Filas | Contenido | Uso en el generador |
|---|---|---|---|
| direcciones | 37369 | 32 estados (de 301 a 3087 por estado); 0 no caben en el modelo; 0 códigos postales de menos de 5 dígitos | calle, colonia, CP y municipio del domicilio (del municipio de su UMF cuando hay); el número se sortea; se descartan los que no caben o cuyo CP no es del estado |
| diagnostico | 1004 | 19 categorías CIE-10 | diagnóstico de cada cita, acorde a sexo y edad (reglas en datos/plantilla.py); de él salen la especialidad, la receta y los estudios |
| sintoma | 1000 | Moderada: 479, Leve: 382, Grave: 139 | motivo y síntomas del mismo sistema que el diagnóstico: leves y moderados en consulta, moderados y graves en urgencias |
| triage_niveles | 5 | rojo (Glasgow 3–8), naranja (Glasgow 9–12), amarillo (Glasgow 13–15), verde (Glasgow 15–15), azul (Glasgow 15–15) | rangos de signos vitales y Glasgow de cada color del triage |
| plantillas_gabinete (datos/, no viene en el zip v18) | 30 | cubren 30 de 30 estudios de gabinete | método, interpretación (normal o con hallazgo) y tipo de archivo de cada estudio de gabinete |
