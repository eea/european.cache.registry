#!/bin/sh
# Start the image the way production runs it (non-root, read-only root
# filesystem, Postgres, migrations, gunicorn) and check that it serves.
#
# Usage: test/smoke.sh <image>
#
# No bind mounts: on Jenkins the agent runs in a container, so its workspace
# does not exist for the Docker daemon. Requests are made from inside the app
# container, so no port is published on the host.
set -eu

IMAGE="$1"
POSTGRES_IMAGE="${POSTGRES_IMAGE:-postgres:16-alpine}"
NAME="${SMOKE_NAME:-ecr-smoke-$$}"
NET="$NAME-net"
DB="$NAME-db"
APP="$NAME-app"
TOKEN="smoke-token-$$"

cleanup() {
  docker rm -f -v "$APP" "$DB" > /dev/null 2>&1 || true
  docker network rm "$NET" > /dev/null 2>&1 || true
}
fail() {
  echo "SMOKE TEST FAILED: $1" >&2
  echo "----- app logs -----" >&2
  docker logs "$APP" >&2 2>&1 || true
  exit 1
}
trap cleanup EXIT

docker network create "$NET" > /dev/null
# Hosts are short network aliases: the container names hold the Jenkins build tag
# and can be longer than a DNS label (63 characters), which does not resolve.
docker run -d --name "$DB" --network "$NET" --network-alias db \
  -e POSTGRES_USER=ecr -e POSTGRES_PASSWORD=ecr -e POSTGRES_DB=ecr \
  "$POSTGRES_IMAGE" > /dev/null

docker run -d --name "$APP" --network "$NET" \
  --read-only --tmpfs /tmp \
  -e FLASK_APP=cache_registry/app.py \
  -e POSTGRES_ADDR=db \
  -e DB_SCHEMA=postgresql -e DB_HOST=db \
  -e DB_USER=ecr -e DB_PASS=ecr -e DB_NAME=ecr \
  -e API_TOKEN="$TOKEN" \
  "$IMAGE" > /dev/null

# The image's HEALTHCHECK calls /healthz with the token; wait for it.
echo "Waiting for $APP to become healthy..."
status=""
for _ in $(seq 120); do
  status=$(docker inspect -f '{{.State.Status}} {{.State.Health.Status}}' "$APP")
  case "$status" in
    "running healthy") break ;;
    exited* | dead* | *unhealthy) fail "container is '$status'" ;;
  esac
  sleep 2
done
[ "$status" = "running healthy" ] || fail "not healthy after 4 minutes ('$status')"

[ "$(docker exec "$APP" id -u)" != "0" ] || fail "the app runs as root"
docker exec "$APP" sh -c 'touch /var/local/european.cache.registry/x' 2> /dev/null \
  && fail "the application directory is writable"

# status code, path, send the token?
docker exec -i -e TOKEN="$TOKEN" "$APP" python - << 'EOF' || fail "HTTP checks"
import os
import sys
import urllib.error
import urllib.request

CHECKS = [
    (401, "/healthz", False),
    (401, "/undertaking/FGAS/list", False),
    (401, "/export/user/json/FGAS", False),
    (200, "/healthz", True),
    (200, "/undertaking/FGAS/list", True),  # reads from Postgres
    (200, "/export/undertaking/FGAS", True),  # XLSX export
    (404, "/sync/fgases_debug_noneu", True),  # removed debug endpoint
]

failed = False
for expected, path, with_token in CHECKS:
    headers = {"Authorization": os.environ["TOKEN"]} if with_token else {}
    request = urllib.request.Request("http://127.0.0.1:5000" + path, headers=headers)
    try:
        response = urllib.request.urlopen(request, timeout=30)
        status, cache = response.status, response.headers.get("Cache-Control")
    except urllib.error.HTTPError as e:
        status, cache = e.code, e.headers.get("Cache-Control")
    ok = status == expected and cache == "no-store"
    failed = failed or not ok
    token = "token" if with_token else "anon "
    print(f"{'ok  ' if ok else 'FAIL'} {token} {path} -> {status} (expected {expected})")
sys.exit(1 if failed else 0)
EOF

echo "Smoke test passed"
