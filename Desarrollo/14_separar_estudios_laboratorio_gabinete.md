# Separar los estudios de laboratorio y de gabinete: revisión del diseño

Revisión hecha el 10 de diciembre de 2026 con la skill `revisar-diseno`, sobre `sql/07_laboratorio.sql`, `sql/11_reglas.sql`,
`sql/12_vistas.sql`, `sql/13_revision.sql`, `sql/31_pruebas_reglas.sql`, los catálogos de `datos/catalogos/laboratorio/`
y los CSV de `Desarrollo/Estudios.zip`. No se cambió SQL, ni datos, ni diagramas.

## 0. Conteos actuales (comprobados con `revisar.py`)

36 tablas, 266 columnas, 47 llaves foráneas y 12 circuitos independientes. El enunciado dice «263 columnas, 47 tablas»:
47 es el número de llaves foráneas, no de tablas, y 263 era el conteo de v20 antes de integrar las PR #1 y #2.

## 1. Hallazgos en los datos que cambian la propuesta

| # | Hallazgo | Evidencia (comprobado) |
|---|---|---|
| H1 | Los CSV traen **631** estudios, no 630 | 469 de laboratorio y 162 de gabinete; ninguna clave ni nombre se repite entre los dos |
| H2 | **La equivalencia no es uno a uno.** 21 de los 44 estudios de laboratorio del proyecto son **perfiles** que equivalen a varias claves oficiales | `equivalencia_estudios_proyecto.csv`, `tipo_equivalencia = perfil: varias claves`. Ejemplos: Química Sanguínea de 6 Elementos → 6 claves; Perfil Prenatal → 6 claves |
| H3 | Varias claves las comparten varios estudios del proyecto | 40.01.017 (Glucosa) la usan los estudios 8, 9, 10, 12, 26 y 39; 40.07.001, 40.07.002 y 40.07.003 la usan los tres cultivos (40, 41 y 42) |
| H4 | Los 30 de gabinete sí son uno a uno y sin repetir | 30 claves GAB distintas |
| H5 | Entre los 74 estudios usan 98 claves distintas: 68 de laboratorio y 30 de gabinete. Las 98 existen en los CSV | — |
| H6 | Solo los 44 estudios de laboratorio actuales tienen parámetros (`detalle_estudio`) y método (`regla_metodos`) | Los otros ~400 de laboratorio no podrían llevar resultado |
| H7 | Hay equivalencias que pierden información | CTGO (estudio 12, 3 glucosas) → solo 40.01.017 Glucosa; urocultivo, exudado faríngeo y coprocultivo → el mismo «Cultivo (sólo aislamiento)», con muestra «según el sitio» |
| H8 | La columna `muestra` parece rellenada por omisión | 395 de 469 dicen «suero o plasma», incluso 40.07.002 *Identificación bacteriana* |
| H9 | Hay nombres más largos que `VARCHAR(120)` | El más largo mide 143 caracteres |
| H10 | `nivel_atencion_minimo` choca con lo que el generador ya hace | 15 de los 30 de gabinete y 5 de los de laboratorio piden nivel 2 o 3. Hay que revisar si hoy se realizan en UMF (nivel 1) |

**Consecuencia de H2 y H3:** no se puede tener `estudio.clave NOT NULL UNIQUE` con las claves reales y conservar a la vez los
74 estudios tal como están. Un perfil no tiene una clave, y una clave aparece en varios perfiles.

## 2. Diseño propuesto (supertipo con dos subtipos, con discriminador)

```sql
CREATE TABLE estudio (
    estudio_id            SERIAL CONSTRAINT pk_estudio PRIMARY KEY,
    tipo                  VARCHAR(12)  NOT NULL CONSTRAINT ck_estudio_tipo CHECK (tipo IN ('laboratorio', 'gabinete')),
    clave                 VARCHAR(12)  NOT NULL CONSTRAINT uq_estudio_clave UNIQUE,
    nombre                VARCHAR(160) NOT NULL CONSTRAINT uq_estudio_nombre UNIQUE,
    nivel_atencion_minimo SMALLINT     NOT NULL CONSTRAINT ck_estudio_nivel CHECK (nivel_atencion_minimo BETWEEN 1 AND 3),
    preparacion           TEXT,
    CONSTRAINT uq_estudio_id_tipo UNIQUE (estudio_id, tipo)          -- destino de las FK compuestas
);

CREATE TABLE estudio_laboratorio (
    estudio_id    INTEGER     CONSTRAINT pk_estudio_laboratorio PRIMARY KEY,
    tipo          VARCHAR(12) NOT NULL DEFAULT 'laboratorio' CONSTRAINT ck_estudio_laboratorio_tipo CHECK (tipo = 'laboratorio'),
    grupo         VARCHAR(60) NOT NULL,          -- Química Clínica, Hematología, Microbiología…
    muestra       VARCHAR(40) NOT NULL,          -- suero o plasma, orina, heces…
    procesamiento VARCHAR(25) CONSTRAINT ck_estudio_laboratorio_procesamiento
                  CHECK (procesamiento IN ('en_sitio', 'en_sitio_o_referencia', 'referencia')),
    CONSTRAINT fk_estudio_laboratorio_estudio FOREIGN KEY (estudio_id, tipo) REFERENCES estudio (estudio_id, tipo)
);

CREATE TABLE estudio_gabinete (
    estudio_id      INTEGER     CONSTRAINT pk_estudio_gabinete PRIMARY KEY,
    tipo            VARCHAR(12) NOT NULL DEFAULT 'gabinete' CONSTRAINT ck_estudio_gabinete_tipo CHECK (tipo = 'gabinete'),
    modalidad       VARCHAR(50) NOT NULL,        -- Radiología simple, Tomografía, Ultrasonido…
    region          VARCHAR(40) NOT NULL,        -- Tórax, Cabeza, Columna…
    medio_contraste BOOLEAN     NOT NULL,
    cie9mc          VARCHAR(6)  NOT NULL,        -- procedimiento, CIE-9-MC (catálogo de la NOM-024)
    CONSTRAINT fk_estudio_gabinete_estudio FOREIGN KEY (estudio_id, tipo) REFERENCES estudio (estudio_id, tipo)
);

-- los parámetros solo son de laboratorio: la FK baja al subtipo
ALTER TABLE detalle_estudio ... REFERENCES estudio_laboratorio;
```

### Qué columnas del CSV quedan fuera, y por qué

| Columna del CSV | Decisión | Motivo (regla del proyecto) |
|---|---|---|
| `grupo` (número) | fuera | Sale de la clave (40.**01**.003): regla «¿se puede obtener de otro lado?» |
| `nombre_grupo` | entra como `grupo` | Es del estudio. Son 24 valores, demasiados para un CHECK, y una tabla de una lista sobraría |
| `en_contrato_segundo_nivel`, `en_contrato_tercer_nivel`, `fuente` | fuera | Contratos y procedencia: política o metadato (regla 6) |
| `area` (gabinete) | fuera | El área que realiza el estudio sale de la cita (reunión del 8 de dic.); además la determina la modalidad |
| `cie9mc_descripcion` | fuera | Depende de `cie9mc`, no del estudio (dependencia transitiva) |
| `procesamiento` | **a confirmar** | En el SMI depende de la unidad (Tabasco HGZ frente a UMAE Puebla), no solo del estudio. Si es de la unidad, es política (regla 6) |

### Exclusividad y totalidad

- **No en los dos subtipos:** la estructura lo garantiza. El estudio tiene un solo `tipo`; `estudio_laboratorio` solo puede
  apuntar a `(id, 'laboratorio')` y `estudio_gabinete` solo a `(id, 'gabinete')`. Cambiar `estudio.tipo` con el subtipo
  ya creado lo rechaza la FK.
- **En al menos uno (totalidad):** ninguna FK puede exigir que exista la fila hija. Hace falta un `CONSTRAINT TRIGGER
  ... DEFERRABLE INITIALLY DEFERRED` sobre `estudio` y sobre los subtipos (al borrar) que compruebe, al confirmar la
  transacción, que el estudio tiene su fila en el subtipo de su tipo. Es regla de la base (coherencia), no de negocio,
  y va en `docs/disparadores.md` y en `sql/13_revision.sql`. El modo de carga (`fn_en_carga`) debe dejarla para la revisión.

### Con discriminador frente a sin discriminador

| | Con `tipo` y FK compuesta (recomendada) | Sin `tipo` |
|---|---|---|
| Que no esté en los dos | La estructura (FK y CHECK) | Disparador en cada subtipo; con concurrencia necesita bloqueo |
| Que esté en alguno | Disparador diferido | Disparador diferido |
| `fn_detalle_solicitud_validar`, `sql/13` y las vistas | **Sin cambios**: siguen leyendo `estudio.tipo` | Cambiar cada `e.tipo` por `EXISTS` sobre un subtipo, o por una vista |
| Columnas | +3 (`tipo` en el supertipo, ya existe, y un `tipo` constante en cada subtipo) | 2 menos |
| Lo que marca `revisar.py` | «columna que nunca cambia» en los dos `tipo` de los subtipos: se justifica por escrito | nada |

Se recomienda conservar el discriminador. Es lo único que hace que la exclusividad dependa de la estructura y no de un disparador, que es justo
lo que pide el profesor. El costo es una columna constante por subtipo, que queda documentada.

### Circuitos y responsabilidades

- `estudio_laboratorio`: las características de laboratorio de un estudio. `estudio_gabinete`: las características de
  gabinete de un estudio. Cada una tiene una responsabilidad y datos propios, y ninguna tiene columnas siempre NULL.
- Cada subtipo tiene una sola FK, hacia `estudio`. No se forma ningún circuito nuevo: se agregan 2 tablas y 2 aristas, así que el
  número de circuitos independientes sigue en 12.
- El circuito que ya existía `detalle_estudio – estudio – detalle_solicitud – resultado – parametro` pasa a recorrer
  `estudio_laboratorio`. Su justificación (lo cuida `fn_resultado_validar`) no cambia.
- `detalle_solicitud` sigue apuntando a `estudio`, porque una solicitud mezcla los dos tipos en la misma orden.
  **A confirmar:** `interpretacion` y `archivo` siguen siempre NULL en los estudios de laboratorio. Si el profesor también quiere separar
  «cómo se hace» en la realización, la opción simétrica sería sacarlas a un informe de gabinete 1:1 con `detalle_solicitud`
  (el laboratorio ya tiene su `resultado`). Esto queda fuera de este cambio, salvo que se pida.

Conteo esperado: 38 tablas, 279 columnas (266 + 2 en `estudio` + 5 + 6) y 49 llaves foráneas.

## 3. La decisión de carga: 74 frente a 631

| Opción | Qué es | Gana | Pierde |
|---|---|---|---|
| **A. 631 oficiales** (recomendada) | Un estudio es una clave oficial. Los 21 perfiles se reparten en sus claves: pedir «QS de 6» son 6 renglones de `detalle_solicitud` | Las claves reales, sin NULL y únicas; el catálogo completo | Los perfiles como unidad de pedido y lo que señala H7 (CTGO, sitio del cultivo). Hay que repartir los parámetros de cada perfil entre sus claves y pasar las reglas por nombre (`estudios.csv`, `estudios_diagnostico.csv`, `metodos`, `plantillas_gabinete.csv`) a los nombres oficiales. El generador solo pide los 98 estudios que tienen parámetros o plantilla |
| B. Solo los 74 | Se conservan los estudios del proyecto | Los ids y las reglas actuales | No cumple «claves reales»: 21 estudios no tienen una clave (necesitarían `clave` NULL o varias) |
| C. 631 más perfiles | Los oficiales y una tabla perfil–estudio | No se pierde nada | Una tabla más y una relación de estudio consigo mismo por una asociativa (regla 2 y regla 3: hay que justificarla ante el profesor) |

Con A, `sql/13_revision.sql:817` («estudio de laboratorio sin método») tiene que limitarse a los estudios que se piden, o
llenar el método de los 469. Los 533 estudios sin parámetros quedan en el catálogo para pedirse, pero el generador no los usa.

## 4. Lo que se rompe y hay que adaptar

- `sql/31_pruebas_reglas.sql:884` (`UPDATE estudio SET tipo = 'gabinete'` y que la revisión lo detecte): con la FK
  compuesta, el UPDATE lo rechaza la estructura. La prueba debe pasar a `debe_fallar`, porque el caso se vuelve imposible.
- `sql/31_pruebas_reglas.sql:855` sigue fallando por el CHECK: sin cambio.
- `sql/20_carga_catalogos.sql:18`: la carga de los tres catálogos.
- `datos/depurar_catalogos.py` (líneas 137, 585–590, 1237–1260 y 1800), `generar_datos_inventados.py` (463–464, 789, 2149 y 2202),
  `estudio_area.csv` (sigue sirviendo al generador), `exportar_sql_puro.py`, el diagrama y la documentación.
- Lo que hoy usa `estudio.tipo` sigue funcionando con el discriminador; sin él, todo se reescribe.

## 5. Tabla de salida

| Tabla.columna | Problema | Evidencia | Propuesta | Qué se pierde | ¿Confirmar con el profesor? |
|---|---|---|---|---|---|
| estudio.tipo | Un CHECK no basta para separar | Pedido del profesor | Supertipo con 2 subtipos y FK compuesta | — | No |
| estudio.clave | No existe; la equivalencia no es 1:1 | H2, H3 | Opción A: un estudio por clave oficial | Los perfiles como unidad | **Sí** (A, B o C) |
| estudio_laboratorio.procesamiento | Puede depender de la unidad | SMI de dos unidades distintas | Dejarla fuera, o confirmar | Si se deja fuera, en qué sitio se procesa | **Sí** |
| estudio_laboratorio.muestra | Datos dudosos | H8 | Entra, revisando los casos «suero o plasma» evidentes | — | No |
| estudio.nivel_atencion_minimo | Choca con los datos generados | H10 | Atributo informativo; la política sigue siendo del negocio (regla 6). A lo más, una consulta en `sql/13` | — | Supuesto: hay que comprobarlo con la base pequeña |
| detalle_solicitud.interpretacion, archivo | Siempre NULL en laboratorio | Esquema actual | Fuera de este cambio | — | **Sí**, si quiere la separación también en la realización |
| subtipo.tipo | Columna constante | Diseño | Se justifica: es lo que hace estructural la exclusividad | — | No |
