# BD IMSS — del E-R a PostgreSQL

Base de datos del IMSS: modelo relacional v15 (`IMSS_relacional_v15.drawio`), scripts de PostgreSQL y datos ficticios.

> **Proyecto escolar.** No es un sistema oficial ni está afiliado al IMSS. Todas las personas, citas y expedientes
> son **ficticios**.

La base es 1:1 con el relacional: **54 tablas** en 10 esquemas (uno por módulo), 330 columnas y 75 llaves foráneas.
Se construye, se carga y se comprueba con un solo comando.

## Inicio rápido

### Opción A: con Docker (no hace falta instalar PostgreSQL ni Python)

Requiere Docker (Docker Desktop en Windows o macOS; Docker Engine con `docker compose` en Linux). Desde esta carpeta:

```
docker compose up -d --wait
```

La primera vez construye la imagen y la base (unos 15 segundos más la descarga de la imagen). Si algo falla, el
contenedor se detiene y `docker compose logs` dice por qué.

| Quiero… | Comando |
|---|---|
| Ver el avance | `docker compose logs -f` |
| Abrir `psql` | `docker compose exec bd psql -U imss -d imss` |
| Apagar o encender (la base se conserva) | `docker compose stop` · `docker compose start` |
| Reconstruir desde cero | `docker compose down -v` y luego `docker compose up -d --build --wait` |
| Cambiar puerto, usuario, contraseña o carga | copia `.env.ejemplo` como `.env` y edítalo |

### Opción B: sin Docker

Requiere Python 3 (solo biblioteca estándar) y PostgreSQL 15 o posterior con `btree_gist` (paquetes *contrib*).
Probado en PostgreSQL 18.

| Quiero… | Comando |
|---|---|
| Probarlo todo sin tocar mi servidor (servidor desechable, se borra al terminar) | `python3 construir.py --temporal` |
| Crear la base `imss` en mi servidor | `python3 construir.py` |
| Rehacerla si ya existe | `python3 construir.py --recrear` |
| Usar otro servidor | agrega `--host`, `--puerto` y `--usuario` (la contraseña, en `PGPASSWORD`) |

Solo con `psql` y la carga básica: `createdb imss && psql -v ON_ERROR_STOP=1 -d imss -f sql/instalar_todo.sql`.

`construir.py` genera los CSV, crea la estructura, la compara con el `.drawio`, carga los datos, exige las reglas,
verifica (84 comprobaciones en 0), prueba que se rechacen datos inválidos (46 casos) y corre las consultas de
ejemplo. Cada paso se detiene al primer error y deja el detalle en `construccion.log`.

## Conectarse

Desde cualquier cliente de PostgreSQL (DBeaver, pgAdmin, DataGrip, VS Code, `psql`…) o desde un lenguaje anfitrión:

| Dato | Con Docker | Sin Docker |
|---|---|---|
| Servidor | `localhost` | el de tu servidor (`localhost` si es local) |
| Puerto | `5433` | `5432`, o el de tu servidor |
| Base | `imss` | `imss` (o la de `--base`) |
| Usuario / contraseña | `imss` / `imss` | los de tu servidor |
| URL | `postgresql://imss:imss@localhost:5433/imss` | `postgresql://USUARIO@localhost:5432/imss` |

JDBC: `jdbc:postgresql://localhost:5433/imss`. Las tablas no están en `public`: cada módulo es un esquema
(`consulta.cita`, `farmacia.receta`…). Las consultas de ejemplo, 22 que cruzan módulos, están en
[`sql/32_consultas.sql`](sql/32_consultas.sql).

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

Diagrama completo: [`relacional/png/00_completo.png`](relacional/png/00_completo.png) · en texto:
[`relacional/ESQUEMA_RELACIONAL.md`](relacional/ESQUEMA_RELACIONAL.md) · arquitectura y decisiones:
[`ARQUITECTURA_v15.md`](ARQUITECTURA_v15.md).

![Tablas puente](relacional/png/01_tablas_puente.png)

## Los datos

| Origen | Qué trae | Filas |
|---|---|---|
| Catálogos oficiales (zip v15) | unidades, áreas, estudios, patrones, registros patronales, medicamentos… ya convertidos en `datos/csv_zip/` | 31,255 |
| Carga básica | 5,000 derechohabientes con afiliaciones, citas, notas, recetas, estudios, hospitalizaciones e incapacidades de 2000 a 2026 (`datos/csv_basica/`) | 294,568 |
| Carga masiva | lo mismo para 1,000,000 de derechohabientes; se genera con el zip y `construir.py` | 45,492,633 |

La carga básica es la de esta rama. La masiva necesita el zip de catálogos `Catalogos_BD_IMSS_v15-*.zip` en la raíz
(viene en la rama `proyecto-completo`), unos 4 GB para los CSV y 8 GB para la base.

Los datos son consistentes entre módulos (cada paciente se atiende en su estado y solo mientras tiene derecho; el
diagnóstico va con su sexo y edad; las defunciones cierran afiliaciones) y reconocibles como inventados: CURP con
entidad `XX`, NSS de la subdelegación `00`, folios `FIC-`, teléfonos `000`, correos en `example.com`, `.net` y `.org`.
Las dos cargas exigen 81 reglas antes de confirmar (`fn_exigir_reglas()`): si algo no cumple, no se guarda nada.

Para revisar las reglas en cualquier momento:

```sql
SELECT * FROM public.fn_revisar_cardinalidad() WHERE violaciones > 0;   -- llaves y cardinalidades del E-R
SELECT * FROM public.fn_revisar_coherencia()   WHERE violaciones > 0;   -- reglas de negocio entre módulos
SELECT * FROM public.fn_revisar_reglas()       WHERE violaciones > 0;   -- reglas de los disparadores
```

## Qué hay en el repositorio

| Ruta | Contenido |
|---|---|
| `IMSS_relacional_v15.drawio` | **el modelo vigente** |
| `sql/` | estructura (`00–12`), revisión de reglas (`13`), carga masiva (`14`), cargas (`20` zip, `21` básica, `22` masiva), verificación y pruebas (`30`, `31`), consultas (`32`) |
| `datos/` | generadores, plantilla de valores, CSV del zip y de la carga básica |
| `construir.py` | construcción y comprobación automáticas |
| `compose.yaml`, `Dockerfile`, `docker/`, `.env.ejemplo` | el servidor en Docker |
| `relacional/` | diagrama y esquema en texto, generados leyendo la base |
| `EJECUCION.md` | guía completa: opciones, las dos cargas, Docker, cargar desde el editor de un cliente |
| `ARQUITECTURA_v15.md` | arquitectura, desviaciones del diagrama y decisiones |
| `ANALISIS_CATALOGOS_v15.md` | análisis de campo del zip de catálogos (generado) |

## Problemas comunes

| Síntoma | Qué hacer |
|---|---|
| `La base «imss» ya existe` | agrega `--recrear`, o usa `--base otro_nombre` |
| `No hay datos de la carga masiva` | falta el zip: usa `--carga basica` (en Docker, deja `IMSS_CARGA` vacío o en `basica`) |
| Docker: `port is already allocated` | el puerto 5433 está ocupado: pon otro en `IMSS_PUERTO` (`.env`) |
| Docker: cambié usuario o contraseña y no cambian | solo cuentan al crear el volumen: `docker compose down -v` y vuelve a levantarlo |
| `extension "btree_gist" is not available` | instala los paquetes *contrib* de PostgreSQL |
| `Los datos violan reglas del modelo: …` | la carga no guardó nada; el mensaje dice qué regla y cuántas filas |
| Después del 31 de julio de 2027 falla «Estatus del derechohabiente distinto de su derecho calculado» | regenera con otra fecha de corte (`HOY` en `datos/generar_datos_inventados.py`) |

## Pendiente

Diccionario de datos, interfaz y conexión desde un lenguaje anfitrión, CRUD, integración y ensayo (9 de diciembre) y
entrega final (10 de diciembre).

## Qué no se publica

Formatos originales llenados y documentos de planeación (datos personales), y el zip de catálogos fuera de la rama
`proyecto-completo` (trae un número de registro patronal que parece real; en la base se sustituye por uno ficticio).
