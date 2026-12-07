import contextlib
from io import StringIO
import sys
import threading

from flask import current_app, request


from cache_registry.api.views import ApiView
from cache_registry.match import call_run, call_flush
from cache_registry.sync.commands import (
    call_auditors,
    call_bdr,
    call_fgases,
    call_licences,
    call_ods,
    call_stocks,
    call_sync_collections_title,
)


class _ThreadLocalStdout:
    """sys.stdout replacement that sends prints to a per-thread buffer.

    The sync commands report progress with print(). Swapping sys.stdout
    directly is process-wide, so with a threaded server one request's
    response could include another request's output. With this proxy each
    thread only captures its own prints; other threads write to the original
    stream.
    """

    def __init__(self, default):
        self._default = default
        self._local = threading.local()

    def _target(self):
        return getattr(self._local, "buffer", None) or self._default

    def write(self, data):
        return self._target().write(data)

    def flush(self):
        return self._target().flush()

    def __getattr__(self, name):
        return getattr(self._target(), name)


_install_lock = threading.Lock()


@contextlib.contextmanager
def stdout_redirect(where):
    with _install_lock:
        if not isinstance(sys.stdout, _ThreadLocalStdout):
            sys.stdout = _ThreadLocalStdout(sys.stdout)
        proxy = sys.stdout
    previous = getattr(proxy._local, "buffer", None)
    proxy._local.buffer = where
    try:
        yield where
    finally:
        proxy._local.buffer = previous


class MgmtCommand(ApiView):
    command_func = None

    def get(self, **kwargs):
        kwargs = kwargs or request.args.to_dict()
        with stdout_redirect(StringIO()) as output:
            try:
                success = self.command_func(**kwargs)
                message = ""
            except Exception:
                # Details go to the logs/Sentry, not to the API response.
                current_app.logger.exception(
                    "Command %s failed", self.__class__.__name__
                )
                success = False
                message = "Command failed; see the server logs for details."

        output.seek(0)
        message = output.read() + message
        return {"success": success, "message": message}


class SyncAuditorsView(MgmtCommand):
    command_func = staticmethod(call_auditors)


class SyncFgasesView(MgmtCommand):
    command_func = staticmethod(call_fgases)


class SyncODSView(MgmtCommand):
    command_func = staticmethod(call_ods)


class SyncLicencesView(MgmtCommand):
    command_func = staticmethod(call_licences)


class SyncStocksView(MgmtCommand):
    command_func = staticmethod(call_stocks)


class SyncCollectionsTitleView(MgmtCommand):
    command_func = staticmethod(call_sync_collections_title)


class SyncBdr(MgmtCommand):
    command_func = staticmethod(call_bdr)


class MatchRun(MgmtCommand):
    command_func = staticmethod(call_run)


class MatchFlush(MgmtCommand):
    command_func = staticmethod(call_flush)
