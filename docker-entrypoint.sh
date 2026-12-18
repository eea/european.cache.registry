#!/bin/bash
set -e

COMMANDS="shell utils db sync runserver api match"

if [ -z "$POSTGRES_ADDR" ]; then
  export POSTGRES_ADDR="postgres"
fi

# Python instead of netcat: the hardened base image has no nc
postgres_ready() {
  python -c "import socket, sys; socket.create_connection((sys.argv[1], 5432), timeout=2).close()" "$POSTGRES_ADDR" 2> /dev/null
}

while ! postgres_ready; do
  echo "Waiting for Postgres server at '$POSTGRES_ADDR' to accept connections on port 5432..."
  sleep 1s
done

# The "migrations already ran" marker lives in a writable dir (default /tmp,
# mount a tmpfs/emptyDir there when the root filesystem is read-only).
# A .skip-db-init in the work dir (e.g. dev bind mount) still skips migrations.
# The marker is written only AFTER a successful upgrade: a failed upgrade
# must be retried on the next start, not skipped. Concurrent upgrades from
# several replicas are serialized by a Postgres advisory lock in
# migrations/env.py, so running the upgrade on every start is safe.
DB_INIT_MARKER="${STATE_DIR:-/tmp}/.skip-db-init"

if [ ! -e .skip-db-init ] && [ ! -e "$DB_INIT_MARKER" ]; then
  echo "Running DB CMD: python -m flask db upgrade head"
  python -m flask db upgrade head
  touch "$DB_INIT_MARKER"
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

