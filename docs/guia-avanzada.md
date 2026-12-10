# Guía avanzada

Detalles de la construcción, la configuración y las dos cargas de datos. Para empezar, basta el [README](../README.md).

## Con Docker

Solo hace falta Docker: el servidor, Python y sus versiones vienen en la imagen. Desde la carpeta raíz del repositorio:

```
docker compose up -d --wait
```

Al terminar, cualquier cliente se conecta con servidor `localhost`, puerto `5433`, base `imss`, usuario `imss` y
contraseña `imss` (más abajo, [«Conectarse desde cualquier cliente»](#conectarse-desde-cualquier-cliente)).

### Qué hace

| Momento | Qué pasa |
|---|---|
| Construir la imagen (`up` lo hace la primera vez; `--build` lo repite) | imagen `imss-bd`: PostgreSQL 18 oficial (Debian 13), Python 3 y solo los archivos que usa `construir.py`. El `.dockerignore` deja fuera `.git`, los documentos y `.env` |
| Primer arranque | crea el servidor en el volumen `imss_datos` y corre `construir.py` dentro del contenedor, con todos sus pasos y comprobaciones. Construye la base como `imss_construccion` y al final la renombra `imss`: ningún cliente ve una base a medias |
| Si algo falla | el contenedor se detiene y `docker compose logs` dice por qué. No queda una `imss` incompleta, y el siguiente arranque vuelve a intentarlo |
| Arranques siguientes | la base ya existe: el servidor queda listo en un segundo |

El punto de entrada es `docker/iniciar.sh`: arranca PostgreSQL con el de la imagen oficial y, si la base no existe,
la construye. El contenedor se reporta «healthy» cuando la base `imss` está completa; `--wait` espera a eso.

| Quiero… | Comando |
|---|---|
| Ver el avance y los datos de conexión | `docker compose logs -f` |
| Abrir `psql` dentro del contenedor | `docker compose exec bd psql -U imss -d imss` |
| Apagar o encender (la base se conserva) | `docker compose stop` · `docker compose start` |
| Reconstruir desde cero, por ejemplo tras cambiar `sql/` o los generadores | `docker compose down -v` y luego `docker compose up -d --build --wait` |
| Traer el registro de la construcción | `docker compose cp bd:/imss/construccion.log .` |

### Por qué esta imagen y estos ajustes

- **Imagen oficial de PostgreSQL, sobre Debian 13.** Trae el servidor, `psql` y `btree_gist`, y se actualiza con
  cada versión menor. Ubuntu daría lo mismo, pero habría que agregar el repositorio de PostgreSQL e instalarlo.
  Alpine es más chica, pero su biblioteca C (musl) hace más lentos a Python y a PostgreSQL.
- **Collation `C.UTF-8` del proveedor interno de PostgreSQL.** Es la más rápida para ordenar y crear índices, y no
  depende de la versión del sistema. Ordena por código de carácter: `Zeta` antes que `arbol`, y `Árbol` después de
  `nube`. Para ordenar en español: `ORDER BY nombre COLLATE "es-MX-x-icu"`.
- **WAL mínimo y confirmación asíncrona** (`wal_level=minimal`, `synchronous_commit=off`). Cargan más rápido. Un
  apagón puede perder las últimas transacciones, pero no corrompe la base: `fsync` sigue activo.
- **Solo mientras se construye la base:** puntos de control cada 8 GB de WAL o 30 minutos, y el WAL viejo se borra
  en lugar de guardarse para reusarlo. Al terminar, todo vuelve a lo normal y un punto de control libera el WAL de la
  carga. Sin esto, con la masiva quedaban 8 GB ocupados de más.
- **Memoria.**
  - `shared_buffers=1GB`;
  - `maintenance_work_mem=1GB`, para los índices de la masiva;
  - 1 GB de `/dev/shm` (`shm_size`) para las consultas en paralelo: el límite normal de Docker, 64 MB, no alcanza.

  En Docker Desktop, dale al menos 4 GB a la máquina virtual.

Los ajustes fijos están en `docker/postgresql.conf` y entran al `postgresql.conf` del volumen al crearlo. Los de la
construcción los pone y los quita `docker/iniciar.sh`.

### Configurar (`.env`)

Copia `.env.ejemplo` como `.env` y cambia lo que necesites:

| Variable | Por omisión | Para qué |
|---|---|---|
| `IMSS_USUARIO`, `IMSS_CONTRASENA` | `imss`, `imss` | usuario del servidor. Solo cuentan al crear el volumen; para cambiarlos, `docker compose down -v` |
| `IMSS_PUERTO` | `5433` | puerto en tu computadora |
| `IMSS_ESCUCHA` | `127.0.0.1` | solo esta computadora; `0.0.0.0` acepta también la red local (cambia antes la contraseña) |
| `IMSS_CARGA` | vacío | vacío o `basica`: 5,000 derechohabientes; `masiva`: el millón (ver abajo) |
| `IMSS_DERECHOHABIENTES` | vacío | otro volumen para la carga elegida |

### La base completa (el millón)

Por omisión se construye la base pequeña. La completa se monta con un solo comando, desde la carpeta del proyecto:

```
python3 montar_completa.py
```

El script hace tres cosas:
- Usa los catálogos depurados que vienen en el repositorio (`datos/catalogos/`).
- No pregunta nada: reemplaza la base actual (lo capturado a mano se pierde; respáldalo antes con `pg_dump`).
- Ejecuta `docker compose down -v` y `docker compose up -d --build --wait` con `IMSS_CARGA=masiva`.

En la completa se usa cada dato de los catálogos al menos una vez:
- todas las unidades, servicios, áreas, especialidades y modalidades;
- todos los registros patronales;
- todos los medicamentos, estudios y parámetros.

Al construirla, `sql/33_cobertura.sql` lo comprueba y detiene la construcción si algo queda sin usar.

Sin Docker, `python3 montar_completa.py --sin-docker` hace lo mismo en tu PostgreSQL; agrega `--host`, `--puerto` y
`--usuario` si hace falta. Para volver a la pequeña: `docker compose down -v` y `docker compose up -d --build
--wait`.

El contenedor genera el millón, lo carga, exige las reglas y borra los CSV del contenedor.

Medido con el generador actual en la corrida del 10 de diciembre de 2026: unos 40 minutos con 2 núcleos, 3.6 GB de CSV
y unos 16 GB de disco mientras construye.

### Desde otro contenedor

Un cliente que también corre en Docker (por ejemplo, pgAdmin) no llega a `localhost:5433`, porque dentro de su
contenedor `localhost` es él mismo. Tienes dos opciones:
- en Docker Desktop, usa el servidor `host.docker.internal` y el puerto `5433`;
- conecta el cliente a la red de este proyecto, con `docker network connect imss_default NOMBRE_DEL_CONTENEDOR`, y
  usa el servidor `bd` y el puerto `5432`.

## Requisitos (sin Docker)

- Python 3 (solo biblioteca estándar).
- PostgreSQL 15 o posterior con la extensión `btree_gist` (paquetes *contrib*). Probado en 18.
- Opcional: `rsvg-convert` (para las imágenes).

## Un solo comando (desde la carpeta raíz)

| Para | Comando |
|---|---|
| Probar todo sin tocar tu servidor | `python3 construir.py --temporal` |
| Crear la base `imss` en tu servidor y conectarte a ella con cualquier cliente | `python3 construir.py` |
| Otro servidor (local, contenedor o remoto) | agrega `--host`, `--puerto` y `--usuario` (la contraseña va en `PGPASSWORD`, o la pregunta una vez) |
| Borrarla y crearla de nuevo | `python3 construir.py --recrear` |
| Otro nombre de base | `python3 construir.py --base imss_pruebas` |
| Solo regenerar CSV y scripts de SQL puro | `python3 construir.py --solo-archivos` |
| No regenerar los CSV | agrega `--sin-regenerar` |
| **Carga básica** (5,000 derechohabientes; la de por omisión) | no agregues nada, o `--carga basica` |
| **Carga masiva** (1,000,000) | agrega `--carga masiva`, o usa `python3 montar_completa.py --sin-docker` |
| Otro volumen para la carga elegida | agrega `--derechohabientes 30000` |
| Guardar como referencia la masiva recién generada | agrega `--actualizar-huella` (solo si el generador cambió a propósito) |

### Las dos cargas

Las dos salen del mismo generador, con la misma plantilla y las mismas reglas; cambian el volumen y la forma de
insertar. Se usa una u otra en cada base (las dos juntas chocarían en los IDs).

| | Carga básica | Carga masiva |
|---|---|---|
| Derechohabientes | 5,000 (5,713 registros: quien cotiza y fue beneficiario tiene dos) | 1,000,000 (1,144,715 registros) |
| Filas ficticias | 193,296 | unos 35 millones (34,864,261 en la corrida del 10 de diciembre de 2026; con 20,000, 851,579) |
| CSV | `datos/csv_basica/` (**en git**) | `datos/csv_masiva/` (3.6 GB, se genera). Si hay una huella de referencia (`--actualizar-huella` escribe `datos/csv_masiva.sha256`), se compara archivo por archivo |
| Script | `sql/21_carga_basica.sql` | `sql/22_carga_masiva.sql` |
| Cómo inserta | `\copy` con todo activo: cada fila pasa por llaves primarias, UNIQUE, CHECK, llaves foráneas y las validaciones de los disparadores (en modo carga, sin los automáticos: ver [disparadores](disparadores.md)) | como `pg_restore`: `\copy` sin llaves foráneas, índices secundarios ni disparadores; las llaves primarias, UNIQUE y CHECK siguen activos. Al final repone índices y llaves foráneas, y PostgreSQL revisa cada llave contra todas las filas |
| Antes del COMMIT | `fn_exigir_reglas()`: reglas de disparadores, cardinalidades del E-R y coherencia entre módulos | lo mismo, dentro de `fn_carga_masiva_fin()` |
| `construir.py --temporal` | menos de un minuto | con el millón, unos 40 minutos con 2 núcleos |
| Desde el editor de un cliente, sin `construir.py` | `INSERT` (`sql/sql_puro/3_carga_basica_*.sql`) | `3_carga_masiva_psql.sql`, solo con el cliente `psql` |

En ninguna de las dos se confirma algo que viole una regla: si un dato rompe una llave, un UNIQUE, una cardinalidad
o una regla de negocio, la transacción entera se deshace. Los IDs de cada tabla ficticia van de 1 al total, sin
huecos, y las secuencias quedan listas para el siguiente `INSERT` (`sql/30`, sección 1, lo muestra tabla por tabla).

La masiva ocupa unos 3.6 GB de CSV y unos 16 GB de disco mientras se construye. En la corrida del 10 de diciembre de 2026
(34,864,261 filas ficticias) tardó unos 40 minutos con 2 núcleos. El servidor desechable guarda sus datos en una carpeta `servidor_temporal_*` dentro del proyecto y
la borra al terminar.

La conexión se configura con `--host`, `--puerto` y `--usuario`, o con `PGHOST`, `PGPORT`, `PGUSER` y `PGPASSWORD`.
Si el servidor pide contraseña y no está en `PGPASSWORD`, `construir.py` la pregunta una vez. Si un paso falla, se
detiene y deja el detalle en `construccion.log`.

## Qué hace, en orden

| # | Paso | Script | Falla si… |
|---|---|---|---|
| 0 | Catálogos depurados | `datos/depurar_catalogos.py --verificar` | `datos/catalogos/` rompe una llave, una referencia, un formato o una regla de negocio (ver `docs/catalogos.md`) |
| 2 | Datos ficticios → CSV (afiliaciones desde 2000; datos clínicos de enero de 2026 a febrero de 2027), un proceso por estado (`--procesos N`): siempre la básica y, con la carga masiva, la masiva (si hay huella de referencia, se compara; si difiere, avisa) | `datos/generar_datos_inventados.py`, su plantilla `datos/plantilla.py` y las reglas de `datos/reglas/` | una fila no tiene las columnas esperadas |
| 3 | Scripts de SQL puro, para el editor de cualquier cliente | `datos/exportar_sql_puro.py` | un CSV no coincide con su carga |
| 4 | Estructura, reglas, vistas, revisión de reglas y funciones de carga masiva | `sql/00` a `sql/14` | error de SQL |
| 5 | Comparación con el diagrama | `datos/verificar_modelo.py` | la base difiere de `modelo/IMSS_relacional_v20.drawio`: tablas, columnas, tipos, NN, PK, FK, UQ, CK, UNIQUE de varias columnas (U1…), UNIQUE parciales (UQ*) o exclusiones (EX) |
| 6 | Cargas | `sql/20` (catálogos depurados) y `sql/21` (básica) o `sql/22` (masiva); ambas llaman a `fn_exigir_reglas()` antes del COMMIT | un dato rompe una llave, una cardinalidad o una regla |
| 7 | Verificación | `sql/30_verificacion.sql` | alguna de las 127 comprobaciones no da 0 (7 de disparadores, 19 de llaves y cardinalidad, 70 de coherencia y políticas, 31 clínicas y de contenido —entre ellas, que cada regla de `datos/reglas` apunte a algo del catálogo—, y tablas vacías) |
| 7b | Validación de los datos generados | `sql/35_validacion_datos.sql` (`-v carga=basica` o `masiva`) | una regla del generador (fechas, calendario, horario, enrutamiento, recetas) da violaciones, o un caso de la matriz de su carga da 0 |
| 7c | Consistencia, sentido común y trazabilidad | `sql/36_trazabilidad.sql` | la cadena de un derechohabiente no cuadra (beneficiario → titular → afiliación → registro patronal → OOAD; adscripción → UMF), un dato no tiene sentido (edad, domicilio, apellidos, signos vitales, dos consultas el mismo día, dato personal que no se ve ficticio) o falta un parentesco. Muestra además la trazabilidad de una persona de cada parentesco y las citas por derechohabiente |
| 8 | Pruebas de reglas | `sql/31_pruebas_reglas.sql` | un dato inválido es aceptado, la revisión no detecta un hueco, un flujo de captura a mano no queda completo, o la carga masiva deja pasar un dato inválido (204 casos) |
| 9 | Consultas de ejemplo | `sql/32_consultas.sql` | error de SQL |
| 9b | Cobertura de catálogos (solo la completa) | `sql/33_cobertura.sql` | algún dato de catálogo quedó sin usar |
| 9c | Pendientes de datos | `sql/34_pendientes.sql` | nunca falla: lista, por sección, lo que falta por investigar o decidir (ver `Desarrollo/11_pendientes_y_entrada_de_datos.md`) |
| 10 | Diagrama | `modelo/generar_diagrama.py` → `docs/diagramas/` y `docs/esquema-relacional.md` | el acomodo o la clasificación quedaron desactualizados |

## Conectarse desde cualquier cliente

`construir.py` deja la base en el servidor y, al terminar, muestra los datos de conexión. Desde ahí sirve
cualquier cliente de PostgreSQL: DBeaver, pgAdmin, DataGrip, la extensión de PostgreSQL de VS Code, TablePlus,
Beekeeper, `psql`… y cualquier lenguaje anfitrión con su controlador. Todos piden lo mismo:

| Dato | Valor |
|---|---|
| Tipo de servidor o controlador | PostgreSQL |
| Servidor (host) | el de tu servidor; si corre en tu computadora, `localhost` |
| Puerto | el de tu servidor (por omisión, `5432`) |
| Base | `imss` (o la que diste con `--base`) |
| Usuario y contraseña | los de tu servidor; los mismos con que corriste `construir.py` |
| URL | `postgresql://USUARIO@localhost:5432/imss`; en JDBC, `jdbc:postgresql://localhost:5432/imss` |

Desde una terminal: `psql -h localhost -p 5432 -U USUARIO -d imss`.

**Con Docker**: servidor `localhost`, puerto `5433`, base `imss`, usuario `imss`, contraseña
`imss` (o los de tu `.env`); URL `postgresql://imss:imss@localhost:5433/imss`.

Todas las tablas están en el esquema `public`, así que en SQL se escriben sin prefijo (`cita`). Las consultas de
ejemplo están en `sql/32_consultas.sql`: ábrelo en el editor del cliente y ejecuta cada consulta aparte.

## Cargar desde el editor de un cliente (sin `construir.py` ni `psql`)

Solo hace falta si no puedes correr `construir.py` ni `psql`, por ejemplo con un servidor remoto al que solo llegas
desde un cliente gráfico. Genera los scripts (`python3 construir.py --solo-archivos`), crea una base vacía (UTF8) y
ejecuta los archivos de `sql/sql_puro/` como script, en este orden:

| Orden | Archivo | Qué esperar |
|---|---|---|
| 1 | `1_estructura.sql` | 36 tablas, reglas, vistas, funciones de revisión y de carga masiva |
| 2 | `2_catalogos.sql` | catálogos depurados |
| 3 | **Una** de las dos cargas: | |
| | `3_carga_basica_01.sql` … `_04.sql`, **en orden** | carga básica con `INSERT`: corre en el editor de cualquier cliente. Cada archivo es una transacción; el último ajusta las secuencias y exige todas las reglas |
| | `3_carga_masiva_psql.sql` (solo si ya generaste la masiva) | usa `\copy`, así que solo corre con el cliente `psql`: `psql -d imss -f sql/sql_puro/3_carga_masiva_psql.sql` (algunos clientes gráficos lo invocan; en DBeaver, *Herramientas* → *Ejecutar script*). Sus rutas son absolutas: solo sirve en la computadora donde se generó |
| 4 | `4_verificacion.sql` | filas por tabla con su rango de IDs (sin huecos) y las 127 comprobaciones en 0 (con la masiva tarda un minuto) |
| 5 | `5_pruebas_reglas.sql` | 204 de 204 correctas; no deja cambios |
| 6 | `6_consultas.sql` | 25 consultas que cruzan módulos; conviene ejecutar cada una aparte |

Son SQL puro, sin órdenes de `psql`. Cada archivo es una transacción. Si algo falla, corrige y ejecuta `ROLLBACK`
antes de reintentar; para empezar de cero, borra la base y créala otra vez. Los archivos de `sql/sql_puro/` se
generan: no se editan a mano. En el editor de cada cliente gráfico aún no se han probado.

## Dónde cambiar cada cosa

| Cambio | Archivo |
|---|---|
| Una tabla o columna | primero `modelo/IMSS_relacional_v20.drawio`, luego `sql/01`–`10`; `construir.py` las compara (y avisa de columnas repetidas o flechas sueltas en el dibujo) |
| Una regla | `CHECK` en `sql/01`–`10`, o disparador en `sql/11` (y su caso en `sql/31`) |
| Un catálogo de la fuente nueva | la entrega va en `datos/fuentes/Parte-N.zip` y las reglas en `datos/fuentes/complementos/`; luego `python3 datos/depurar_catalogos.py` (ver `docs/catalogos.md`) |
| Cantidad, años o forma de los datos ficticios | `datos/generar_datos_inventados.py` (constantes al inicio: `CARGAS`, `ESCALA_CITAS`, `PERSONAS_POR_UMF`, `INICIO`, `HOY`, `NAC_MIN`, `NAC_MAX`) |
| Una regla de cardinalidad o de coherencia que las cargas exigen | `sql/13_revision.sql` (y su caso en `sql/31`) |
| Nombres, apellidos, puestos, textos clínicos y reglas por sexo | `datos/plantilla.py` |
| Criterios clínicos y de contenido: fármacos, edades, padecimientos, signos vitales, códigos postales… | `datos/reglas/*.csv` (ver `datos/reglas/README.md`) |

Después de cualquier cambio: `python3 construir.py --temporal`.

No edites `sql/20`, `sql/21`, `sql/22` ni los CSV: los generadores los sobrescriben.

## Fecha de corte de los datos

Los datos ficticios van del **1 de enero de 2000 al 2 de diciembre de 2026**: hasta ese día hay citas atendidas,
y después solo citas programadas (hasta mayo de 2027). Las verificaciones se hacen a la fecha de corte, así que la
base se puede construir en cualquier fecha.

Las vistas, en cambio, calculan la vigencia con la fecha actual (`CURRENT_DATE`). Desde el 1 de agosto de 2027 vencen
algunas vigencias, y `v_derechohabiente` mostrará sin derecho a personas que lo tenían a la fecha de corte. Para moverlo, regenera los datos con otra fecha de corte (`HOY` en
`datos/generar_datos_inventados.py`).
