# Reporte: base 1:1 con el relacional actualizado (4 de diciembre de 2026)

> Después de este reporte, los scripts de `sql/dbeaver/` se llaman ahora `sql/sql_puro/` (`datos/exportar_sql_puro.py`): son los mismos, para el editor de cualquier cliente.

## 1. Qué se pidió

1. Revisar si la base tenía más tablas que el relacional actual, en especial las de atributos multivaluados que
   se quitaron del diagrama, y dejarla 1:1 con él.
2. Quitar lo que quede fuera del relacional y mantener la consistencia de los datos.
3. Subir a `main` la base sin el zip (para probar) y, en otra rama, la versión con el zip completo y el millón
   (para el proyecto real).

## 2. Qué se encontró

El relacional actualizado (el `IMSS_relacional_v15(1).drawio` del 3 de diciembre) tiene **54 tablas, 330
columnas y 75 llaves foráneas**; la base tenía 60, 333 y 81. La comparación automática no lo detectaba porque
seguía leyendo la versión anterior del diagrama.

| Diferencia | En la base | En el relacional actual |
|---|---|---|
| 6 tablas de más | `telefono_ooad`, `telefono_subdelegacion`, `telefono_unidad`, `telefono_derechohabiente`, `telefono_empleado`, `contacto_patron` | ya no existen: el teléfono y el correo son columnas |
| Columnas que faltaban | — | `telefono` en `ooad`, `subdelegacion`, `unidad_medica`, `derechohabiente` y `empleado`; `correo_electronico` en `derechohabiente`, `empleado` y `patron` |
| Columna de más | `consultorio.unidad_medica_id` (relación «Dispone», que repetía la unidad del área) | solo `area_unidad_id` («Ubica») |
| Estudios | `solicitud_estudio.fecha_hora_entrega` y `detalle_solicitud.fecha_hora_resultado` | cada estudio tiene `empleado_realiza_id` (relación nueva «Realiza»), `fecha_hora_realizacion`, `fecha_hora_validacion` y `fecha_hora_entrega` |
| Obligatoriedad | 4 llaves admitían nulo | `unidad_medica.tipo_unidad_medica_id` y `organo_id`, `registro_patronal.patron_id` e `incapacidad.empleado_autoriza_id` son NOT NULL |
| Tipo | `patron.telefono VARCHAR(100)` | `VARCHAR(15)` |
| Vista de más | `organizacion.v_unidad_medica` | la página 2 declara 7 vistas y esta no es una de ellas |

Errores del dibujo, corregidos en la copia del repositorio (el archivo original no se tocó):

- `estudio.area_medica_id` aparece dos veces (una fila duplicada, sin flecha);
- la flecha de `detalle_solicitud.empleado_realiza_id` a `empleado` está dibujada, pero sin pegar a ninguna tabla;
- la leyenda dice «60 tablas · 332 columnas · 81 llaves foráneas».

Quedan desactualizadas, para que el equipo decida si las corrige:

- **Página 2 («Constraints y checks»):** todavía nombra `telefono_*`, `contacto_patron`,
  `consultorio.unidad_medica_id` (con su `UNIQUE` y su disparador) y `solicitud_estudio.fecha_hora_entrega`.
- **E-R (página 3):** conserva `fecha_hora_entrega` en `Solicitud_estudio`, además de en `Detalle_solicitud`.

## 3. Qué se cambió

| Capa | Cambio |
|---|---|
| Estructura (`sql/01`–`10`) | 6 tablas fuera; 13 columnas nuevas con `CHECK` (teléfono de 10 dígitos, correo con formato de correo); `consultorio` sin `unidad_medica_id`, con `UNIQUE (area_unidad_id, numero)`; 4 NOT NULL; en `detalle_solicitud`, la llave «Realiza» con su índice y tres `CHECK`: quien realiza y la fecha van juntos, quien libera y la fecha de validación van juntos, y el orden es realización → validación → entrega |
| Reglas (`sql/11`) | sale el disparador del consultorio, porque la redundancia ya no existe; el de `detalle_solicitud` también exige que quien realiza sea laboratorista, técnico radiólogo o químico |
| Revisión en bloque (`sql/13`) | 81 reglas (antes 80). Sale «consultorio con un área de otra unidad». Entran: número de consultorio repetido en la unidad, estudio realizado antes de admitirse su solicitud, y el estado de la solicitud según el avance de sus estudios. Quien realiza debe ser de la misma unidad |
| Vistas (`sql/12`) | sale `v_unidad_medica` |
| Catálogos del zip | cada teléfono y correo pasa a su columna. El zip trae uno por fila, así que no se pierde ninguno. Los 35 registros patronales sin patrón (pensiones e incorporación voluntaria) quedan a nombre del IMSS, que se agrega como patrón 501 con sus datos públicos. Los 37 cambios quedan en `datos/ajustes_zip.csv` |
| Datos ficticios | un teléfono por persona (el primero que tenía), correo en dominios reservados para ejemplos (`example.com`/`.net`/`.org`), y realización, validación y entrega de cada estudio |
| Verificador del diagrama | lee el relacional nuevo; acepta flechas pegadas a una fila (no solo a la tabla) y señala columnas repetidas y flechas sueltas |
| Pruebas (`sql/31`) | 46 casos (antes 39): teléfono de 3 dígitos, correo sin arroba, registro patronal sin patrón, estudio realizado por un médico, validado sin realizarse, entregado antes de validarse, número de consultorio repetido en la unidad, estado de solicitud incoherente |
| Consultas (`sql/32`), auditoría (`auditoria/`) | la unidad del consultorio se toma de su área; las fechas de estudios son las nuevas |
| `construir.py` | sin zip, carga la básica por omisión; con zip, la masiva, y la compara con el millón de referencia (`datos/csv_masiva.sha256`) |

### Consistencia de los datos

El generador usa una segunda semilla solo para lo nuevo (correo, realización y validación), así que **todo lo
demás sale idéntico** a la versión anterior. Se comprobó comparando los CSV, columna por columna:

| Carga | Tablas idénticas | En las tablas que cambian |
|---|---|---|
| Básica | 28 de 33 | todas las columnas que siguen existiendo, idénticas fila por fila |
| Masiva | 28 de 33, byte por byte | igual |

- **Teléfono:** cada derechohabiente y empleado conserva el primero que tenía. Como el modelo guarda uno solo,
  se pierde el segundo: lo tenían 713 de los 5,000 derechohabientes de la básica (140,167 del millón en la masiva).
- **Entrega de cada estudio:** es exactamente la antigua fecha de resultado, que a su vez era la entrega de la
  solicitud (6,544 de 6,544 en la básica).
- **Quién libera:** el mismo empleado de antes en todos los estudios.

## 4. Pruebas

| # | Prueba | Resultado |
|---|---|---|
| 1 | `construir.py --temporal --carga basica` | ✅ 18 s: la base coincide con el relacional; 294,568 filas ficticias; 84 comprobaciones en 0; 46/46 |
| 2 | `construir.py --temporal` (masiva, generando el millón) | ✅ 525 s: generar 68, cargar y exigir las reglas 236, verificar 110, probar 85, consultas 16; 45,492,633 filas; 84 comprobaciones en 0; 46/46 |
| 3 | Comparación de los CSV con la versión anterior, tabla por tabla y columna por columna | ✅ ver §3 |
| 4 | Comparación de la base con el relacional (`datos/verificar_modelo.py`) | ✅ 54 tablas, 330 columnas, 75 llaves foráneas: coincide, con las 2 desviaciones declaradas |
| 5 | El verificador contra el `.drawio` original, sin las correcciones | ✅ señala la columna repetida y la flecha suelta |
| 6 | Determinismo y huella: `proyecto-completo` clonada de GitHub, `construir.py --temporal` desde cero | ✅ 500 s; la masiva generada en el clon es idéntica a la de referencia (33 de 33 archivos); 84 comprobaciones en 0; 46/46; la construcción no cambia ningún archivo versionado. Además, la versión anterior regenerada desde git es idéntica byte por byte a la que había |
| 7 | `main` clonada de GitHub, sin zip: `construir.py --temporal` | ✅ 10 s; elige sola la básica; 84 comprobaciones en 0; 46/46 |
| 8 | `sql/instalar_todo.sql` solo con `psql` | ✅ 6 s: estructura, zip, básica, verificación y 46/46 |
| 9 | Scripts de DBeaver (`INSERT`) en una base vacía | ✅ las mismas filas que con `\copy` (26,828 citas, 6,544 estudios, 4,494 empleados, 501 patrones), 0 violaciones y 46/46 |
| 10 | `auditoria/ataques.sql`, `auditoria/incoherencias.sql` y `auditoria/mutacion_y_concurrencia.sh` sobre la básica | ✅ corren sin error; resultados en §5 |
| 11 | Privacidad de lo que se sube | ✅ los 135 archivos que se suben (sin el zip): ni el número real del registro patronal 1, ni rutas personales, ni el correo del usuario, ni CURP con entidad real, ni correos fuera de `example.*` |

## 5. Auditoría

### Corregido en esta revisión

| # | Hallazgo | Corrección |
|---|---|---|
| R1 | `datos/verificar_modelo.py` comparaba contra el relacional anterior; por eso no avisó de las 6 tablas de más | el repositorio tiene el relacional actual; el verificador además detecta columnas repetidas y flechas sueltas |
| R2 | El verificador fallaba con flechas pegadas a una fila, como las tiene el relacional nuevo | toma la tabla a la que pertenece la fila |
| R3 | `v_unidad_medica`, fuera del modelo, llamaba «UMAE» a una unidad sin órgano (E7 de `AUDITORIA_ADVERSARIAL_v15.md`) | se quitó; además, `organo_id` ya es obligatorio |
| R4 | Un `CHECK` como `validacion >= realizacion` deja pasar una validación sin realización, porque con NULL la comparación no falla | los `CHECK` de `detalle_solicitud` exigen el paso anterior explícitamente; la prueba «validado sin haberse realizado» lo confirma |
| R5 | La prueba «incapacidad a quien no es asegurado» habría fallado por el NOT NULL nuevo, no por su regla | ahora indica quién autoriza; además, `sql/31` acepta el NOT NULL como rechazo válido |
| R6 | `auditoria/ataques.sql` no decía si la revisión en bloque detecta después lo que se cuela | ahora lo dice caso por caso |

### Revisado: lo que ya se conocía

- **Ataques (`auditoria/ataques.sql`, 62 casos sobre la básica):**
  - **56 aceptados:** modifican un registro relacionado (o usan `TRUNCATE`) y el disparador solo revisa la tabla donde se
    escribe. **48 de ellos los detecta la revisión en bloque**, la que exigen las cargas y repite `sql/30`.
  - **Los otros 8 pasan inadvertidos**, y todos son anteriores a este cambio:
    - nota de consulta con un tipo de nota de urgencias;
    - cita en un área de laboratorio;
    - consultorio en un área de laboratorio;
    - incapacidad por maternidad a un hombre;
    - empleado que no es médico, con especialidad;
    - unidad con hora de cierre, pero sin hora de apertura;
    - nombre vacío;
    - presión diastólica mayor que la sistólica.

    Se pueden agregar como reglas en `sql/13` (pendiente de decidir).
  - **Del resto:** 2 casos rechazados y 4 sin caso, porque en la básica nadie está internado al corte.
- **Incoherencias (`auditoria/incoherencias.sql`, 71 conteos):** 4 no dan 0, y ya se conocían.
  - 6 citas «programadas» quedaron en el pasado, porque hoy es posterior al corte del 2 de diciembre.
  - 7 incapacidades son de personas que hoy están dadas de baja (eran asegurados cuando se dieron).
  - 88 casos en los que `dias_acumulados` suma más de una serie (E3).
  - 3,757 consultas de especialidad caen en áreas que el catálogo oficial clasifica como hospitalización, como
    Medicina Interna o Pediatría.
- **Mutación:** al quitar uno por uno los 27 disparadores, `sql/31` no nota la falta de 12, los mismos 12 de
  antes. Las cargas siguen exigiendo esas reglas en bloque.
- **Concurrencia:** con `REPEATABLE READ`, dos sesiones simultáneas pueden dejarle dos ingresos abiertos a un
  paciente. Ya se conocía; con `READ COMMITTED` queda uno.

### Aceptado (decisiones de este cambio)

| # | Punto | Por qué |
|---|---|---|
| C1 | Un solo teléfono por persona: se pierde el segundo de 14 % de los derechohabientes (140,167 del millón) | es lo que pide el relacional; se conserva el primero |
| C2 | El IMSS queda como patrón de los 35 registros de pensiones e incorporación voluntaria | el relacional exige patrón; queda anotado en `ajustes_zip.csv`, por confirmar con el equipo |
| C3 | Correos en `example.com`, `.net` y `.org` | no se parecen a correos reales, pero no pueden ser de nadie |
| C4 | El millón no se sube como CSV | 4 GB; se genera con el zip y se compara con su huella. Con otra versión de Python podría salir distinto: entonces `construir.py` avisa, y los datos siguen cumpliendo todas las reglas porque la carga las exige |
| C5 | El zip de `proyecto-completo` trae el número original del registro patronal 1, y el repositorio es público | decisión del equipo; la base carga uno ficticio |

## 6. Ramas

| Rama | Para qué | Qué trae |
|---|---|---|
| `main` | probar | estructura, reglas, catálogos convertidos (`datos/csv_zip/`), carga básica, documentación; **sin el zip** |
| `proyecto-completo` | el proyecto real | lo de `main`, más el zip de catálogos v15 y la huella del millón (`datos/csv_masiva.sha256`); la carga por omisión es la masiva |

El millón no se sube como CSV: son 4 GB, y GitHub no acepta archivos de más de 100 MB. Se genera con el zip en
unos 2 minutos, y `construir.py` comprueba que cada uno de sus 33 archivos sea idéntico al de
referencia.
