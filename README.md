# Base de datos IMSS

Base de datos relacional en PostgreSQL basada en el modelo del IMSS (derechohabientes, citas, expedientes, farmacia,
laboratorio, hospitalización e incapacidades), con datos ficticios y un servidor listo para levantar con Docker.

> **Proyecto académico.** No es un sistema oficial ni está afiliado al IMSS. Todas las personas, citas y expedientes
> son ficticios.

| | |
|---|---|
| Modelo | 38 tablas en el esquema `public`, 270 columnas y 48 llaves foráneas |
| Motor | PostgreSQL 18 (en Docker) |
| Datos | 5,000 derechohabientes ficticios, de 2000 a 2026: 206,506 filas ficticias y 31,200 de los catálogos oficiales |
| Comprobaciones | 96 verificaciones de consistencia y 90 pruebas de reglas, en cada construcción |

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
docker compose exec bd psql -U imss -d imss -c "SELECT count(*) FROM derechohabiente"
```

Debe responder `5000`.

**4. Conéctate con tu cliente.** Usa los datos de la sección siguiente.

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
| Borrar todo y reconstruir desde cero (necesario si ya tenías la base v15) | `docker compose down -v` y luego `docker compose up -d --build --wait` |

Los comandos se ejecutan dentro de la carpeta del proyecto.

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

## Estructura del repositorio

| Ruta | Contenido |
|---|---|
| `compose.yaml`, `Dockerfile`, `docker/`, `.env.ejemplo` | servidor en Docker |
| `construir.py` | construcción y verificación automáticas de la base |
| `modelo/` | modelo relacional vigente (`IMSS_relacional_v16.drawio`) y su generador de diagramas |
| `sql/` | estructura, reglas, vistas, cargas, verificación y consultas de ejemplo |
| `datos/` | generadores de datos ficticios y CSV (catálogos y carga básica) |
| `docs/` | documentación |

## Documentación

| Documento | Contenido |
|---|---|
| [Guía avanzada](docs/guia-avanzada.md) | configuración, cargas de datos, otros clientes y detalles de Docker |
| [Arquitectura](docs/arquitectura.md) | capas, reglas, derivados y datos |
| [Disparadores](docs/disparadores.md) | qué valida y qué completa la base sola, y cómo capturar a mano (alta, consulta, urgencia, hospitalización…) |
| [Esquema relacional](docs/esquema-relacional.md) | tablas, llaves y columnas en texto |
| [Diagramas](docs/diagramas/00_completo.png) | diagrama completo y uno por módulo |
| [Análisis de catálogos](docs/analisis-catalogos.md) | revisión campo por campo de los catálogos oficiales |

## Datos ficticios

Los datos son ficticios y reconocibles como tales: CURP con entidad `XX`, NSS de la subdelegación `00`, folios `FIC-`,
teléfonos `000` y correos en `example.com`, `.net` y `.org`.
