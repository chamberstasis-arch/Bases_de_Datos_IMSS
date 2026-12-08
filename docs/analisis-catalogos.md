# Análisis de campo de los catálogos

> Archivo generado por `datos/analizar_catalogos.py` a partir de `Catalogos_BD_IMSS_v15-20261204T065624Z-1-001.zip` y de la base cargada. No editar a mano.

Cada tabla de `01_carga_directa_postgresql` se cargó en la base, con todas sus restricciones y
disparadores, después de restaurar los formatos de la sección 1.

## 0. Resumen

| Medida | Resultado |
|---|---|
| Tablas del zip cargadas completas | 11 de 15 |
| Filas del zip cargadas | 31,198 de 31,159 |
| Columnas con formato alterado por Excel | 5 (en 3 tablas) |
| Columnas del zip que no se cargan en su tabla | 1 |
| Columnas del modelo que la hoja no trae | 8: organo_desconcentrado.tipo, organo_desconcentrado.nombre_director, organo_desconcentrado.telefono, organo_desconcentrado.estado, organo_desconcentrado.especialidad_principal, parametro.sexo, parametro.edad_min, parametro.edad_max |

## 1. Formatos que Excel alteró

El README del zip dice CSV con UTF-8, pero las hojas son `.xlsx`: Excel convirtió algunos textos en números.
`preparar_datos_zip.py` los restaura (no cuentan como cambio de dato).

| Tabla | Columna | Celdas | De | Qué pasó |
|---|---|---|---|---|
| patron | codigo_postal | 50 | 500 | código postal sin el cero inicial (Excel lo guardó como número) |
| patron | telefono | 500 | 500 | número en notación científica (p. ej. 4.499139022E9) |
| subdelegacion | telefono | 134 | 134 | número en notación científica (p. ej. 4.499139022E9) |
| unidad_medica | codigo_postal | 75 | 1487 | código postal sin el cero inicial (Excel lo guardó como número) |
| unidad_medica | telefono | 1346 | 1487 | número en notación científica (p. ej. 4.499139022E9) |

## 2. Columnas del zip que no se cargan en su tabla

| Tabla | Columna del zip |
|---|---|
| estudio | tipo |

## 3. Perfil por columna (lo cargado)

«Largo» es el máximo encontrado contra el límite del modelo. Todas las filas cumplen los `CHECK`, `UNIQUE`,
llaves foráneas y disparadores.

| Tabla | Columna | Tipo | Obligatoria | Nulos | Distintos | Largo |
|---|---|---|---|---|---|---|
| organo_desconcentrado | organo_id | integer | sí | 0 | 60 | 2 |
| organo_desconcentrado | tipo | varchar(4) | sí | 0 | 2 | 4 / 4 |
| organo_desconcentrado | nombre | varchar(120) | sí | 0 | 60 | 104 / 120 |
| organo_desconcentrado | nombre_director | varchar(120) |  | 25 | 35 | 47 / 120 |
| organo_desconcentrado | telefono | varchar(15) |  | 0 | 57 | 10 / 15 |
| organo_desconcentrado | estado | varchar(40) |  | 25 | 32 | 31 / 40 |
| organo_desconcentrado | especialidad_principal | varchar(80) |  | 35 | 9 | 41 / 80 |
| tipo_unidad_medica | tipo_unidad_medica_id | integer | sí | 0 | 36 | 2 |
| tipo_unidad_medica | clave | varchar(10) | sí | 0 | 36 | 8 / 10 |
| tipo_unidad_medica | nombre | varchar(80) | sí | 0 | 36 | 69 / 80 |
| tipo_unidad_medica | nivel_atencion | smallint | sí | 0 | 3 | 1 |
| area_medica | area_medica_id | integer | sí | 0 | 58 | 2 |
| area_medica | nombre | varchar(80) | sí | 0 | 58 | 47 / 80 |
| area_medica | descripcion | text |  | 0 | 58 | 123 |
| area_medica | categoria | varchar(20) | sí | 0 | 8 | 17 / 20 |
| area_medica | admite_camas | boolean | sí | 0 | 2 | 5 |
| bloque | bloque_id | integer | sí | 0 | 34 | 2 |
| bloque | nombre | varchar(80) | sí | 0 | 34 | 27 / 80 |
| parametro | parametro_id | integer | sí | 0 | 150 | 3 |
| parametro | nombre | varchar(80) | sí | 0 | 134 | 53 / 80 |
| parametro | unidad_medida | varchar(20) |  | 0 | 36 | 13 / 20 |
| parametro | sexo | character(1) | sí | 0 | 3 | 1 / 1 |
| parametro | edad_min | smallint | sí | 0 | 2 | 2 |
| parametro | edad_max | smallint |  | 149 | 1 | 2 |
| parametro | valor_ref_min | numeric(10,3) |  | 37 | 62 | 7 |
| parametro | valor_ref_max | numeric(10,3) |  | 37 | 80 | 8 |
| parametro | valor_ref_texto | varchar(80) |  | 0 | 133 | 75 / 80 |
| patron | patron_id | integer | sí | 0 | 501 | 3 |
| patron | rfc | varchar(13) | sí | 0 | 501 | 12 / 13 |
| patron | razon_social | varchar(150) | sí | 0 | 501 | 63 / 150 |
| patron | calle | varchar(120) | sí | 0 | 434 | 52 / 120 |
| patron | numero_exterior | varchar(10) | sí | 0 | 327 | 10 / 10 |
| patron | colonia | varchar(80) | sí | 0 | 414 | 50 / 80 |
| patron | codigo_postal | character(5) | sí | 0 | 458 | 5 / 5 |
| patron | ciudad | varchar(80) |  | 0 | 180 | 52 / 80 |
| patron | municipio | varchar(80) | sí | 0 | 117 | 26 / 80 |
| patron | estado | varchar(40) | sí | 0 | 32 | 31 / 40 |
| patron | telefono | varchar(15) |  | 1 | 500 | 10 / 15 |
| patron | correo_electronico | varchar(100) |  | 1 | 452 | 41 / 100 |
| modalidad | modalidad_id | integer | sí | 0 | 16 | 2 |
| modalidad | clave | varchar(5) | sí | 0 | 16 | 2 / 5 |
| modalidad | regimen | varchar(20) | sí | 0 | 2 | 11 / 20 |
| modalidad | descripcion | text |  | 0 | 16 | 213 |
| modalidad | permite_beneficiarios | boolean | sí | 0 | 2 | 5 |
| medicamento | medicamento_id | integer | sí | 0 | 187 | 3 |
| medicamento | nombre | varchar(120) | sí | 0 | 156 | 51 / 120 |
| medicamento | presentacion | varchar(80) | sí | 0 | 123 | 44 / 80 |
| medicamento | via_administracion | varchar(20) | sí | 0 | 10 | 13 / 20 |
| especialidad | especialidad_id | integer | sí | 0 | 75 | 2 |
| especialidad | nombre | varchar(80) | sí | 0 | 75 | 49 / 80 |
| unidad_medica | unidad_medica_id | integer | sí | 0 | 1487 | 4 |
| unidad_medica | tipo_unidad_medica_id | integer | sí | 0 | 36 | 2 |
| unidad_medica | organo_id | integer | sí | 0 | 60 | 2 |
| unidad_medica | numero_unidad | varchar(10) | sí | 0 | 1487 | 9 / 10 |
| unidad_medica | nombre | varchar(120) | sí | 0 | 1485 | 80 / 120 |
| unidad_medica | hora_apertura | time |  | 0 | 2 | 8 |
| unidad_medica | hora_cierre | time |  | 0 | 2 | 8 |
| unidad_medica | calle | varchar(120) | sí | 0 | 1116 | 102 / 120 |
| unidad_medica | numero_exterior | varchar(10) | sí | 0 | 424 | 10 / 10 |
| unidad_medica | colonia | varchar(80) | sí | 0 | 1168 | 47 / 80 |
| unidad_medica | codigo_postal | character(5) | sí | 0 | 1326 | 5 / 5 |
| unidad_medica | ciudad | varchar(80) |  | 0 | 916 | 53 / 80 |
| unidad_medica | municipio | varchar(80) | sí | 0 | 734 | 49 / 80 |
| unidad_medica | estado | varchar(40) | sí | 0 | 32 | 31 / 40 |
| unidad_medica | telefono | varchar(15) |  | 141 | 1277 | 10 / 15 |
| estudio | estudio_id | integer | sí | 0 | 74 | 2 |
| estudio | area_medica_id | integer | sí | 0 | 8 | 2 |
| estudio | nombre | varchar(120) | sí | 0 | 74 | 62 / 120 |
| estudio | preparacion | text |  | 0 | 74 | 211 |
| subdelegacion | subdelegacion_id | integer | sí | 0 | 134 | 3 |
| subdelegacion | ooad_id | integer | sí | 0 | 35 | 2 |
| subdelegacion | nombre | varchar(120) | sí | 0 | 134 | 40 / 120 |
| subdelegacion | municipio | varchar(80) | sí | 0 | 116 | 26 / 80 |
| subdelegacion | telefono | varchar(15) |  | 0 | 132 | 10 / 15 |
| area_unidad | area_unidad_id | integer | sí | 0 | 27496 | 5 |
| area_unidad | unidad_medica_id | integer | sí | 0 | 1487 | 4 |
| area_unidad | area_medica_id | integer | sí | 0 | 58 | 2 |
| area_unidad | piso_ala | varchar(40) |  | 0 | 45 | 32 / 40 |
| area_unidad | estatus | varchar(15) | sí | 0 | 1 | 6 / 15 |
| detalle_estudio | detalle_estudio_id | integer | sí | 0 | 187 | 3 |
| detalle_estudio | estudio_id | integer | sí | 0 | 44 | 2 |
| detalle_estudio | parametro_id | integer | sí | 0 | 150 | 3 |
| detalle_estudio | bloque_id | integer |  | 15 | 34 | 2 |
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
| Unidades en un estado distinto al de su OOAD | 3 |
| Patrones en un estado distinto al de la OOAD de su registro patronal | 7 |
| Registros patronales sin patrón en el zip (pensiones, incorporación voluntaria), a nombre del IMSS | 35 |
| `numero_unidad` repetidos | 0 |
| Unidades sin ninguna área | 0 |
| Unidades de primer nivel sin Medicina Familiar | UDDX: 10, UMFR: 4, BS: 3, CCSM: 1, LRCE: 1, UCMA: 1 |
| Unidades de primer nivel con áreas que admiten camas | UMFH: 80, UMF/UMAA: 16, UDDX: 10, UMFR: 4, CCSM: 1 |
| Unidades de segundo o tercer nivel sin urgencias | UMAA: 9, CEXT: 2 |
| Estatus de las áreas por unidad | activa: 27496 |
| Estudios de laboratorio sin parámetros | 0 |
| Estudios de gabinete con parámetros | 0 |
| Parámetros que ningún estudio usa | 0 |
| Registros patronales por situación | vigente: 640, suspendido: 39, baja: 24 |
| Prima por clase de riesgo (mín–máx) | clase 1: 0.00500–0.00625, clase 2: 0.01018–0.01300, clase 3: 0.02340–0.02988, clase 4: 0.04200–0.05348, clase 5: 0.06982–0.08707 |
| Modalidades que no permiten beneficiarios | 32, 40 |
| Medicamentos por vía de administración | oral: 119, intravenosa: 29, intramuscular: 12, inhalada: 7, subcutanea: 7, topica: 6, oftalmica: 3, otica: 2, rectal: 1, sublingual: 1 |
| Número del registro patronal reservado | sustituido por uno ficticio |

## 5. Catálogos de apoyo (`03_catalogos_apoyo_poblado`)

No se cargan como tablas; el generador de datos ficticios los usa.

| Catálogo | Filas | Contenido | Uso en el generador |
|---|---|---|---|
| direcciones | 37267 | 32 estados (de 309 a 3187 por estado); 0 no caben en el modelo; 1888 códigos postales sin el cero inicial; 851 con el código de relleno 99999 | calle, colonia, CP y municipio del domicilio (del municipio de su UMF cuando hay); el número se sortea; se descartan los de CP 99999 |
| diagnostico | 1000 | 19 categorías CIE-10 | diagnóstico de cada cita, acorde a sexo y edad (reglas en datos/plantilla.py); de él salen la especialidad, la receta y los estudios |
| sintoma | 1000 | Moderada: 477, Leve: 384, Grave: 139 | motivo y síntomas del mismo sistema que el diagnóstico: leves y moderados en consulta, moderados y graves en urgencias |
| triage_niveles | 5 | rojo, naranja, amarillo, verde, azul | rangos de signos vitales y Glasgow de cada color del triage |
| escala_glasgow | 15 | ocular 1–4, verbal 1–5, motora 1–6 | valida los rangos de los CHECK del triage |
| estudios_gabinete_plantillas | 30 | cubren 30 de 30 estudios de gabinete | método, interpretación (normal o con hallazgo) y tipo de archivo de cada estudio de gabinete |
