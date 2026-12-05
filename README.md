# BD IMSS — del E-R a PostgreSQL

Diseño y construcción de una base de datos sobre el IMSS: E-R → modelo relacional → scripts PostgreSQL → carga de datos.

> **Proyecto escolar.** No es un sistema oficial ni está afiliado al IMSS. Todas las personas, citas y
> expedientes cargados son **ficticios**.

---

## Cómo va (4 de diciembre de 2026)

La base es **1:1 con el relacional v15** (`IMSS_relacional_v15.drawio`, revisado el 4 de diciembre: 54 tablas,
sin las de teléfonos y contactos) y carga los catálogos del zip v15. Todo se construye y comprueba con un comando:
`python3 construir.py --temporal`. Guía completa en [`EJECUCION.md`](EJECUCION.md).

### Ramas

| Rama | Para qué | Trae | Carga por omisión |
|---|---|---|---|
| `main` | probar | todo, menos el zip de catálogos; la carga básica ya generada | básica: 5,000 derechohabientes, en segundos |
| `proyecto-completo` | el proyecto real | lo de `main` más el zip de catálogos v15 y la huella del millón | masiva: 1,000,000, que se genera idéntica (unos 10 minutos) |
| `docker-main` | probar sin instalar PostgreSQL ni Python | lo de `main` más el servidor en Docker (`compose.yaml`) | básica, construida dentro del contenedor |

Las dos tienen la misma estructura, las mismas reglas y los mismos catálogos ya convertidos (`datos/csv_zip/`).
La masiva no se sube como CSV (son 4 GB): se genera con el zip y `construir.py` comprueba, archivo por archivo, que
salió igual a la de referencia (`datos/csv_masiva.sha256`).

| Entregable | Fecha planeada | Estado | Nota |
|---|---|---|---|
| Alcance, descripción y diagramas E-R | 18–23 nov | ✅ | E-R v15 incluido en el `.drawio` |
| Investigación de campo | 23 nov | 🟡 | formatos transcritos |
| Modelo relacional | 26 nov | ✅ | v15; arquitectura en [`ARQUITECTURA_v15.md`](ARQUITECTURA_v15.md) |
| Diccionario de datos | 26 nov | 🟡 | falta el documento |
| Script | 29 nov | ✅ | `sql/`, igual al relacional salvo 2 desviaciones declaradas |
| Carga de datos | 29 nov | ✅ | dos cargas: básica (5,000 derechohabientes, en git) y masiva (1,000,000, 45.5 millones de filas); ninguna confirma datos que violen llaves, cardinalidades o reglas; 84 comprobaciones en 0 |
| Conexión desde cualquier cliente | — | 🟡 | `construir.py` deja la base en el servidor y muestra los datos de conexión; probado con `psql`, falta con los clientes gráficos del equipo |
| Interfaz y conexión desde un lenguaje anfitrión | 30 nov | ❌ | sin empezar |
| CRUD | 1 dic | ❌ | sin empezar |
| Integración, pruebas y ensayo | 9 dic | ⏳ | |
| **Entrega final** | **10 dic** | ⏳ | |

---

## Uso

### Con Docker (sin instalar PostgreSQL ni Python)

Solo hace falta Docker: Docker Desktop en Windows o macOS, o Docker Engine con `docker compose` en Linux. Desde la
carpeta raíz:

```
docker compose up -d --wait
```

La primera vez construye la imagen y la base. Igual que `construir.py`, la compara con el `.drawio`, carga, exige
las reglas, verifica (84 comprobaciones) y prueba que se rechacen datos inválidos (46 casos). Con la carga básica
tarda unos 15 segundos, más la descarga de la imagen la primera vez. `--wait` regresa cuando la base está lista;
si algo falla, el contenedor se detiene y `docker compose logs` dice por qué.

Después, conéctate desde cualquier cliente de PostgreSQL (DBeaver, pgAdmin, DataGrip, VS Code, `psql`…) o desde un
lenguaje anfitrión:

| Dato | Valor |
|---|---|
| Servidor (host) | `localhost` |
| Puerto | `5433` (no `5432`, para no chocar con un PostgreSQL ya instalado) |
| Base | `imss` |
| Usuario / contraseña | `imss` / `imss` |
| URL | `postgresql://imss:imss@localhost:5433/imss` · JDBC: `jdbc:postgresql://localhost:5433/imss` |

Las tablas están en un esquema por módulo (`organizacion`, `consulta`…), no en `public`.

| Quiero… | Comando |
|---|---|
| Ver el avance y los datos de conexión | `docker compose logs -f` |
| Abrir `psql` dentro del contenedor | `docker compose exec bd psql -U imss -d imss` |
| Apagar o encender (la base se conserva) | `docker compose stop` · `docker compose start` |
| Reconstruir desde cero (por ejemplo, tras cambiar `sql/` o los generadores) | `docker compose down -v` y luego `docker compose up -d --build --wait` |
| Cambiar el puerto, el usuario, la contraseña o la carga | copia `.env.ejemplo` como `.env` y edítalo |

Qué trae la imagen, cómo se ajustó y cómo usar la masiva: [`EJECUCION.md`](EJECUCION.md#con-docker).

### Requisitos (sin Docker)

- Python 3, solo biblioteca estándar.
- PostgreSQL 15 o posterior con `btree_gist` (paquete *contrib*). Probado en 18.
- Para la carga masiva y el análisis de campo: el zip `Catalogos_BD_IMSS_v15-*.zip` en la raíz. Viene en la rama
  `proyecto-completo`, no en `main`. La carga básica no lo necesita.

### Construir y comprobar (desde la carpeta raíz)

| Quiero… | Comando | Tiempo |
|---|---|---|
| Probar todo, sin tocar mi servidor (básica en `main`, masiva en `proyecto-completo`) | `python3 construir.py --temporal` | 15 s · 10 min |
| Elegir la carga | agrega `--carga basica` o `--carga masiva` (la masiva necesita el zip) | |
| Crear la base `imss` en mi servidor y conectarme con cualquier cliente | `python3 construir.py` | |
| Usar otro servidor (local, contenedor o remoto) | agrega `--host`, `--puerto` y `--usuario` | |
| Rehacerla si ya existe | agrega `--recrear` | |
| Otro volumen | agrega `--derechohabientes 50000` | |
| Usar los CSV que ya tengo | agrega `--sin-regenerar` | |
| Solo generar CSV y scripts de SQL puro | `python3 construir.py --solo-archivos` | |

La conexión se toma de `--host`, `--puerto` y `--usuario`, o de `PGHOST`, `PGPORT`, `PGUSER` y `PGPASSWORD`; si el
servidor pide contraseña y no está en `PGPASSWORD`, se pregunta una vez. Cada paso se detiene al primer error y deja el
detalle en `construccion.log`. Con `--temporal`, el servidor se crea en una carpeta `servidor_temporal_*` y se
borra al terminar. La masiva necesita unos 4 GB para CSV y 8 GB para la base.

`construir.py` hace, en orden:

1. genera los CSV;
2. crea la estructura;
3. la compara con el `.drawio`;
4. carga los datos y exige las reglas;
5. verifica: `sql/30`, 84 comprobaciones en 0;
6. prueba que se rechacen datos inválidos: `sql/31`, 46 casos;
7. corre las consultas de ejemplo y regenera el diagrama.

### Sin `construir.py`

- Solo con `psql`, con la carga básica:

  ```
  createdb imss && psql -v ON_ERROR_STOP=1 -d imss -f sql/instalar_todo.sql
  ```

- Paso a paso, desde la raíz:
  1. `sql/instalar_esquema.sql`;
  2. `sql/20_carga_datos_zip.sql`;
  3. `sql/21_carga_basica.sql` **o** `sql/22_carga_masiva.sql`, no las dos;
  4. `sql/30_verificacion.sql`;
  5. `sql/31_pruebas_reglas.sql`.
- Desde el editor de cualquier cliente: los archivos de SQL puro de `sql/sql_puro/` (`--solo-archivos` los genera), en
  el orden de [`EJECUCION.md`](EJECUCION.md#cargar-desde-el-editor-de-un-cliente-sin-construirpy-ni-psql).

### Consultar

Conéctate a la base `imss` con cualquier cliente de PostgreSQL (DBeaver, pgAdmin, DataGrip, VS Code, `psql`…): al
terminar, `construir.py` muestra servidor, puerto, base, usuario y la URL. Las tablas están en un esquema por módulo,
no en `public` ([`EJECUCION.md`](EJECUCION.md#conectarse-desde-cualquier-cliente)). Abre
[`sql/32_consultas.sql`](sql/32_consultas.sql): 22 consultas entre módulos que funcionan con las dos cargas.

Para revisar las reglas en cualquier momento:

```sql
SELECT * FROM public.fn_revisar_cardinalidad() WHERE violaciones > 0;   -- llaves y cardinalidades del E-R
SELECT * FROM public.fn_revisar_coherencia()   WHERE violaciones > 0;   -- reglas de negocio entre módulos
SELECT * FROM public.fn_revisar_reglas()       WHERE violaciones > 0;   -- reglas de los disparadores
SELECT public.fn_exigir_reglas();                                       -- error si algo no da 0
```

### Problemas comunes

| Mensaje o síntoma | Qué hacer |
|---|---|
| `La base «imss» ya existe` | agrega `--recrear`, o usa `--base otro_nombre` |
| `No hay datos de la carga masiva` | falta el zip: cámbiate a la rama `proyecto-completo` o usa `--carga basica` (en Docker, `IMSS_CARGA` vacío o `basica` en `.env`) |
| Docker: `port is already allocated` | el puerto 5433 está ocupado: pon otro en `IMSS_PUERTO` (`.env`) |
| Docker: `container imss-bd-1 exited (1)` | no se pudo construir la base: `docker compose logs` dice por qué; corrige y vuelve a `docker compose up -d --wait` |
| Docker: cambié usuario o contraseña en `.env` y no cambian | solo cuentan al crear el volumen: `docker compose down -v` y vuelve a levantarlo |
| `extension "btree_gist" is not available` | instala los paquetes *contrib* de PostgreSQL |
| `Los datos violan reglas del modelo: …` | la carga no guardó nada; el mensaje dice qué regla y cuántas filas |
| Después del 31 de julio de 2027 falla «Estatus del derechohabiente distinto de su derecho calculado» | regenera con otra fecha de corte (`HOY` en `datos/generar_datos_inventados.py`) |

Más detalle, qué hace cada paso y dónde cambiar cada cosa: [`EJECUCION.md`](EJECUCION.md). Revisión contra el
relacional, pruebas y auditoría: [`REPORTE_RELACIONAL_v15.md`](REPORTE_RELACIONAL_v15.md) (y, de las dos cargas,
[`REPORTE_CARGAS_v15.md`](REPORTE_CARGAS_v15.md)).

---

## El modelo

| Módulo (esquema) | Tablas |
|---|---|
| `laboratorio` | 9 |
| `organizacion` | 9 |
| `expediente` | 7 |
| `derechohabiencia` | 6 |
| `farmacia` | 5 |
| `hospitalizacion` | 5 |
| `afiliacion` | 4 |
| `incapacidad` | 4 |
| `consulta` | 3 |
| `personal` | 2 |
| **Total** | **54** (330 columnas, 75 llaves foráneas) |

![Tablas puente](relacional/png/01_tablas_puente.png)

Diagrama completo: [`relacional/png/00_completo.png`](relacional/png/00_completo.png) ·
en texto: [`relacional/ESQUEMA_RELACIONAL.md`](relacional/ESQUEMA_RELACIONAL.md)

---

## Los datos

| Origen | Qué trae | Filas |
|---|---|---|
| Zip de catálogos v15 | 21 catálogos: unidades, áreas por unidad, estudios, patrones, registros patronales, medicamentos… | 31,255 |
| Datos ficticios, carga básica | 5,000 derechohabientes con sus afiliaciones, citas, notas, recetas, estudios, hospitalizaciones e incapacidades de 2000 a 2026 | 294,568 |
| Datos ficticios, carga masiva | lo mismo para 1,000,000 de derechohabientes | 45,492,633 |

El análisis de campo del zip (qué cambió, qué alteró Excel, perfil de cada columna) está en
[`ANALISIS_CATALOGOS_v15.md`](ANALISIS_CATALOGOS_v15.md) y en `ARQUITECTURA_v15.md` §4.

Lo inventado se reconoce a simple vista: CURP con entidad `XX`, NSS de la subdelegación `00`, folios `FIC-`,
teléfonos `000`, correos en los dominios reservados `example.com`, `.net` y `.org`. La carga masiva tiene **1,000,000 de derechohabientes de 1 a 99 años** repartidos en los 32 estados, con
**5.3 millones de citas** (de unas 116,000 en 2000 a 263,000 en 2025), 5.7 millones de notas médicas,
2.4 millones de recetas y 800,000 solicitudes de estudios. Los valores salen de una plantilla amplia
([`datos/plantilla.py`](datos/plantilla.py): nombres por generación, 435 apellidos, 120 puestos, 24 padecimientos
crónicos, frases clínicas) y de los catálogos de apoyo del zip, así que casi no se repiten: hay 941,000 nombres
completos distintos y 1.3 millones de textos de síntomas distintos. Los datos son consistentes entre módulos:

- cada paciente se atiende en su estado y solo mientras tiene derecho;
- el diagnóstico va con el sexo y la edad, y de él salen el motivo, la especialidad, la receta y los estudios;
- los padecimientos crónicos del expediente generan sus consultas de control;
- el personal cambia con los años, y cada médico tiene una edad acorde a su CURP;
- las incapacidades forman series;
- las defunciones cierran afiliaciones y adscripciones.

### Dos cargas

| | Básica | Masiva |
|---|---|---|
| Derechohabientes | 5,000 | 1,000,000 |
| CSV | `datos/csv_basica/`, 20 MB, en git | `datos/csv_masiva/`, 4 GB, se genera con el zip |
| Cómo inserta | fila por fila con todo activo: llaves, `UNIQUE`, `CHECK`, llaves foráneas y disparadores | como `pg_restore`: sin llaves foráneas ni índices secundarios mientras copia; llaves primarias y `UNIQUE` siguen activos, y al final repone y revisa todo |
| `construir.py --temporal` | 15 segundos | 10 minutos |

Las dos exigen, antes de confirmar, 81 reglas en bloque (`sql/13_revision.sql`):

- las 26 de los disparadores;
- 23 de llaves y cardinalidades del E-R;
- 32 de coherencia entre módulos.

Por ejemplo: un expediente por derechohabiente, y ninguno sin él; toda receta con medicamentos; toda estancia
cubierta por camas del ingreso al egreso, sin huecos; quien está dado de baja no tiene nada abierto. Si un dato
falla, no se guarda nada. Los IDs de cada tabla van de 1 al total, sin huecos. Detalle en
`ARQUITECTURA_v15.md` §5.5; las reglas con que se generan los datos, en §5.4.

En [`sql/32_consultas.sql`](sql/32_consultas.sql) hay 22 consultas de ejemplo que cruzan módulos: del expediente a
los estudios del paciente, estudios en un estado y año, quién tenía derecho en una fecha de 2007, defunciones por
año, médicos de un consultorio a lo largo del tiempo… Fecha de corte: 2 de diciembre de 2026.

---

## Qué hay en el repositorio

| Ruta | Contenido |
|---|---|
| `construir.py`, `EJECUCION.md` | construcción automática y guía |
| `compose.yaml`, `Dockerfile`, `docker/`, `.env.ejemplo` | el servidor en Docker (rama `docker-main`) |
| `REPORTE_RELACIONAL_v15.md` | revisión contra el relacional actualizado (tablas de más), pruebas y auditoría |
| `REPORTE_CARGAS_v15.md` | pruebas y auditoría de las dos cargas (llaves, cardinalidad, reglas) |
| `IMSS_relacional_v15.drawio` | **modelo vigente** |
| `ARQUITECTURA_v15.md` | arquitectura, contraste con v13, zip de catálogos, desviaciones y pendientes |
| `ANALISIS_CATALOGOS_v15.md` | análisis de campo del zip de catálogos (generado) |
| `sql/` | estructura (`00–12`), revisión de reglas (`13`), funciones de carga masiva (`14`), cargas (`20` zip, `21` básica, `22` masiva), verificación (`30`, `31`), consultas de ejemplo (`32`) y `sql_puro/` (generado: los mismos scripts sin órdenes de `psql`, para el editor de cualquier cliente) |
| `datos/` | generadores y su plantilla (`plantilla.py`), comprobación contra el diagrama, análisis de campo, CSV del zip, `ajustes_zip.csv` y la carga básica (`csv_basica/`); la masiva (≈4 GB) se genera y no se versiona (en `proyecto-completo`, su huella `csv_masiva.sha256`) |
| `auditoria/` | ataques a las reglas, conteos de incoherencias y prueba de mutación y concurrencia |
| `relacional/` | diagrama generado leyendo la base |
| `01_PLAN_Y_ROADMAP.md` | plan |
| `Legacy/` | versiones y documentos anteriores: `v13/` (E-R y contexto), `zip_anterior/` (zip, cobertura y CLUES) |

## Qué no se publica

| Se queda fuera | Motivo |
|---|---|
| Formatos originales llenados | datos personales y médicos |
| Zips de catálogos (en `main`) | traen un número de registro patronal que parece real (en la base se sustituye); el zip v15 se versiona solo en `proyecto-completo` |
| Documento de planeación | nombres completos de personas |
| Transcripción de la revisión en clase | conversación de terceros |

Además, el número de un registro patronal se sustituyó por uno ficticio. Los catálogos sí incluyen nombres y
teléfonos institucionales (por ejemplo, de titulares de las OOAD).

## Supuestos tomados (por confirmar)

Ver la sección 5 de [`ARQUITECTURA_v15.md`](ARQUITECTURA_v15.md).
