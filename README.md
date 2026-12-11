# Base de datos IMSS

Base de datos relacional en PostgreSQL basada en el modelo del IMSS (derechohabientes, citas, expedientes, farmacia,
laboratorio, hospitalización e incapacidades), con datos ficticios y un servidor listo para levantar con Docker.

> **Proyecto académico.** No es un sistema oficial ni está afiliado al IMSS. Todas las personas, citas y expedientes
> son ficticios.

| | |
|---|---|
| Modelo | 40 tablas en el esquema `public`, 276 columnas y 52 llaves foráneas, 13 circuitos (relacional v20, con el módulo de estudios de laboratorio y gabinete) |
| Motor | PostgreSQL 18 (en Docker) |
| Datos | afiliaciones desde 2000 y datos clínicos de enero de 2026 a febrero de 2027, sobre 31,099 filas de los catálogos depurados (17 tablas) (`datos/catalogos/`). Dos cargas con las mismas reglas: |
| · carga básica (por omisión) | 5,000 derechohabientes ficticios (5,420 registros: quien cotiza y fue beneficiario tiene dos), 274,907 filas, unas 5 citas por persona |
| · carga masiva | `python3 montar_completa.py`: un millón de derechohabientes (1,079,371 registros; unos 38 millones de filas ficticias), con todos los datos de los catálogos en uso |
| Comprobaciones | 134 verificaciones de consistencia, la validación de los datos generados (`sql/35`), 17 reglas de consistencia, sentido común y trazabilidad del derechohabiente (`sql/36`) y 203 pruebas de reglas, en cada construcción |

## Requisitos

| Necesitas | Para qué | Cómo comprobarlo |
|---|---|---|
| [Git](https://git-scm.com/downloads) | descargar el proyecto | `git --version` |
| [Docker](https://docs.docker.com/get-started/get-docker/) con Compose v2 | ejecutar el servidor (Docker Desktop en Windows y macOS; Docker Engine en Linux) | `docker compose version` |
| Un cliente de PostgreSQL | consultar la base: DBeaver, pgAdmin, DataGrip, VS Code, `psql`… | — |

Recursos: unos 2 GB de disco y 4 GB de memoria para Docker. No hace falta instalar PostgreSQL ni Python. Si no puedes
usar Docker, consulta [Instalación sin Docker](#instalación-sin-docker).

## Instalación

**1. Descarga el proyecto.**

```
git clone https://github.com/chamberstasis-arch/Bases_de_Datos_IMSS.git
cd Bases_de_Datos_IMSS
```

**2. Levanta el servidor.** Con Docker abierto (en Windows y macOS, abre antes Docker Desktop):

```
docker compose up -d --wait
```

La primera vez descarga PostgreSQL, construye la base, la carga y la verifica. Casi todo el tiempo es la descarga de
PostgreSQL (unos 650 MB); la construcción de la base toma menos de un minuto. El comando termina cuando la base está
lista.

**3. Comprueba que funciona.**

```
docker compose exec bd psql -U imss -d imss -c "SELECT count(DISTINCT curp) FROM derechohabiente"
```

Debe responder `5000` (personas; son 5,420 registros, porque quien cotiza y fue beneficiario tiene dos).

**4. Conéctate con tu cliente.** Usa los datos de la sección siguiente.

**5. (Opcional) Monta la base completa, con el millón de derechohabientes.** Por omisión el servidor trae la base
pequeña (5,000). Para la completa (unos 38 millones de filas ficticias), con Docker abierto:

```
python3 montar_completa.py
```

- Usa los catálogos depurados del repositorio (`datos/catalogos/`): no hay que descargar nada más.
- Tarda de 20 a 40 minutos, según los núcleos (40 con 2), y necesita unos 16 GB libres mientras construye (3.6 GB son de CSV). Para ver el avance, en otra terminal: `docker compose logs -f bd`.
- No pregunta nada: **reemplaza la base actual**. Lo que hayas capturado a mano se pierde; respáldalo antes con
  `pg_dump` (ver [Actualizar a la versión más reciente](#actualizar-a-la-versión-más-reciente)).
- La carga cumple las mismas reglas que la pequeña. Antes de confirmar exige todas las validaciones (modalidad del
  registro patronal, puesto, seguro facultativo, continuación voluntaria…). También comprueba que se use todo dato de
  catálogo que se puede usar. Si algo no cumple, no guarda nada.

Comprueba que quedó cargada: el mismo comando del paso 3 debe responder `1000000`. Sin Docker:
`python3 montar_completa.py --sin-docker` (agrega `--host`, `--puerto` y `--usuario` si hace falta). Para volver a la
pequeña: `docker compose down -v` y luego `docker compose up -d --build --wait`.

## Conectarse desde un cliente

Cualquier cliente de PostgreSQL pide los mismos datos:

| Dato | Valor |
|---|---|
| Tipo de conexión | PostgreSQL |
| Servidor (host) | `localhost` |
| Puerto | `5433` |
| Base de datos | `imss` |
| Usuario | `imss` |
| Contraseña | `imss` |
| URL | `postgresql://imss:imss@localhost:5433/imss` |
| JDBC | `jdbc:postgresql://localhost:5433/imss` |

- **DBeaver:** *Base de datos* → *Nueva conexión* → *PostgreSQL* → escribe servidor, puerto, base, usuario y
  contraseña → *Finalizar*. Si pide descargar el controlador, acepta.
- **pgAdmin:** clic derecho en *Servers* → *Register* → *Server*. En *General*, un nombre; en *Connection*, los datos de
  la tabla.
- **Terminal:** `psql -h localhost -p 5433 -U imss -d imss` (contraseña `imss`).
- **Un lenguaje de programación:** usa la URL o los datos de la tabla con el controlador de PostgreSQL del lenguaje.

Todas las tablas están en el esquema `public` (`cita`, `receta`…). Hay 25 consultas de ejemplo que cruzan módulos en [`sql/32_consultas.sql`](sql/32_consultas.sql).

Si el cliente corre en otro contenedor, o quieres abrir el servidor a tu red local, ve a la
[guía avanzada](docs/guia-avanzada.md).

## Uso diario

| Quiero… | Comando |
|---|---|
| Apagar el servidor (los datos se conservan) | `docker compose stop` |
| Encenderlo de nuevo | `docker compose start` |
| Ver el registro de la construcción | `docker compose logs` |
| Borrar todo y reconstruir desde cero | `docker compose down -v` y luego `docker compose up -d --build --wait` |
| Aplicar cambios nuevos del repositorio | ver [Actualizar a la versión más reciente](#actualizar-a-la-versión-más-reciente) |
| Montar la base completa, con el millón de derechohabientes (de 20 a 40 minutos) | `python3 montar_completa.py` |
| Volver a la base pequeña | `docker compose down -v` y luego `docker compose up -d --build --wait` |

Los comandos se ejecutan dentro de la carpeta del proyecto.

## Actualizar a la versión más reciente

La base se construye una sola vez, cuando se crea el volumen. Después, cada arranque solo la enciende. Por eso
`git pull` por sí solo no cambia nada en el servidor: si el repositorio trae cambios en tablas, columnas, reglas o
datos, hay que rehacer la imagen y la base:

```
git pull
docker compose down -v
docker compose up -d --build --wait
```

- `git pull` baja los cambios. Si avisa que tienes archivos modificados, revísalos con `git status` antes de seguir.
- `docker compose down -v` borra el contenedor **y el volumen con la base anterior**. Sin `-v` el volumen se queda
  y el registro dice «La base «imss» ya está construida»: seguirías con la versión vieja.
- `--build` arma la imagen otra vez con los archivos nuevos. Sin él, Docker reutiliza la copia anterior del
  proyecto.

**Lo que capturaste a mano se pierde con `-v`.** Si lo necesitas, respáldalo antes de borrar:

```
docker compose exec bd pg_dump -U imss -d imss > respaldo.sql
```

El respaldo trae la estructura vieja: sirve para consultar o copiar los datos, pero puede no cargar tal cual en la
base nueva si cambiaron las columnas.

**Comprobar la actualización.** `docker compose logs bd` debe terminar con «Base «imss» lista», sin líneas que
empiecen con ✗. Para revisar una tabla en particular, por ejemplo la nota médica:

```
docker compose exec bd psql -U imss -d imss -c "\d nota_medica"
```

Sin Docker, basta con `git pull` y luego `python3 construir.py --recrear`.

## Configuración opcional

Para cambiar el puerto, el usuario, la contraseña o la carga de datos, copia `.env.ejemplo` como `.env`, edítalo y
reconstruye. Cada variable está explicada en el archivo y en la [guía avanzada](docs/guia-avanzada.md#configurar-env).
El usuario y la contraseña solo cuentan al crear la base: para cambiarlos, `docker compose down -v` primero.

## Solución de problemas

| Síntoma | Qué hacer |
|---|---|
| `Cannot connect to the Docker daemon` | abre Docker Desktop, o inicia el servicio de Docker (`sudo systemctl start docker`) |
| `port is already allocated` | el puerto 5433 está ocupado: pon otro en `IMSS_PUERTO` dentro de `.env` |
| El contenedor se detiene al arrancar | `docker compose logs` indica el paso que falló; al volver a arrancar se intenta de nuevo |
| El cliente no conecta | espera a que `docker compose up` termine y revisa servidor `localhost`, puerto `5433`, base `imss` |
| Cambié usuario o contraseña y no se aplican | `docker compose down -v` y vuelve a levantarlo |
| Hice `git pull` pero la base no cambió | falta borrar el volumen y reconstruir: [Actualizar a la versión más reciente](#actualizar-a-la-versión-más-reciente) |
| Docker Desktop se queda sin memoria | en *Settings* → *Resources*, asígnale al menos 4 GB |

## Instalación sin Docker

Requiere Python 3 (solo biblioteca estándar) y PostgreSQL 15 o posterior con la extensión `btree_gist` (paquetes
*contrib*); probado con PostgreSQL 18. Desde la carpeta del proyecto:

| Quiero… | Comando |
|---|---|
| Probar todo sin tocar mi servidor (servidor temporal, se borra al terminar) | `python3 construir.py --temporal` |
| Crear la base `imss` en mi servidor | `python3 construir.py` |
| Rehacerla si ya existe | `python3 construir.py --recrear` |
| Usar otro servidor | agrega `--host`, `--puerto` y `--usuario` (la contraseña va en `PGPASSWORD`) |

Al terminar, `construir.py` muestra los datos de conexión de tu servidor (normalmente puerto `5432`).

**En Windows** los mismos comandos funcionan con `py` en lugar de `python3` (por ejemplo, `py construir.py --temporal`),
desde PowerShell o CMD:

- Si `psql` no está en el PATH, `construir.py` busca la versión más reciente en `C:\Program Files\PostgreSQL\<versión>\bin`.
  Si PostgreSQL está en otra carpeta, agrega su `bin` al PATH.
- La contraseña del usuario `postgres` es la que se eligió al instalar PostgreSQL. Puedes ponerla antes en la
  terminal (PowerShell: `$env:PGPASSWORD = "…"`; CMD: `set PGPASSWORD=…`) o escribirla cuando `construir.py` la pida.
  En ese caso agrega `--usuario postgres`.
- `--temporal` levanta su propio servidor en un puerto libre de `localhost`, así que no choca con el PostgreSQL ya instalado.
- La carga masiva necesita unos 16 GB libres en el disco del proyecto.
- Todo se lee y se escribe en UTF-8 y con fin de línea LF (`.gitattributes`), aunque git tenga `core.autocrlf=true`.

## Estructura del repositorio

| Ruta | Contenido |
|---|---|
| `compose.yaml`, `Dockerfile`, `docker/`, `.env.ejemplo` | servidor en Docker |
| `construir.py` | construcción y verificación automáticas de la base (por omisión, la pequeña) |
| `montar_completa.py` | monta la base completa, con el millón de derechohabientes |
| `modelo/` | modelo relacional vigente (`IMSS_relacional_v20.drawio`) y su generador de diagramas |
| `sql/` | estructura, reglas, vistas, cargas, verificación y consultas de ejemplo |
| `datos/` | generadores de datos ficticios y CSV (catálogos y carga básica) |
| `datos/fuentes/`, `datos/catalogos/` | fuente única de catálogos (entregas del equipo y complementos) y su versión depurada y validada, que genera `datos/depurar_catalogos.py` y con que se construye la base |
| `docs/` | documentación |

## Documentación

| Documento | Contenido |
|---|---|
| [Guía avanzada](docs/guia-avanzada.md) | configuración, cargas de datos, otros clientes y detalles de Docker |
| [Arquitectura](docs/arquitectura.md) | capas, reglas, derivados y datos |
| [Guía de inserción con SQL](docs/insertar-datos.md) | cómo insertar con SQL un paciente, sus citas, recetas, estudios, urgencias, hospitalizaciones e incapacidades, paso a paso |
| [Disparadores](docs/disparadores.md) | qué valida y qué completa la base sola (incluidas las reglas del IMSS de afiliación: modalidad del registro patronal, giro del patrón, puesto, seguro facultativo y continuación voluntaria), y cómo capturar a mano (alta, consulta, urgencia, hospitalización…) |
| [Esquema relacional](docs/esquema-relacional.md) | tablas, llaves y columnas en texto |
| [Diagramas](docs/diagramas/00_completo.png) | diagrama completo y uno por módulo |
| [Catálogos](docs/catalogos.md) | fuente única de catálogos, cómo se depuran, qué se corrigió, qué se apartó y qué falta |

## Datos ficticios

Los datos son ficticios y reconocibles como tales: CURP con entidad `XX`, NSS de la subdelegación `00`,
teléfonos `000` y correos en `example.com`, `.net` y `.org`.
