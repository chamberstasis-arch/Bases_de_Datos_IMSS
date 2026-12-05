# Reporte: cargas de datos, llaves y cardinalidad (4 de diciembre de 2026)

> Este reporte es anterior a la revisión contra el relacional actualizado. Desde entonces la base tiene 54 tablas
> (no 60), las cargas exigen 81 reglas (no 80), `sql/30` hace 84 comprobaciones y `sql/31` tiene 46 casos. Ver
> [`REPORTE_RELACIONAL_v15.md`](REPORTE_RELACIONAL_v15.md). Además, los scripts de `sql/dbeaver/` se llaman ahora `sql/sql_puro/` (`datos/exportar_sql_puro.py`): son los mismos, para el editor de cualquier cliente.

## 1. Qué se pidió

1. Tener dos opciones de carga de datos ficticios: una básica y una masiva.
2. Que la masiva trate bien las llaves primarias y foráneas.
3. Que no queden «huecos ilógicos» que violen las reglas de negocio. Por ejemplo, un derechohabiente con dos
   expedientes.
4. Que todo cumpla la cardinalidad del E-R y las reglas establecidas.

## 2. Resultado

| | Carga básica | Carga masiva |
|---|---|---|
| Derechohabientes / filas ficticias | 5,000 / 301,517 | 1,000,000 / 46,341,247 |
| CSV | `datos/csv_basica/` (20 MB, en git) | `datos/csv_masiva/` (3.8 GB, se genera con el zip) |
| Script | `sql/21_carga_basica.sql` | `sql/22_carga_masiva.sql` + `sql/14_carga_masiva.sql` |
| Cómo inserta | fila por fila con todo activo | como `pg_restore`, con llaves primarias, `UNIQUE` y `CHECK` activos; repone y valida llaves foráneas e índices al final |
| Reglas exigidas antes del COMMIT | 80 (`fn_exigir_reglas`) | las mismas 80 |
| `construir.py --temporal` completo | 15 s | 10 min |
| Comprobaciones de `sql/30` | 83 en 0 | 83 en 0 |
| Pruebas de `sql/31` | 39 / 39 | 39 / 39 |
| IDs | de 1 al total en las 34 tablas con secuencia, sin huecos | igual |

Las 80 reglas que exigen las dos cargas viven en `sql/13_revision.sql`:

- `fn_revisar_reglas()`: las 27 reglas de los disparadores de `sql/11`, revisadas sobre todas las filas.
- `fn_revisar_cardinalidad()`: 22 reglas.
  - 2 son de llaves: nada sin validar, y ninguna secuencia detrás de su tabla.
  - 20 son de cardinalidad del E-R: los mínimos y máximos que una llave foránea no exige.
- `fn_revisar_coherencia()`: 31 reglas de negocio entre módulos. Ninguna depende de la fecha actual.

La tabla completa de cardinalidades y su garantía está en `ARQUITECTURA_v15.md` §5.5.

## 3. Huecos encontrados en los datos y corregidos

Se corrieron las reglas nuevas sobre el millón generado antes de este cambio. Casi todas daban 0, pero tres no:

| Regla | Filas | Causa | Corrección en `datos/generar_datos_inventados.py` |
|---|---|---|---|
| Califica: parentesco que no corresponde a la edad | 408,329 | el registro HIJO («menor de 16») vencía *el día* que cumplía 16 | vence la víspera |
| Registra: el mismo beneficiario registrado dos veces a la vez con el mismo asegurado | 165,089 | ese día, HIJO y HEST estaban vigentes a la vez | misma corrección: HEST empieza el día que HIJO ya terminó |
| Derechohabiente dado de baja con afiliación, registro o adscripción abiertos | 3,137 | la baja por pérdida del derecho cerraba la adscripción, pero no los registros de beneficiario | la baja cierra también sus registros, como beneficiario y como titular, en el último día con derecho (no cambia ninguna cita) |

Con los datos regenerados, las 80 reglas dan 0 en las dos cargas.

## 4. Pruebas realizadas

| # | Prueba | Resultado |
|---|---|---|
| 1 | `construir.py --temporal --carga basica`: generar, estructura, comparación con el `.drawio`, carga, verificación, pruebas, consultas, diagrama | ✅ 15 s; 83 comprobaciones en 0; 39/39 |
| 2 | `construir.py --temporal` (masiva) | ✅ 915 s: generar 74, cargar 389, verificar 361 (antes de A10), probar 67, consultas 15; 83 en 0; 39/39 |
| 3 | `construir.py --recrear --sin-regenerar` sobre un servidor ya existente (masiva) | ✅ 490 s: carga 223, verificación 183 (antes de A10); 83 en 0; 39/39 |
| 4 | Scripts de DBeaver de la carga básica (`INSERT`, SQL puro) en una base vacía | ✅ 12 s; mismas filas que con `\copy`; 0 violaciones |
| 5 | `sql/instalar_todo.sql` solo con `psql` | ✅ estructura, zip, básica, verificación y 39/39 |
| 6 | Determinismo: generar dos veces y comparar el hash de todos los CSV | ✅ idénticos (básica y masiva) |
| 7 | La revisión detecta huecos metidos a propósito (`sql/31`, `debe_detectar`) | ✅ 7/7: derechohabiente sin expediente, receta sin medicamentos, solicitud sin estudios, estancia con un minuto sin cama, parentesco imposible, cita con médico de otra unidad, baja con adscripción abierta |
| 8 | La carga masiva rechaza datos inválidos aunque copie sin llaves foráneas (`sql/31`, `carga_debe_fallar`; cada caso exige ver *su* motivo en el error) | ✅ 4/4: segundo expediente (`UNIQUE` activo al copiar), detalle de una receta inexistente (llave foránea al reponerla), segunda adscripción vigente (índice único parcial al reponerlo), receta sin medicamentos (`fn_exigir_reglas`) |
| 9 | Los 28 casos previos de datos inválidos (disparadores, `CHECK`, `UNIQUE`, `EXCLUDE`), más «dos expedientes» | ✅ 28/28 |
| 10 | Las 22 consultas de ejemplo con IDs elegidos por subconsulta | ✅ en las dos cargas; con el millón, ninguna pasa de 3.1 s |
| 11 | Privacidad: los 140 archivos versionables contra el número real del registro patronal 1 del zip, rutas personales, correos y CURP con formato real | ✅ ninguno los contiene (todas las CURP usan la entidad ficticia `XX`). El nombre «Armando» solo aparece como nombre común de la plantilla y de los datos ficticios |
| 12 | Los scripts de carga con `DO … PERFORM` en lugar de `\g /dev/null` (hallazgo A7) | ✅ básica completa en 13 s. El mecanismo masivo sobre los CSV de la básica y los scripts de DBeaver dan las mismas 26,828 citas, 0 violaciones, las 81 llaves foráneas validadas y las secuencias al día |
| 13 | **Construcción masiva final**, con todos los cambios (`--temporal --sin-regenerar`) | ✅ 457 s sin generar (unos 9 min con la generación): carga 241, verificación 113, pruebas 72, consultas 25; 83 en 0; 39/39 |

## 5. Auditoría

Revisión del código de las cargas (`sql/13`, `sql/14`, `sql/21`, `sql/22`, `sql/30`, `sql/31`, `sql/32`,
`datos/generar_datos_inventados.py`, `datos/exportar_dbeaver.py`, `construir.py`), buscando cómo podría colarse un
dato inválido.

### Corregido

| # | Hallazgo | Riesgo | Corrección |
|---|---|---|---|
| A1 | La masiva solo exigía, antes del COMMIT, las 27 reglas de los disparadores. Las cardinalidades del E-R (mínimos: receta sin medicamentos, ingreso sin médico tratante…) y la coherencia entre módulos se revisaban después, en `sql/30`, con los datos ya confirmados | **alto**: los tres huecos de §3 habrían quedado guardados | `fn_exigir_reglas()` exige las 80 en las dos cargas |
| A2 | Los tres huecos de datos de §3 | **alto** | generador corregido |
| A3 | `fn_carga_masiva_fin` no comprobaba haber repuesto todo lo que quitó | medio: una llave foránea perdida dejaría de vigilar en silencio | cuenta las llaves validadas y los índices válidos repuestos, y falla si no son los mismos |
| A4 | La revisión en bloque corría sin estadísticas de las tablas recién llenadas | medio: planes malos, carga lenta | `ANALYZE` de las tablas cargadas, dentro de la transacción, antes de reponer llaves y revisar |
| A5 | Las secuencias se ajustaban después de revisar, y nada comprobaba que quedaran al día | medio: el primer `INSERT` de la aplicación chocaría con un ID existente | se ajustan antes de revisar, y la regla «secuencia por debajo del mayor ID» lo vigila |
| A6 | Las consultas de ejemplo usaban IDs fijos del millón | bajo: con la básica no devolvían nada | subconsultas que eligen el paciente, asegurado, UMF o consultorio con más datos |
| A7 | Los scripts de carga usaban `\g /dev/null` | bajo: falla en `psql` de Windows (por ejemplo, `3_carga_masiva_psql.sql` desde DBeaver) | bloques `DO … PERFORM` |
| A8 | `--derechohabientes` se ignoraba en silencio con `--sin-regenerar` | bajo | aviso |
| A9 | `sql/30` contaba todas las tablas dos veces | bajo: 46 millones de filas recorridas de más | se cuentan una vez, con su rango de IDs |
| A10 | `sql/30` evaluaba dos veces la vista con todas las reglas: una para mostrarla y otra para decidir si fallar | medio: la verificación del millón tardaba 3 a 6 minutos | se calcula una vez en una tabla temporal: 57 s |

### Revisado sin cambios

- **Cobertura de los disparadores:** cada comprobación de los 24 disparadores de `sql/11` tiene su regla en
  `fn_revisar_reglas` (27 en total). Con los disparadores apagados en la masiva, nada queda sin revisar.
- **Concurrencia:** la masiva toma bloqueos exclusivos de las tablas que llena (`ALTER TABLE`) durante toda la
  transacción. Nadie puede insertar mientras faltan las llaves foráneas.
- **Inyección:** las funciones arman SQL dinámico solo con `regclass` y `format('%I')`.
- **Datos sensibles:** `Legacy/Formatos/`, planeación, revisiones y el zip anterior siguen fuera de git
  (`.gitignore`). El zip de catálogos v15 se versiona solo en la rama `proyecto-completo`, por decisión del equipo;
  trae el número original del registro patronal 1, pero la base carga uno ficticio (`datos/ajustes_zip.csv` dice
  «(reservado)»).

### Aceptado (documentado)

| # | Punto | Por qué se acepta |
|---|---|---|
| B1 | `setval` no es transaccional: si una carga falla, las secuencias quedan avanzadas | inocuo: las cargas usan IDs explícitos y la siguiente las vuelve a ajustar |
| B2 | En DBeaver, la básica con `INSERT` confirma por partes: si la revisión del último archivo falla, lo anterior ya quedó | hay que borrar la base y empezar de cero (`EJECUCION.md`); `construir.py` y `psql` cargan todo en una transacción |
| B3 | `sql/31` toma bloqueos exclusivos de 4 tablas y, con el millón, tarda un minuto en el caso que exige las 80 reglas | se corre en bases de prueba; no deja cambios (`ROLLBACK`) |
| B4 | «Estatus distinto del derecho calculado» usa `CURRENT_DATE` | vale hasta el 31 de julio de 2027 (sección «Fecha de corte» de `EJECUCION.md`); por eso no está entre las 80 que exigen las cargas |
| B5 | El E-R marca la participación del derechohabiente en «Abre» como parcial; aquí se exige un expediente por persona | decisión del equipo («se recomienda UNIQUE»), y en la práctica todo adscrito a una UMF tiene expediente |
| B6 | En la básica nadie está hospitalizado a la fecha de corte, así que la consulta 9 sale vacía | con 5,000 personas, la probabilidad de un internamiento abierto ese día es baja; en la masiva hay 59 |

## 6. Cómo reproducir

```
python3 construir.py --temporal --carga basica      # 15 s, sin zip
python3 construir.py --temporal                     # 10 min, con el zip
```

En cualquier base cargada:

```sql
SELECT * FROM public.fn_revisar_cardinalidad() WHERE violaciones > 0;
SELECT * FROM public.fn_revisar_coherencia()   WHERE violaciones > 0;
SELECT * FROM public.fn_revisar_reglas()       WHERE violaciones > 0;
```

Las tres deben devolver cero filas.
