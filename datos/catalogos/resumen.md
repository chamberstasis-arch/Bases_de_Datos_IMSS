# Resumen de la depuración

Generado por `datos/depurar_catalogos.py`; no se edita a mano. Las decisiones y el significado de cada archivo están en
[`docs/catalogos.md`](../../docs/catalogos.md).

## Archivos

| Archivo | Filas |
|---|---:|
| `geografia/estado.csv` | 32 |
| `geografia/municipio.csv` | 2,478 |
| `geografia/codigo_postal.csv` | 31,851 |
| `organizacion/area_medica.csv` | 64 |
| `afiliacion/patron.csv` | 501 |
| `afiliacion/registro_patronal.csv` | 748 |
| `afiliacion/fraccion.csv` | 29 |
| `afiliacion/afiliacion.csv` | 9,976 |
| `afiliacion/ocupacion_sinco.csv` | 67 |
| `afiliacion/puesto.csv` | 177 |
| `clinica/triage_color.csv` | 5 |
| `clinica/triage_signo.csv` | 41 |
| `clinica/triage_gravedad.csv` | 15 |
| `clinica/signos_normales_menores.csv` | 6 |
| `clinica/crecimiento.csv` | 16 |
| `clinica/imc_menores.csv` | 30 |
| `clinica/obesidad.csv` | 4 |
| `reglas/modalidad.csv` | 15 |
| `reglas/registro_grupo.csv` | 4 |
| `reglas/parametros.csv` | 3 |
| `apartados/patron.csv` | 23 |
| `apartados/registro_patronal.csv` | 4 |
| `apartados/afiliacion.csv` | 30 |
| `bitacora.csv` | 706 |
| `observaciones.csv` | 17 |

## Correcciones (bitácora)

| Regla | Archivo | Cambios |
|---|---|---:|
| clave_en_minusculas | triage_gravedad | 3 |
| clave_no_vacia | obesidad | 1 |
| columna_renombrada | obesidad | 1 |
| cp_de_otro_municipio | patron | 9 |
| cp_inexistente | patron | 5 |
| estado_nombre_inegi | patron | 23 |
| facultativo_exclusivo | afiliacion | 9 |
| fraccion_tres_digitos | registro_patronal | 38 |
| modalidad_en_registro_imss | afiliacion | 32 |
| puesto_restituido | puesto | 59 |
| registro_no_vigente | afiliacion | 8 |
| rfc_digito_verificador | patron | 459 |
| signo_como_columna | triage_signo | 1 |
| triage_sin_huecos | triage_signo | 1 |

## Apartados (no se cargan)

| Archivo | Motivo | Filas |
|---|---|---:|
| patron | patrón sin registro patronal: no puede tener afiliaciones hasta que se le dé de alta uno (requiere el catálogo de subdelegaciones) | 23 |
| registro_patronal | registro de modalidad 40 en un patrón del grupo «educativa», que solo admite 32, 17, 36, 38, 42 (datos/fuentes/complementos/registro_grupo.csv) | 4 |
| afiliacion | continuación voluntaria al mismo tiempo que un empleo del régimen obligatorio o una pensión | 8 |
| afiliacion | continuación voluntaria sin una baja del régimen obligatorio con 52 semanas en los 5 años previos (LSS art. 218) | 7 |
| afiliacion | pensión duplicada: la persona ya tenía una pensión vigente en ese registro del IMSS | 15 |

## Observaciones (para revisar, no rompen reglas)

| Tipo | Casos |
|---|---:|
| fuente_sustituida | 1 |
| modalidad_tipo_patron | 12 |
| patron_repetido | 1 |
| puesto_sin_sinco | 1 |
| registro_imss_sin_criterio | 1 |
| registro_sin_afiliaciones | 1 |
