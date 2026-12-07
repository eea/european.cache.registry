import io
import sys
import threading

import pytest
from flask import url_for

from cache_registry.api.commands import stdout_redirect
from cache_registry.sync.utils import _get_model
from instance.settings import FGAS


@pytest.mark.parametrize(
    "endpoint, kwargs",
    [
        ("api.company-list", {"domain": FGAS}),
        ("misc.export-company-list", {"domain": FGAS}),
        ("misc.export-user-list", {"domain": FGAS}),
        ("misc.export-user-list-json", {"domain": FGAS}),
        ("misc.settings", {}),
        ("misc.crashme", {}),
    ],
)
def test_endpoints_require_token(anonymous_client, endpoint, kwargs):
    resp = anonymous_client.get(url_for(endpoint, **kwargs), expect_errors=True)
    assert resp.status_code == 401


def test_check_sync_stays_public(anonymous_client):
    # Used by monitoring; only returns "success"/"failed".
    resp = anonymous_client.get(
        url_for("misc.log-check_sync", domain=FGAS), expect_errors=True
    )
    assert resp.status_code != 401


def test_empty_api_token_rejects_everything(app, anonymous_client):
    app.config["API_TOKEN"] = ""
    resp = anonymous_client.get(
        url_for("api.company-list", domain=FGAS), expect_errors=True
    )
    assert resp.status_code == 401
    resp = anonymous_client.get(
        url_for("api.company-list", domain=FGAS),
        headers={"Authorization": ""},
        expect_errors=True,
    )
    assert resp.status_code == 401


def test_admin_removed(client):
    assert client.get("/admin/", expect_errors=True).status_code == 404


def test_get_model_rejects_non_models():
    assert _get_model("Type").__tablename__
    for name in ("__import__", "db", "os", "Nope"):
        with pytest.raises(ValueError):
            _get_model(name)


def test_stdout_redirect_is_per_thread():
    other_thread_done = threading.Event()
    captured_other = io.StringIO()

    def other():
        with stdout_redirect(captured_other):
            print("other thread")
        other_thread_done.set()

    with stdout_redirect(io.StringIO()) as mine:
        thread = threading.Thread(target=other)
        thread.start()
        thread.join()
        print("main thread")
    assert other_thread_done.is_set()
    assert mine.getvalue() == "main thread\n"
    assert captured_other.getvalue() == "other thread\n"
    # Output outside a redirect goes to the real stream again.
    assert sys.stdout._target() is not mine
