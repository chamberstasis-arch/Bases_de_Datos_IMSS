# Servidor PostgreSQL 18 con la base del IMSS: al primer arranque la construye y verifica con construir.py, y
# después cualquier cliente se conecta a él (DBeaver, pgAdmin, DataGrip, VS Code, psql, un lenguaje anfitrión…).
#
# Base: la imagen oficial de PostgreSQL (Debian 13): trae el servidor, psql y btree_gist, y está hecha para
# contenedores. Ubuntu daría lo mismo, pero habría que agregar el repositorio de PostgreSQL e instalarlo a mano.
# Alpine es más chica, pero su biblioteca C (musl) hace más lentos a Python y a PostgreSQL.
FROM postgres:18

# Python 3 (solo biblioteca estándar) para construir.py y los generadores de datos
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 \
 && rm -rf /var/lib/apt/lists/*

# POSTGRES_DB=postgres: la imagen oficial no crea otra base vacía; «imss» la crea construir.py.
# Collation C.UTF-8 del proveedor interno de PostgreSQL: la más rápida al ordenar y crear índices, sin depender de
# la versión de glibc, y con mayúsculas y minúsculas correctas en todo Unicode (á, ñ…).
ENV POSTGRES_USER=imss \
    POSTGRES_DB=postgres \
    POSTGRES_INITDB_ARGS="--locale-provider=builtin --locale=C.UTF-8" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Solo lo que necesita construir.py (ver .dockerignore): ni documentos, ni Legacy/, ni archivos privados.
COPY --chown=postgres:postgres . /imss
# sed: por si el clon viene de Windows con fin de línea CRLF. Los ajustes del servidor (docker/postgresql.conf) se
# agregan a la plantilla de postgresql.conf de la imagen oficial: quedan en el volumen al crearlo.
RUN chown postgres:postgres /imss \
 && sed -i 's/\r$//' /imss/docker/iniciar.sh /imss/docker/postgresql.conf \
 && chmod +x /imss/docker/iniciar.sh \
 && cat /imss/docker/postgresql.conf >> /usr/share/postgresql/postgresql.conf.sample
WORKDIR /imss

ENTRYPOINT ["/imss/docker/iniciar.sh"]
CMD ["postgres"]

# «Sano» cuando la base «imss» ya está completa (se construye con otro nombre y se renombra al final). Se pregunta
# desde la base postgres, para no llenar el registro de «database "imss" does not exist» mientras se construye.
HEALTHCHECK --interval=10s --timeout=5s --retries=3 --start-period=60m --start-interval=2s \
    CMD [ "$(psql -XAtq -U "$POSTGRES_USER" -d postgres -c "SELECT 1 FROM pg_database WHERE datname = 'imss'")" = 1 ]
