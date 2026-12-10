# Servidor PostgreSQL 18 con la base del IMSS: al primer arranque la construye y verifica con construir.py.
# Base: la imagen oficial (Debian 13), que ya trae el servidor, psql y btree_gist.
FROM postgres:18

# Python 3 (solo biblioteca estándar) para construir.py y los generadores
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 \
 && rm -rf /var/lib/apt/lists/*

# POSTGRES_DB=postgres: la base «imss» la crea construir.py. Collation C.UTF-8 interna: la más rápida y no depende
# de la versión de glibc.
ENV POSTGRES_USER=imss \
    POSTGRES_DB=postgres \
    POSTGRES_INITDB_ARGS="--locale-provider=builtin --locale=C.UTF-8" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Solo lo que necesita construir.py (ver .dockerignore)
COPY --chown=postgres:postgres . /imss
# sed: por si el clon viene de Windows (fin de línea CRLF). Los ajustes de docker/postgresql.conf se agregan a la
# plantilla de la imagen oficial y quedan en el volumen al crearlo.
RUN chown postgres:postgres /imss \
 && sed -i 's/\r$//' /imss/docker/iniciar.sh /imss/docker/postgresql.conf \
 && chmod +x /imss/docker/iniciar.sh \
 && cat /imss/docker/postgresql.conf >> /usr/share/postgresql/postgresql.conf.sample
WORKDIR /imss

ENTRYPOINT ["/imss/docker/iniciar.sh"]
CMD ["postgres"]

# «Sano» cuando la base «imss» ya está completa (se construye con otro nombre y se renombra al final)
HEALTHCHECK --interval=10s --timeout=5s --retries=3 --start-period=120m --start-interval=2s \
    CMD [ "$(psql -XAtq -U "$POSTGRES_USER" -d postgres -c "SELECT 1 FROM pg_database WHERE datname = 'imss'")" = 1 ]
