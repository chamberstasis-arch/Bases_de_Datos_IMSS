# Auditoría adversarial de la base v15 (4 de diciembre de 2026)

> **Estado posterior:**
> - **Corregido:** los datos de la sección 6, en el generador (las citas programadas ahora llegan hasta mayo de
>   2027) y E3 (`v_incapacidad` ya suma por serie).
> - **Comprobado en cada carga:** `sql/30` revisa 27 reglas de consistencia.
> - **Pendiente, por decisión del equipo:** las secciones 2 a 4 (disparadores y validación al insertar).
> - **No cambian:** los conteos de abajo describen los datos de antes de la corrección.
> - **Nombres:** los scripts de `sql/dbeaver/` se llaman ahora `sql/sql_puro/` (`datos/exportar_sql_puro.py`): son los mismos, para el editor de cualquier cliente.

Segunda autoauditoría (la hizo quien escribió los scripts), esta vez intentando romper la base. Complementa
`AUDITORIA_v15.md`; no se corrigió nada.

**Cómo se hizo:** en un servidor PostgreSQL 18 desechable se construyó la base dos veces, una con `psql` y otra con
los archivos de `sql/dbeaver/`. Sobre ella se corrió lo siguiente:

- 62 ataques a las reglas, todos revertidos con `ROLLBACK`;
- 72 consultas de coherencia de los datos;
- una prueba de mutación: quitar cada uno de los 28 disparadores y ver si `sql/31` lo nota;
- una prueba con dos sesiones simultáneas;
- fallas provocadas en `construir.py`, sobre una copia del proyecto;
- los generadores de CSV, corridos dos veces con distinta semilla.

Los scripts quedaron en `auditoria/` (ver el final).

## Veredicto

- **Aguantó:** la carga por DBeaver es idéntica a la de `psql`. Los generadores son deterministas, las secuencias no
  chocan y `construir.py` se detiene ante datos inválidos, datos incoherentes o una estructura distinta al diagrama.
- **No aguantó:** las reglas solo vigilan la escritura en la tabla que dispara. Las burlan un `UPDATE` o un `DELETE`
  posterior en otra tabla, un `TRUNCATE` o dos sesiones simultáneas. **61 de 62 ataques fueron aceptados.**
- **Falsa seguridad:** 12 de los 28 disparadores se pueden borrar y `sql/31` sigue dando 27 de 27. En ese caso
  `construir.py` termina con «✓ construida y verificada».
- **Datos ficticios:** 63 de las 72 consultas dan 0. Lo que sobra es menor; lo más visible es que las citas
  «programadas» quedan en el pasado a partir de enero de 2027.

## 1. Lo que aguantó

| Prueba | Resultado |
|---|---|
| Carga con `psql` contra carga con `sql/dbeaver/` | huella idéntica en las 60 tablas (126,335 filas) |
| 41 secuencias después de la carga | ninguna devuelve un id ya usado |
| Generadores corridos con `PYTHONHASHSEED` distinto | salida idéntica, y la misma que está en el repositorio |
| CSV con un valor fuera de su `CHECK` | `construir.py` se detiene en la carga y muestra la fila |
| Urgencia sin triage (válida para las restricciones) | se detiene en `sql/30` |
| Columna con otro tamaño que el diagrama | se detiene en `verificar_modelo.py` |
| Vistas | ninguna repite filas |
| Nombres de restricciones | todos siguen la convención de la página 2 |
| Datos ficticios | 63 de 72 consultas dan 0 |

Las consultas en cero cubren:

- CURP contra sexo y fecha de nacimiento;
- edades de hijos y padres, parentescos y beneficiarios fuera de edad;
- orden en el tiempo de cita, nota, receta, estudio, ingreso, cama, triage e incapacidad;
- que médico, cama, farmacia y liberador sean de la misma unidad que la cita;
- que nada cuelgue de citas canceladas;
- que el estatus guardado coincida con el derecho calculado.

## 2. Reglas de la página 2 que se pueden burlar

Se repitieron los 18 ataques de la auditoría anterior (A1 a A4): **los 18 siguen aceptados**. Los casos 16 y 20 de
aquella vez no habían probado nada: uno falló por otra causa y el otro no encontró datos. Ahora son R1 y R2, y los dos
se aceptan.

| # | Gravedad | Ataque aceptado | Regla que rompe |
|---|---|---|---|
| R3 | Alta | Cambiar el paciente de una cita que ya tiene nota e incapacidad, y pasarla a un beneficiario | tres a la vez: la nota en el expediente del paciente de la cita, la incapacidad solo para asegurados y la afiliación cubierta del mismo asegurado |
| R4 | Alta | Mover una incapacidad a la cita de otro asegurado | la incapacidad cubre el empleo de otra persona |
| R2 | Alta | Registrar un reingreso válido y después borrar el egreso anterior | dos ingresos abiertos del mismo paciente |
| R10 | Media | Dos sesiones crean a la vez un ingreso abierto del mismo paciente, en `REPEATABLE READ` | dos ingresos abiertos (**reproducido**; confirma A5) |
| R1 | Media | Cambiar a gabinete una solicitud de laboratorio que ya tiene detalles | el tipo del estudio debe coincidir con el de la solicitud |
| R9 | Media | Mover un área con consultorios a otra unidad | el área del consultorio debe ser de su misma unidad |
| R5 | Media | Mover a otro estudio un parámetro que ya tiene resultados | el resultado debe ser de un parámetro del estudio solicitado |
| R6 | Media | Quitar `admite_camas` a un área con camas ocupadas | las camas solo existen en áreas que las admiten |
| R7–R8 | Baja | `TRUNCATE` de `nota_consulta` o de `asigna` | todas las notas quedan sin subtipo, o todos los ingresos sin cama |

En R10, con `READ COMMITTED` (el modo normal de `psql` y DBeaver) la regla resistió una prueba escalonada. Aun así
queda una ventana: si los dos `COMMIT` coinciden, pasan los dos. Esto vale para todas las reglas que hacen una
consulta dentro de un disparador.

**Causa común:** cada disparador está en la tabla que escribe el dato. Ninguno está en las tablas a las que esa regla
consulta, como `cita`, `area_unidad`, `area_medica`, `detalle_estudio` o `egreso` al borrar. `TRUNCATE` no dispara
disparadores por fila; requiere ser dueño de la tabla, y en este proyecto todo se hace con un mismo usuario.

## 3. Las pruebas no vigilan todas las reglas

**Mutación.** Se quitó cada disparador por separado. En 12 de los 28 casos `sql/31` siguió dando 27 de 27:

- `nota_medica.tg_medico`, `nota_medica.tg_total`;
- `receta.tg_almacena`, `egreso.tg_fecha`, `medico_trata.tg_medico`;
- `incapacidad.tg_total`, `incapacidad.tg_valida`;
- `detalle_laboratorio.tg_subtipo`, `detalle_solicitud.tg_total`;
- `estudio.tg_area`, `solicitud_estudio.tg_area`;
- `ooad.tg_disjunto` (solo se prueba en la dirección de `umae`).

**Una prueba pasa por la razón equivocada.** La prueba 26 («Incapacidad a quien no es asegurado») sigue dando OK sin
su disparador. La rechaza otra regla, «no cubre ningún empleo», porque el arnés acepta cualquier rechazo sin revisar
cuál regla lo produjo.

**Efecto:** al borrar una regla de `sql/11_reglas.sql`, `construir.py` dice «✓ Base construida y verificada»
(reproducido). Además, `sql/31` prueba directamente solo 4 de los 90 `CHECK`.

## 4. Lógica que nada revisa (la página 2 no la pide)

**No son errores contra el diagrama.** Son huecos que un revisor podría probar; decidir cuáles cerrar le toca al
equipo. Todos fueron aceptados.

**Los que más se notarían:**

| # | Ataque aceptado | Por qué importa |
|---|---|---|
| L11 | Dar de alta (egreso) sin liberar la cama | la cama queda ocupada para siempre; el índice único impide asignarla a otro paciente |
| L16 | Incapacidad por maternidad a un hombre | error evidente para cualquier revisor |
| L6, L7, L10 | Nota, receta e ingreso sobre una cita cancelada | actos clínicos de una consulta que no ocurrió |
| L9 | Piezas surtidas en una receta que no se surtió | inverso de B3 |
| L18 | Incapacidad subsecuente sin una inicial | B1 en los datos |
| L13, L14 | Cama en mantenimiento; un ingreso en dos camas a la vez | `estado_operativo` no se usa en ninguna regla |
| L4, L5 | Médico con dos citas a la misma hora; cita para alguien dado de baja | B6 y B4 en los datos |

**Los demás:**

- **Citas:** en un área de laboratorio; antes de nacer el paciente; con un médico de otra unidad.
- **Receta y estudios:** receta expedida un año antes de su cita; solicitud cancelada que ya tiene resultados.
- **Hospitalización:** cama asignada antes del ingreso; triage antes de llegar a urgencias; urgencia con destino pero
  sin hora de egreso; un paciente que fallece y después tiene citas atendidas.
- **Incapacidad:** de 30,000 días.
- **Afiliación:** con un registro patronal suspendido; que empieza antes de nacer el asegurado.
- **Identidad:** CURP con mes 13 o que contradice el sexo; nombre vacío o de puros espacios.
- **Signos vitales:** presión arterial 60/120.
- **Parentesco:** beneficiario registrado como «Asegurado ordinario»; asegurado con parentesco «Hijo menor de 16»; hijo
  menor de 16 años 30 años mayor que su asegurado.
- **Catálogos y personal:** consultorio en un área de laboratorio; enfermera con especialidad médica.

## 5. Defectos de estructura

| # | Gravedad | Defecto |
|---|---|---|
| E1 | Media | **El IMC desborda.** Los `CHECK` aceptan peso hasta 400 y talla desde 0.30, pero `imc` es `NUMERIC(5,2)` (máximo 999.99). Con peso 400 y talla 0.30 la base responde «numeric field overflow» en vez de una regla; cualquier peso de 90 kg o más con talla 0.30 desborda. Es el único ataque rechazado, y no por una regla. |
| E2 | Media | **`NULL` dentro de un `CHECK` lo deja pasar.** Se acepta entrega de estudios sin admisión (`ck_solicitud_estudio_fechas`) y hora de cierre sin hora de apertura (`ck_unidad_medica_horario`). |
| E3 | Media | **`v_incapacidad.dias_acumulados` mezcla series.** Suma todas las incapacidades del mismo ramo, aunque la página 2 dice «en la serie»; ninguna columna liga una subsecuente con su inicial. Afecta a 14 personas con más de una serie. |
| E4 | Media | **El catálogo `parentesco` mezcla dos cosas:** tipos de titular (OR, ES, PE, FA, VO) y parentescos familiares. Por eso pasan L26 y L28. La página 2 ya duda de `asegurado.parentesco_id`. |
| E5 | Media | **Datos guardados que pueden contradecir lo calculado:** `cama.estado_operativo` contra `asigna`; `derechohabiente.estatus` contra sus afiliaciones; receta surtida contra sus piezas; estado de la solicitud contra sus resultados. Solo el de la cama se revisa, y solo al cargar (`sql/30`). |
| E6 | Baja | **Cada área médica tiene una sola categoría.** Las 705 citas de especialidad ocurren en áreas de hospitalización (Medicina Interna, Cardiología…): no se distingue la consulta de especialidad del piso. Ninguna regla limita en qué área puede haber una cita. |
| E7 | Baja | **`v_unidad_medica` llama «UMAE» a una unidad sin órgano** (`organo_id` admite `NULL`). Hoy ninguna unidad está así; se comprobó forzando el caso. |
| E8 | Detalle | **Diferencias menores:** las 62 llaves restantes quedan en `NO ACTION` (implícito), no en `RESTRICT` como dice la página 2; aquí el efecto es igual. Además hay 7 índices de FK que repiten el inicio de un `UNIQUE` (`ix_area_unidad_unidad_medica_id`, `ix_consultorio_unidad_medica_id`, `ix_detalle_receta_receta_id`, `ix_detalle_estudio_estudio_id`, `ix_resultado_detalle_solicitud_id`, `ix_cama_area_unidad_id`, `ix_asigna_cama_id`). La página 2 pide índice en toda FK, así que se pueden dejar. |

## 6. Datos ficticios (además de B1 a B10)

| Gravedad | Incoherencia | Casos |
|---|---|---|
| Media | Las citas «programadas» envejecen: la última es del 31 de diciembre de 2026 | 28 de 402 ya tienen fecha pasada; el 1 de enero de 2027 serán las 402 |
| Media | Afiliaciones vigentes de derechohabientes con estatus `baja` | 39 |
| Baja | Incapacidades a derechohabientes dados de baja | 9 |
| Baja | Citas de especialidad atendidas por un médico sin especialidad | 48 de 909 |
| Baja | Incapacidad autorizada por un médico distinto al de la cita (puede ser válido) | 158 de 320 |
| Baja | Incapacidades por riesgo de trabajo sin afiliación de régimen obligatorio | 2 |
| Baja | Empleados sin área: no se puede saber su unidad | 6 |

## 7. Automatización

| Gravedad | Hallazgo |
|---|---|
| Media | Borrar una regla no rompe la construcción (sección 3). |
| Baja | `--base "x'y"` mete el nombre en SQL sin escapar. El error dice «No hay conexión con PostgreSQL… Arranca el servidor», que no es la causa. |
| Baja | `--recrear` con DBeaver conectado a la base falla en `dropdb` («is being accessed by other users»). El mensaje se entiende, pero la guía no lo advierte. |
| Baja | Si un paso falla, la base queda a medias y hay que repetir con `--recrear`; el mensaje no lo dice. |

Siguen vigentes C1 a C3 de la auditoría anterior.

## 8. Aparte

`AUDITORIA_v15.md`, este informe y `auditoria/` no están en `.gitignore`, así que un `git add -A` los subiría. Sigue
abierta la pregunta de si el repositorio de GitHub es público.

## Orden sugerido de corrección

1. **Reglas que se rompen al modificar o borrar** (A2, A3, R1 a R9). Hay dos caminos:
   - más simple: impedir cambiar las columnas clave de un registro que ya tiene dependientes, por ejemplo
     `cita.derechohabiente_id`;
   - más completo: añadir disparadores en las tablas referidas.
2. **`sql/31`:** que cada prueba revise qué regla la rechazó, y agregar casos para los 12 disparadores sin vigilancia y
   para A1 a A3 y R1 a R9.
3. **Estructura:** E1 (IMC), E2, E3 y E7.
4. **Datos:** B1–B5 y B10, las citas programadas que envejecen y E15.
5. **Con el equipo:** decidir qué reglas de la sección 4 se agregan.

## Cómo reproducir

Desde la carpeta raíz, con la base construida (por ejemplo `imss`):

```
psql -X -d imss -f auditoria/ataques.sql          # 62 ataques; «ACEPTADO» = la regla se burla; no deja cambios
psql -X -d imss -f auditoria/incoherencias.sql    # 72 conteos; lo que no es 0 es un hallazgo
bash auditoria/mutacion_y_concurrencia.sh imss    # copia la base, quita reglas una a una y prueba dos sesiones
```

Los dos `.sql` son SQL puro y deberían correr en DBeaver, pero solo se probaron con `psql`. El script de mutación usa
la base como plantilla: nadie más debe estar conectado a ella mientras corre.
