#!/bin/bash
set -e

COMMANDS="shell utils db sync runserver api match"

if [ -z "$POSTGRES_ADDR" ]; then
  export POSTGRES_ADDR="postgres"
fi

while ! nc -z $POSTGRES_ADDR 5432; do
  echo "Waiting for Postgres server at '$POSTGRES_ADDR' to accept connections on port 5432..."
  sleep 1s
done

# The "migrations already ran" marker lives in a writable dir (default /tmp,
# mount a tmpfs/emptyDir there when the root filesystem is read-only).
# A .skip-db-init in the work dir (e.g. dev bind mount) still skips migrations.
DB_INIT_MARKER="${STATE_DIR:-/tmp}/.skip-db-init"

if [ ! -e .skip-db-init ] && [ ! -e "$DB_INIT_MARKER" ]; then
  touch "$DB_INIT_MARKER"
  echo "Running DB CMD: python -m flask db upgrade head"
  python -m flask db upgrade head
fi

if [ "$DEBUG" = 'True' ]; then
    python -m flask run -h 0.0.0.0 -p $PORT
fi

if [ -z "$1" ]; then
  echo "Serving on port '$PORT'"
  exec gunicorn manage:app \
                --name european.cache.registry \
                --timeout 300 \
                --bind 0.0.0.0:$PORT \
                --worker-tmp-dir /dev/shm \
                --access-logfile - \
                --error-logfile -
fi

if [[ $COMMANDS == *"$1"* ]]; then
  exec python -m flask "$@"
fi

exec "$@"

