# Cambio de llaves: toda PK es `tabla_id` entera y autoincremental (11 dic, orden del usuario)

Se aplica DIRECTO sobre la base del millón (no se regenera) y en todo el repositorio. Tabla de equivalencias:

| Tabla | Antes | Después |
|---|---|---|
| empleado | `matricula` VARCHAR(12) PK (`'F0000123'`) | `empleado_id` SERIAL PK (`123` = los dígitos de la matrícula). La columna `matricula` deja de existir |
| cita, nota_medica, medico_trata | `empleado_matricula` VARCHAR(12) FK | `empleado_id` INTEGER FK |
| detalle_solicitud | `empleado_realiza_matricula`, `empleado_libera_matricula` | `empleado_realiza_id`, `empleado_libera_id` INTEGER FK |
| modalidad | `clave` VARCHAR(5) PK (`'10'`, `'PE'`) | `modalidad_id` SERIAL PK = número oficial del IMSS (10, 13, 14, 17, 30, 32, 33, 35, 36, 38, 40, 42, 43, 44); pensionados (antes `'PE'`) = **45**. Ya no hay columna `clave` |
| afiliacion | `modalidad_clave` VARCHAR(5) FK | `modalidad_id` INTEGER FK (`'10'` → `10`, `'PE'` → `45`) |
| tipo_unidad_medica | `clave` VARCHAR(10) PK (`'UMF'`) | `tipo_unidad_medica_id` SERIAL PK, numerado en el orden de `datos/catalogos/organizacion/tipo_unidad_medica.csv` (abajo). Ya no hay columna `clave`; queda `nombre` |
| unidad_medica | `tipo_unidad_medica_clave` FK; `organo_id` FK | `tipo_unidad_medica_id` INTEGER FK; `organo_desconcentrado_id` INTEGER FK |
| organo_desconcentrado | `organo_id` SERIAL PK | `organo_desconcentrado_id` SERIAL PK (mismo valor) |
| subdelegacion | `ooad_id` FK | `organo_desconcentrado_id` FK |
| receta, solicitud_estudio | `folio` VARCHAR(20) UQ (`'FIC-R00000001'`) | **se quita**: el folio es el ID (`receta_id` = número del folio) |
| incapacidad | `serie_folio` VARCHAR(20) UQ | **se quita**: el folio es `incapacidad_id` |

Sin cambio: `estudio_laboratorio.estudio_id` y `estudio_gabinete.estudio_id` (subtipos: su PK es el ID del estudio, diseño M3),
`beneficiario.titular_id`/`familiar_id` (dos papeles hacia derechohabiente). Resultado: 40 tablas, 276 columnas, 52 FK.

`tipo_unidad_medica_id`: 1 BS · 2 CCSM · 3 CEXT · 4 HCARD · 5 HESP · 6 HGO · 7 HGOMF · 8 HGO_UMAE · 9 HGP · 10 HGPMF ·
11 HGP_UMAE · 12 HGR · 13 HGRMF · 14 HGS · 15 HGSMF · 16 HGZ · 17 HGZMF · 18 HG_UMAE · 19 HINF · 20 HONCO · 21 HORTO ·
22 HPED · 23 HPSIQ · 24 HPSIQMF · 25 HTO · 26 LRCE · 27 UCMA · 28 UDDX · 29 UMAA · 30 UMF · 31 UMF/UMAA · 32 UMFH · 33 UMFR.
Donde el SQL comparaba con una sigla se usa el número con la sigla en comentario: `tipo_unidad_medica_id = 30  -- UMF`.

Nombres de índices y restricciones: siguen la regla de siempre con la columna nueva (`ix_cita_empleado_id`,
`fk_cita_empleado`, `ck_detalle_solicitud_realiza`…); las que eran de los folios desaparecen (`uq_receta_folio`…).
Secuencias: `empleado_empleado_id_seq`, `modalidad_modalidad_id_seq`, `tipo_unidad_medica_tipo_unidad_medica_id_seq`,
`organo_desconcentrado_organo_desconcentrado_id_seq`.

## Reparto (cada quien sus archivos; nadie corre construir.py ni montar_completa.py; nadie toca la base del millón)

| Quién | Archivos |
|---|---|
| Coordinador | `sql/01`–`10` (estructura), `sql/11_reglas.sql`, `sql/13_revision.sql`, `sql/14_carga_masiva.sql`, `datos/reglas.py` y `sql/12_reglas_datos.sql`, `construir.py`; migración de la base del millón y de la de prueba |
| Balance de población C1 | `datos/generar_datos_inventados.py`, `datos/exportar_sql_puro.py`, `sql/22_carga_masiva.sql`; después, regenerar `datos/csv_basica` y `sql/21` (cuando el coordinador avise) |
| bases-de-datos-imss-41 | Validaciones: `sql/12_vistas.sql`, `sql/30`–`36`, `sql/39`, `sql/31_pruebas_reglas.sql`, y las consultas de `Desarrollo/nuevos-alcances/validar_millon*` |
| bases-de-datos-imss-23 | Catálogos (`datos/depurar_catalogos.py`, `datos/catalogos/**` csv, `sql/20_carga_catalogos.sql`, `docs/catalogos.md`), diagramas (`modelo/*.drawio` v20, `Desarrollo/diagrama/*v21*`, `datos/verificar_modelo.py` si hace falta) y docs (`docs/*.md`, `README.md`, `Desarrollo/12_guia_relacional_v20.md`) |
