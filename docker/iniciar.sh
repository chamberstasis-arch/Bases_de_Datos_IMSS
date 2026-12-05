#!/usr/bin/env bash
# Punto de entrada del contenedor. Arranca PostgreSQL con el entrypoint de la imagen oficial y, si la base «imss» no
# existe (primer arranque, o un intento anterior que no terminó), la construye y verifica con construir.py.
# Se construye con el nombre «imss_construccion» y se renombra al final: ningún cliente ve una base a medias, y si
# algo falla no queda una «imss» incompleta (el siguiente arranque vuelve a empezar).
set -Eeuo pipefail

BASE=imss
EN_CONSTRUCCION=imss_construccion

docker-entrypoint.sh "$@" &
servidor=$!
construccion=
# docker stop manda SIGINT (STOPSIGNAL de la imagen oficial): se corta la construcción, si la hay, y PostgreSQL se
# apaga rápido y limpio
detener() {
    if [ -n "$construccion" ]; then kill -TERM "$construccion" 2> /dev/null || true; fi
    kill -INT "$servidor" 2> /dev/null || true
    wait "$servidor" || true
    exit 0
}
trap detener INT TERM

# Al crear el volumen, la imagen oficial levanta un servidor provisional que solo escucha por socket;
# el definitivo escucha también por TCP.
until pg_isready -q -h 127.0.0.1 -p 5432 -U "$POSTGRES_USER" -d postgres; do
    if ! kill -0 "$servidor" 2> /dev/null; then wait "$servidor"; exit; fi
    sleep 1
done

export PGHOST=/var/run/postgresql PGPORT=5432 PGUSER="$POSTGRES_USER"
consulta() { psql -XAtq -v ON_ERROR_STOP=1 -d postgres -c "$1"; }

if [ "$(consulta "SELECT 1 FROM pg_database WHERE datname = '$BASE'")" = 1 ]; then
    echo "La base «$BASE» ya está construida."
else
    echo "Construyendo la base «$BASE»: unos segundos con la carga básica, unos 10 minutos con la masiva…"
    opciones=(--base "$EN_CONSTRUCCION" --recrear)
    if [ -n "${IMSS_CARGA:-}" ]; then opciones+=(--carga "$IMSS_CARGA"); fi
    if [ -n "${IMSS_DERECHOHABIENTES:-}" ]; then opciones+=(--derechohabientes "$IMSS_DERECHOHABIENTES"); fi
    # Mientras se carga: puntos de control espaciados (menos escrituras repetidas; con la masiva, minutos menos), y el
    # WAL viejo se borra en lugar de guardarse renombrado para reusarlo (si no, se quedarían ocupados unos 8 GB)
    consulta "ALTER SYSTEM SET max_wal_size = '8GB'" > /dev/null
    consulta "ALTER SYSTEM SET checkpoint_timeout = '30min'" > /dev/null
    consulta "ALTER SYSTEM SET wal_recycle = off" > /dev/null
    consulta "SELECT pg_reload_conf()" > /dev/null
    # En segundo plano para que docker stop no tenga que esperar a que termine. sed quita los datos de conexión que
    # imprime construir.py: son los de dentro del contenedor.
    gosu postgres python3 /imss/construir.py "${opciones[@]}" \
        > >(sed -u '/^Conéctate desde cualquier cliente/,/no en public\.$/d') &
    construccion=$!
    if wait "$construccion"; then
        construccion=
        rm -rf /imss/datos/csv_masiva          # ya están en la base: libera unos 4 GB del contenedor
        # De vuelta a los valores normales. El punto de control borra el WAL de la carga (con la masiva, varios GB).
        consulta "ALTER SYSTEM RESET max_wal_size" > /dev/null
        consulta "ALTER SYSTEM RESET checkpoint_timeout" > /dev/null
        consulta "SELECT pg_reload_conf()" > /dev/null
        consulta "CHECKPOINT" > /dev/null
        consulta "ALTER SYSTEM RESET wal_recycle" > /dev/null
        consulta "SELECT pg_reload_conf()" > /dev/null
        # Al final, para que «healthy» (la base «imss» existe) signifique que ya terminó todo
        consulta "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$EN_CONSTRUCCION'" > /dev/null
        consulta "ALTER DATABASE $EN_CONSTRUCCION RENAME TO $BASE"
    else
        echo "✗ No se pudo construir la base «$BASE». El detalle está arriba y en /imss/construccion.log" \
             "(docker compose cp bd:/imss/construccion.log .). Al volver a arrancar se intenta de nuevo." >&2
        kill -INT "$servidor"
        wait "$servidor" || true
        exit 1
    fi
fi

cat << FIN
Base «$BASE» lista. Conéctate desde cualquier cliente de PostgreSQL (DBeaver, pgAdmin, DataGrip, VS Code, psql…):
    servidor localhost · puerto ${IMSS_PUERTO:-5433} · base $BASE · usuario $POSTGRES_USER
    contraseña: la de IMSS_CONTRASENA en .env (por omisión, imss)
    URL: postgresql://$POSTGRES_USER@localhost:${IMSS_PUERTO:-5433}/$BASE  ·  JDBC: jdbc:postgresql://localhost:${IMSS_PUERTO:-5433}/$BASE
    Las tablas están en un esquema por módulo (organizacion, personal, consulta…), no en public.
FIN

wait "$servidor"
