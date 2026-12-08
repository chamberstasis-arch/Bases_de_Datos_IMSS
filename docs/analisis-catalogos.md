# Análisis de campo de los catálogos v15

> **Corresponde a la versión 15 del modelo** (nombres con esquema). Se regenera al construir con el zip.
>
> Archivo generado por `datos/analizar_catalogos.py` a partir de `Catalogos_BD_IMSS_v15-20261204T065624Z-1-001.zip` y de la base cargada. No editar a mano.

Cada tabla de `01_carga_directa_postgresql` se cargó en la base v15, con todas sus restricciones y
disparadores, después de restaurar los formatos de la sección 1.

## 0. Resumen

| Medida | Resultado |
|---|---|
| Tablas del zip cargadas completas | 16 de 20 |
| Filas del zip cargadas | 31,282 de 31,241 |
| Columnas con formato alterado por Excel | 8 (en 5 tablas) |
| Columnas del zip que v15 modela aparte | 0 |
| Columnas de v15 que el zip no trae | 3: parametro.sexo, parametro.edad_min, parametro.edad_max |

## 1. Formatos que Excel alteró

El README del zip dice CSV con UTF-8, pero las hojas son `.xlsx`: Excel convirtió algunos textos en números.
`preparar_datos_zip.py` los restaura (no cuentan como cambio de dato).

| Tabla | Columna | Celdas | De | Qué pasó |
|---|---|---|---|---|
| ooad | telefono | 35 | 35 | número en notación científica (p. ej. 4.499139022E9) |
| patron | codigo_postal | 50 | 500 | código postal sin el cero inicial (Excel lo guardó como número) |
| patron | telefono | 500 | 500 | número en notación científica (p. ej. 4.499139022E9) |
| subdelegacion | telefono | 134 | 134 | número en notación científica (p. ej. 4.499139022E9) |
| umae | telefono | 25 | 25 | número en notación científica (p. ej. 4.499139022E9) |
| umae | codigo_postal | 9 | 25 | código postal sin el cero inicial (Excel lo guardó como número) |
| unidad_medica | codigo_postal | 75 | 1487 | código postal sin el cero inicial (Excel lo guardó como número) |
| unidad_medica | telefono | 1346 | 1487 | número en notación científica (p. ej. 4.499139022E9) |

## 2. Columnas del zip que v15 modela aparte

Ninguna.

## 3. Perfil por columna (lo cargado)

«Largo» es el máximo encontrado contra el límite de v15. Todas las filas cumplen los `CHECK`, `UNIQUE`,
llaves foráneas y disparadores de v15.

| Tabla | Columna | Tipo v15 | Obligatoria | Nulos | Distintos | Largo |
|---|---|---|---|---|---|---|
| organizacion.organo_desconcentrado | organo_id | integer | sí | 0 | 60 | 2 |
| organizacion.organo_desconcentrado | nombre | varchar(120) | sí | 0 | 60 | 104 / 120 |
| organizacion.tipo_unidad_medica | tipo_unidad_medica_id | integer | sí | 0 | 36 | 2 |
| organizacion.tipo_unidad_medica | clave | varchar(10) | sí | 0 | 36 | 8 / 10 |
| organizacion.tipo_unidad_medica | nombre | varchar(80) | sí | 0 | 36 | 69 / 80 |
| organizacion.tipo_unidad_medica | nivel_atencion | smallint | sí | 0 | 3 | 1 |
| organizacion.area_medica | area_medica_id | integer | sí | 0 | 58 | 2 |
| organizacion.area_medica | nombre | varchar(80) | sí | 0 | 58 | 47 / 80 |
| organizacion.area_medica | descripcion | text |  | 0 | 58 | 123 |
| organizacion.area_medica | categoria | varchar(20) | sí | 0 | 7 | 16 / 20 |
| organizacion.area_medica | admite_camas | boolean | sí | 0 | 2 | 5 |
| laboratorio.bloque | bloque_id | integer | sí | 0 | 34 | 2 |
| laboratorio.bloque | nombre | varchar(80) | sí | 0 | 34 | 27 / 80 |
| laboratorio.parametro | parametro_id | integer | sí | 0 | 150 | 3 |
| laboratorio.parametro | nombre | varchar(80) | sí | 0 | 134 | 53 / 80 |
| laboratorio.parametro | unidad_medida | varchar(20) |  | 0 | 36 | 13 / 20 |
| laboratorio.parametro | sexo | character(1) | sí | 0 | 3 | 1 / 1 |
| laboratorio.parametro | edad_min | smallint | sí | 0 | 2 | 2 |
| laboratorio.parametro | edad_max | smallint |  | 149 | 1 | 2 |
| laboratorio.parametro | valor_ref_min | numeric(10,3) |  | 37 | 62 | 7 |
| laboratorio.parametro | valor_ref_max | numeric(10,3) |  | 37 | 80 | 8 |
| laboratorio.parametro | valor_ref_texto | varchar(80) |  | 0 | 133 | 75 / 80 |
| afiliacion.patron | patron_id | integer | sí | 0 | 501 | 3 |
| afiliacion.patron | rfc | varchar(13) | sí | 0 | 501 | 12 / 13 |
| afiliacion.patron | razon_social | varchar(150) | sí | 0 | 501 | 63 / 150 |
| afiliacion.patron | calle | varchar(120) | sí | 0 | 434 | 52 / 120 |
| afiliacion.patron | numero | varchar(10) | sí | 0 | 327 | 10 / 10 |
| afiliacion.patron | colonia | varchar(80) | sí | 0 | 414 | 50 / 80 |
| afiliacion.patron | codigo_postal | character(5) | sí | 0 | 458 | 5 / 5 |
| afiliacion.patron | ciudad | varchar(80) |  | 0 | 180 | 52 / 80 |
| afiliacion.patron | municipio | varchar(80) | sí | 0 | 117 | 26 / 80 |
| afiliacion.patron | estado | varchar(40) | sí | 0 | 32 | 31 / 40 |
| afiliacion.patron | telefono | varchar(15) |  | 1 | 500 | 10 / 15 |
| afiliacion.patron | correo_electronico | varchar(100) |  | 1 | 452 | 41 / 100 |
| afiliacion.modalidad | modalidad_id | integer | sí | 0 | 16 | 2 |
| afiliacion.modalidad | clave | varchar(5) | sí | 0 | 16 | 2 / 5 |
| afiliacion.modalidad | regimen | varchar(20) | sí | 0 | 2 | 11 / 20 |
| afiliacion.modalidad | descripcion | text |  | 0 | 16 | 213 |
| afiliacion.modalidad | permite_beneficiarios | boolean | sí | 0 | 2 | 5 |
| farmacia.medicamento | medicamento_id | integer | sí | 0 | 187 | 3 |
| farmacia.medicamento | nombre | varchar(120) | sí | 0 | 156 | 51 / 120 |
| farmacia.medicamento | presentacion | varchar(80) | sí | 0 | 123 | 44 / 80 |
| farmacia.medicamento | via_administracion | varchar(20) | sí | 0 | 10 | 13 / 20 |
| personal.especialidad | especialidad_id | integer | sí | 0 | 75 | 2 |
| personal.especialidad | nombre | varchar(80) | sí | 0 | 75 | 49 / 80 |
| expediente.tipo_nota | tipo_nota_id | integer | sí | 0 | 16 | 2 |
| expediente.tipo_nota | nombre | varchar(40) | sí | 0 | 16 | 36 / 40 |
| expediente.tipo_nota | contexto | varchar(15) | sí | 0 | 2 | 9 / 15 |
| incapacidad.ramo_seguro | ramo_seguro_id | integer | sí | 0 | 3 | 1 |
| incapacidad.ramo_seguro | clave | varchar(5) | sí | 0 | 3 | 3 / 5 |
| incapacidad.ramo_seguro | nombre | varchar(60) | sí | 0 | 3 | 18 / 60 |
| incapacidad.ramo_seguro | descripcion | text |  | 0 | 3 | 153 |
| incapacidad.tipo_incapacidad | tipo_incapacidad_id | integer | sí | 0 | 3 | 1 |
| incapacidad.tipo_incapacidad | clave | varchar(5) | sí | 0 | 3 | 3 / 5 |
| incapacidad.tipo_incapacidad | nombre | varchar(60) | sí | 0 | 3 | 11 / 60 |
| incapacidad.tipo_incapacidad | descripcion | text |  | 0 | 3 | 130 |
| organizacion.umae | organo_id | integer | sí | 0 | 25 | 2 |
| organizacion.umae | nombre | varchar(120) | sí | 0 | 25 | 104 / 120 |
| organizacion.umae | director | varchar(120) |  | 25 | 0 | 0 / 120 |
| organizacion.umae | telefono | varchar(15) |  | 0 | 24 | 10 / 15 |
| organizacion.umae | especialidad_principal | varchar(80) |  | 0 | 9 | 41 / 80 |
| organizacion.umae | calle | varchar(120) | sí | 0 | 19 | 41 / 120 |
| organizacion.umae | numero | varchar(10) | sí | 0 | 9 | 4 / 10 |
| organizacion.umae | colonia | varchar(80) | sí | 0 | 17 | 24 / 80 |
| organizacion.umae | codigo_postal | character(5) | sí | 0 | 18 | 5 / 5 |
| organizacion.umae | ciudad | varchar(80) |  | 0 | 10 | 26 / 80 |
| organizacion.umae | municipio | varchar(80) | sí | 0 | 13 | 19 / 80 |
| organizacion.umae | estado | varchar(40) | sí | 0 | 10 | 31 / 40 |
| organizacion.ooad | organo_id | integer | sí | 0 | 35 | 2 |
| organizacion.ooad | nombre | varchar(120) | sí | 0 | 35 | 30 / 120 |
| organizacion.ooad | nombre_director | varchar(120) |  | 0 | 35 | 47 / 120 |
| organizacion.ooad | estado_ubicacion | varchar(40) | sí | 0 | 32 | 31 / 40 |
| organizacion.ooad | telefono | varchar(15) |  | 0 | 33 | 10 / 15 |
| organizacion.unidad_medica | unidad_medica_id | integer | sí | 0 | 1487 | 4 |
| organizacion.unidad_medica | tipo_unidad_medica_id | integer | sí | 0 | 36 | 2 |
| organizacion.unidad_medica | organo_id | integer | sí | 0 | 60 | 2 |
| organizacion.unidad_medica | numero_unidad | varchar(10) | sí | 0 | 1487 | 9 / 10 |
| organizacion.unidad_medica | nombre | varchar(120) | sí | 0 | 1485 | 80 / 120 |
| organizacion.unidad_medica | hora_apertura | time |  | 0 | 2 | 8 |
| organizacion.unidad_medica | hora_cierre | time |  | 0 | 2 | 8 |
| organizacion.unidad_medica | calle | varchar(120) | sí | 0 | 1116 | 102 / 120 |
| organizacion.unidad_medica | numero | varchar(10) | sí | 0 | 424 | 10 / 10 |
| organizacion.unidad_medica | colonia | varchar(80) | sí | 0 | 1168 | 47 / 80 |
| organizacion.unidad_medica | codigo_postal | character(5) | sí | 0 | 1326 | 5 / 5 |
| organizacion.unidad_medica | ciudad | varchar(80) |  | 0 | 916 | 53 / 80 |
| organizacion.unidad_medica | municipio | varchar(80) | sí | 0 | 734 | 49 / 80 |
| organizacion.unidad_medica | estado | varchar(40) | sí | 0 | 32 | 31 / 40 |
| organizacion.unidad_medica | telefono | varchar(15) |  | 141 | 1277 | 10 / 15 |
| laboratorio.estudio | estudio_id | integer | sí | 0 | 74 | 2 |
| laboratorio.estudio | area_medica_id | integer | sí | 0 | 8 | 2 |
| laboratorio.estudio | nombre | varchar(120) | sí | 0 | 74 | 62 / 120 |
| laboratorio.estudio | tipo | varchar(12) | sí | 0 | 2 | 11 / 12 |
| laboratorio.estudio | indicaciones | text |  | 0 | 74 | 211 |
| organizacion.subdelegacion | subdelegacion_id | integer | sí | 0 | 134 | 3 |
| organizacion.subdelegacion | ooad_id | integer | sí | 0 | 35 | 2 |
| organizacion.subdelegacion | nombre | varchar(120) | sí | 0 | 134 | 40 / 120 |
| organizacion.subdelegacion | municipio | varchar(80) | sí | 0 | 116 | 26 / 80 |
| organizacion.subdelegacion | telefono | varchar(15) |  | 0 | 132 | 10 / 15 |
| organizacion.area_unidad | area_unidad_id | integer | sí | 0 | 27496 | 5 |
| organizacion.area_unidad | unidad_medica_id | integer | sí | 0 | 1487 | 4 |
| organizacion.area_unidad | area_medica_id | integer | sí | 0 | 58 | 2 |
| organizacion.area_unidad | piso_ala | varchar(40) |  | 0 | 45 | 32 / 40 |
| organizacion.area_unidad | estatus | varchar(15) | sí | 0 | 1 | 6 / 15 |
| laboratorio.detalle_estudio | detalle_estudio_id | integer | sí | 0 | 189 | 3 |
| laboratorio.detalle_estudio | estudio_id | integer | sí | 0 | 44 | 2 |
| laboratorio.detalle_estudio | parametro_id | integer | sí | 0 | 150 | 3 |
| laboratorio.detalle_estudio | bloque_id | integer |  | 15 | 34 | 2 |
| afiliacion.registro_patronal | registro_patronal_id | integer | sí | 0 | 703 | 3 |
| afiliacion.registro_patronal | patron_id | integer | sí | 0 | 501 | 3 |
| afiliacion.registro_patronal | subdelegacion_id | integer | sí | 0 | 134 | 3 |
| afiliacion.registro_patronal | numero_registro | character(11) | sí | 0 | 703 | 11 / 11 |
| afiliacion.registro_patronal | clase | smallint | sí | 0 | 5 | 1 |
| afiliacion.registro_patronal | fraccion | varchar(5) | sí | 0 | 29 | 3 / 5 |
| afiliacion.registro_patronal | prima | numeric(7,5) | sí | 0 | 472 | 7 |
| afiliacion.registro_patronal | estado | varchar(12) | sí | 0 | 3 | 10 / 12 |

## 4. Coherencia entre catálogos

| Revisión | Resultado |
|---|---|
| Unidades en un estado distinto al de su OOAD | 3 |
| Unidades de una UMAE en otro estado que la UMAE | 0 |
| Patrones en un estado distinto al de la OOAD de su registro patronal | 7 |
| Registros patronales sin patrón en el zip (pensiones, incorporación voluntaria), a nombre del IMSS | 35 |
| `numero_unidad` repetidos | 0 |
| Unidades sin ninguna área | 0 |
| Unidades de primer nivel sin Medicina Familiar | UDDX: 10, UMFR: 4, BS: 3, CCSM: 1, LRCE: 1, UCMA: 1 |
| Unidades de primer nivel con áreas que admiten camas | UMFH: 80, UMF/UMAA: 16, UDDX: 10, UMFR: 4, CCSM: 1 |
| Unidades de segundo o tercer nivel sin urgencias | UMAA: 9, CEXT: 2 |
| Estatus de las áreas por unidad | activa: 27496 |
| Estudios cuyo tipo no es la categoría de su área | 0 |
| Estudios de laboratorio sin parámetros | 0 |
| Estudios de gabinete con parámetros | 0 |
| Parámetros que ningún estudio usa | 0 |
| Registros patronales por situación | vigente: 640, suspendido: 39, baja: 24 |
| Prima por clase de riesgo (mín–máx) | clase 1: 0.00500–0.00625, clase 2: 0.01018–0.01300, clase 3: 0.02340–0.02988, clase 4: 0.04200–0.05348, clase 5: 0.06982–0.08707 |
| Modalidades que no permiten beneficiarios | 32, 40 |
| Tipos de nota por contexto | urgencias: 6, consulta: 10 |
| Medicamentos por vía de administración | oral: 119, intravenosa: 29, intramuscular: 12, inhalada: 7, subcutanea: 7, topica: 6, oftalmica: 3, otica: 2, rectal: 1, sublingual: 1 |
| Número del registro patronal reservado | sustituido por uno ficticio |

## 5. Catálogos de apoyo (`03_catalogos_apoyo_poblado`)

No se cargan como tablas; el generador de datos ficticios los usa.

| Catálogo | Filas | Contenido | Uso en el generador |
|---|---|---|---|
| direcciones | 37267 | 32 estados (de 309 a 3187 por estado); 0 no caben en v15; 1888 códigos postales sin el cero inicial; 851 con el código de relleno 99999 | calle, colonia, CP y municipio del domicilio (del municipio de su UMF cuando hay); el número se sortea; se descartan los de CP 99999 |
| diagnostico | 1000 | 19 categorías CIE-10 | diagnóstico de cada cita, acorde a sexo y edad (reglas en datos/plantilla.py); de él salen la especialidad, la receta y los estudios |
| sintoma | 1000 | Moderada: 477, Leve: 384, Grave: 139 | motivo y síntomas del mismo sistema que el diagnóstico: leves y moderados en consulta, moderados y graves en urgencias |
| triage_niveles | 5 | rojo, naranja, amarillo, verde, azul | rangos de signos vitales y Glasgow de cada color del triage |
| escala_glasgow | 15 | ocular 1–4, verbal 1–5, motora 1–6 | valida los rangos de los CHECK del triage |
| estudios_gabinete_plantillas | 30 | cubren 30 de 30 estudios de gabinete | método, interpretación (normal o con hallazgo) y tipo de archivo de cada estudio de gabinete |
