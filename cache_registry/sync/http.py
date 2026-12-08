from flask import current_app

CONNECT_TIMEOUT = 10


def request_timeout():
    """(connect, read) timeout for requests to upstream services.

    Without a timeout a hanging upstream blocks a sync (and a gunicorn worker)
    indefinitely. The read timeout is configurable with HTTP_TIMEOUT (seconds).
    """
    return (CONNECT_TIMEOUT, current_app.config.get("HTTP_TIMEOUT", 300))
