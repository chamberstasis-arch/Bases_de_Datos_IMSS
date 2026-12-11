# Resumen de la depuración

Generado por `datos/depurar_catalogos.py`; no se edita a mano. Las decisiones y el significado de cada archivo están en
[`docs/catalogos.md`](../../docs/catalogos.md).

## Archivos

| Archivo | Filas |
|---|---:|
| `geografia/estado.csv` | 32 |
| `geografia/municipio.csv` | 2,478 |
| `geografia/codigo_postal.csv` | 31,851 |
| `geografia/direccion.csv` | 37,368 |
| `organizacion/area_medica.csv` | 64 |
| `organizacion/organo_desconcentrado.csv` | 60 |
| `organizacion/subdelegacion.csv` | 133 |
| `organizacion/tipo_unidad_medica.csv` | 33 |
| `organizacion/unidad_medica.csv` | 1,476 |
| `organizacion/area_unidad.csv` | 21,922 |
| `afiliacion/patron.csv` | 566 |
| `afiliacion/registro_patronal.csv` | 805 |
| `afiliacion/fraccion.csv` | 276 |
| `afiliacion/afiliacion.csv` | 9,975 |
| `afiliacion/ocupacion_sinco.csv` | 111 |
| `afiliacion/puesto.csv` | 189 |
| `afiliacion/modalidad.csv` | 15 |
| `laboratorio/estudio.csv` | 631 |
| `laboratorio/estudio_laboratorio.csv` | 469 |
| `laboratorio/estudio_gabinete.csv` | 162 |
| `laboratorio/equivalencia_estudio.csv` | 74 |
| `laboratorio/estudio_area.csv` | 631 |
| `laboratorio/parametro.csv` | 668 |
| `laboratorio/detalle_estudio.csv` | 684 |
| `clinica/especialidad.csv` | 75 |
| `clinica/medicamento.csv` | 1,864 |
| `clinica/medicamento_zip.csv` | 1,847 |
| `clinica/farmacia.csv` | 1,472 |
| `clinica/diagnostico.csv` | 1,012 |
| `clinica/sintoma.csv` | 1,000 |
| `clinica/triage_color.csv` | 5 |
| `clinica/triage_signo.csv` | 41 |
| `clinica/triage_gravedad.csv` | 15 |
| `clinica/signos_normales_menores.csv` | 6 |
| `clinica/crecimiento.csv` | 16 |
| `clinica/imc_menores.csv` | 30 |
| `clinica/obesidad.csv` | 4 |
| `reglas/modalidad.csv` | 15 |
| `reglas/registro_grupo.csv` | 4 |
| `reglas/parametros.csv` | 4 |
| `reglas/metodos.csv` | 469 |
| `reglas/resultados.csv` | 4 |
| `reglas/calendario_laboral.csv` | 1,095 |
| `reglas/dias_festivos.csv` | 28 |
| `apartados/patron.csv` | 3 |
| `apartados/registro_patronal.csv` | 4 |
| `apartados/afiliacion.csv` | 31 |
| `apartados/direccion.csv` | 1 |
| `bitacora.csv` | 9,698 |
| `observaciones.csv` | 16 |
| `manifiesto.csv` | 60 |

## Para qué sirve cada archivo (manifiesto.csv)

| Uso | Archivos |
|---|---:|
| apartado | 4 |
| apoyo | 11 |
| carga | 17 |
| control | 2 |
| referencia | 11 |
| regla | 15 |

## Correcciones (bitácora)

| Regla | Archivo | Cambios |
|---|---|---:|
| H8/H9 | estudio_laboratorio | 5 |
| K2 | detalle_estudio | 1 |
| K2b | parametro | 4 |
| K2c | parametro | 485 |
| amc_b_con_laboratorio | area_unidad | 306 |
| amc_c_mayor_capacidad | area_unidad | 49 |
| catalogo_ampliado_M5 | medicamento | 1 |
| clave_en_minusculas | triage_gravedad | 3 |
| clave_no_vacia | obesidad | 1 |
| columna_renombrada | obesidad | 1 |
| cp_de_otro_municipio | direccion | 972 |
| cp_de_otro_municipio | patron | 9 |
| cp_inexistente | direccion | 219 |
| cp_inexistente | patron | 5 |
| estado_nombre_inegi | direccion | 3,087 |
| estado_nombre_inegi | patron | 29 |
| estado_solo_del_ooad | organo_desconcentrado | 25 |
| facultativo_exclusivo | afiliacion | 9 |
| gabinete_alta_especialidad | area_unidad | 39 |
| modalidad_34_sin_confirmar | puesto | 4 |
| modalidad_34_sin_confirmar | reglas/registro_grupo | 1 |
| modalidad_en_registro_imss | afiliacion | 24 |
| modalidad_sin_servicio | reglas/modalidad | 1 |
| municipio_nombre_inegi | direccion | 3,891 |
| precedencia_parte_mayor | fuentes | 4 |
| registro_no_vigente | afiliacion | 8 |
| rfc_digito_verificador | patron | 466 |
| signo_como_columna | triage_signo | 1 |
| subdelegacion_sin_fuente_a_la_del_estado | registro_patronal | 6 |
| triage_sin_huecos | triage_signo | 1 |

## Apartados (no se cargan)

| Archivo | Motivo | Filas |
|---|---|---:|
| patron | modalidad 34 sin confirmar: personas trabajadoras del hogar: la LSS (art. 12 fr. IV y cap. XI, DOF 16-11-2022) las incluye en el régimen obligatorio, pero ni la LSS ni el RACERF traen un número «34»; el v18 las integra en la 10 | 3 |
| registro_patronal | modalidad 34 sin confirmar: personas trabajadoras del hogar: la LSS (art. 12 fr. IV y cap. XI, DOF 16-11-2022) las incluye en el régimen obligatorio, pero ni la LSS ni el RACERF traen un número «34»; el v18 las integra en la 10 | 3 |
| registro_patronal | subdelegación 75 inexistente (no está entre las 133 del IMSS) y el patrón no es de Nayarit | 1 |
| afiliacion | continuación voluntaria al mismo tiempo que un empleo del régimen obligatorio o una pensión | 8 |
| afiliacion | continuación voluntaria sin una baja del régimen obligatorio con 52 semanas en los 5 años previos (LSS art. 218) | 7 |
| afiliacion | pensión duplicada: la persona ya tenía una pensión vigente en ese registro del IMSS | 16 |
| direccion | municipio homónimo o sin códigos postales y CP que no lo aclara | 1 |

## Observaciones (para revisar, no rompen reglas)

| Tipo | Casos |
|---|---:|
| amc_empate_de_capacidad | 1 |
| amc_en_umf | 1 |
| fuente_sustituida | 1 |
| gabinete_alta_especialidad | 1 |
| ooad_sin_laboratorio_en_umf | 1 |
| posologia_sin_presentacion | 1 |
| puesto_sin_sinco | 1 |
| registro_imss_sin_criterio | 7 |
| registro_sin_afiliaciones | 1 |
| riesgo_distinto_cbm | 1 |
