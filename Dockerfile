ARG REQFILE=requirements-prod.txt

# ---- build stage: compilers and headers only live here ----
FROM python:3.13-slim AS builder

ARG REQFILE

RUN apt-get update \
 && apt-get install -y --no-install-recommends build-essential \
 && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH

COPY requirements*.txt /tmp/req/
RUN pip install --no-cache-dir -r /tmp/req/$REQFILE \
 && pip uninstall -y -q pip \
 && python -m compileall -q /opt/venv

# ---- runtime stage ----
FROM python:3.13-slim
LABEL maintainer="EEA: IDM2 C-TEAM <eea-edw-c-team-alerts@googlegroups.com>"

ARG APP_UID=1000
ARG APP_GID=1000

ENV WORK_DIR=/var/local/european.cache.registry \
    PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=5000 \
    STATE_DIR=/tmp

# Install the Debian security updates published since the base image was
# built; netcat is used by the entrypoint to wait for Postgres. pip is not
# needed at runtime (and its vendored libraries are flagged by scanners).
RUN apt-get update \
 && apt-get upgrade -y \
 && apt-get install -y --no-install-recommends netcat-traditional \
 && rm -rf /var/lib/apt/lists/* \
 && python -m pip uninstall -y -q pip \
 && groupadd --system --gid $APP_GID app \
 && useradd --system --uid $APP_UID --gid app --home-dir /tmp --shell /usr/sbin/nologin app

COPY --from=builder /opt/venv /opt/venv
COPY docker-entrypoint.sh /bin/docker-entrypoint.sh

WORKDIR $WORK_DIR
# Code stays root-owned: the app user can read but not modify it.
# Runtime writes go to /tmp (STATE_DIR, tempfiles) and /dev/shm (gunicorn).
COPY . $WORK_DIR/
RUN chmod 0755 /bin/docker-entrypoint.sh \
 && rm -f $WORK_DIR/docker-entrypoint.sh \
 && python -m compileall -q $WORK_DIR

USER app

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
  CMD python -c "import os,urllib.request as u; u.urlopen(u.Request('http://127.0.0.1:%s/healthz' % os.environ.get('PORT', '5000'), headers={'Authorization': os.environ.get('API_TOKEN', '')}), timeout=4)" || exit 1

ENTRYPOINT ["docker-entrypoint.sh"]
