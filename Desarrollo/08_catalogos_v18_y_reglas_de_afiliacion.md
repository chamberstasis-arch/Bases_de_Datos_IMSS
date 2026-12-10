# Catálogos v18 y reglas de afiliación del IMSS

9 de diciembre de 2026, sobre `main` (el modelo v18 de `rafufus` ya está unido). El modelo no cambia: siguen siendo
36 tablas, 262 columnas y 47 llaves foráneas. Cambian los catálogos, los datos ficticios y las reglas de negocio que
cuida la base.

## 1. Catálogos: una sola fuente

| Antes | Ahora |
|---|---|
| `Catalogos_BD_IMSS_v15-*.zip`, con hojas `.xlsx` y columnas de v15 | `Catalogos_BD_IMSS_v18-*.zip`, con un CSV por tabla y las columnas de v18 (llegó en `temp_csv/`) |
| `preparar_datos_zip.py` juntaba OOAD y UMAE, partía parámetros por rango y agregaba `PE` y el patrón IMSS | el zip ya lo trae; el script solo comprueba columnas y rangos, y restaura la fracción sin cero inicial (`11` → `011`, 20 registros) |
| `datos/lector_xlsx.py`, `datos/ajustes_zip.csv`, `sql/20_windows.sql` | se borran |
| plantillas de gabinete en el zip | ya no vienen: se conservan en `datos/plantillas_gabinete.csv`, por nombre del estudio |

Lo que cambia en los datos del catálogo:
- Unidades médicas y áreas por unidad: depuradas desde CLUES. Quedan 1,476 unidades y 27,388 áreas, con otros ID.
- Parámetros: 179 rangos (antes 150) y 236 renglones de estudio.
- Directores y teléfonos verificados.
- Registros patronales: números reales con la modalidad en las posiciones 9 y 10.

Las 31,124 filas cargan con todos los disparadores, incluidos los nuevos (ver `docs/analisis-catalogos.md`).

## 2. Lo que el catálogo dice de la afiliación

| Dígitos 9-10 | Registros | Patrones |
|---|---|---|
| 10 | 555 (492 vigentes) | 460 empresas |
| 32 | 109 | 39 instituciones educativas públicas: universidades, Tecnológico Nacional, IPN, Colegio de Bachilleres |
| 33 | 35 | el IMSS (RFC `IMS421231I45`), uno o dos por estado |
| 38 | 4 | Secretaría de Educación de Veracruz |

Ningún registro es de las modalidades 13, 14, 17, 30, 34, 35, 36, 42, 43 o 44.

Hallazgo en los datos anteriores: 1,231 afiliaciones de trabajadores (modalidad 10) estaban en registros de
universidades, y 131 estudiantes (32) en registros de empresas.

## 3. Decisiones del usuario (9 de diciembre)

1. El zip v18 es la única fuente de catálogos.
2. **Regla estricta con excepción del IMSS:**
   - la modalidad de la afiliación es la de su registro;
   - los registros del IMSS admiten 33, 40 y PE;
   - las modalidades sin registro quedan en el catálogo sin usarse, y la cobertura no las cuenta.
3. **Seguro facultativo exclusivo:** no se traslapa con otra afiliación propia.
4. Commit y push a `main`, sin coautor.

## 4. Reglas nuevas

Cada una tiene su disparador (`sql/11_reglas.sql`), su regla en bloque (`sql/13_revision.sql`), su prueba
(`sql/31`) y su texto en `docs/disparadores.md`. Los criterios que son listas o patrones están en `datos/reglas/`.

| Regla | Fundamento |
|---|---|
| Modalidad de la afiliación = dígitos 9-10 del registro (`modalidad_registro.csv`) | Estructura del registro patronal: letra y 2 dígitos del municipio, 5 de consecutivo, 2 de modalidad y verificador |
| El patrón corresponde a la modalidad de sus registros: educativo 32, IMSS 33, gobierno 38, empresa las demás (`registros.csv`, por razón social o RFC) | Seguro facultativo: lo tramita la institución educativa pública. Modalidad 38: dependencias públicas |
| Puesto de la modalidad o del giro del patrón (`puestos.csv`, por inicio de la fracción) | Catálogo de Actividades del RACERF, art. 196: el primer dígito de la fracción es la división económica, los dos primeros el grupo |
| Facultativo con fin de vigencia y sin otra afiliación propia a la vez | El seguro es para estudiantes sin otra seguridad social; las universidades lo cancelan con un alta laboral |
| Continuación voluntaria: tras una baja con 52 semanas en los 5 años previos, sin empleo ni pensión a la vez | LSS art. 218 |
| Fracción de 3 dígitos con una sola clase de riesgo | RACERF: la fracción determina la clase |
| Prefijo de municipio en una sola subdelegación | Estructura del registro patronal |
| Código postal del estado: derechohabiente, patrón y unidad médica | SEPOMEX (ya existía en bloque solo para derechohabiente) |

No se exigió que una unidad sea del estado de su OOAD. El catálogo trae cinco casos reales en contra:
- Isla de Cedros, en Baja California, depende de la OOAD Baja California Sur.
- San Luis Río Colorado y Luis B. Sánchez, en Sonora, dependen de la OOAD Baja California.

Tampoco se exigió una banda de prima por clase: la prima de una empresa se mueve con su siniestralidad.

## 5. Cobertura de la carga completa

La primera corrida del millón cargó y pasó la verificación, las pruebas y las consultas. Falló la cobertura en tres
puntos, que vienen del propio catálogo.

**Tipos de unidad CAPRE y UM_COVID: no tienen ninguna unidad.** El zip depuró las unidades temporales. La cobertura
solo cuenta los tipos con unidades. Desde el 10 de diciembre ya no se cargan (`preparar_datos_zip.py`), como pidió la
revisión de unidades médicas del equipo (carpeta `02_unidades_medicas`).

**7 renglones del Perfil Prenatal, con los rangos de hombres y de niños:** hemoglobina, hematocrito y leucocitos.
Nunca aplican a una embarazada de 15 a 45 años.
- La regla de sexo y edad de cada estudio pasó de `plantilla.py` (con ID) a `datos/reglas/estudios.csv` (con
  nombres).
- Tiene su revisión en bloque: «Estudio pedido para un paciente fuera del sexo o la edad del estudio».
- La cobertura exime esos renglones.
- Desde el 10 de diciembre ya no se cargan: `preparar_datos_zip.py` los quita con la misma regla (236 → 229
  renglones). Lo propuso la revisión de laboratorio y gabinete del equipo (carpeta «3. Laboratorio y gabinete»).

**Beta-hCG cuantitativa de hombres: el zip la trae a propósito.** En hombres es marcador del tumor de testículo
(C62.9 está en el catálogo de diagnósticos).
- Se abre a ambos sexos.
- Se pide con ese diagnóstico.
- Desde el 10 de diciembre puede salir alta con C62 (6 de cada 10 casos): `resultados.csv` la marca como marcador
  de tumor y la revisión de embarazo no la señala.

## 6. Generador

- Lee los CSV del zip (`comun.catalogo`).
- Indexa los registros por modalidad de su número y por estado.
- **Empleos:** solo modalidad 10, en registros de empresas, con un puesto general o del giro.
- **Estudiantes:** 32, en una institución educativa de su estado, con fin de vigencia.
- **IMSS:** pensionados, SSFAM y continuación voluntaria, en un registro del IMSS. La 40 solo se usa si hay 52 semanas en los 5 años previos.
- **Trabajadores del gobierno (38):** solo donde hay registros de esa modalidad.
- Se quitan la migración de la 34 a la 10 y la lista de puestos de `plantilla.py`.

## 7. Comprobaciones

| Comprobación | Resultado |
|---|---|
| Base contra el diagrama v18 | coinciden: 36 tablas, 262 columnas, 47 llaves foráneas |
| Carga básica (5,000), fila por fila con todo activo | entra; `fn_exigir_reglas()` en 0 |
| Pruebas de reglas | 140 de 140 (eran 103) |
| Ejemplos de alta y beneficiario de `docs/insertar-datos.md` | entran |
| Carga completa (1,000,000) con cobertura | 39,605,783 filas; carga en 305 s; verificación, 140 de 140 pruebas, consultas y cobertura en 0. Huella (`datos/csv_masiva.sha256`) y `sql/22` actualizados: queda resuelto el pendiente del reporte 07 |

## 8. Diagrama

Página 2 del v18: se agrega el recuadro «Reglas de afiliación (disparadores, catálogos v18)». Tablas, columnas y
restricciones no cambian.
