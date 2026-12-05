# Auditoría de los scripts v15 (3 de diciembre de 2026)

> **Estado al 4 de diciembre:**
> - **Corregido:** todos los hallazgos de datos (B1 a B10), en el generador; `sql/30` los comprueba después de
>   cargar.
> - **Pendiente, por decisión del equipo:** las reglas por disparador (A1 a A5). La prioridad es la integridad y
>   consistencia de los datos, no la validación al insertar.
> - **Siguen vigentes:** C y D.
> - **Nombres:** los scripts de `sql/dbeaver/` se llaman ahora `sql/sql_puro/` (`datos/exportar_sql_puro.py`): son los mismos, para el editor de cualquier cliente.

Autoauditoría: la hizo quien escribió los scripts. Se hizo sobre una base construida desde una copia limpia del
repositorio (sin el zip), cargada con los archivos de `sql/dbeaver/` mediante `psql`. No se corrigió nada.

## Veredicto

La **estructura** corresponde al diagrama y la **construcción** funciona. Las **reglas** protegen bien las
inserciones, pero se pueden romper borrando o modificando. Los **datos ficticios** pasan la verificación y aun
así tienen incoherencias que la verificación no revisa.

## Lo que se comprobó y está bien

| Comprobación | Resultado |
|---|---|
| Copia limpia sin zip, `construir.py --temporal` | termina sin errores |
| Los cinco archivos de DBeaver en una base vacía (con `psql`) | sin errores |
| Orden de columnas contra el diagrama | idéntico en las 60 tablas |
| `ON DELETE CASCADE` | 19 llaves, las que pide la página 2 |
| `CHECK`, `UNIQUE` compuestos e índices parciales de la página 2 | presentes (revisión por lectura) |
| Número del registro patronal reservado en archivos versionables | no aparece |
| `.drawio` v15: patrones de CURP, números de 11 dígitos, imágenes | ninguno |
| Vigencias que vencen entre el 2 de diciembre de 2026 y el 1 de junio de 2027 | ninguna: las vistas no cambian en ese lapso |
| Domicilios y nombres de patrón, unidad médica y UMAE contra el zip | sin cambios fuera de `ajustes_zip.csv` |

## Hallazgos

### A. Reglas

| # | Gravedad | Hallazgo |
|---|---|---|
| A1 | Alta | **Se puede insertar un beneficiario con fecha de fin futura aunque la modalidad no los permita.** El disparador solo revisa cuando `fecha_fin_vigencia` es nula. Por lectura: tampoco revisa nada si el asegurado no tiene ninguna afiliación. |
| A2 | Alta | **La participación total se rompe al borrar.** Aceptado: borrar el subtipo de una nota, de un detalle de gabinete o de un derechohabiente (tras borrar su registro); borrar el único empleo cubierto de una incapacidad; borrar la única cama de un ingreso. Los disparadores diferidos solo miran `INSERT` del registro principal. |
| A3 | Media | **Modificar el registro referido no se vuelve a validar.** Aceptado: cambiar el tipo o el expediente de una nota ya clasificada; cambiar la modalidad de una afiliación con beneficiarios; mover un consultorio de área; mover una cita después de su egreso de urgencias; mover un ingreso después de su egreso; cambiar la categoría de un área con estudios; cambiar el estudio de un detalle con resultados; volver no censable una cama ocupada; mover el inicio de una incapacidad fuera de la afiliación. |
| A4 | Baja (discutible) | Se acepta quitar el puesto de médico a quien ya atendió citas, y que una farmacia deje de almacenar un medicamento ya surtido. Puede ser historial legítimo. |
| A5 | Baja (por lectura) | «Un solo ingreso abierto por paciente» no bloquea filas: dos transacciones simultáneas podrían crear dos. |

La limitación de A3 estaba anotada solo como comentario en `sql/11_reglas.sql`; no se informó al entregar.
Las 27 pruebas de `sql/31` no cubren ningún caso de A1 a A3 (salvo inserciones relacionadas).

### B. Datos ficticios (todos pasan `sql/30`)

| # | Gravedad | Incoherencia | Casos |
|---|---|---|---|
| B1 | Media | Incapacidades subsecuentes o de recaída sin una inicial previa | 83 de 320 |
| B2 | Media | Pares de incapacidades de la misma persona con fechas traslapadas | 7 |
| B3 | Media | Recetas marcadas como surtidas sin ninguna pieza surtida | 74 de 2,509 |
| B4 | Media | Citas de derechohabientes con estatus `baja` (12 programadas desde el 1 de diciembre) | 166 |
| B5 | Media | Afiliaciones vigentes con registro patronal no vigente | 60 |
| B6 | Baja | Mismo médico con dos citas a la misma hora | 4 |
| B7 | Baja | Citas ambulatorias atendidas mientras el paciente estaba hospitalizado | 4 |
| B8 | Baja | Afiliados antes de los 15 años | 3 |
| B9 | Baja | Urgencia con egreso posterior a la fecha de corte de los datos | 1 |
| B10 | Media para la demostración | Valores que nunca aparecen, así que sus consultas salen vacías: cita `en_atencion`; egreso `fuga` y `defuncion`; urgencia `defuncion`; ingreso por `traslado`. Solo hay 3 ingresos abiertos. | |

### C. Automatización

| # | Gravedad | Hallazgo |
|---|---|---|
| C1 | Media | `--temporal` no comprueba que existan `initdb` y `pg_ctl`; si faltan en el `PATH` (común en Debian y Ubuntu) termina con un error de Python en vez de un mensaje. Reproducido. |
| C2 | Baja | `--temporal` no toca tu servidor, pero sí reescribe archivos del proyecto (CSV, cargas, diagrama, cobertura). La guía no lo dice. |
| C3 | Sin probar | DBeaver, Windows (`--temporal` usa un socket Unix) y PostgreSQL 15–17. Solo se probó Linux con PostgreSQL 18. |

### D. Exactitud de lo documentado

| # | Hallazgo |
|---|---|
| D1 | Se dijo que había «tres desviaciones, las únicas». Hay una cuarta diferencia: `UNIQUE` en `expediente.derechohabiente_id`, recomendado en la página 2 pero no marcado en la tabla. Está en `ARQUITECTURA_v15.md` §5.3. |
| D2 | `datos/verificar_modelo.py` no compara `CHECK`, `ON DELETE`, `UNIQUE` compuestos, orden de columnas ni `UNIQUE` sobrantes. «La base coincide con el diagrama» vale para lo que sí compara. |
| D3 | Se dijo que cada dato cambiado queda en `datos/ajustes_zip.csv`. No están el traslado de electrocardiograma y espirometría a Imagenología ni la sustitución del registro patronal 1. |
| D4 | En `sql/08_hospitalizacion.sql` el comentario sobre `rol` quedó encima de `ingreso_id`. |

## Aparte: publicación

El repositorio tiene remoto en GitHub y el commit de v13 ya está en `origin/main` con CSV derivados del zip, que
incluyen nombres de directores de OOAD y UMAE. No se revisó si el repositorio es público; conviene confirmarlo.

## Orden sugerido de corrección

1. A1 y A2, con un caso en `sql/31` para cada uno.
2. B1–B5 y B10 en `datos/generar_datos_inventados.py`, y agregar esas comprobaciones a `sql/30`.
3. A3 (disparadores sobre `UPDATE` de las tablas referidas).
4. C1, C2, D1–D4.
5. Probar en DBeaver.
